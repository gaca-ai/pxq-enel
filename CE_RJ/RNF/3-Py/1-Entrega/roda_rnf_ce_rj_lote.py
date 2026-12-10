"""
Run rnf_ce_rj.py for every UF / reference month in an interval, with system parquets available.

A (UF, month) is available when BOTH src/parquet/<UF>_RNF_SISTEMA_AT_<AAAAMM>.parquet and
..._BT_<AAAAMM>.parquet exist. By default only runs those whose two outputs
(1-Entrega/rnf/rnf_<UF>_<ref>.xlsx and 1-Entrega/receita_nao_faturada/receita_nao_faturada_<UF>_<ref>.xlsx)
are not both present. With --forceall, runs everything in the interval and overwrites.

Each run is a separate process, in chronological order per UF. A run that fails does not stop the batch: its
error is recorded and the next run starts. At the end a consolidated report lists what was processed, skipped
and failed (printed and saved in 2-Checks/lote/), with the full log of every run.

Usage (from CE_RJ/RNF):
    python 3-Py/1-Entrega/roda_rnf_ce_rj_lote.py                                   # all UFs, all months
    python 3-Py/1-Entrega/roda_rnf_ce_rj_lote.py --de 2026-07 --ate 2026-09        # interval, both UFs
    python 3-Py/1-Entrega/roda_rnf_ce_rj_lote.py --uf CE --de 2026-08              # from a month on
    python 3-Py/1-Entrega/roda_rnf_ce_rj_lote.py --forceall
For a single month, run rnf_ce_rj.py directly.
"""

import argparse
import datetime as dt
import os
import re
import subprocess
import sys
import time
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "rnf_ce_rj.py"
BASE = Path(__file__).resolve().parents[2]           # CE_RJ/RNF
DIR_PARQUET = BASE / "src" / "parquet"
DIR_RNF = BASE / "1-Entrega" / "rnf"
DIR_LAY = BASE / "1-Entrega" / "receita_nao_faturada"
DIR_LOTE = BASE / "2-Checks" / "lote"
RE_PARQUET = re.compile(r"^(CE|RJ)_RNF_SISTEMA_(AT|BT)_(\d{6})\.parquet$")
RE_MES = re.compile(r"^\d{4}-\d{2}$")


def descobrir() -> tuple:
    """(uf, ref) pairs with both AT and BT parquets, and the incomplete pairs (missing level)."""
    niveis = {}
    for p in DIR_PARQUET.glob("*.parquet"):
        m = RE_PARQUET.match(p.name)
        if m:
            niveis.setdefault((m[1], f"{m[3][:4]}-{m[3][4:]}"), set()).add(m[2])
    completos = sorted(k for k, n in niveis.items() if n == {"AT", "BT"})
    incompletos = {k: ({"AT", "BT"} - n).pop() for k, n in niveis.items() if n != {"AT", "BT"}}
    return completos, incompletos


def saidas(uf: str, ref: str) -> tuple:
    return DIR_RNF / f"rnf_{uf}_{ref}.xlsx", DIR_LAY / f"receita_nao_faturada_{uf}_{ref}.xlsx"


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
    ap = argparse.ArgumentParser(description="Batch runner for rnf_ce_rj.py")
    ap.add_argument("--uf", default="All", help="CE, RJ or All (default)")
    ap.add_argument("--de", help="first month AAAA-MM (default: first available)")
    ap.add_argument("--ate", help="last month AAAA-MM (default: last available)")
    ap.add_argument("--forceall", action="store_true", help="run all selected, overwriting existing outputs")
    args = ap.parse_args()

    uf_sel = None if args.uf.lower() == "all" else args.uf.upper()
    if uf_sel not in (None, "CE", "RJ"):
        sys.exit("--uf deve ser CE, RJ ou All")
    for m in (args.de, args.ate):
        if m and not RE_MES.match(m):
            sys.exit("--de e --ate devem estar no formato AAAA-MM")

    no_intervalo = lambda uf, ref: (uf_sel in (None, uf) and (not args.de or ref >= args.de)
                                    and (not args.ate or ref <= args.ate))
    completos, incompletos = descobrir()
    relatorio = []                                     # (uf, ref, status, minutes, detail)
    for (uf, ref), falta in sorted(incompletos.items()):
        if no_intervalo(uf, ref):
            relatorio.append((uf, ref, "NAO EXECUTADO", 0.0, f"falta o parquet {falta} (rode roda_prepara_base_lote.py)"))

    execucoes = []
    for uf, ref in completos:
        if not no_intervalo(uf, ref):
            continue
        if all(s.exists() for s in saidas(uf, ref)) and not args.forceall:
            relatorio.append((uf, ref, "PULADO", 0.0, "saidas ja existem (use --forceall para refazer)"))
        else:
            execucoes.append((uf, ref))
    if not execucoes and not relatorio:
        sys.exit(f"Nenhum par AT/BT de parquet em {DIR_PARQUET} no intervalo informado")

    DIR_LOTE.mkdir(parents=True, exist_ok=True)
    carimbo = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    total = len(execucoes)
    print(f"{total} execucoes" + (" (forceall)" if args.forceall else ""), flush=True)
    inicio = time.time()
    for n, (uf, ref) in enumerate(execucoes, start=1):
        cabecalho(n, total, f"RNF {uf} {ref}", inicio)
        t0 = time.time()
        rc, log = executa([sys.executable, str(SCRIPT), uf, ref], DIR_LOTE / f"log_{carimbo}_{uf}_{ref}.txt")
        minutos = (time.time() - t0) / 60
        if rc == 0:
            ok = "TODAS AS CONFERENCIAS OK" in log
            relatorio.append((uf, ref, "OK" if ok else "OK COM ALERTA", minutos,
                              "" if ok else "conferencia com diferenca: ver o log"))
        else:
            relatorio.append((uf, ref, "ERRO", minutos, motivo_erro(log)))
        print(f"  >> {uf} {ref}: {relatorio[-1][2]} em {minutos:,.1f} min" + (f": {relatorio[-1][4]}" if relatorio[-1][4] else ""),
              flush=True)

    # consolidated report
    relatorio.sort(key=lambda x: (x[0], x[1]))
    arq = DIR_LOTE / f"relatorio_lote_rnf_{carimbo}.csv"
    with open(arq, "w", encoding="utf-8-sig") as f:
        f.write("UF;Mes;Status;Minutos;Detalhe\n")
        for uf, ref, st, mi, det in relatorio:
            f.write(f"{uf};{ref};{st};{mi:.1f};{det.replace(';', ',')}\n")
    print(f"\n[{total}/{total}] 100% concluido")
    print(f"\n===== Relatorio do lote ({(time.time() - inicio) / 60:,.1f} min) =====")
    print(f"{'UF':<4}{'Mes':<9}{'Status':<16}Detalhe")
    for uf, ref, st, mi, det in relatorio:
        print(f"{uf:<4}{ref:<9}{st:<16}{det}")
    contagem = {s: sum(1 for r in relatorio if r[2] == s) for s in dict.fromkeys(r[2] for r in relatorio)}
    print("Resumo: " + " | ".join(f"{s} {n}" for s, n in contagem.items()))
    print(f"Relatorio: {arq}")
    print(f"Logs: {DIR_LOTE}")


if __name__ == "__main__":
    main()
