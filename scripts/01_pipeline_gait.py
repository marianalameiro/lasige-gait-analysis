"""
Script 01 - Pipeline de Métricas de Marcha (Gait Metrics)
Processa os 3 sensores em modo streaming (chunks), sem carregar tudo em RAM.
Sujeito 30837 | Saída: bouts por sensor + agregação por dia e por hora

Uso: python scripts/01_pipeline_gait.py
"""

import os
from datetime import datetime

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.signal import butter, filtfilt, find_peaks

# Pré-computar máscaras de frequência (reutilizadas em cada janela)
_FREQS      = np.fft.rfftfreq(int(5 * 100.0), d=1 / 100.0)
_GAIT_MASK  = (_FREQS >= 0.5) & (_FREQS <= 3.0)   # banda de marcha
_TOTAL_MASK = (_FREQS > 0.1) & (_FREQS <= 10.0)   # potência total (sem DC)

# ── Paths ─────────────────────────────────────────────────────────────────────
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, 'dados', 'raw')
RES   = os.path.join(RAIZ, 'resultados')
FIGS  = os.path.join(RES, 'figuras')
os.makedirs(FIGS, exist_ok=True)

FICHEIROS = {
    'tronco':    os.path.join(DADOS, '30837_trunk-freeliving.resampled-003.csv'),
    'pulso_esq': os.path.join(DADOS, '30837_leftwrist_freeliving.resampled-002.csv'),
    'pulso_dir': os.path.join(DADOS, '30837_rightwrist_freeliving.resampled-004.csv'),
}

# ── Parâmetros ────────────────────────────────────────────────────────────────
FS         = 100.0
JANELA_N   = int(5 * FS)     # 500 amostras = 5 s por janela de atividade
BOUT_MIN_N = int(10 * FS)    # bout mínimo: 10 s
DIST_PASSO = int(0.4 * FS)   # min 0.4 s entre passos = 40 amostras
FC_LP      = 3.0             # Hz — filtro passa-baixo
CHUNK_SIZE = 360_000         # 1 hora a 100 Hz
PROG_CADA  = 10              # imprimir progresso a cada N chunks

# Limiares std por sensor (g)
# trunk: marcha ~0.05-0.3g, sedentário <0.02g
# pulso: mais ruído de swing → limiar ligeiramente mais alto
STD_LIMIARES = {'tronco': 0.05, 'pulso_esq': 0.08, 'pulso_dir': 0.08}

# Mínimo de potência na banda de marcha (0.5-3 Hz) como fracção da potência total
# Filtra janelas com movimento não-rítmico (gestos, ruído não-periódico)
# Tronco: ~90% das janelas válidas sobrevivem | Pulso: ~76% (remove falsos positivos)
RATIO_GAIT_MIN = 0.35


# ── Funções de processamento ──────────────────────────────────────────────────

def _butter_lp(x, fc=FC_LP, fs=FS, ordem=4):
    b, a = butter(ordem, fc / (0.5 * fs), btype='low')
    return filtfilt(b, a, x)


def _magnitude(x, y, z):
    return np.sqrt(x**2 + y**2 + z**2)


def _metricas_bout(mag_buf, acc_z_buf, t_ini, t_fim):
    """
    Calcula métricas de um único bout.
    Retorna dict com as métricas ou None se bout inválido.
    """
    mag   = np.asarray(mag_buf,   dtype=np.float64)
    acc_z = np.asarray(acc_z_buf, dtype=np.float64)
    dur_s = len(mag) / FS

    if len(mag) < BOUT_MIN_N:
        return None

    mag_f = _butter_lp(mag)

    # Deteção de passos
    h = np.mean(mag_f) + 0.05 * np.std(mag_f)
    picos, _ = find_peaks(mag_f, height=h, distance=DIST_PASSO)
    if len(picos) < 3:
        return None

    iv  = np.diff(picos) / FS      # intervalos em segundos
    cad = 60.0 / np.mean(iv)
    cv  = np.std(iv) / np.mean(iv) * 100.0

    # Filtro fisiológico: fora de [40, 160] steps/min → descarta
    if not (40.0 <= cad <= 160.0):
        return None

    # Regularidade via autocorrelação de Accel-Z (bouts ≥ 15 s)
    regularidade = np.nan
    lag_passo_s  = np.nan
    if len(acc_z) >= int(15 * FS):
        z = acc_z[:10_000]
        z = (z - np.mean(z)) / (np.std(z) + 1e-9)
        max_lag = int(3.0 * FS)
        ac = np.correlate(z, z, mode='full')[len(z)-1:][:max_lag]
        ac = ac / ac[0]
        picos_ac, _ = find_peaks(ac, height=0.1, distance=int(0.3 * FS))
        if len(picos_ac) >= 1:
            regularidade = float(ac[picos_ac[0]])
            lag_passo_s  = float(picos_ac[0] / FS)

    return {
        't_inicio':           t_ini,
        't_fim':              t_fim,
        'data':               t_ini.date(),
        'hora':               t_ini.hour,
        'duracao_s':          round(dur_s, 1),
        'n_passos':           len(picos),
        'cadencia_steps_min': round(cad, 1),
        'cv_passo_%':         round(cv, 1),
        'regularidade':       round(float(regularidade), 3) if not np.isnan(regularidade) else np.nan,
        'lag_passo_s':        round(float(lag_passo_s), 3) if not np.isnan(lag_passo_s) else np.nan,
    }


