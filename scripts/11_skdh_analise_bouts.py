"""
Script 11 - Análise do output SKDH lombar (free-living)
Sujeito 30837 | Sensor tronco | free-living

Trabalha sobre o ficheiro já produzido pelo script 06 (skdh_lumbar_bouts.csv).
Faz três coisas:

  1. O QUE A BIBLIOTECA ESTÁ A DEVOLVER
     Inspeciona a estrutura do CSV da SKDH (granularidade, n.º de colunas,
     n.º de strides e de bouts) e gera um dicionário das colunas em
     resultados/skdh_dicionario_colunas.csv.

  2. DIVIDIR POR BOUT
     O CSV vem por gait cycle (stride). Aqui agregamos para uma linha por
     walking bout, com médias/medianas e variabilidade -> skdh_por_bout.csv.

  3. FREE-LIVING GAIT CHARACTERISTICS
     Caracterização da marcha em vida livre: volume diário, distribuição
     dos bouts (curtos vs longos), perfil horário e métricas-resumo
     ponderadas pela duração dos bouts -> skdh_freeliving_caracteristicas.csv.

Não requer correr a SKDH de novo; lê apenas o output do script 06.
"""

import os
import numpy as np
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES  = os.path.join(RAIZ, 'resultados')

ENTRADA = os.path.join(RES, 'skdh_lumbar_bouts.csv')

# A SKDH escreve 4 linhas de cabeçalho (nome, versão, data, parâmetros)
# antes da tabela propriamente dita.
SKIP_HEADER = 4

# Métricas por stride que faz sentido resumir por bout.
METRICAS_STRIDE = [
    'stride time', 'stance time', 'swing time', 'step time',
    'initial double support', 'terminal double support',
    'double support', 'single support',
    'step length', 'stride length', 'gait speed', 'cadence',
    'harmonic ratio - V', 'stride SPARC',
]

# Métricas de assimetria (resumidas pela média do valor absoluto: o que
# interessa é a magnitude do desequilíbrio, não o sinal).
METRICAS_ASSIMETRIA = [
    'stride time asymmetry', 'stance time asymmetry', 'swing time asymmetry',
    'step time asymmetry', 'step length asymmetry', 'stride length asymmetry',
    'gait speed asymmetry',
]

# Métricas que a SKDH já calcula ao nível do bout (constantes dentro do bout).
METRICAS_NIVEL_BOUT = [
    'bout:phase coordination index', 'bout:gait symmetry index',
    'bout:step regularity - V', 'bout:stride regularity - V',
    'bout:autocovariance symmetry - V', 'bout:regularity index - V',
]

