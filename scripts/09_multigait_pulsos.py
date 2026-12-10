"""
Script 09 - MultiGait para sensores de pulso
Sujeito 30837 | Pulso esquerdo e direito | free-living | 100 Hz

Algoritmos:
  - KheirkhahanGSD (wrist) — deteção de gait sequences
  - McCamleyIC — deteção de initial contacts
  - Cadence, WeinbergSL (wrist), Ws — cadência, comprimento de passada, velocidade

Requer: pip install git+https://github.com/DMegaritis/multigait.git
"""

import os
import sys
import warnings
import numpy as np
import pandas as pd

warnings.filterwarnings('ignore')

RAIZ  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, 'dados', 'raw')
RES   = os.path.join(RAIZ, 'resultados')
os.makedirs(RES, exist_ok=True)

FICHEIROS = {
    'left':  os.path.join(DADOS, '30837_leftwrist_freeliving.resampled-002.csv'),
    'right': os.path.join(DADOS, '30837_rightwrist_freeliving.resampled-004.csv'),
}

# Metadados do sujeito 30837 — ajustar com valores reais se disponíveis
PARTICIPANT_METADATA = {
    'height_m':      1.70,
    'arm_length_cm': 65.0,
    'leg_length_cm': 88.0,
    'foot_length_cm': 27.0,
    'sensor_height_m': 1.0,
    'sensor_locations': ['Left Wrist', 'Right Wrist'],
    'shoe_length_cm': 27.0,
}


class GaitDatapoint:
    """Estrutura mínima de datapoint compatível com o pipeline MultiGait."""
    def __init__(self, data_ss, participant_metadata, sampling_rate_hz, participant_id='30837'):
        self.data            = {'Wrist': data_ss}
        self.data_ss         = data_ss
        self.participant_metadata = participant_metadata
        self.recording_metadata   = {'sampling_rate_hz': sampling_rate_hz}
        self.sampling_rate_hz     = sampling_rate_hz
        self.participant_id       = participant_id
        self.group_label          = {'participant_id': participant_id}


def detectar_eixos(df_g):
    """
    Deteta automaticamente o eixo vertical (IS) pelo maior valor médio de gravidade.
    Devolve DataFrame com colunas acc_is, acc_ml, acc_pa em m/s².
    """
    g = 9.81
    cols = ['Accel-X (g)', 'Accel-Y (g)', 'Accel-Z (g)']
    # Média sobre os primeiros 10 000 samples para eficiência
    means = df_g[cols].iloc[:10000].mean().abs()
    is_col = means.idxmax()                     # eixo com mais gravidade → IS
    outros = [c for c in cols if c != is_col]
    # Entre os outros dois, o com maior variância → PA (antero-posterior)
    variancias = df_g[outros].iloc[:10000].var()
    pa_col = variancias.idxmax()
    ml_col = [c for c in outros if c != pa_col][0]

    df_si = pd.DataFrame({
        'acc_is': df_g[is_col] * g,
        'acc_ml': df_g[ml_col] * g,
        'acc_pa': df_g[pa_col] * g,
    }, index=df_g.index)

    print(f"  Eixo IS={is_col}  ML={ml_col}  PA={pa_col}")
    return df_si


def carregar_pulso(path):
    """Lê o CSV do pulso, converte eixos e devolve DataFrame com índice datetime."""
    print(f"  A carregar {os.path.basename(path)} ...")
    df = pd.read_csv(path, parse_dates=['Time'], index_col='Time')
    df.columns = df.columns.str.strip()
    df.index.name = 'time'
    print(f"  {len(df):,} amostras | {len(df)/100/3600:.1f} h")
    return detectar_eixos(df)


def correr_multigait(wrist_label, path, out_csv):
    from multigait.pipeline.multimobility_pipeline import MultimobilityPipelineSuggested

    print(f"\n[{wrist_label}] A correr MultiGait ...")
    df_si = carregar_pulso(path)

    dp = GaitDatapoint(
        data_ss=df_si,
        participant_metadata=PARTICIPANT_METADATA,
        sampling_rate_hz=100.0,
        participant_id=f'30837_{wrist_label}',
    )

    pipeline = MultimobilityPipelineSuggested()
    pipeline.safe_run(dp)

    # Agregar resultados
    frames = {}
    if hasattr(pipeline, 'raw_per_stride_parameters_') and pipeline.raw_per_stride_parameters_ is not None:
        frames['stride'] = pipeline.raw_per_stride_parameters_
        print(f"  {len(frames['stride'])} strides detetados")
    if hasattr(pipeline, 'per_wb_parameters_') and pipeline.per_wb_parameters_ is not None:
        frames['bout'] = pipeline.per_wb_parameters_
        print(f"  {len(frames['bout'])} walking bouts")
    if hasattr(pipeline, 'aggregated_parameters_') and pipeline.aggregated_parameters_ is not None:
        frames['agg'] = pipeline.aggregated_parameters_
        print(f"  Métricas agregadas: {list(pipeline.aggregated_parameters_.columns) if hasattr(pipeline.aggregated_parameters_, 'columns') else '...'}")

    # Guardar resultados
    for key, df in frames.items():
        path_out = out_csv.replace('.csv', f'_{key}.csv')
        try:
            df.reset_index().to_csv(path_out, index=False)
            print(f"  Guardado: {os.path.basename(path_out)}")
        except Exception as e:
            print(f"  Aviso ao guardar {key}: {e}")

    return frames


if __name__ == '__main__':
    print("=" * 65)
    print("MULTIGAIT — SENSORES DE PULSO | Sujeito 30837")
    print("=" * 65)

    for side, path in FICHEIROS.items():
        out = os.path.join(RES, f'multigait_{side}.csv')
        try:
            correr_multigait(side, path, out)
        except Exception as e:
            print(f"\n[ERRO {side}]: {e}")
            import traceback; traceback.print_exc()

    print("\nConcluído.")