def processar_sensor(caminho, label, limiar_std):
    """
    Lê o ficheiro CSV em chunks de 1 hora e extrai todos os bouts de marcha.
    Bouts que cruzam a fronteira entre chunks são acumulados corretamente.
    Retorna DataFrame com uma linha por bout.
    """
    bouts_lista = []

    # Estado do bout em progresso (persiste entre chunks)
    em_bout    = False
    mag_buf    = []
    acc_z_buf  = []
    t_ini_bout = None
    t_fim_bout = None

    n_chunks = 0
    t_start  = datetime.now()

    for chunk in pd.read_csv(caminho, chunksize=CHUNK_SIZE, parse_dates=['Time']):
        chunk.columns = chunk.columns.str.strip()
        n_chunks += 1

        x   = chunk['Accel-X (g)'].values
        y   = chunk['Accel-Y (g)'].values
        z   = chunk['Accel-Z (g)'].values
        t   = chunk['Time'].values   # numpy datetime64
        mag = _magnitude(x, y, z)

        # Processar janelas completas de 5 s no chunk
        n_janelas = len(mag) // JANELA_N
        for j in range(n_janelas):
            s = j * JANELA_N
            e = s + JANELA_N
            seg = mag[s:e]
            # Critério 1: std mínimo (presença de movimento)
            if np.std(seg) <= limiar_std:
                ativa = False
            else:
                # Critério 2: potência na banda de marcha (0.5-3 Hz) ≥ RATIO_GAIT_MIN
                seg_dc = seg - np.mean(seg)
                fft_pow = np.abs(np.fft.rfft(seg_dc)) ** 2
                tp = fft_pow[_TOTAL_MASK].sum()
                ratio = fft_pow[_GAIT_MASK].sum() / tp if tp > 0 else 0.0
                ativa = ratio >= RATIO_GAIT_MIN

            if ativa:
                if not em_bout:
                    em_bout    = True
                    t_ini_bout = pd.Timestamp(t[s])
                # Acumula amostras no bout em progresso
                mag_buf.extend(mag[s:e])
                acc_z_buf.extend(z[s:e])
                t_fim_bout = pd.Timestamp(t[e - 1])
            else:
                if em_bout:
                    # Fecha bout
                    m = _metricas_bout(mag_buf, acc_z_buf, t_ini_bout, t_fim_bout)
                    if m:
                        bouts_lista.append(m)
                    em_bout   = False
                    mag_buf   = []
                    acc_z_buf = []

        if n_chunks % PROG_CADA == 0:
            t_ultimo = pd.Timestamp(t[-1]).strftime('%Y-%m-%d %H:%M')
            elapsed  = (datetime.now() - t_start).total_seconds()
            print(f"    chunk {n_chunks:4d} | {t_ultimo} | {len(bouts_lista):5d} bouts | {elapsed:.0f}s")

    # Fechar último bout se ainda em progresso
    if em_bout and mag_buf:
        m = _metricas_bout(mag_buf, acc_z_buf, t_ini_bout, t_fim_bout)
        if m:
            bouts_lista.append(m)

    total_s = (datetime.now() - t_start).total_seconds()
    print(f"    Concluído: {n_chunks} chunks | {len(bouts_lista)} bouts | {total_s:.0f}s")
    return pd.DataFrame(bouts_lista)


# ── Agregação ─────────────────────────────────────────────────────────────────

