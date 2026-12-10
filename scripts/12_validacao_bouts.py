"""
Script 12 - Validação dos dados por bout (SKDH lombar, free-living)
Sujeito 30837 | Sensor tronco

Lê skdh_por_bout.csv (312 bouts, output do script 11) e faz validação
estatística de cada métrica numérica.

Validação por IQR (mais robusta que média±SD para dados de marcha, que são
enviesados — assimetria, CV, etc.). Para cada métrica:

  - média, desvio-padrão, mediana, Q1, Q3, IQR (sobre os 312 bouts);
  - limites de validação Q1 − 1.5×IQR  e  Q3 + 1.5×IQR (regra de Tukey);
  - marca, por bout, quais as métricas que caem fora desses limites (outliers).

Produz:
  resultados/validacao_bouts.csv          -> 1 linha por bout + flags de outlier
  resultados/validacao_resumo_metricas.csv -> 1 linha por métrica (estatísticas/limites)
"""

import os
import numpy as np
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES  = os.path.join(RAIZ, 'resultados')

ENTRADA = os.path.join(RES, 'skdh_por_bout.csv')

# Colunas de identificação (não são métricas a validar)
ID_COLS = ['day_n', 'bout_n', 'bout_start']

# Fator de IQR para os limites de validação (regra de Tukey, padrão = 1.5)
IQR_K = 1.5

# Limiar clinicamente fiável (Bouça-Machado 2021: só bouts >=30s discriminam
# doentes de saudáveis).
BOUT_MIN_CLINICO_S = 30.0


def taxa_outliers(b, metricas):
    """Devolve (n_celulas_outlier, n_celulas_validas) para um conjunto de bouts,
    usando os limites IQR calculados sobre esse mesmo conjunto."""
    q1, q3 = b[metricas].quantile(0.25), b[metricas].quantile(0.75)
    lo, hi = q1 - IQR_K * (q3 - q1), q3 + IQR_K * (q3 - q1)
    fora = ((b[metricas] < lo) | (b[metricas] > hi))
    validas = b[metricas].notna()
    return int((fora & validas).sum().sum()), int(validas.sum().sum())


def main():
    b = pd.read_csv(ENTRADA)

    # Métricas = todas as colunas numéricas exceto identificadores
    metricas = [c for c in b.select_dtypes('number').columns if c not in ID_COLS]

    # --- Resumo estatístico por métrica (sobre os 312 bouts) ---
    q1 = b[metricas].quantile(0.25)
    q3 = b[metricas].quantile(0.75)
    iqr = q3 - q1
    resumo = pd.DataFrame({
        'metrica':  metricas,
        'n':        [b[m].notna().sum() for m in metricas],
        'media':    [b[m].mean()        for m in metricas],
        'desvio_padrao': [b[m].std()    for m in metricas],
        'mediana':  [b[m].median()      for m in metricas],
        'q1':       q1.values,
        'q3':       q3.values,
        'iqr':      iqr.values,
    })
    resumo['limite_inf_iqr'] = resumo['q1'] - IQR_K * resumo['iqr']
    resumo['limite_sup_iqr'] = resumo['q3'] + IQR_K * resumo['iqr']

    # --- Validação por bout: flag de outlier por métrica (regra de Tukey) ---
    val = b.copy()
    limites = resumo.set_index('metrica')[['limite_inf_iqr', 'limite_sup_iqr']]
    flags = {}
    for m in metricas:
        lo, hi = limites.loc[m, 'limite_inf_iqr'], limites.loc[m, 'limite_sup_iqr']
        flags[f'{m}__outlier'] = ((b[m] < lo) | (b[m] > hi)).astype('Int64')
        flags[f'{m}__outlier'][b[m].isna()] = pd.NA  # NaN não é outlier nem válido

    val = pd.concat([val, pd.DataFrame(flags, index=val.index)], axis=1)

    # Nº de métricas fora dos limites em cada bout (utilíssimo para triagem)
    flag_cols = list(flags.keys())
    val['n_metricas_outlier'] = val[flag_cols].sum(axis=1, skipna=True).astype(int)

    # --- Guardar ---
    out_val = os.path.join(RES, 'validacao_bouts.csv')
    out_res = os.path.join(RES, 'validacao_resumo_metricas.csv')
    val.to_csv(out_val, index=False)
    resumo.to_csv(out_res, index=False)

    # --- Relatório no terminal ---
    print("=" * 65)
    print("VALIDAÇÃO DOS DADOS POR BOUT (IQR — regra de Tukey 1.5×)")
    print("=" * 65)
    print(f"  Bouts          : {len(b)}")
    print(f"  Métricas        : {len(metricas)}")
    print(f"  Bouts com >=1 outlier: {(val['n_metricas_outlier'] > 0).sum()}")
    print(f"  Total de células outlier: {int(val['n_metricas_outlier'].sum())} "
          f"de {len(b)*len(metricas):,}")

    piores = val.nlargest(5, 'n_metricas_outlier')[['bout_n', 'bout_duration_s', 'n_metricas_outlier']]
    print("\n  Bouts com mais métricas fora dos limites:")
    print(piores.to_string(index=False))

    # Métricas que mais geram outliers
    cont = pd.Series({m: int(flags[f'{m}__outlier'].sum()) for m in metricas})
    cont = cont[cont > 0].sort_values(ascending=False)
    if len(cont):
        print("\n  Métricas com mais outliers:")
        print(cont.head(10).to_string())

    # --- Comparação: todos os bouts vs. apenas bouts >=30s (limiar clínico) ---
    print("\n" + "=" * 65)
    print(f"IMPACTO DO FILTRO CLÍNICO (bouts >= {BOUT_MIN_CLINICO_S:.0f}s)")
    print("=" * 65)
    sub = b[b['bout_duration_s'] >= BOUT_MIN_CLINICO_S]

    o_all, v_all = taxa_outliers(b, metricas)
    o_sub, v_sub = taxa_outliers(sub, metricas)

    comp = pd.DataFrame({
        'conjunto':         ['todos os bouts', f'bouts >= {BOUT_MIN_CLINICO_S:.0f}s'],
        'n_bouts':          [len(b), len(sub)],
        'celulas_validas':  [v_all, v_sub],
        'celulas_outlier':  [o_all, o_sub],
        'taxa_outlier_pct': [round(100*o_all/v_all, 1), round(100*o_sub/v_sub, 1)],
    })
    print(comp.to_string(index=False))

    out_comp = os.path.join(RES, 'validacao_comparacao_filtro.csv')
    comp.to_csv(out_comp, index=False)

    print(f"\n  Guardado: {os.path.basename(out_val)}")
    print(f"  Guardado: {os.path.basename(out_res)}")
    print(f"  Guardado: {os.path.basename(out_comp)}")


if __name__ == '__main__':
    if not os.path.exists(ENTRADA):
        raise SystemExit(f"Não encontrei {ENTRADA}. Corre primeiro o script 11.")
    main()
