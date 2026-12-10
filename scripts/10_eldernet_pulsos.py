"""
Script 10 - ElderNet para sensores de pulso
Sujeito 30837 | Pulso esquerdo e direito | free-living

ElderNet: ResNet-18 pré-treinado (UK Biobank) + fine-tuned (RUSH MAP)
Estima por janela de 10 s a 30 Hz:
  - Velocidade de marcha (m/s)
  - Comprimento de passada (m)
  - Cadência (steps/min)
  - Regularidade da marcha (0–1)
  - Deteção de marcha (binário)

Referência: https://github.com/yonbrand/gait-quality
"""

import os, sys, warnings
import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader, Dataset
from scipy.signal import resample_poly
from math import gcd

warnings.filterwarnings('ignore')

# Adicionar o repo ElderNet ao path
ELDERNET_DIR = '/Users/mariana/Desktop/everything/gait-quality'
sys.path.insert(0, ELDERNET_DIR)

RAIZ  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, 'dados', 'raw')
RES   = os.path.join(RAIZ, 'resultados')
os.makedirs(RES, exist_ok=True)

FICHEIROS = {
    'left':  os.path.join(DADOS, '30837_leftwrist_freeliving.resampled-002.csv'),
    'right': os.path.join(DADOS, '30837_rightwrist_freeliving.resampled-004.csv'),
}

FS_IN   = 100   # Hz dos dados de entrada
FS_OUT  = 30    # Hz esperado pelo ElderNet
WIN_S   = 10    # segundos por janela
WIN_SAMPLES = WIN_S * FS_OUT  # 300 amostras por janela
STEP_S  = 10    # janelas não sobrepostas (pode diminuir para mais resolução)

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

# Configuração dos modelos ElderNet (de conf/models_config.txt)
MODELOS = {
    'gait_detection': dict(
        weights  = os.path.join(ELDERNET_DIR, 'weights/gait_detection_weights.pt'),
        head     = 'fc',
        output_size      = 2,
        is_classification= True,
        is_regression    = False,
        feature_vector_size = 50,
        num_layers_regressor= None,
        batch_norm       = False,
        max_mu           = None,
        name_start_idx   = 0,
    ),
    'gait_speed': dict(
        weights  = os.path.join(ELDERNET_DIR, 'weights/gait_speed_weights.pt'),
        head     = 'fc',
        output_size      = 1,
        is_classification= False,
        is_regression    = True,
        feature_vector_size = 128,
        num_layers_regressor= 0,
        batch_norm       = False,
        max_mu           = 2.0,
        name_start_idx   = 1,
    ),
    'cadence': dict(
        weights  = os.path.join(ELDERNET_DIR, 'weights/cadence_weights.pt'),
        head     = 'fc',
        output_size      = 1,
        is_classification= False,
        is_regression    = True,
        feature_vector_size = 128,
        num_layers_regressor= 1,
        batch_norm       = True,
        max_mu           = 160.0,
        name_start_idx   = 1,
    ),
    'gait_length': dict(
        weights  = os.path.join(ELDERNET_DIR, 'weights/gait_length_weights.pt'),
        head     = 'fc',
        output_size      = 1,
        is_classification= False,
        is_regression    = True,
        feature_vector_size = 128,
        num_layers_regressor= 1,
        batch_norm       = True,
        max_mu           = 2.0,
        name_start_idx   = 1,
    ),
    'regularity': dict(
        weights  = os.path.join(ELDERNET_DIR, 'weights/regularity_weights.pt'),
        head     = 'fc',
        output_size      = 1,
        is_classification= False,
        is_regression    = True,
        feature_vector_size = 128,
        num_layers_regressor= 1,
        batch_norm       = False,
        max_mu           = 1.0,
        name_start_idx   = 1,
    ),
}


class WindowDataset(Dataset):
    def __init__(self, X):
        self.X = X.astype(np.float32)
    def __len__(self):
        return len(self.X)
    def __getitem__(self, i):
        return self.X[i]


def carregar_e_reamostrar(path):
    print(f"  A carregar {os.path.basename(path)} ...")
    df = pd.read_csv(path, parse_dates=['Time'])
    df.columns = df.columns.str.strip()
    print(f"  {len(df):,} amostras @ {FS_IN} Hz | {len(df)/FS_IN/3600:.1f} h")

    accel = df[['Accel-X (g)', 'Accel-Y (g)', 'Accel-Z (g)']].values
    times = df['Time'].values

    # Resample de 100 Hz para 30 Hz
    g = gcd(FS_OUT, FS_IN)
    up, down = FS_OUT // g, FS_IN // g
    accel_30 = resample_poly(accel, up, down, axis=0)

    # Timestamps reamostrados
    n_out = len(accel_30)
    t0 = pd.Timestamp(times[0])
    t1 = pd.Timestamp(times[-1])
    times_30 = pd.date_range(t0, t1, periods=n_out)

    print(f"  Após reamostragem: {len(accel_30):,} amostras @ {FS_OUT} Hz")
    return accel_30, times_30


