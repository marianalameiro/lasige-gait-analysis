"""
Script 00 - Exploração e Caracterização dos Dados de Marcha
Sujeito 30837 | Tronco, Pulso Esquerdo, Pulso Direito | 100 Hz
Corre a partir da raiz do projecto: python scripts/00_exploracao.py
"""

import os
import sys
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from scipy.signal import butter, filtfilt, find_peaks

# ── Paths ─────────────────────────────────────────────────────────────────────
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, 'dados', 'raw')
FIGS  = os.path.join(RAIZ, 'resultados', 'figuras')
os.makedirs(FIGS, exist_ok=True)

FICHEIROS = {
    'tronco':    os.path.join(DADOS, '30837_trunk-freeliving.resampled-003.csv'),
    'pulso_esq': os.path.join(DADOS, '30837_leftwrist_freeliving.resampled-002.csv'),
    'pulso_dir': os.path.join(DADOS, '30837_rightwrist_freeliving.resampled-004.csv'),
}

# ── Parâmetros globais ────────────────────────────────────────────────────────
FS          = 100.0   # Hz
COLS_ACC    = ['Accel-X (g)', 'Accel-Y (g)', 'Accel-Z (g)']
FC_LP       = 3.0     # Hz — passa-baixo para marcha
JANELA_S    = 5       # s — janela de atividade
JANELA_N    = int(JANELA_S * FS)
STD_LIMIAR  = 0.05    # g — limiar para bout de marcha (trunk: walk ~0.05-0.3g, sedentário <0.02g)
BOUT_MIN_S  = 10      # s — duração mínima de bout
DIST_PASSO  = int(0.4 * FS)  # amostras — distância mínima entre passos


# ── Utilitários ───────────────────────────────────────────────────────────────

def butter_lp(x, fc=FC_LP, fs=FS, ordem=4):
    b, a = butter(ordem, fc / (0.5 * fs), btype='low')
    return filtfilt(b, a, x)


def magnitude(df):
    return np.sqrt(df[COLS_ACC[0]]**2 + df[COLS_ACC[1]]**2 + df[COLS_ACC[2]]**2)


def ler_amostrado(caminho, step=1000):
    """Lê 1 em cada `step` linhas para overview rápido do sinal completo."""
    df = pd.read_csv(caminho, skiprows=lambda i: i > 0 and i % step != 0)
    df.columns = df.columns.str.strip()
    df['Time'] = pd.to_datetime(df['Time'])
    return df


def ler_a_partir_de(caminho, t_inicio_str, n_amostras):
    """Lê `n_amostras` linhas a partir do timestamp `t_inicio_str`."""
    t0 = pd.Timestamp(t_inicio_str)
    chunks = []
    total = 0
    for chunk in pd.read_csv(caminho, chunksize=200_000, parse_dates=['Time']):
        chunk.columns = chunk.columns.str.strip()
        if chunk['Time'].iloc[-1] < t0:
            continue
        chunk = chunk[chunk['Time'] >= t0]
        falta = n_amostras - total
        chunks.append(chunk.iloc[:falta])
        total += len(chunk)
        if total >= n_amostras:
            break
    return pd.concat(chunks).reset_index(drop=True) if chunks else None


def detectar_bouts(mag, janela_n=JANELA_N, limiar=STD_LIMIAR, bout_min_s=BOUT_MIN_S):
    """
    Devolve lista de (inicio, fim) em amostras dos bouts de caminhada.
    Critério: std da magnitude > limiar em janelas de janela_n amostras.
    """
    n_j = len(mag) // janela_n
    std_j = np.array([np.std(mag[i*janela_n:(i+1)*janela_n]) for i in range(n_j)])
    ativa = std_j > limiar

    bout_min_j = int(np.ceil(bout_min_s / JANELA_S))
    bouts = []
    em_bout = False
    ini = 0
    for i, a in enumerate(ativa):
        if a and not em_bout:
            ini = i
            em_bout = True
        elif not a and em_bout:
            if (i - ini) >= bout_min_j:
                bouts.append((ini * janela_n, i * janela_n))
            em_bout = False
    if em_bout and (n_j - ini) >= bout_min_j:
        bouts.append((ini * janela_n, n_j * janela_n))

    return bouts, std_j, ativa


