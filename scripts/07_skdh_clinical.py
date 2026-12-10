"""
Script 07 - Pipeline SKDH para dados de avaliação clínica (ficheiros CWA)
Sujeitos 262 e 2357 | Sensor lombar | dados clínicos (não free-living)

Para dados clínicos remove-se DETACH e PredictGaitLumbarLgbm.
O leitor de CWA é feito em Python puro (o ReadCwa do SKDH é incompatível com Python 3.14).

Requer: pip install scikit-digital-health
"""

import os
import struct
import numpy as np
import pandas as pd
import skdh

RAIZ    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS   = os.path.join(RAIZ, 'dados', 'clinical_assessment')
RES     = os.path.join(RAIZ, 'resultados')
os.makedirs(RES, exist_ok=True)

# Altura por sujeito em metros — ajustar com valores reais
ALTURAS = {
    '262':  1.70,
    '2357': 1.70,
}

FICHEIROS = {
    '262':  os.path.join(DADOS, '262_trunk_clinical.cwa'),
    '2357': os.path.join(DADOS, '2357_trunk_clinical.cwa'),
}


def read_cwa(path):
    """Lê ficheiro CWA Axivity e devolve (time_unix, accel_g, fs)."""
    with open(path, 'rb') as f:
        data = f.read()

    samples, times = [], []
    offset  = 1024  # salta bloco de metadata (sempre 1024 bytes)
    fs      = 100.0
    g_per_c = 0.015625  # default ±8g, 10-bit

    while offset + 512 <= len(data):
        blk = data[offset:offset + 512]
        bt  = struct.unpack('<H', blk[0:2])[0]

        if bt != 0x5841:  # não é bloco 'AX'
            offset += 512
            continue

        ts_unix    = struct.unpack('<I', blk[14:18])[0]
        rate_byte  = blk[24]
        n_samp     = struct.unpack('<H', blk[28:30])[0]
        range_code = (rate_byte >> 6) & 0x3
        range_g    = 16 >> range_code              # 0→16g, 1→8g, 2→4g, 3→2g
        g_per_c    = (range_g * 2.0) / 1024.0
        fs         = 3200.0 / (1 << (15 - (rate_byte & 0x0F)))

        raw = blk[30:30 + n_samp * 4]
        if len(raw) < n_samp * 4:
            offset += 512
            continue

        for i in range(n_samp):
            v  = struct.unpack('<I', raw[i*4:i*4+4])[0]
            xr = (v >>  0) & 0x3FF; xr = xr - 1024 if xr >= 512 else xr
            yr = (v >> 10) & 0x3FF; yr = yr - 1024 if yr >= 512 else yr
            zr = (v >> 20) & 0x3FF; zr = zr - 1024 if zr >= 512 else zr
            samples.append([xr * g_per_c, yr * g_per_c, zr * g_per_c])
            times.append(ts_unix + i / fs)

        offset += 512

    return np.array(times, dtype=np.float64), np.array(samples, dtype=np.float64), fs


def correr_skdh_clinical(subject_id, path_cwa, height_m, output_csv):
    print(f"\n[{subject_id}]  {os.path.basename(path_cwa)}")

    time, accel, fs = read_cwa(path_cwa)
    dur_min = (time[-1] - time[0]) / 60
    print(f"  {len(time):,} amostras | fs={fs:.0f} Hz | {dur_min:.1f} min")

    # Para dados clínicos: tratar toda a gravação como marcha (gait_pred=True)
    # e ajustar bout mínimo para testes curtos
    pipeline = skdh.Pipeline()
    pipeline.add(
        skdh.gait.GaitLumbar(
            downsample=True,
            height_factor=0.53,
            provide_leg_length=False,
            min_bout_time=5.0,           # mais curto para testes clínicos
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
        save_file=output_csv,
    )

    result = pipeline.run(
        time=time, accel=accel, fs=fs,
        height=height_m,
        gait_pred=True,  # toda a gravação é considerada marcha
    )
    print(f"  Guardado: {output_csv}")
    return result


if __name__ == '__main__':
    print("=" * 65)
    print("PIPELINE SKDH — AVALIAÇÃO CLÍNICA | Sujeitos 262 e 2357")
    print("=" * 65)

    for sid, cwa_path in FICHEIROS.items():
        out = os.path.join(RES, f'skdh_clinical_{sid}.csv')
        correr_skdh_clinical(sid, cwa_path, ALTURAS[sid], out)

    print("\nConcluído.")
