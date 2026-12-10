"""
Script 13 - Runner em lote da pipeline SKDH (escala: milhares de ficheiros)

Varre a pasta de dados, decide por ficheiro qual pipeline usar (free-living CSV
ou clínico CWA), lê a altura do sujeito de um ficheiro de metadados, corre a
SKDH e guarda um output por ficheiro. Robusto a falhas: um ficheiro que rebente
não interrompe os restantes; o progresso é registado e a corrida é retomável.

Reutiliza as funções já validadas dos scripts 06 e 07.

Escala para qualquer número de ficheiros: processa-os em paralelo (vários
processos em simultâneo), cada um isolado — um crash ou fuga de memória não
afeta os restantes. O checkpoint torna a corrida retomável a qualquer momento.

Uso:
  python3 13_pipeline_batch.py                # corre tudo o que falta, em paralelo
  python3 13_pipeline_batch.py --workers 8    # nº de processos em simultâneo
  python3 13_pipeline_batch.py --workers 1    # série (debug)
  python3 13_pipeline_batch.py --reprocessar  # ignora o log e corre tudo
  python3 13_pipeline_batch.py --limite 50    # só os primeiros 50 (teste)

Metadados (dados/metadados.csv), uma linha por sujeito:
  subject_id,height_m,tipo
  30837,1.70,freeliving
  262,1.68,clinical
"""

import os
import sys
import gc
import csv
import glob
import time as _time
import traceback
import importlib.util
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd
import skdh

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, 'dados')
RES = os.path.join(RAIZ, 'resultados', 'batch')
LOG = os.path.join(RES, '_log_processamento.csv')
META = os.path.join(DADOS, 'metadados.csv')
ALTURA_FALLBACK = 1.70  # usado só se o sujeito não estiver nos metadados

os.makedirs(RES, exist_ok=True)