def agregar_por_dia(df):
    if df.empty:
        return pd.DataFrame()
    return (
        df.groupby('data')
        .agg(
            n_bouts             = ('duracao_s',          'count'),
            tempo_caminhada_min = ('duracao_s',          lambda x: round(x.sum() / 60, 1)),
            n_passos_total      = ('n_passos',           'sum'),
            cadencia_mediana    = ('cadencia_steps_min', 'median'),
            cadencia_p25        = ('cadencia_steps_min', lambda x: round(float(x.quantile(0.25)), 1)),
            cadencia_p75        = ('cadencia_steps_min', lambda x: round(float(x.quantile(0.75)), 1)),
            cv_mediano_pct      = ('cv_passo_%',         'median'),
            regularidade_med    = ('regularidade',       'median'),
            bout_dur_media_s    = ('duracao_s',          'mean'),
        )
        .round(1)
        .reset_index()
    )


def agregar_por_hora(df):
    if df.empty:
        return pd.DataFrame()
    return (
        df.groupby(['data', 'hora'])
        .agg(
            n_bouts           = ('duracao_s',          'count'),
            tempo_caminhada_s = ('duracao_s',          'sum'),
            n_passos          = ('n_passos',           'sum'),
            cadencia_mediana  = ('cadencia_steps_min', 'median'),
            cv_mediano_pct    = ('cv_passo_%',         'median'),
        )
        .round(1)
        .reset_index()
    )


# ── Figuras ───────────────────────────────────────────────────────────────────

def figura_sumario_diario(pares_label_dia):
    """Bar plots de 3 métricas diárias para cada sensor."""
    labels = [lb for lb, _ in pares_label_dia]
    dfs    = [df for _, df in pares_label_dia]
    ncols  = len(labels)

    fig, axes = plt.subplots(3, ncols, figsize=(6 * ncols, 10))
    fig.suptitle('Métricas de Marcha — Resumo Diário | Sujeito 30837', fontsize=13)
    if ncols == 1:
        axes = axes.reshape(-1, 1)

    linhas = [
        ('n_passos_total',      'Passos totais',               None),
        ('tempo_caminhada_min', 'Tempo de caminhada (min)',     None),
        ('cadencia_mediana',    'Cadência mediana (steps/min)', (40, 160)),
    ]
    for col, (label, df) in enumerate(zip(labels, dfs)):
        if df.empty:
            continue
        df = df.copy()
        df['data_str'] = df['data'].astype(str)
        for row, (coluna, titulo, ylim) in enumerate(linhas):
            ax = axes[row][col]
            ax.bar(df['data_str'], df[coluna], color='steelblue', alpha=0.82)
            ax.set_title(f'{label.replace("_", " ").title()}\n{titulo}', fontsize=9)
            ax.tick_params(axis='x', rotation=40, labelsize=7)
            if coluna == 'cadencia_mediana':
                ax.axhline(80,  color='green',  linestyle='--', linewidth=1, label='80')
                ax.axhline(120, color='orange', linestyle='--', linewidth=1, label='120')
                ax.set_ylim(0, 160)
                ax.legend(fontsize=7)

    plt.tight_layout()
    fig.savefig(os.path.join(FIGS, '01_metricas_diarias.png'), dpi=120)
    plt.close()


def figura_distribuicoes(pares_label_bouts):
    """Histogramas de cadência e duração para cada sensor."""
    labels = [lb for lb, _ in pares_label_bouts]
    dfs    = [df for _, df in pares_label_bouts]
    ncols  = len(labels)

    fig, axes = plt.subplots(2, ncols, figsize=(6 * ncols, 8))
    fig.suptitle('Distribuições de Bouts de Marcha | Sujeito 30837', fontsize=13)
    if ncols == 1:
        axes = axes.reshape(-1, 1)

    for col, (label, df) in enumerate(zip(labels, dfs)):
        if df.empty:
            continue
        nome = label.replace('_', ' ').title()

        ax = axes[0][col]
        ax.hist(df['cadencia_steps_min'], bins=40,
                color='royalblue', edgecolor='white', alpha=0.85)
        med = df['cadencia_steps_min'].median()
        ax.axvline(med, color='red', linestyle='--', label=f'Mediana {med:.1f}')
        ax.set_xlabel('Cadência (steps/min)')
        ax.set_ylabel('Nº de bouts')
        ax.set_title(f'{nome}\nDistribuição de Cadência')
        ax.legend(fontsize=8)

        ax = axes[1][col]
        dur_min = df['duracao_s'] / 60
        ax.hist(dur_min, bins=40,
                color='seagreen', edgecolor='white', alpha=0.85)
        med_d = dur_min.median()
        ax.axvline(med_d, color='red', linestyle='--', label=f'Mediana {med_d:.1f} min')
        ax.set_xlabel('Duração do bout (min)')
        ax.set_ylabel('Nº de bouts')
        ax.set_title(f'{nome}\nDistribuição de Duração')
        ax.legend(fontsize=8)

    plt.tight_layout()
    fig.savefig(os.path.join(FIGS, '01_distribuicoes_bouts.png'), dpi=120)
    plt.close()


