# Análise SKDH — marcha em free-living (sujeito 30837, sensor lombar)

Documento gerado a partir de `skdh_lumbar_bouts.csv` (output do script 06) pelo
script `scripts/11_skdh_analise_bouts.py`. Responde às três tarefas:
**(1)** o que a biblioteca devolve, **(2)** divisão por bout, **(3)** caracterização
da marcha em vida livre.

---

## 1. O que é que a biblioteca (SKDH) está a devolver

O algoritmo usado é `skdh.gait.GaitLumbar`. O ficheiro de saída tem **4 linhas
de cabeçalho** próprias da SKDH (nome, versão `0.17.13`, data, e os parâmetros da
pipeline) e só depois a tabela.

A tabela é devolvida **por gait cycle (stride)** — ou seja, **uma linha por ciclo
de marcha**, não por bout:

| Propriedade | Valor |
|---|---|
| Granularidade | 1 linha = 1 stride (ciclo de marcha) |
| Linhas (strides) | 5 898 |
| Walking bouts | 128 |
| Colunas | 58 |
| Dias reais (via `IC Time`) | 6 |
| Período | 2019-05-27 16:58 → 2019-06-03 16:02 |

> **Nota importante:** a coluna `Day N` está sempre a `1` e `Date` sempre
> `2019-05-27`, porque a pipeline usou `day_window: (0 24)` e tratou toda a
> gravação como um único "dia de processamento". Os dias reais só se obtêm a
> partir de `IC Time`. O script 11 faz a divisão por dia por essa via.

As 58 colunas dividem-se nestas famílias (dicionário completo em
`skdh_dicionario_colunas.csv`):

- **Identificação (9):** `Day N`, `Date`, janelas de processamento, `Bout N`,
  `Bout Starts`, `IC Time` (instante do contacto inicial deste stride).
- **Volume (3):** `Bout Duration` (s), `Bout Steps`, `Gait Cycles`.
- **Temporal (9):** `stride time`, `stance time`, `swing time`, `step time`,
  duplo apoio inicial/terminal/total, `single support`, `cadence`.
- **Espacial (6):** `step length`, `stride length`, `gait speed` (+ variantes
  `m1`). A velocidade é `stride length / stride time`.
- **Espacial-modelo (3):** `m1/m2 delta h` — variação vertical do centro de
  massa pelo modelo do pêndulo invertido (dois métodos de estimativa).
- **Simetria (14):** todas as colunas `… asymmetry` — diferença da métrica
  entre lados consecutivos (esquerda vs direita).
- **Qualidade por stride (4):** `harmonic ratio - V` (ritmicidade; maior =
  melhor), `stride SPARC` (suavidade), covariâncias intra-passo/passada.
- **Qualidade por bout (6):** `phase coordination index`, `gait symmetry
  index`, regularidade passo/passada, simetria por autocovariância — constantes
  dentro de cada bout.
- **Debug (3) + Evento (1):** eixos estimados, freq. de passo, `Turn`.

---

## 2. Dividir por bout

Como o output vem por stride, o script agrega para **1 linha por walking bout**
(`skdh_por_bout.csv`, 128 bouts × 48 colunas). Regras de agregação:

- **Métricas por stride** (tempo, comprimento, velocidade, cadência, qualidade):
  guarda-se a **mediana** (robusta a outliers) e o **CV** (variabilidade
  intra-bout — indicador de instabilidade da marcha).
- **Assimetrias:** **média do valor absoluto** (interessa a magnitude do
  desequilíbrio, não o sinal, que oscila entre passos).
- **Métricas que a SKDH já dá por bout** (PCI, regularidade, simetria): copia-se
  o valor (é constante no bout).
- **Identificação:** `bout_start`, `bout_duration_s`, `bout_steps`,
  `n_gait_cycles`, `n_strides_validos`.

Verificação de consistência: soma de `bout_steps` = 5 898 passos; soma de
`n_gait_cycles` = 5 610 ciclos válidos. A duração dos bouts vai de **9 s**
(mínimo, = `min_bout_time` 8 s arredondado) até **342 s**, mediana **12 s**.

---

## 3. Free-living gait characteristics

Caracterização da marcha em vida livre (`skdh_freeliving_caracteristicas.csv`,
`…_distribuicao_bouts.csv`, `…_por_dia.csv`). Métricas-resumo **ponderadas pela
duração do bout** — bouts longos representam mais marcha real e pesam mais.

### Volume de marcha
| Métrica | Valor |
|---|---|
| Dias de marcha | 6 |
| Bouts totais | 312 (≈ 52,0/dia) |
| Marcha total | 74,1 min (≈ 12,4 min/dia) |
| Passos | 7 402 (≈ 1 233/dia) |