def detectar_passos_por_bout(mag_filt, bouts):
    """
    Deteta passos dentro de cada bout separadamente.
    Devolve lista de arrays de índices — um por bout.
    """
    picos_por_bout = []
    for ini, fim in bouts:
        seg = mag_filt[ini:fim]
        h = np.mean(seg) + 0.05 * np.std(seg)
        picos, _ = find_peaks(seg, height=h, distance=DIST_PASSO)
        picos_por_bout.append(picos + ini)
    return picos_por_bout


def metricas_por_bout(picos_por_bout):
    """
    Calcula cadência e CV por bout; agrega com mediana.
    Evita misturar intervalos entre bouts distintos.
    """
    cadencias, cvs, n_passos = [], [], []
    for picos in picos_por_bout:
        if len(picos) < 3:
            continue
        iv = np.diff(picos) / FS
        cad = 60 / np.mean(iv)
        cv  = np.std(iv) / np.mean(iv) * 100
        cadencias.append(cad)
        cvs.append(cv)
        n_passos.append(len(picos))
    if not cadencias:
        return {}
    return {
        'n_bouts_validos':        len(cadencias),
        'n_passos_total':         sum(n_passos),
        'cadencia_mediana':       round(float(np.median(cadencias)), 1),
        'cadencia_media':         round(float(np.mean(cadencias)), 1),
        'cadencia_iqr':           round(float(np.percentile(cadencias, 75) - np.percentile(cadencias, 25)), 1),
        'cv_passo_mediano_%':     round(float(np.median(cvs)), 1),
    }


def autocorrelacao(acc_z, max_lag_s=3.0):
    """Autocorrelação normalizada de acc_z (até 10 000 amostras)."""
    z = acc_z[:10_000]
    z = (z - np.mean(z)) / (np.std(z) + 1e-9)
    ac = np.correlate(z, z, mode='full')[len(z)-1:]
    ac /= ac[0]
    lags = np.arange(len(ac)) / FS
    max_lag = int(max_lag_s * FS)
    ac, lags = ac[:max_lag], lags[:max_lag]
    picos, _ = find_peaks(ac, height=0.1, distance=int(0.3 * FS))
    reg_p  = float(ac[picos[0]]) if len(picos) >= 1 else np.nan
    reg_pa = float(ac[picos[1]]) if len(picos) >= 2 else np.nan
    return lags, ac, reg_p, reg_pa, picos


# ═════════════════════════════════════════════════════════════════════════════
# FIGURA 1 — Envelope de atividade da gravação completa (todos os sensores)
# ═════════════════════════════════════════════════════════════════════════════
print("─" * 60)
print("FIG 1 — Envelope de atividade (gravação completa, 1 em 1000 amostras)")

fig, axes = plt.subplots(3, 1, figsize=(17, 9))
fig.suptitle('Envelope de Atividade — Gravação Completa | Sujeito 30837', fontsize=13)

resumo = {}
for ax, (nome, caminho) in zip(axes, FICHEIROS.items()):
    df = ler_amostrado(caminho, step=1000)
    mag = magnitude(df)
    dur_h = (df['Time'].iloc[-1] - df['Time'].iloc[0]).total_seconds() / 3600
    resumo[nome] = {
        't_inicio': df['Time'].iloc[0],
        't_fim':    df['Time'].iloc[-1],
        'dur_h':    round(dur_h, 1),
        'mag_mean': round(float(mag.mean()), 3),
        'mag_std':  round(float(mag.std()), 3),
    }
    ax.plot(df['Time'], mag, linewidth=0.35, alpha=0.75, color='steelblue')
    ax.axhline(1.0, color='gray', linewidth=0.8, linestyle='--', label='1 g (repouso)')
    ax.set_ylabel('|acc| (g)', fontsize=9)
    titulo = nome.replace('_', ' ').title()
    ax.set_title(f'{titulo}  ({dur_h:.1f} h)', fontsize=10)
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%d/%m %H:%M'))
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=12))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=30, ha='right', fontsize=7)
    ax.legend(fontsize=8)
    print(f"  {nome}: {df['Time'].iloc[0].date()} → {df['Time'].iloc[-1].date()} | {dur_h:.1f}h | "
          f"mag {mag.mean():.3f} ± {mag.std():.3f} g")

