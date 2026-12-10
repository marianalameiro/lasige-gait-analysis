"""
Script 08 - Análise Exploratória das Métricas SKDH
Combina dados free-living (sujeito 30837) e avaliação clínica (sujeitos 262 e 2357)

Gera figuras em resultados/figuras/skdh_*
"""

import os
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from scipy import stats

warnings.filterwarnings('ignore')

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES  = os.path.join(RAIZ, 'resultados')
FIGS = os.path.join(RES,  'figuras')
os.makedirs(FIGS, exist_ok=True)


# ── Leitura ───────────────────────────────────────────────────────────────────

def ler_skdh(path, label):
    df = pd.read_csv(path, skiprows=4)
    df['_fonte'] = label
    df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
    return df


print("A carregar ficheiros SKDH...")
df_fl  = ler_skdh(os.path.join(RES, 'skdh_lumbar_bouts.csv'),      'Free-living 30837')
df_c262  = ler_skdh(os.path.join(RES, 'skdh_clinical_262.csv'),    'Clínico 262')
df_c2357 = ler_skdh(os.path.join(RES, 'skdh_clinical_2357.csv'),   'Clínico 2357')

print(f"  Free-living 30837: {len(df_fl):,} ciclos")
print(f"  Clínico 262:       {len(df_c262):,} ciclos")
print(f"  Clínico 2357:      {len(df_c2357):,} ciclos")

df_all = pd.concat([df_fl, df_c262, df_c2357], ignore_index=True)

# Métricas por stride (individuais)
METRICAS_STRIDE = {
    'stride time':              'Tempo de passada (s)',
    'step time':                'Tempo de passo (s)',
    'stance time':              'Stance time (s)',
    'swing time':               'Swing time (s)',
    'double support':           'Duplo suporte (s)',
    'cadence':                  'Cadência (steps/min)',
    'gait speed':               'Velocidade (m/s)',
    'step length':              'Comprimento do passo (m)',
    'stride length':            'Comprimento da passada (m)',
    'harmonic ratio - V':       'Harmonic Ratio (V)',
    'intra-stride covariance - V': 'Intra-stride Covariance (V)',
    'stride SPARC':             'Stride SPARC (suavidade)',
}

# Métricas bout-level (repetidas por bout, usar 1.ª ocorrência)
METRICAS_BOUT = {
    'bout:regularity index - V':   'Regularity Index (V)',
    'bout:gait symmetry index':    'Gait Symmetry Index',
    'bout:step regularity - V':    'Step Regularity (V)',
    'bout:stride regularity - V':  'Stride Regularity (V)',
    'bout:phase coordination index': 'Phase Coordination Index',
}

FONTES = ['Free-living 30837', 'Clínico 262', 'Clínico 2357']
CORES  = {'Free-living 30837': 'steelblue', 'Clínico 262': 'tomato', 'Clínico 2357': 'seagreen'}


# ── Agregar bout-level (1.ª linha de cada bout) ───────────────────────────────

def bouts_unicos(df):
    return df.groupby(['_fonte', 'Day N', 'Bout N'], as_index=False).first()

df_bouts = bouts_unicos(df_all)
print(f"\nBouts únicos: {len(df_bouts)}")
for f in FONTES:
    n = (df_bouts['_fonte'] == f).sum()
    print(f"  {f}: {n} bouts")


# ═══════════════════════════════════════════════════════════════════════════════
# FIGURA 1 — Distribuições das métricas principais por fonte
# ═══════════════════════════════════════════════════════════════════════════════
print("\nFIG 1 — Distribuições das métricas stride-level ...")

COLS_FIG1 = ['cadence', 'gait speed', 'step length', 'stride time',
             'stance time', 'swing time', 'harmonic ratio - V', 'stride SPARC']
LABELS_FIG1 = [METRICAS_STRIDE[c] for c in COLS_FIG1]

fig, axes = plt.subplots(2, 4, figsize=(20, 9))
fig.suptitle('Distribuições das Métricas de Marcha (por ciclo de marcha)', fontsize=13)
axes = axes.flatten()

for ax, col, lbl in zip(axes, COLS_FIG1, LABELS_FIG1):
    for fonte in FONTES:
        vals = df_all.loc[df_all['_fonte'] == fonte, col].dropna()
        if len(vals) < 5:
            continue
        ax.hist(vals, bins=30, alpha=0.55, color=CORES[fonte], label=fonte, density=True)
        ax.axvline(vals.median(), color=CORES[fonte], linestyle='--', linewidth=1.5)
    ax.set_xlabel(lbl, fontsize=9)
    ax.set_ylabel('Densidade', fontsize=8)
    ax.legend(fontsize=7)
    ax.tick_params(labelsize=7)

plt.tight_layout()
fig.savefig(os.path.join(FIGS, 'skdh_01_distribuicoes.png'), dpi=120)
plt.close()
print("  Guardada: skdh_01_distribuicoes.png")