### Qualidade da marcha (ponderada por duração)
| Métrica | Valor | Leitura |
|---|---|---|
| Velocidade | **1,11 m/s** | dentro do normal adulto (≈1,0–1,4 m/s) |
| Cadência | 110,7 passos/min | normal |
| Comprimento de passada | 1,20 m | normal |
| Harmonic ratio (V) | 2,20 | marcha rítmica/suave |

### Distribuição dos bouts por duração (categorias Bouça-Machado 2021 / Del Din 2016)
| Classe | Nº bouts | Tempo total | Veloc. mediana |
|---|---|---|---|
| 5–15 s | 251 | 29,4 min | 1,01 m/s |
| 15–30 s | 43 | 14,0 min | 1,18 m/s |
| 30–60 s | 12 | 7,8 min | 1,26 m/s |
| >60 s | 6 | 23,0 min | 1,12 m/s |

**Padrão típico de free-living:** a esmagadora maioria dos bouts é muito curta
(251 dos 312 têm 5–15 s — marcha doméstica fragmentada), tal como descrito em
Bouça-Machado (doentes em FL "more often perform a large number of very short
bouts ≤10 s"). A velocidade sobe com bouts mais longos, confirmando Del Din: bouts
longos aproximam-se da marcha de laboratório. **Nota clínica importante:** segundo
o mesmo paper, **só bouts ≥30 s** discriminam doentes de saudáveis — aqui são
apenas 18 bouts. Para comparações clínicas, filtrar por ≥30 s.

### Por dia
| Dia | Strides | Veloc. mediana | Cadência mediana |
|---|---|---|---|
| 2019-05-27 | 263 | 1,05 m/s | 107 |
| 2019-05-28 | 987 | 1,16 m/s | 111 |
| 2019-05-29 | 3 140 | 1,00 m/s | 115 |
| 2019-05-30 | 740 | 1,09 m/s | 111 |
| 2019-05-31 | 2 180 | 1,20 m/s | 111 |
| 2019-06-03 | 92 | 1,18 m/s | 111 |

O 1.º e o último dia têm pouca marcha (registo parcial). 29-mai e 31-mai
concentram a maioria dos strides.

---

## 4. Verificação dos parâmetros face à literatura

Os parâmetros do pipeline ([scripts/06_skdh_lumbar.py](../scripts/06_skdh_lumbar.py)) foram
cruzados com os dois artigos que estão na origem do método `GaitLumbar`:
**Del Din et al. 2016** (o algoritmo: CWT + pêndulo invertido) e
**Bouça-Machado et al. 2021** (o mesmo método aplicado a free-living, L5, 100 Hz —
o nosso cenário exato).

| Parâmetro | Base no artigo | Estado |
|---|---|---|
| `gait_event_method='v cwt'` | Del Din: IC/FC por continuous wavelet transform do eixo vertical | ✅ alinhado |
| `filter_cutoff=20.0`, `filter_order=4` | Del Din: "fourth-order Butterworth filter at 20 Hz" | ✅ alinhado |
| `height_factor=0.53` | Del Din: `l = height × 0.53` (método preferido) | ✅ alinhado |
| `max_stride_time=2.25` | Del Din: ICs no intervalo "0.25–2.25 s" do IC anterior | ✅ alinhado |
| `provide_leg_length=False` | Del Din: usa altura×0.53, não comprimento da perna | ✅ alinhado |
| `correct_orientation=True` | Del Din: transformação para sistema vertical–horizontal | ✅ alinhado |
| **`min_bout_time`: 8.0 → 5.0** | Bouça: bouts > 5 s e ≥ 5 ICs | ⚠️ **afinado** |
| `max_bout_separation_time=0.5` | Não especificado em nenhum dos papers | ❓ mantido (default SKDH) |
| `downsample`, `wavelet_scale`, `loading_factor`, … | Internos da SKDH, não cobertos pelos papers | ❓ mantidos |

**Afinação aplicada:** `min_bout_time` de 8 s → 5 s. O valor de 8 s descartava bouts
de 5–8 s, que são a forma mais comum de marcha em free-living. Efeito: **128 → 312
bouts**, 5 898 → 7 402 strides. As categorias de bout na secção 3 foram também
alinhadas com as da literatura (5-15 / 15-30 / 30-60 / >60 s).

**Limitação a declarar (Del Din 2016):** a concordância deste método com o
laboratório é **excelente para as médias** (velocidade, step time, stride length)
mas **fraca para variabilidade e assimetria**. As colunas `…_cv` e `…asymmetry`
agregadas por bout são, portanto, as **menos fiáveis** — usar com cautela.

---

### Ficheiros produzidos
- `skdh_dicionario_colunas.csv` — dicionário das 58 colunas (tarefa 1)
- `skdh_por_bout.csv` — 312 bouts agregados (tarefa 2)
- `skdh_freeliving_caracteristicas.csv` — resumo global (tarefa 3)
- `skdh_freeliving_distribuicao_bouts.csv` — bouts por classe de duração
- `skdh_freeliving_por_dia.csv` — marcha por dia
