# LASIGE — Análise de Marcha a partir de Acelerometria

Estágio no LASIGE (Faculdade de Ciências da Universidade de Lisboa), 2025–2026.
Análise de dados de acelerometria de pessoas com doença de Parkinson, recolhidos
com sensores Axivity (tronco/lombar e pulsos esquerdo e direito, 100 Hz),
em dois contextos: avaliação clínica e vida livre (*free-living*).

Autora: Mariana Lameiro.

## O que este repositório contém

Só código e documentação. **Não contém dados de doentes** — nem ficheiros
`.cwa`, `.csv` de dados brutos, `.wav` ou `.zip` de dados. Os dados ficam na
Drive do LASIGE e nunca devem ser colocados aqui (ver `.gitignore`).

## Estrutura

```
lasige-repo/
├── README.md
├── requirements.txt
├── .gitignore
├── data/
│   ├── metadados.csv           # uma linha por sujeito (subject_id,height_m,tipo)
│   └── metadados.csv.example   # modelo da mesma tabela
├── docs/
│   ├── ANALISE_SKDH_FREELIVING.md   # análise SKDH da marcha em vida livre (sujeito 30837)
│   ├── ANALISE_SVM_PULSO_ESQ.md    # notas de análise SVM — pulso esquerdo
│   ├── ANALISE_SVM_TRONCO.md       # notas de análise SVM — tronco
│   ├── PROMPT_SVM.md               # prompt de análise diária de SVM
│   └── PROPOSTA.md                 # proposta de estágio (ritmos circadianos em lares)
├── resultados/                 # tabelas-resumo e conclusões geradas pelos scripts
│   ├── CONCLUSAO_MARCHA.txt / auditoria_final.txt / conclusao_estatistica.txt
│   ├── bouts_*.csv / metricas_diarias_*.csv / metricas_horarias_*.csv
│   ├── multigait_*_agg.csv / skdh_*.csv / validacao_*.csv / relatorio_*.csv / resumo_final.csv
│   ├── batch/_log_processamento.csv
│   └── svm/resumo_svm_*.csv    # resumos horários de SVM (pulso esquerdo e tronco)
└── scripts/
    ├── 00_exploracao.py            # exploração e caracterização dos dados de marcha (sujeito 30837)
    ├── 01_auditoria.py             # auditoria: filtro Butterworth 3 Hz, deteção de passos
    ├── 01_pipeline_gait.py         # pipeline de métricas de marcha em streaming (por chunks)
    ├── 02_conclusao.py             # relatório de interpretação biomecânica (cadência, simetria)
    ├── 02_metricas_qualidade.py    # estabilidade e simetria entre pulsos
    ├── 03_estatistica.py           # teste-t entre pulsos esquerdo e direito
    ├── 05_skdh_exploration.py      # autocorrelação / regularidade do passo (SKDH)
    ├── 06_skdh_lumbar.py           # pipeline SKDH para o sensor lombar (free-living)
    ├── 07_skdh_clinical.py         # pipeline SKDH para dados clínicos (ficheiros .cwa)
    ├── 08_exploracao_skdh.py       # análise exploratória das métricas SKDH (figuras)
    ├── 09_multigait_pulsos.py      # MultiGait nos sensores de pulso
    ├── 10_eldernet_pulsos.py       # ElderNet (ResNet-18) nos sensores de pulso
    ├── 11_skdh_analise_bouts.py    # análise do output SKDH: por bout, características free-living
    ├── 12_validacao_bouts.py       # validação por bout (IQR / regra de Tukey)
    ├── 13_pipeline_batch.py        # runner em lote da pipeline SKDH (paralelo, retomável)
    └── svm/
        ├── analise_svm.py          # SVM por hora — pulso esquerdo (script inicial)
        └── analise_svm_2.py        # SVM por hora — tronco (script inicial)
```

## Dados

Os scripts esperam os dados nesta estrutura (não incluída no repo):

```
dados/
├── raw/                  # CSVs reamostrados (free-living, sujeito 30837)
├── clinical_assessment/  # ficheiros .cwa (sujeitos 262 e 2357)
├── processed/            # (vazio)
└── metadados.csv         # subject_id,height_m,tipo — ver data/metadados.csv.example
```

- **Sujeito 30837** — free-living, 3 sensores (tronco, pulso esquerdo, pulso
  direito), ~6 dias de gravação (27 mai – 3 jun 2019).
- **Sujeitos 262 e 2357** — avaliação clínica, sensor lombar, ficheiros `.cwa`.
- Os IDs dos sujeitos são pseudónimos; os dados brutos são dados de saúde e
  não podem ser partilhados nem publicados.

## Como correr

```bash
pip install -r requirements.txt
python scripts/00_exploracao.py        # a partir da raiz do projeto
python scripts/13_pipeline_batch.py --workers 4
```

Ordem sugerida: `00` → `01_pipeline_gait` → `02_*` / `03` → `05` → `06`
→ `11` → `12`; `07` para os dados clínicos; `09`/`10` para os pulsos;
`13` para correr tudo em lote.

## Notas

- A altura dos sujeitos está fixada a 1,70 m nos scripts 06 e 07 como valor
  provisório — os valores reais estão em `data/metadados.csv`
  (262: 1,68 m; 2357: 1,72 m; 30837: 1,70 m).
- O leitor de `.cwa` do script 07 é feito em Python puro porque o `ReadCwa`
  da SKDH é incompatível com Python 3.14.
- Os scripts `svm/analise_svm*.py` são os primeiros scripts do projeto e
  apontam para caminhos absolutos no portátil
  (`/Users/marianalameiro/Desktop/free living/saida…`) — é preciso atualizar
  os caminhos antes de os correr.
- O script 02 (`02_conclusao.py`) e o 03 (`03_estatistica.py`) usam caminhos
  relativos à raiz do projeto.
- Versão da SKDH usada nos resultados: 0.17.13.

## Resultados

As tabelas-resumo e conclusões geradas pelos scripts estão neste repo, em
`resultados/` — métricas diárias e horárias, bouts, agregados MultiGait e
SKDH, validações e os resumos horários de SVM. São só agregados: não contêm
dados brutos nem séries temporais por sujeito.

A análise escrita da marcha em vida livre está em
`docs/ANALISE_SKDH_FREELIVING.md`. As figuras geradas (`resultados/figuras/`
na Drive) e os dados brutos ficam na Drive do LASIGE e não estão neste repo.