def _importar(nome_modulo, caminho):
    """Importa um script da pasta scripts/ pelo caminho (nomes começam por dígito)."""
    spec = importlib.util.spec_from_file_location(nome_modulo, caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

_s06 = _importar('s06', os.path.join(os.path.dirname(__file__), '06_skdh_lumbar.py'))
_s07 = _importar('s07', os.path.join(os.path.dirname(__file__), '07_skdh_clinical.py'))


# ----------------------------------------------------------------------
# Metadados e descoberta de ficheiros
# ----------------------------------------------------------------------
def carregar_metadados():
    """Devolve dict subject_id -> {'height_m', 'tipo'}. Vazio se não existir."""
    if not os.path.exists(META):
        print(f"AVISO: {META} não existe. Usar altura fallback {ALTURA_FALLBACK} m.")
        return {}
    df = pd.read_csv(META, dtype={'subject_id': str})
    return {r['subject_id']: {'height_m': float(r['height_m']),
                              'tipo': str(r.get('tipo', '')).strip().lower()}
            for _, r in df.iterrows()}


def subject_id_de(path):
    """Extrai o id do sujeito do nome do ficheiro (prefixo antes do 1.º '_')."""
    base = os.path.basename(path)
    return base.split('_')[0].split('-')[0]


def descobrir_ficheiros():
    """Encontra todos os CSV e CWA sob dados/, ignorando ficheiros auxiliares."""
    fichs = []
    for ext in ('*.csv', '*.cwa'):
        fichs += glob.glob(os.path.join(DADOS, '**', ext), recursive=True)
    # excluir metadados e qualquer coisa em pastas de resultados
    return sorted(f for f in fichs
                  if os.path.abspath(f) != os.path.abspath(META)
                  and 'resultado' not in f.lower()
                  and not os.path.basename(f).startswith('teste'))


def decidir_tipo(path, meta_sujeito):
    """Decide free-living vs clínico: extensão manda; metadados desempatam."""
    if path.lower().endswith('.cwa'):
        return 'clinical'
    if path.lower().endswith('.csv'):
        # um CSV pode ser clínico se os metadados o disserem
        if meta_sujeito and meta_sujeito.get('tipo') == 'clinical':
            return 'clinical'
        return 'freeliving'
    return None


# ----------------------------------------------------------------------
# Pipelines (reutilizam 06 e 07)
# ----------------------------------------------------------------------
def correr_freeliving(path, height_m, out_csv):
    time_, accel, fs = _s06.carregar_csv(path)
    pipe = skdh.Pipeline()
    pipe.add(skdh.preprocessing.CalibrateAccelerometer())
    pipe.add(skdh.context.PredictGaitLumbarLgbm())
    pipe.add(skdh.gait.GaitLumbar(
        downsample=True, height_factor=0.53, provide_leg_length=False,
        min_bout_time=5.0, max_bout_separation_time=0.5,
        gait_event_method='v cwt', correct_orientation=True,
        filter_cutoff=20.0, filter_order=4, use_cwt_scale_relation=False,
        wavelet_scale='default', round_scale=True,
        max_stride_time=2.25, loading_factor=0.2,
    ), save_file=out_csv)
    pipe.run(time=time_, accel=accel, fs=fs, height=height_m)
    n = len(time_)
    del time_, accel
    return n


def correr_clinical(path, height_m, out_csv):
    time_, accel, fs = _s07.read_cwa(path)
    pipe = skdh.Pipeline()
    pipe.add(skdh.gait.GaitLumbar(
        downsample=True, height_factor=0.53, provide_leg_length=False,
        min_bout_time=5.0, max_bout_separation_time=0.5,
        gait_event_method='v cwt', correct_orientation=True,
        filter_cutoff=20.0, filter_order=4, use_cwt_scale_relation=False,
        wavelet_scale='default', round_scale=True,
        max_stride_time=2.25, loading_factor=0.2,
    ), save_file=out_csv)
    pipe.run(time=time_, accel=accel, fs=fs, height=height_m, gait_pred=True)
    n = len(time_)
    del time_, accel
    return n


# ----------------------------------------------------------------------
# Log / checkpoint
# ----------------------------------------------------------------------
def ja_processados():
    if not os.path.exists(LOG):
        return set()
    df = pd.read_csv(LOG)
    return set(df[df['estado'] == 'ok']['ficheiro'])


def registar(ficheiro, estado, tipo, n_amostras, segundos, erro=''):
    novo = not os.path.exists(LOG)
    with open(LOG, 'a', newline='') as f:
        w = csv.writer(f)
        if novo:
            w.writerow(['ficheiro', 'estado', 'tipo', 'n_amostras', 'segundos', 'erro'])
        w.writerow([ficheiro, estado, tipo, n_amostras, round(segundos, 1), erro])


# ----------------------------------------------------------------------
# Processar um ficheiro (executado por cada worker, em processo próprio)
# ----------------------------------------------------------------------
def processar_um(path):
    """Corre a pipeline para um ficheiro. Devolve um dict com o resultado.
    Não levanta exceções — captura-as e devolve-as no dict, para que uma
    falha não derrube o pool."""
    meta = carregar_metadados()
    sid = subject_id_de(path)
    meta_s = meta.get(sid)
    height = meta_s['height_m'] if meta_s else ALTURA_FALLBACK
    tipo = decidir_tipo(path, meta_s)
    out = os.path.join(RES, f'{sid}__{tipo}__{os.path.splitext(os.path.basename(path))[0]}.csv')

    t0 = _time.time()
    try:
        if tipo == 'freeliving':
            n = correr_freeliving(path, height, out)
        elif tipo == 'clinical':
            n = correr_clinical(path, height, out)
        else:
            raise ValueError(f"tipo de ficheiro não reconhecido: {path}")
        res = dict(path=path, estado='ok', tipo=tipo, n=n,
                   segundos=_time.time() - t0, height=height, erro='')
    except Exception as e:
        res = dict(path=path, estado='erro', tipo=tipo, n=0,
                   segundos=_time.time() - t0, height=height, erro=repr(e))
    finally:
        gc.collect()
    return res


# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------
def main(reprocessar=False, limite=None, workers=None):
    fichs = descobrir_ficheiros()
    feitos = set() if reprocessar else ja_processados()

    pendentes = [f for f in fichs if f not in feitos]
    if limite:
        pendentes = pendentes[:limite]

    if workers is None:
        workers = max(1, (os.cpu_count() or 2) - 1)
    workers = min(workers, len(pendentes)) or 1

    print("=" * 65)
    print("PIPELINE SKDH EM LOTE")
    print("=" * 65)
    print(f"  Encontrados : {len(fichs)} ficheiros")
    print(f"  Já feitos   : {len(feitos)}")
    print(f"  A processar : {len(pendentes)}")
    print(f"  Workers     : {workers} em paralelo")
    print()

    ok = falhas = 0
    feito = 0
    t_inicio = _time.time()

    def reportar(res):
        nonlocal ok, falhas, feito
        feito += 1
        # registo no log feito no processo principal -> sem corrida de escrita
        registar(res['path'], res['estado'], res['tipo'], res['n'], res['segundos'], res['erro'])
        nome = os.path.basename(res['path'])
        if res['estado'] == 'ok':
            ok += 1
            print(f"  OK  [{feito}/{len(pendentes)}] {nome} ({res['tipo']}, h={res['height']}m)"
                  f"  {res['n']:,} amostras  {res['segundos']:.0f}s")
        else:
            falhas += 1
            print(f"  ERRO [{feito}/{len(pendentes)}] {nome}: {res['erro']}")

    if workers == 1:
        for path in pendentes:
            reportar(processar_um(path))
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futuros = {ex.submit(processar_um, p): p for p in pendentes}
            for fut in as_completed(futuros):
                try:
                    reportar(fut.result())
                except Exception as e:
                    # crash duro do worker (ex.: OOM) — regista e segue
                    p = futuros[fut]
                    registar(p, 'erro', '?', 0, 0, f'worker crash: {e!r}')
                    falhas += 1
                    feito += 1
                    print(f"  ERRO [{feito}/{len(pendentes)}] {os.path.basename(p)}: worker crash: {e}")

    dt = _time.time() - t_inicio
    print("\n" + "-" * 65)
    print(f"Concluído: {ok} ok, {falhas} falhas em {dt/60:.1f} min. "
          f"Log: {os.path.basename(LOG)}")


if __name__ == '__main__':
    rep = '--reprocessar' in sys.argv
    lim = None
    if '--limite' in sys.argv:
        lim = int(sys.argv[sys.argv.index('--limite') + 1])
    wk = None
    if '--workers' in sys.argv:
        wk = int(sys.argv[sys.argv.index('--workers') + 1])
    main(reprocessar=rep, limite=lim, workers=wk)