plt.tight_layout()
fig.savefig(os.path.join(FIGS, '00_fig1_envelope_completo.png'), dpi=120)
plt.close()
print("  Guardada: 00_fig1_envelope_completo.png")


# ═════════════════════════════════════════════════════════════════════════════
# FIGURA 2 — Análise detalhada 1h no tronco
# ═════════════════════════════════════════════════════════════════════════════
print("\nFIG 2 — Análise detalhada 1h tronco (sinal, bouts, intervalos)")

T_INICIO_DET = '2019-05-28 10:00:00'
N_1H = int(1 * 3600 * FS)

print(f"  A carregar 1h a partir de {T_INICIO_DET} ...")
df_det = ler_a_partir_de(FICHEIROS['tronco'], T_INICIO_DET, N_1H)

if df_det is None or len(df_det) < JANELA_N * 2:
    print("  AVISO: dados insuficientes para análise detalhada.")
else:
    mag_b = magnitude(df_det).values
    mag_f = butter_lp(mag_b)
    bouts, std_j, ativa_j = detectar_bouts(mag_b)
    picos_por_bout = detectar_passos_por_bout(mag_f, bouts)
    picos = np.concatenate(picos_por_bout) if picos_por_bout else np.array([], dtype=int)
    met = metricas_por_bout(picos_por_bout)
    print(f"  {met}")

    t_s = np.arange(len(mag_b)) / FS
    t_j = np.arange(len(std_j)) * JANELA_S

    fig, axes = plt.subplots(3, 1, figsize=(17, 11))
    fig.suptitle(f'Tronco — Análise detalhada 1h | início {T_INICIO_DET}', fontsize=13)

    # a) Sinal bruto vs filtrado + passos (primeiros 30 s)
    ax = axes[0]
    n30 = int(30 * FS)
    ax.plot(t_s[:n30], mag_b[:n30], alpha=0.35, color='gray',
            linewidth=0.8, label='Bruto')
    ax.plot(t_s[:n30], mag_f[:n30], color='royalblue',
            linewidth=1.3, label=f'Filtrado ({FC_LP} Hz)')
    pv = picos[picos < n30]
    ax.plot(t_s[pv], mag_f[pv], 'rv', markersize=5, label='Passos detetados')
    ax.set_xlabel('Tempo (s)')
    ax.set_ylabel('|acc| (g)')
    ax.set_title('Sinal bruto vs filtrado — primeiros 30 s')
    ax.legend(fontsize=9)

    # b) Atividade por janelas + bouts
    ax = axes[1]
    cores = ['tomato' if a else 'lightgray' for a in ativa_j]
    ax.bar(t_j, std_j, width=JANELA_S * 0.9, color=cores, alpha=0.85)
    ax.axhline(STD_LIMIAR, color='black', linestyle='--', linewidth=1,
               label=f'Limiar {STD_LIMIAR} g')
    n_bouts = len(bouts)
    dur_bouts_s = sum(f - i for i, f in bouts) / FS
    ax.set_xlabel('Tempo (s)')
    ax.set_ylabel('Std magnitude (g)')
    ax.set_title(f'Bouts de marcha detetados: {n_bouts} bouts | {dur_bouts_s/60:.1f} min ativos'
                 f' | vermelho = caminhada')
    ax.legend(fontsize=9)

    # c) Histograma de intervalos entre passos
    ax = axes[2]
    # Intervalos dentro de cada bout (sem misturar bouts)
    ivs_todos = []
    for p in picos_por_bout:
        if len(p) >= 2:
            ivs_todos.extend(np.diff(p) / FS)
    if ivs_todos:
        ivs = np.array(ivs_todos)
        ax.hist(ivs, bins=50, color='steelblue', edgecolor='white', alpha=0.85)
        ax.axvline(np.median(ivs), color='red', linestyle='--',
                   label=f'Mediana {np.median(ivs):.3f} s')
        ax.set_xlabel('Intervalo entre passos (s)')
        ax.set_ylabel('Contagem')
        cad = met.get('cadencia_mediana', '??')
        cv  = met.get('cv_passo_mediano_%', '??')
        n_p = met.get('n_passos_total', 0)
        nb  = met.get('n_bouts_validos', 0)
        ax.set_title(f'{n_p} passos em {nb} bouts | Cadência mediana {cad} steps/min | CV passo {cv}%')
        ax.legend(fontsize=9)

    plt.tight_layout()
    fig.savefig(os.path.join(FIGS, '00_fig2_detalhado_tronco_1h.png'), dpi=120)
    plt.close()
    print("  Guardada: 00_fig2_detalhado_tronco_1h.png")

    # ═════════════════════════════════════════════════════════════════════════
    # FIGURA 3 — Autocorrelação de Accel-Z (regularidade do passo)
    # ═════════════════════════════════════════════════════════════════════════
    print("\nFIG 3 — Autocorrelação (regularidade da marcha)")

    # Usar apenas amostras dentro de um bout (se existir)
    if bouts:
        ini_b, fim_b = bouts[0]
        acc_z_bout = df_det['Accel-Z (g)'].values[ini_b:fim_b]
    else:
        acc_z_bout = df_det['Accel-Z (g)'].values

    lags, ac, reg_p, reg_pa, picos_ac = autocorrelacao(acc_z_bout)

    fig, ax = plt.subplots(figsize=(13, 4))
    ax.plot(lags, ac, color='royalblue', linewidth=1.2, label='Autocorrelação')
    if len(picos_ac) >= 1:
        ax.plot(lags[picos_ac[0]], ac[picos_ac[0]], 'ro', markersize=8,
                label=f'Passo: lag={lags[picos_ac[0]]:.2f} s | reg={reg_p:.2f}')
    if len(picos_ac) >= 2:
        ax.plot(lags[picos_ac[1]], ac[picos_ac[1]], 'g^', markersize=8,
                label=f'Passada: lag={lags[picos_ac[1]]:.2f} s | reg={reg_pa:.2f}')
    ax.axhline(0, color='gray', linewidth=0.7)
    ax.set_xlabel('Lag (s)')
    ax.set_ylabel('Autocorrelação normalizada')
    ax.set_title('Regularidade do passo — Autocorrelação de Accel-Z | Tronco, 1.º bout detetado')
    ax.legend(fontsize=9)
    plt.tight_layout()
    fig.savefig(os.path.join(FIGS, '00_fig3_autocorrelacao_tronco.png'), dpi=120)
    plt.close()
    print("  Guardada: 00_fig3_autocorrelacao_tronco.png")


# ═════════════════════════════════════════════════════════════════════════════
# SUMÁRIO FINAL
# ═════════════════════════════════════════════════════════════════════════════
print("\n" + "═" * 60)
print("SUMÁRIO DE CARACTERIZAÇÃO — Sujeito 30837 | fs = 100 Hz")
print("═" * 60)
for nome, r in resumo.items():
    print(f"\n{nome.upper()}")
    print(f"  Período  : {r['t_inicio']} → {r['t_fim']}")
    print(f"  Duração  : {r['dur_h']} h")
    print(f"  Mag. méd.: {r['mag_mean']} ± {r['mag_std']} g")

print(f"\nNOTA: As 3 sessões são NÃO simultâneas (datas distintas).")
print(f"Algoritmo de bouts: std(magnitude) > {STD_LIMIAR} g em janelas de {JANELA_S} s")
print(f"Filtro: Butterworth passa-baixo {FC_LP} Hz, ordem 4")
print(f"\nFiguras em: {FIGS}")
print("─" * 60)