def figura_heatmap_horario(pares_label_hora):
    """Heatmap hora × dia de passos por hora para cada sensor."""
    labels = [lb for lb, _ in pares_label_hora]
    dfs    = [df for _, df in pares_label_hora]
    ncols  = len(labels)

    fig, axes = plt.subplots(1, ncols, figsize=(7 * ncols, 5))
    fig.suptitle('Actividade Horária (nº de passos) | Sujeito 30837', fontsize=13)
    if ncols == 1:
        axes = [axes]

    for ax, label, df in zip(axes, labels, dfs):
        if df.empty:
            continue
        df = df.copy()
        df['data_str'] = df['data'].astype(str)
        pivot = df.pivot_table(index='hora', columns='data_str',
                               values='n_passos', aggfunc='sum', fill_value=0)
        im = ax.imshow(pivot.values, aspect='auto', cmap='YlOrRd', origin='lower')
        ax.set_yticks(range(len(pivot.index)))
        ax.set_yticklabels(pivot.index, fontsize=7)
        ax.set_xticks(range(len(pivot.columns)))
        ax.set_xticklabels(pivot.columns, rotation=45, ha='right', fontsize=7)
        ax.set_xlabel('Data')
        ax.set_ylabel('Hora do dia')
        ax.set_title(label.replace('_', ' ').title())
        fig.colorbar(im, ax=ax, label='Passos')

    plt.tight_layout()
    fig.savefig(os.path.join(FIGS, '01_heatmap_horario.png'), dpi=120)
    plt.close()


# ── MAIN ──────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    t_global = datetime.now()
    print("=" * 65)
    print("PIPELINE DE MÉTRICAS DE MARCHA — Sujeito 30837")
    print(f"Início: {t_global.strftime('%H:%M:%S')}")
    print(f"Critério de bout: std > limiar AND ratio_gait >= {RATIO_GAIT_MIN}")
    print("=" * 65)

    pares_bouts = []
    pares_dia   = []
    pares_hora  = []

    for label, caminho in FICHEIROS.items():
        print(f"\n[{label.upper()}]  limiar_std={STD_LIMIARES[label]}g")
        df_bouts = processar_sensor(caminho, label, STD_LIMIARES[label])

        if df_bouts.empty:
            print(f"  AVISO: nenhum bout detetado para {label}")
            pares_bouts.append((label, df_bouts))
            pares_dia.append((label, pd.DataFrame()))
            pares_hora.append((label, pd.DataFrame()))
            continue

        df_dia  = agregar_por_dia(df_bouts)
        df_hora = agregar_por_hora(df_bouts)

        # Guardar CSVs
        df_bouts.to_csv(os.path.join(RES, f'bouts_{label}.csv'),             index=False)
        df_dia.to_csv(  os.path.join(RES, f'metricas_diarias_{label}.csv'),  index=False)
        df_hora.to_csv( os.path.join(RES, f'metricas_horarias_{label}.csv'), index=False)

        pares_bouts.append((label, df_bouts))
        pares_dia.append(  (label, df_dia))
        pares_hora.append( (label, df_hora))

        # Imprimir sumário rápido
        print(f"\n  --- Sumário {label} ---")
        print(df_dia[['data', 'n_bouts', 'tempo_caminhada_min',
                       'n_passos_total', 'cadencia_mediana']].to_string(index=False))

    print("\nA gerar figuras ...")
    figura_sumario_diario(pares_dia)
    figura_distribuicoes(pares_bouts)
    figura_heatmap_horario(pares_hora)
    print("  Guardadas: 01_metricas_diarias.png | 01_distribuicoes_bouts.png | 01_heatmap_horario.png")

    total_s = (datetime.now() - t_global).total_seconds()
    print(f"\nPipeline concluída em {total_s/60:.1f} min")
    print("=" * 65)