def criar_janelas(accel_30, times_30):
    """Cria janelas não sobrepostas de WIN_SAMPLES amostras. Shape: (N, 3, 300)."""
    step = STEP_S * FS_OUT
    n = len(accel_30)
    starts = np.arange(0, n - WIN_SAMPLES + 1, step)
    windows = np.stack([accel_30[s:s + WIN_SAMPLES].T for s in starts])  # (N, 3, 300)
    win_times = times_30[starts + WIN_SAMPLES // 2]                       # timestamp do centro
    return windows, win_times


def carregar_modelo(cfg):
    from utils import setup_model
    model = setup_model(
        net                  = 'ElderNet',
        output_size          = cfg['output_size'],
        epoch_len            = WIN_S,
        is_classification    = cfg.get('is_classification', False),
        is_regression        = cfg.get('is_regression', False),
        max_mu               = cfg.get('max_mu'),
        num_layers_regressor = cfg.get('num_layers_regressor'),
        batch_norm           = cfg.get('batch_norm', False),
        head                 = cfg.get('head'),
        eldernet_linear_output = cfg.get('feature_vector_size', 128),
        pretrained           = True,
        trained_model_path   = cfg['weights'],
        name_start_idx       = cfg.get('name_start_idx', 1),
        device               = DEVICE,
    )
    model.eval()
    return model


def inferencia(model, windows, batch_size=512, is_classification=False):
    dataset = WindowDataset(windows)
    loader  = DataLoader(dataset, batch_size=batch_size, shuffle=False, num_workers=0)
    preds   = []
    with torch.inference_mode():
        for batch in loader:
            batch = batch.to(DEVICE)
            out   = model(batch)
            if is_classification:
                out = torch.softmax(out, dim=1)[:, 1]  # prob de marcha
            preds.append(out.cpu().numpy())
    return np.concatenate(preds).flatten()


def correr_eldernet(wrist_label, path, out_csv):
    print(f"\n[{wrist_label}] A correr ElderNet ...")

    accel_30, times_30 = carregar_e_reamostrar(path)
    windows, win_times  = criar_janelas(accel_30, times_30)
    print(f"  {len(windows):,} janelas de {WIN_S}s")

    resultados = {'timestamp': win_times}

    for nome, cfg in MODELOS.items():
        print(f"  Modelo: {nome} ...", end=' ', flush=True)
        try:
            model  = carregar_modelo(cfg)
            preds  = inferencia(model, windows, is_classification=cfg.get('is_classification', False))
            resultados[nome] = preds
            print(f"ok (med={np.nanmedian(preds):.3f})")
        except Exception as e:
            print(f"ERRO: {e}")
            resultados[nome] = np.full(len(windows), np.nan)

    df_out = pd.DataFrame(resultados)
    df_out.to_csv(out_csv, index=False)
    print(f"  Guardado: {os.path.basename(out_csv)}")

    # Sumário por dia
    df_out['date'] = pd.to_datetime(df_out['timestamp']).dt.date
    # Só janelas com marcha detetada (prob > 0.5)
    df_gait = df_out[df_out['gait_detection'] > 0.5] if 'gait_detection' in df_out else df_out
    print(f"\n  Janelas com marcha: {len(df_gait):,} de {len(df_out):,} ({100*len(df_gait)/len(df_out):.1f}%)")
    print(f"  Velocidade mediana (marcha): {df_gait['gait_speed'].median():.3f} m/s")
    print(f"  Cadência mediana (marcha):   {df_gait['cadence'].median():.1f} steps/min")

    return df_out


if __name__ == '__main__':
    print("=" * 65)
    print("ELDERNET — SENSORES DE PULSO | Sujeito 30837")
    print("=" * 65)
    print(f"Device: {DEVICE}")

    for side, path in FICHEIROS.items():
        out = os.path.join(RES, f'eldernet_{side}.csv')
        try:
            correr_eldernet(side, path, out)
        except Exception as e:
            print(f"\n[ERRO {side}]: {e}")
            import traceback; traceback.print_exc()

    print("\nConcluído.")
