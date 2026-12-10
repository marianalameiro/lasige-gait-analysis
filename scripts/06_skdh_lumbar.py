"""
Script 06 - Pipeline SKDH para sensor lombar (tronco)
Sujeito 30837 | Dados free-living | 100 Hz

Requer: pip install scikit-digital-health
"""

import os
import numpy as np
import pandas as pd
import skdh

RAIZ  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, 'dados', 'raw')
RES   = os.path.join(RAIZ, 'resultados')
os.makedirs(RES, exist_ok=True)

FICHEIRO_TRONCO = os.path.join(DADOS, '30837_trunk-freeliving.resampled-003.csv')
OUTPUT_CSV      = os.path.join(RES, 'skdh_lumbar_bouts.csv')

# Altura do sujeito em metros — necessária para métricas espaciais
# (comprimento de passada, velocidade). Ajustar com valor real do sujeito 30837.
ALTURA_M = 1.70


def carregar_csv(caminho):
    """Lê CSV e devolve time (Unix s), accel (N,3) e fs."""
    df = pd.read_csv(caminho, parse_dates=['Time'])
    df.columns = df.columns.str.strip()

    # Tempo em Unix timestamp (segundos) — formato exigido pelo SKDH
    time = df['Time'].values.astype('datetime64[ns]').astype(np.float64) / 1e9

    accel = df[['Accel-X (g)', 'Accel-Y (g)', 'Accel-Z (g)']].values.astype(np.float64)

    # Frequência de amostragem a partir dos timestamps
    fs = 1.0 / np.median(np.diff(time))

    return time, accel, fs


if __name__ == '__main__':
    print("=" * 65)
    print("PIPELINE SKDH — SENSOR LOMBAR | Sujeito 30837")
    print("=" * 65)

    print("\nA carregar dados do tronco...")
    time, accel, fs = carregar_csv(FICHEIRO_TRONCO)
    print(f"  {len(time):,} amostras | fs={fs:.1f} Hz | {len(time)/fs/3600:.1f} h")

    pipeline = skdh.Pipeline()
    pipeline.add(skdh.preprocessing.CalibrateAccelerometer())
    # DETACH removido: requer dados de temperatura que o CSV não tem
    pipeline.add(skdh.context.PredictGaitLumbarLgbm())
    pipeline.add(
        skdh.gait.GaitLumbar(
            downsample=True,
            height_factor=0.53,
            provide_leg_length=False,
            # Bouça-Machado et al. 2021 (free-living, L5, 100 Hz): bouts com
            # duração > 5 s e >= 5 ICs. O default de 8 s descartava bouts
            # curtos (5-8 s), que são a forma mais comum de marcha em vida livre.
            min_bout_time=5.0,
            max_bout_separation_time=0.5,
            gait_event_method='v cwt',
            correct_orientation=True,
            filter_cutoff=20.0,
            filter_order=4,
            use_cwt_scale_relation=False,
            wavelet_scale='default',
            round_scale=True,
            max_stride_time=2.25,
            loading_factor=0.2,
        ),
        save_file=OUTPUT_CSV,
    )

    print("\nA correr pipeline SKDH...")
    result = pipeline.run(time=time, accel=accel, fs=fs, height=ALTURA_M)

    print("\nPipeline concluída.")
    print(f"Resultados guardados em: {OUTPUT_CSV}")

    # Mostrar sumário
    if os.path.exists(OUTPUT_CSV):
        with open(OUTPUT_CSV) as f:
            linhas = f.readlines()
        print(f"\nFicheiro gerado com {len(linhas)} linhas.")
        print("Primeiras linhas:")
        print("".join(linhas[:10]))
    else:
        print("\nResultados (dict):")
        print(result)