# Dicionário das colunas do output GaitLumbar da SKDH.
DICIONARIO = [
    ('Day N', 'identificação', 'Índice do dia de processamento (day_window).'),
    ('Date', 'identificação', 'Data do início do dia de processamento.'),
    ('Processing Start Hour', 'identificação', 'Hora inicial da janela diária processada (0).'),
    ('Processing End Hour', 'identificação', 'Hora final da janela diária processada (24).'),
    ('Day Start Timestamp', 'identificação', 'Timestamp de início do dia processado.'),
    ('Day End Timestamp', 'identificação', 'Timestamp de fim do dia processado.'),
    ('Bout N', 'identificação', 'Índice do walking bout (sequência contínua de marcha) dentro do dia.'),
    ('Bout Starts', 'identificação', 'Instante de início do bout (Unix epoch, segundos).'),
    ('Bout Duration', 'volume', 'Duração do bout em segundos.'),
    ('Bout Steps', 'volume', 'Número de passos detetados no bout.'),
    ('Gait Cycles', 'volume', 'Número de ciclos de marcha (strides) no bout.'),
    ('IC Time', 'identificação', 'Instante do contacto inicial (initial contact) deste stride.'),
    ('debug:mean step freq', 'debug', 'Frequência média de passo estimada (Hz) — variável de diagnóstico.'),
    ('debug:v axis est', 'debug', 'Eixo vertical estimado pela SKDH — variável de diagnóstico.'),
    ('debug:ap axis est', 'debug', 'Eixo antero-posterior estimado — variável de diagnóstico.'),
    ('Turn', 'evento', 'Indicador/contagem de viragem associada ao stride (-1 = sem viragem).'),
    ('stride time', 'temporal', 'Duração do ciclo de marcha completo (IC a IC do mesmo pé), em s.'),
    ('stride time asymmetry', 'simetria', 'Diferença de stride time entre lados consecutivos, em s.'),
    ('stance time', 'temporal', 'Tempo de apoio (pé no solo) por ciclo, em s.'),
    ('stance time asymmetry', 'simetria', 'Assimetria do tempo de apoio entre lados, em s.'),
    ('swing time', 'temporal', 'Tempo de balanço (pé no ar) por ciclo, em s.'),
    ('swing time asymmetry', 'simetria', 'Assimetria do tempo de balanço entre lados, em s.'),
    ('step time', 'temporal', 'Tempo entre contactos iniciais de pés opostos, em s.'),
    ('step time asymmetry', 'simetria', 'Assimetria do step time entre lados, em s.'),
    ('initial double support', 'temporal', 'Duplo apoio inicial (ambos os pés no solo no início do apoio), em s.'),
    ('initial double support asymmetry', 'simetria', 'Assimetria do duplo apoio inicial, em s.'),
    ('terminal double support', 'temporal', 'Duplo apoio terminal (fim do apoio), em s.'),
    ('terminal double support asymmetry', 'simetria', 'Assimetria do duplo apoio terminal, em s.'),
    ('double support', 'temporal', 'Duplo apoio total (inicial + terminal), em s.'),
    ('double support asymmetry', 'simetria', 'Assimetria do duplo apoio total, em s.'),
    ('single support', 'temporal', 'Apoio unipodal (só um pé no solo), em s.'),
    ('single support asymmetry', 'simetria', 'Assimetria do apoio unipodal, em s.'),
    ('m2 delta h', 'espacial (modelo)', 'Variação vertical do centro de massa — modelo pêndulo invertido (método 2).'),
    ('m2 delta h prime', 'espacial (modelo)', 'Derivada/correção de delta h no método 2.'),
    ('step length', 'espacial', 'Comprimento do passo (entre contactos de pés opostos), em m.'),
    ('step length asymmetry', 'simetria', 'Assimetria do comprimento de passo entre lados, em m.'),
    ('stride length', 'espacial', 'Comprimento da passada (ciclo completo), em m.'),
    ('stride length asymmetry', 'simetria', 'Assimetria do comprimento de passada, em m.'),
    ('gait speed', 'espacial', 'Velocidade de marcha (stride length / stride time), em m/s.'),
    ('gait speed asymmetry', 'simetria', 'Assimetria da velocidade de marcha entre lados, em m/s.'),
    ('cadence', 'temporal', 'Cadência instantânea, em passos/minuto.'),
    ('m1 delta h', 'espacial (modelo)', 'Variação vertical do CdM — método 1 (modelo alternativo).'),
    ('step length m1', 'espacial', 'Comprimento de passo estimado pelo método 1, em m.'),
    ('step length m1 asymmetry', 'simetria', 'Assimetria do step length (método 1), em m.'),
    ('stride length m1', 'espacial', 'Comprimento de passada estimado pelo método 1, em m.'),
    ('stride length m1 asymmetry', 'simetria', 'Assimetria do stride length (método 1), em m.'),
    ('gait speed m1', 'espacial', 'Velocidade de marcha estimada pelo método 1, em m/s.'),
    ('gait speed m1 asymmetry', 'simetria', 'Assimetria da velocidade (método 1), em m/s.'),
    ('intra-step covariance - V', 'qualidade', 'Covariância intra-passo no eixo vertical (consistência do sinal).'),
    ('intra-stride covariance - V', 'qualidade', 'Covariância intra-passada no eixo vertical.'),
    ('harmonic ratio - V', 'qualidade', 'Rácio harmónico vertical — suavidade/ritmicidade da marcha (maior = melhor).'),
    ('stride SPARC', 'qualidade', 'Spectral Arc Length da passada — suavidade do movimento (menos negativo = mais suave).'),
    ('bout:phase coordination index', 'qualidade (bout)', 'Phase Coordination Index — consistência da coordenação esquerda/direita (menor = melhor).'),
    ('bout:gait symmetry index', 'qualidade (bout)', 'Índice de simetria global da marcha no bout.'),
    ('bout:step regularity - V', 'qualidade (bout)', 'Regularidade passo-a-passo (autocorrelação) no eixo vertical.'),
    ('bout:stride regularity - V', 'qualidade (bout)', 'Regularidade passada-a-passada no eixo vertical.'),
    ('bout:autocovariance symmetry - V', 'qualidade (bout)', 'Simetria por autocovariância no eixo vertical.'),
    ('bout:regularity index - V', 'qualidade (bout)', 'Índice de regularidade vertical combinado do bout.'),
]


def carregar():
    df = pd.read_csv(ENTRADA, skiprows=SKIP_HEADER)
    df.columns = df.columns.str.strip()
    df['IC Time'] = pd.to_datetime(df['IC Time'], errors='coerce')
    return df