# ═══════════════════════════════════════════════════════════════════════════════
# FIGURA 2 — Boxplots comparativos entre fontes (métricas chave)
# ═══════════════════════════════════════════════════════════════════════════════
print("FIG 2 — Boxplots comparativos ...")

COLS_FIG2 = ['cadence', 'gait speed', 'step length', 'stride time',
             'harmonic ratio - V', 'stride SPARC',
             'bout:regularity index - V', 'bout:gait symmetry index']
LABELS_FIG2 = [METRICAS_STRIDE.get(c, METRICAS_BOUT.get(c, c)) for c in COLS_FIG2]

fig, axes = plt.subplots(2, 4, figsize=(20, 9))
fig.suptitle('Comparação entre Condições — Métricas de Marcha', fontsize=13)
axes = axes.flatten()

for ax, col, lbl in zip(axes, COLS_FIG2, LABELS_FIG2):
    data_plot = []
    tick_labels = []
    for fonte in FONTES:
        src = df_bouts if col in METRICAS_BOUT else df_all
        vals = src.loc[src['_fonte'] == fonte, col].dropna()
        if len(vals) >= 3:
            data_plot.append(vals)
            tick_labels.append(fonte.replace('Free-living ', 'FL\n').replace('Clínico ', 'Cl\n'))

    if data_plot:
        bp = ax.boxplot(data_plot, patch_artist=True, notch=False, widths=0.5)
        for patch, fonte in zip(bp['boxes'], [f for f in FONTES if len(
                (df_bouts if col in METRICAS_BOUT else df_all).loc[
                (df_bouts if col in METRICAS_BOUT else df_all)['_fonte'] == f, col].dropna()) >= 3]):
            patch.set_facecolor(CORES[fonte])
            patch.set_alpha(0.7)
        ax.set_xticklabels(tick_labels, fontsize=8)
        ax.set_ylabel(lbl, fontsize=8)
        ax.tick_params(labelsize=7)

plt.tight_layout()
fig.savefig(os.path.join(FIGS, 'skdh_02_boxplots.png'), dpi=120)
plt.close()
print("  Guardada: skdh_02_boxplots.png")


# ═══════════════════════════════════════════════════════════════════════════════
# FIGURA 3 — Padrão diário (free-living 30837) — séries temporais
# ═══════════════════════════════════════════════════════════════════════════════
print("FIG 3 — Evolução diária free-living ...")

df_fl_dia = (
    df_fl.groupby('Date')
    .agg(
        n_ciclos            = ('stride time', 'count'),
        cadencia_med        = ('cadence', 'median'),
        velocidade_med      = ('gait speed', 'median'),
        comprimento_med     = ('step length', 'median'),
        stride_time_med     = ('stride time', 'median'),
        harmonic_ratio_med  = ('harmonic ratio - V', 'median'),
        sparc_med           = ('stride SPARC', 'median'),
        cv_stride           = ('stride time', lambda x: x.std()/x.mean()*100 if x.mean() > 0 else np.nan),
    )
    .reset_index()
    .dropna(subset=['Date'])
)
df_fl_dia = df_fl_dia[df_fl_dia['Date'].notna()]

fig, axes = plt.subplots(3, 2, figsize=(14, 12))
fig.suptitle('Evolução Diária — Free-living Sujeito 30837', fontsize=13)

metricas_dia = [
    ('cadencia_med',       'Cadência mediana (steps/min)', 'steelblue'),
    ('velocidade_med',     'Velocidade mediana (m/s)',      'darkorange'),
    ('comprimento_med',    'Comprimento do passo mediano (m)', 'seagreen'),
    ('stride_time_med',    'Tempo de passada mediano (s)',   'mediumpurple'),
    ('harmonic_ratio_med', 'Harmonic Ratio mediano',         'tomato'),
    ('n_ciclos',           'Nº ciclos de marcha detetados', 'gray'),
]

for ax, (col, lbl, cor) in zip(axes.flatten(), metricas_dia):
    ax.bar(df_fl_dia['Date'].astype(str), df_fl_dia[col], color=cor, alpha=0.8)
    ax.set_title(lbl, fontsize=10)
    ax.tick_params(axis='x', rotation=30, labelsize=8)
    ax.tick_params(axis='y', labelsize=8)

plt.tight_layout()
fig.savefig(os.path.join(FIGS, 'skdh_03_evolucao_diaria.png'), dpi=120)
plt.close()
print("  Guardada: skdh_03_evolucao_diaria.png")


# ═══════════════════════════════════════════════════════════════════════════════
# FIGURA 4 — Assimetrias (stride-level)
# ═══════════════════════════════════════════════════════════════════════════════
print("FIG 4 — Assimetrias ...")

