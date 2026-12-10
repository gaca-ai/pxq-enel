"""
Run prepara_base_rnf_sistema.py for every input found under src/, in a month interval.

Scans src/<UF>/<AAAAMM>/ for CLIENTES_ALTA_*.txt (AT) and CLIENTES_BAIXAT_*.txt (BT).
By default only runs combinations whose parquet does not exist yet in src/parquet/.
With --forceall, runs everything in the interval and overwrites existing parquet files.

Each run is a separate process (memory is released between runs). A run that fails does not stop the batch:
its error is recorded and the next run starts. At the end a consolidated report lists what was converted,
skipped and failed (printed and saved in 2-Checks/lote/), with the full log of every run.

Usage (from CE_RJ/RNF):
    python 3-Py/1-Entrega/roda_prepara_base_lote.py
    python 3-Py/1-Entrega/roda_prepara_base_lote.py --de 2026-07 --ate 2026-09
    python 3-Py/1-Entrega/roda_prepara_base_lote.py --uf RJ --nivel BT --forceall
The interval is closed at both ends. For a single file, run prepara_base_rnf_sistema.py directly.
"""

import argparse
import datetime as dt
import os
import re
import subprocess
import sys
import time
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "prepara_base_rnf_sistema.py"
BASE = Path(__file__).resolve().parents[2]           # CE_RJ/RNF
DIR_SRC = BASE / "src"
DIR_PARQUET = DIR_SRC / "parquet"
DIR_LOTE = BASE / "2-Checks" / "lote"

UFS = ["CE", "RJ"]
PADRAO_ENTRADA = {"AT": "CLIENTES_ALTA_*.txt", "BT": "CLIENTES_BAIXAT_*.txt"}
RE_MES = re.compile(r"^\d{4}-\d{2}$")


def descobrir() -> list:
    """Return sorted (uf, ref, nivel) for every month folder holding input files."""
    achados = []
    for uf in UFS:
        for pasta in sorted((DIR_SRC / uf).glob("*")):
            if not (pasta.is_dir() and re.fullmatch(r"\d{6}", pasta.name)):
                continue
            for nivel, padrao in PADRAO_ENTRADA.items():
                if list(pasta.glob(padrao)):
                    achados.append((uf, f"{pasta.name[:4]}-{pasta.name[4:]}", nivel))
    return sorted(achados)


def motivo_erro(log: str) -> str:
    """Last meaningful line of a failed run (the SystemExit message or the exception)."""
    linhas = [l.strip() for l in log.splitlines() if l.strip()]
    for l in reversed(linhas):
        if not l.startswith(("Traceback", "File ", "^", "~")):
            return l[:300]
    return "erro sem mensagem"


def executa(cmd: list, arq_log: Path) -> tuple:
    """Run cmd as a separate process, streaming its output to the screen (indented) and to the log file.
    Returns (return code, full log text)."""
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    linhas = []
    with subprocess.Popen(cmd, cwd=BASE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                          encoding="utf-8", errors="replace", bufsize=1, env=env) as proc, \
            open(arq_log, "w", encoding="utf-8") as log:
        for linha in proc.stdout:
            log.write(linha)
            linhas.append(linha)
            print(f"    {linha}", end="", flush=True)
    return proc.returncode, "".join(linhas)