# ----------------------------------------------------------------------
# TAREFA 1 — O que a biblioteca está a devolver
# ----------------------------------------------------------------------
def tarefa1_o_que_devolve(df):
    print("=" * 65)
    print("1. O QUE A BIBLIOTECA (SKDH) ESTÁ A DEVOLVER")
    print("=" * 65)

    n_strides = len(df)
    n_bouts = df.groupby(['Day N', 'Bout N']).ngroups
    dias_reais = df['IC Time'].dt.date.nunique()

    print(f"  Granularidade : 1 linha por gait cycle (stride)")
    print(f"  Linhas        : {n_strides:,} strides")
    print(f"  Bouts         : {n_bouts}")
    print(f"  Colunas       : {len(df.columns)}")
    print(f"  Dias (IC Time): {dias_reais}")
    print(f"  Período       : {df['IC Time'].min()}  ->  {df['IC Time'].max()}")

    # Categorias de colunas (a partir do dicionário)
    cats = pd.Series([c for _, c, _ in DICIONARIO]).value_counts()
    print("\n  Colunas por categoria:")
    for cat, n in cats.items():
        print(f"    {cat:22s} {n}")

    # Guardar dicionário
    dic = pd.DataFrame(DICIONARIO, columns=['coluna', 'categoria', 'descricao'])
    out = os.path.join(RES, 'skdh_dicionario_colunas.csv')
    dic.to_csv(out, index=False)
    print(f"\n  Guardado: {os.path.basename(out)}")

    # Aviso útil: a SKDH agrupou tudo em Day N=1 mas há vários dias reais
    if df['Day N'].nunique() == 1 and dias_reais > 1:
        print("\n  NOTA: 'Day N' está sempre a 1 (day_window 0-24 abrangeu toda a")
        print("        gravação). A divisão real por dia faz-se via IC Time.")

    return dic


# ----------------------------------------------------------------------
# TAREFA 2 — Dividir por bout
# ----------------------------------------------------------------------
def tarefa2_por_bout(df):
    print("\n" + "=" * 65)
    print("2. DIVIDIR POR BOUT")
    print("=" * 65)

    presentes_stride = [c for c in METRICAS_STRIDE if c in df.columns]
    presentes_assim = [c for c in METRICAS_ASSIMETRIA if c in df.columns]
    presentes_bout = [c for c in METRICAS_NIVEL_BOUT if c in df.columns]

    linhas = []
    for (dia, bout), g in df.groupby(['Day N', 'Bout N']):
        reg = {
            'day_n': dia,
            'bout_n': bout,
            'bout_start': pd.to_datetime(g['Bout Starts'].iloc[0], unit='s'),
            'bout_duration_s': g['Bout Duration'].iloc[0],
            'bout_steps': g['Bout Steps'].iloc[0],
            'n_gait_cycles': g['Gait Cycles'].iloc[0],
            'n_strides_validos': g['stride time'].notna().sum(),
        }
        # Métricas por stride: mediana (robusta) + CV (variabilidade intra-bout)
        for c in presentes_stride:
            chave = c.replace(' - V', '').replace(' ', '_')
            reg[f'{chave}_mediana'] = g[c].median()
            m = g[c].mean()
            reg[f'{chave}_cv'] = (g[c].std() / m) if (m and not np.isnan(m)) else np.nan
        # Assimetrias: média do valor absoluto
        for c in presentes_assim:
            chave = c.replace(' ', '_')
            reg[f'{chave}_abs_media'] = g[c].abs().mean()
        # Métricas que já são por bout: valor (primeiro não-nulo)
        for c in presentes_bout:
            chave = c.replace('bout:', '').replace(' - V', '').replace(' ', '_')
            reg[chave] = g[c].dropna().iloc[0] if g[c].notna().any() else np.nan
        linhas.append(reg)

    por_bout = pd.DataFrame(linhas).sort_values('bout_start').reset_index(drop=True)
    out = os.path.join(RES, 'skdh_por_bout.csv')
    por_bout.to_csv(out, index=False)

    print(f"  {len(por_bout)} bouts agregados ({len(por_bout.columns)} colunas)")
    print(f"  Duração dos bouts: min={por_bout['bout_duration_s'].min():.0f}s "
          f"mediana={por_bout['bout_duration_s'].median():.0f}s "
          f"max={por_bout['bout_duration_s'].max():.0f}s")
    print(f"  Guardado: {os.path.basename(out)}")
    return por_bout