ASSIMETRIAS = [
    ('stride time asymmetry',  'Assimetria do tempo de passada'),
    ('step time asymmetry',    'Assimetria do tempo de passo'),
    ('stance time asymmetry',  'Assimetria do stance time'),
    ('gait speed asymmetry',   'Assimetria da velocidade'),
    ('step length asymmetry',  'Assimetria do comprimento do passo'),
]

fig, axes = plt.subplots(1, len(ASSIMETRIAS), figsize=(20, 5))
fig.suptitle('Distribuição das Assimetrias por Condição', fontsize=13)

for ax, (col, lbl) in zip(axes, ASSIMETRIAS):
    for fonte in FONTES:
        vals = df_all.loc[df_all['_fonte'] == fonte, col].dropna()
        if len(vals) < 5:
            continue
        ax.hist(vals, bins=25, alpha=0.55, color=CORES[fonte], label=fonte, density=True)
    ax.axvline(0, color='black', linestyle='-', linewidth=1)
    ax.set_xlabel(lbl, fontsize=8)
    ax.set_ylabel('Densidade', fontsize=8)
    ax.legend(fontsize=7)
    ax.tick_params(labelsize=7)

plt.tight_layout()
fig.savefig(os.path.join(FIGS, 'skdh_04_assimetrias.png'), dpi=120)
plt.close()
print("  Guardada: skdh_04_assimetrias.png")


# ═══════════════════════════════════════════════════════════════════════════════
# FIGURA 5 — Correlações (free-living 30837)
# ═══════════════════════════════════════════════════════════════════════════════
print("FIG 5 — Matriz de correlação (free-living) ...")

COLS_CORR = ['cadence', 'gait speed', 'step length', 'stride time',
             'harmonic ratio - V', 'stride SPARC',
             'intra-stride covariance - V', 'double support']

df_corr = df_fl[COLS_CORR].dropna()
corr = df_corr.corr()

fig, ax = plt.subplots(figsize=(10, 8))
im = ax.imshow(corr.values, cmap='RdBu_r', vmin=-1, vmax=1)
fig.colorbar(im, ax=ax)
lbls = [METRICAS_STRIDE.get(c, c) for c in COLS_CORR]
ax.set_xticks(range(len(lbls))); ax.set_xticklabels(lbls, rotation=40, ha='right', fontsize=8)
ax.set_yticks(range(len(lbls))); ax.set_yticklabels(lbls, fontsize=8)
for i in range(len(COLS_CORR)):
    for j in range(len(COLS_CORR)):
        ax.text(j, i, f'{corr.values[i,j]:.2f}', ha='center', va='center', fontsize=6,
                color='white' if abs(corr.values[i,j]) > 0.6 else 'black')
ax.set_title('Matriz de Correlação — Free-living Sujeito 30837', fontsize=11)
plt.tight_layout()
fig.savefig(os.path.join(FIGS, 'skdh_05_correlacoes.png'), dpi=120)
plt.close()
print("  Guardada: skdh_05_correlacoes.png")


# ═══════════════════════════════════════════════════════════════════════════════
# SUMÁRIO ESTATÍSTICO
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 65)
print("SUMÁRIO ESTATÍSTICO")
print("=" * 65)

COLS_SUMARIO = ['cadence', 'gait speed', 'step length', 'stride time',
                'harmonic ratio - V', 'bout:regularity index - V',
                'bout:gait symmetry index']

for col in COLS_SUMARIO:
    lbl = METRICAS_STRIDE.get(col, METRICAS_BOUT.get(col, col))
    print(f"\n{lbl}")
    src = df_bouts if col in METRICAS_BOUT else df_all
    for fonte in FONTES:
        vals = src.loc[src['_fonte'] == fonte, col].dropna()
        if len(vals) == 0:
            continue
        print(f"  {fonte:<25} med={vals.median():.3f}  iqr=[{vals.quantile(.25):.3f}, {vals.quantile(.75):.3f}]  n={len(vals)}")

# Guardar sumário em CSV
rows = []
for col in COLS_SUMARIO:
    src = df_bouts if col in METRICAS_BOUT else df_all
    lbl = METRICAS_STRIDE.get(col, METRICAS_BOUT.get(col, col))
    for fonte in FONTES:
        vals = src.loc[src['_fonte'] == fonte, col].dropna()
        if len(vals) == 0:
            continue
        rows.append({
            'metrica': lbl, 'fonte': fonte, 'n': len(vals),
            'mediana': round(vals.median(), 4),
            'p25': round(vals.quantile(.25), 4),
            'p75': round(vals.quantile(.75), 4),
            'media': round(vals.mean(), 4),
            'std': round(vals.std(), 4),
        })
pd.DataFrame(rows).to_csv(os.path.join(RES, 'skdh_sumario_estatistico.csv'), index=False)
print(f"\nSumário guardado: skdh_sumario_estatistico.csv")
print("=" * 65)