def cabecalho(n: int, total: int, descricao: str, inicio: float) -> None:
    """Progress line: item n of total, percentage done, elapsed time and estimate of the remaining time."""
    decorrido = (time.time() - inicio) / 60
    resta = f" | faltam ~{decorrido / (n - 1) * (total - n + 1):,.0f} min" if n > 1 else ""
    print("\n" + "-" * 100, flush=True)
    print(f"[{n}/{total}] {100 * (n - 1) / total:,.0f}% concluido | {decorrido:,.1f} min{resta} | "
          f"Processando {descricao}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Batch runner for prepara_base_rnf_sistema.py")
    ap.add_argument("--forceall", action="store_true",
                    help="run all inputs in the interval, overwriting existing parquet files")
    ap.add_argument("--uf", choices=UFS, help="only this distribution company")
    ap.add_argument("--de", help="first month AAAA-MM (default: first available)")
    ap.add_argument("--ate", help="last month AAAA-MM (default: last available)")
    ap.add_argument("--nivel", choices=list(PADRAO_ENTRADA), help="only this voltage level")
    args = ap.parse_args()
    for m in (args.de, args.ate):
        if m and not RE_MES.match(m):
            sys.exit("--de e --ate devem estar no formato AAAA-MM")

    todos = [t for t in descobrir()
             if (not args.uf or t[0] == args.uf) and (not args.nivel or t[2] == args.nivel)
             and (not args.de or t[1] >= args.de) and (not args.ate or t[1] <= args.ate)]
    if not todos:
        sys.exit(f"Nenhum arquivo de entrada encontrado em {DIR_SRC} com os filtros informados")

    relatorio, execucoes = [], []                      # report rows: (uf, ref, nivel, status, minutes, detail)
    for uf, ref, nivel in todos:
        saida = DIR_PARQUET / f"{uf}_RNF_SISTEMA_{nivel}_{ref.replace('-', '')}.parquet"
        if saida.exists() and not args.forceall:
            relatorio.append((uf, ref, nivel, "PULADO", 0.0, "parquet ja existe (use --forceall para refazer)"))
        else:
            execucoes.append((uf, ref, nivel))

    DIR_LOTE.mkdir(parents=True, exist_ok=True)
    carimbo = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    total = len(execucoes)
    print(f"{len(todos)} combinacoes no intervalo, {total} a executar" + (" (forceall)" if args.forceall else ""),
          flush=True)
    inicio = time.time()
    for n, (uf, ref, nivel) in enumerate(execucoes, start=1):
        cabecalho(n, total, f"{uf} {nivel} {ref}", inicio)
        t0 = time.time()
        rc, log = executa([sys.executable, str(SCRIPT), "--ref", ref, "--nivel", nivel, "--uf", uf],
                          DIR_LOTE / f"log_{carimbo}_prepara_{uf}_{ref}_{nivel}.txt")
        minutos = (time.time() - t0) / 60
        if rc == 0:
            relatorio.append((uf, ref, nivel, "OK", minutos, ""))
        else:
            relatorio.append((uf, ref, nivel, "ERRO", minutos, motivo_erro(log)))
        print(f"  >> {uf} {nivel} {ref}: {relatorio[-1][3]} em {minutos:,.1f} min" + (f": {relatorio[-1][5]}" if relatorio[-1][5] else ""),
              flush=True)

    # consolidated report
    relatorio.sort(key=lambda x: (x[0], x[1], x[2]))
    arq = DIR_LOTE / f"relatorio_lote_prepara_{carimbo}.csv"
    with open(arq, "w", encoding="utf-8-sig") as f:
        f.write("UF;Mes;Nivel;Status;Minutos;Detalhe\n")
        for uf, ref, nivel, st, mi, det in relatorio:
            f.write(f"{uf};{ref};{nivel};{st};{mi:.1f};{det.replace(';', ',')}\n")
    print(f"\n[{total}/{total}] 100% concluido")
    print(f"\n===== Relatorio do lote ({(time.time() - inicio) / 60:,.1f} min) =====")
    print(f"{'UF':<4}{'Mes':<9}{'Nivel':<7}{'Status':<9}Detalhe")
    for uf, ref, nivel, st, mi, det in relatorio:
        print(f"{uf:<4}{ref:<9}{nivel:<7}{st:<9}{det}")
    contagem = {s: sum(1 for r in relatorio if r[3] == s) for s in dict.fromkeys(r[3] for r in relatorio)}
    print("Resumo: " + " | ".join(f"{s} {n}" for s, n in contagem.items()))
    print(f"Relatorio: {arq}")
    print(f"Logs: {DIR_LOTE}")


if __name__ == "__main__":
    main()