# ----------------------------------------------------------------------
# TAREFA 3 — Free-living gait characteristics
# ----------------------------------------------------------------------
def tarefa3_freeliving(df, por_bout):
    print("\n" + "=" * 65)
    print("3. FREE-LIVING GAIT CHARACTERISTICS")
    print("=" * 65)

    # Dia real a partir do IC Time (o Day N da SKDH não distingue dias aqui)
    df = df.copy()
    df['dia'] = df['IC Time'].dt.date
    df['hora'] = df['IC Time'].dt.hour

    # --- Volume de marcha ---
    dur_total_min = por_bout['bout_duration_s'].sum() / 60
    n_dias = df['dia'].nunique()
    passos_totais = por_bout['bout_steps'].sum()

    # Classificação de bouts segundo as categorias usadas em Bouça-Machado
    # et al. 2021 / Del Din et al. 2016 (free-living, L5): 5-15s, 15-30s,
    # 30-60s, >60s. Só bouts >=30s discriminam doentes de saudáveis e dão
    # métricas mais próximas do laboratório.
    def classe(d):
        if d < 15:  return '5-15s'
        if d < 30:  return '15-30s'
        if d < 60:  return '30-60s'
        return '>60s'
    por_bout = por_bout.copy()
    por_bout['classe_bout'] = por_bout['bout_duration_s'].apply(classe)

    # --- Métricas-resumo ponderadas pela duração do bout ---
    # (bouts longos representam mais marcha real -> devem pesar mais)
    w = por_bout['bout_duration_s']
    def ponderada(col):
        if col not in por_bout: return np.nan
        v = por_bout[col]
        m = v.notna() & w.notna()
        return np.average(v[m], weights=w[m]) if m.any() else np.nan

    resumo = {
        'n_dias': n_dias,
        'n_bouts': len(por_bout),
        'duracao_marcha_total_min': round(dur_total_min, 1),
        'duracao_marcha_por_dia_min': round(dur_total_min / n_dias, 1),
        'passos_totais': int(passos_totais),
        'passos_por_dia': int(passos_totais / n_dias),
        'bouts_por_dia': round(len(por_bout) / n_dias, 1),
        'gait_speed_ponderada_mps': round(ponderada('gait_speed_mediana'), 3),
        'cadence_ponderada_spm': round(ponderada('cadence_mediana'), 1),
        'stride_length_ponderada_m': round(ponderada('stride_length_mediana'), 3),
        'double_support_ponderado_s': round(ponderada('double_support_mediana'), 3),
        'harmonic_ratio_ponderado': round(ponderada('harmonic_ratio_mediana'), 3),
        'assimetria_stride_time_abs_media_s': round(
            por_bout.get('stride_time_asymmetry_abs_media', pd.Series([np.nan])).mean(), 4),
    }

    # --- Distribuição por classe de bout ---
    print(f"  Dias de marcha          : {resumo['n_dias']}")
    print(f"  Bouts totais            : {resumo['n_bouts']}  ({resumo['bouts_por_dia']}/dia)")
    print(f"  Marcha total            : {resumo['duracao_marcha_total_min']} min "
          f"({resumo['duracao_marcha_por_dia_min']} min/dia)")
    print(f"  Passos                  : {resumo['passos_totais']:,} "
          f"({resumo['passos_por_dia']:,}/dia)")
    print(f"  Velocidade (ponderada)  : {resumo['gait_speed_ponderada_mps']} m/s")
    print(f"  Cadência (ponderada)    : {resumo['cadence_ponderada_spm']} passos/min")
    print(f"  Comprimento de passada  : {resumo['stride_length_ponderada_m']} m")
    print(f"  Harmonic ratio          : {resumo['harmonic_ratio_ponderado']}")

    print("\n  Distribuição dos bouts por duração:")
    dist = por_bout.groupby('classe_bout').agg(
        n_bouts=('bout_n', 'size'),
        tempo_total_min=('bout_duration_s', lambda s: round(s.sum() / 60, 1)),
        velocidade_med=('gait_speed_mediana', 'median'),
    ).reindex(['5-15s', '15-30s', '30-60s', '>60s']).dropna(how='all')
    print(dist.to_string())

    # --- Perfil por dia ---
    print("\n  Marcha por dia (via IC Time):")
    por_dia = df.groupby('dia').agg(
        strides=('stride time', 'size'),
        velocidade_med=('gait speed', 'median'),
        cadencia_med=('cadence', 'median'),
    )
    print(por_dia.to_string())

    # --- Guardar ---
    out_resumo = os.path.join(RES, 'skdh_freeliving_caracteristicas.csv')
    pd.DataFrame([resumo]).to_csv(out_resumo, index=False)

    out_dist = os.path.join(RES, 'skdh_freeliving_distribuicao_bouts.csv')
    dist.to_csv(out_dist)

    out_dia = os.path.join(RES, 'skdh_freeliving_por_dia.csv')
    por_dia.to_csv(out_dia)

    print(f"\n  Guardado: {os.path.basename(out_resumo)}")
    print(f"  Guardado: {os.path.basename(out_dist)}")
    print(f"  Guardado: {os.path.basename(out_dia)}")
    return resumo


if __name__ == '__main__':
    if not os.path.exists(ENTRADA):
        raise SystemExit(f"Não encontrei {ENTRADA}. Corre primeiro o script 06.")

    df = carregar()
    tarefa1_o_que_devolve(df)
    por_bout = tarefa2_por_bout(df)
    tarefa3_freeliving(df, por_bout)
    print("\nConcluído.")
