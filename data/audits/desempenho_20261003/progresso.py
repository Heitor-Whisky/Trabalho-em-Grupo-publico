"""Progresso de uma rodada da amostra de desempenho (só leitura; não interfere na execução).

Executar da raiz:
  python data/audits/desempenho_20261003/progresso.py <variante>                 # uma linha de situação
  python data/audits/desempenho_20261003/progresso.py <variante> --seguir 10     # atualiza a cada 10 s (Ctrl+C sai)
  python data/audits/desempenho_20261003/progresso.py <variante> --eventos 180   # uma linha por mudança de etapa ou a
                                                                                 # cada 180 s; termina no fim da rodada
  python data/audits/desempenho_20261003/progresso.py <variante> --arquivo PROGRESSO.md --seguir 10
      # reescreve PROGRESSO.md (nesta pasta) a cada 10 s: situação atual, barra e histórico das etapas; deixe o
      # arquivo aberto numa aba do editor, que recarrega sozinho. Termina no fim da rodada.
Opções: --log <arquivo> (padrão: o execucao_*.log que menciona a variante), --referencia <variante> (tempos de uma
variante concluída, de tempos_<variante>.json, para estimar o que falta; sem ela, valem os tempos da primeira linha de
base, abaixo), --rodadas pit [restated icpc09] (só as rodadas que a variante executa; padrão: as três).

Lê: o log do executor (marcas "== <variante> <rodada> <etapa> HH:MM:SS", linhas "basic 15 / 20 ..." da regeneração,
"7/20 X.parquet" da reintegração, "== fim ...: N s"), o registro de memória da variante (memória livre por segundo e
suspensões detectadas) e as partições já gravadas da integração. A estimativa do que falta usa a duração de referência
de cada etapa: dentro da etapa atual, o que sobra da referência; depois, a soma das etapas seguintes.
"""
import argparse
import json
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

O = Path(__file__).resolve().parent
sys.path.insert(0, str(O))
from pastas import pasta
RUNS = ["pit", "restated", "icpc09"]
STEPS = [(r, s) for r in RUNS for s in (["regeneração", "reintegração", "lacunas"] if r != "icpc09" else ["regeneração"])]
# Tempos da linha de base (código de 1e7d02f, 20 companhias, 3 processos na regeneração, 1 na reintegração), em s.
DEFAULT = {("pit", "regeneração"): 584, ("pit", "reintegração"): 278, ("pit", "lacunas"): 8,
           ("restated", "regeneração"): 772, ("restated", "reintegração"): 300, ("restated", "lacunas"): 10,
           ("icpc09", "regeneração"): 100}
NL = chr(10)
LABEL = {"regeneração": "regeneração", "reintegração": "reintegração", "lacunas": "lacunas"}


def fmt(seconds):
    if seconds is None:
        return "?"
    seconds = int(max(seconds, 0))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}h{m:02d}m" if h else (f"{m}m{s:02d}s" if m else f"{s}s")


def bar(done, total, width=20):
    if not total:
        return ""
    filled = int(round(width * min(done / total, 1)))
    return "[" + "#" * filled + "-" * (width - filled) + f"] {done}/{total}"


def reference(variant_ref):
    if not variant_ref:
        return dict(DEFAULT)
    data = json.loads((O / f"tempos_{variant_ref}.json").read_text("utf8"))
    ref = dict(DEFAULT)
    for run, r in data["runs"].items():
        stages = sum(v["seconds"] or 0 for v in r["stages"].values()) + (r["integration"]["seconds"] or 0)
        ref[(run, "regeneração")] = stages
        if "reintegration" in r:
            ref[(run, "reintegração")] = r["reintegration"]["seconds"]
        if "gaps" in r:
            ref[(run, "lacunas")] = r["gaps"]["seconds"]
    return ref


def find_log(variant):
    for path in sorted(O.glob("execucao_*.log"), key=lambda p: p.stat().st_mtime, reverse=True):
        if f"== {variant} " in path.read_text("utf8", errors="replace"):
            return path
    return None


def parse(log, variant):
    """Started steps with their start time, progress lines and failure markers."""
    started, progress, failures, finished = {}, [], [], None
    today = datetime.now().date()
    for line in log.read_text("utf8", errors="replace").splitlines():
        m = re.match(rf"== {re.escape(variant)} (\w+) (regeneração|reintegração|lacunas) (\d\d:\d\d:\d\d)", line)
        if m:
            started[(m.group(1), m.group(2))] = datetime.combine(today, datetime.strptime(m.group(3), "%H:%M:%S").time())
            progress = []
            failures = []  # a retried step starts clean: only failures after the latest start count
            continue
        m = re.match(rf"== {re.escape(variant)} fim (\d\d:\d\d:\d\d)", line)
        if m:
            finished = datetime.combine(today, datetime.strptime(m.group(1), "%H:%M:%S").time())
            continue
        m = re.match(r"(\w+) (\d+) / (\d+)\b", line) or re.match(r"()(\d+)/(\d+) \S+\.parquet", line)
        if m:
            progress.append((m.group(1), int(m.group(2)), int(m.group(3))))
        if "Traceback" in line or "interrompendo" in line or re.search(r"\b\w*Error\b", line):
            failures.append(line.strip())
    # The log has only clock times: a start earlier than the previous one belongs to the next
    # day, and if the latest start is still in the future the run began on an earlier day.
    previous = None
    for key in STEPS:
        if key in started:
            if previous and started[key] < previous:
                started[key] += timedelta(days=1)
            previous = started[key]
    while started and max(started.values()) > datetime.now() + timedelta(minutes=1):
        started = {k: v - timedelta(days=1) for k, v in started.items()}
    return started, progress, failures, finished


def memory(variant, since):
    log = pasta(variant) / "memoria.log"
    now = lowest = None
    gaps = 0
    if not log.exists():
        return now, lowest, gaps
    day = None
    for line in log.read_text("utf8", errors="replace").splitlines():
        m = re.match(r"== (\d{4}-\d{2}-\d{2}) ", line)
        if m:
            day = m.group(1)
            continue
        if "suspensão detectada" in line:
            gaps += 1
        m = re.match(r"(\d\d:\d\d:\d\d) livre=([\d.]+)GB", line)
        if m and day:
            t = datetime.fromisoformat(f"{day} {m.group(1)}")
            value = float(m.group(2))
            now = value
            if since is None or t >= since:
                lowest = value if lowest is None else min(lowest, value)
    return now, lowest, gaps


def regeneration_detail(variant, run, progress):
    """Sub-stage inside the regeneration: engine stages, then the integration's partitions."""
    cfg_path = O / "configs" / f"run_{run}_{variant}.json"
    stages = [s["name"] for s in json.loads(cfg_path.read_text("utf8"))["stages"]] if cfg_path.exists() else []
    name, done, total = progress[-1] if progress else (stages[0] if stages else "?", 0, 0)
    if stages and name == stages[-1] and total and done >= total:
        reg = pasta(variant) / run / "regeneracao"
        cfg = json.loads(cfg_path.read_text("utf8"))
        if cfg.get("integration", {}).get("dependency_contract"):
            parts = len([p for p in (reg / "integration_partitions").glob("*.parquet")]) if (reg / "integration_partitions").exists() else 0
            if parts < total:
                return f"integração {bar(parts, total)}"
        return "integração: gravando o painel longo e o largo"
    position = f" (etapa {stages.index(name) + 1} de {len(stages)})" if name in stages else ""
    return f"{name}{position} {bar(done, total)}"


def status(variant, log, ref):
    started, progress, failures, finished = parse(log, variant)
    now = datetime.now()
    if not started:
        return dict(line=f"[{now:%H:%M:%S}] {variant}: ainda não começou", key="nao_iniciada", done=False)
    current = max(started, key=lambda k: STEPS.index(k))
    index = STEPS.index(current)
    elapsed = (now - started[current]).total_seconds()
    expected = ref.get(current)
    remaining_step = None if expected is None else max(expected - elapsed, 0)
    remaining = (remaining_step or 0) + sum(ref.get(k, 0) for k in STEPS[index + 1:])
    run, step = current
    if step == "regeneração":
        detail = regeneration_detail(variant, run, progress)
    elif step == "reintegração":
        _, done, total = progress[-1] if progress else ("", 0, 0)
        detail = "reintegração " + (bar(done, total) if total else "começando")
        if total and done >= total:
            detail = "reintegração: consolidando o painel longo"
    else:
        detail = "lacunas"
    free, lowest, gaps = memory(variant, started[current])
    total_elapsed = (now - started[min(started, key=lambda k: STEPS.index(k))]).total_seconds()
    over = expected is not None and elapsed > expected * 1.15
    if finished:
        first = started[min(started, key=lambda k: STEPS.index(k))]
        if finished < first:
            finished += timedelta(days=1)
        line = f"[{now:%H:%M:%S}] {variant}: concluída em {fmt((finished - first).total_seconds())}"
        key = "fim"
    elif failures:
        line = f"[{now:%H:%M:%S}] {variant}: FALHA em {run} {LABEL[step]} — {failures[-1][:160]}"
        key = "falha"
    else:
        line = (f"[{now:%H:%M:%S}] {variant} · {run} · {detail} · etapa {index + 1}/{len(STEPS)} há {fmt(elapsed)}"
                + (f" (acima da referência de {fmt(expected)})" if over else f", faltam ~{fmt(remaining_step)}")
                + f" · rodada ~{fmt(remaining)} restantes (decorrido {fmt(total_elapsed)})"
                + (f" · livre {free:.1f} GB" if free is not None else "")
                + (f", mín. {lowest:.1f}" if lowest is not None else "")
                + (f" · {gaps} suspensão(ões) detectada(s)" if gaps else ""))
        key = f"{run}|{step}|{detail.split(' [')[0]}"
    return dict(line=line, key=key, done=bool(finished) or bool(failures))


def write_file(args, log, ref):
    """Rewrite a small Markdown status file every --seguir seconds until the run ends."""
    target = O / args.arquivo
    history, last_key = [], None
    started_at = datetime.now()
    while True:
        s = status(args.variante, log, ref)
        if s["key"] != last_key:
            history.append(s["line"])
            last_key = s["key"]
        parts = s["line"].split(" · ")
        lines = [f"# Progresso: {args.variante}", "",
                 f"Atualizado às {datetime.now():%H:%M:%S} (a cada {int(args.seguir or 10)} s). Este arquivo é reescrito "
                 "sozinho; feche-o quando a rodada terminar.", "", "## Agora", ""]
        lines += [f"- {part}" for part in parts] if len(parts) > 1 else [f"- {s['line']}"]
        lines += ["", "## Etapas", ""] + [f"- {h}" for h in history]
        temporary = target.with_suffix(".tmp")
        temporary.write_text(NL.join(lines) + NL, "utf8")
        temporary.replace(target)
        if s["done"]:
            return 0
        if not alive(args.variante) and (datetime.now() - started_at).total_seconds() > 60:
            history.append(f"[{datetime.now():%H:%M:%S}] o processo da rodada não está mais em execução")
            time.sleep(30)
            if not alive(args.variante):
                s = status(args.variante, log, ref)
                if not s["done"]:
                    target.write_text(NL.join(lines + [f"- {history[-1]}"]) + NL, "utf8")
                    return 2
        time.sleep(args.seguir or 10)


def alive(variant):
    try:
        import psutil
    except ImportError:
        return True
    for p in psutil.process_iter(["cmdline"]):
        tokens = p.info["cmdline"] or []
        # The runner's first argument is the variant; the launcher's configs end in _<variant>.json.
        runner = [i for i, t in enumerate(tokens) if t.replace("\\", "/").endswith("executar_amostra.sh")]
        if runner and len(tokens) > runner[0] + 1 and tokens[runner[0] + 1] == variant:
            return True
        if any(t.replace("\\", "/").endswith(f"_{variant}.json") for t in tokens):
            return True
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("variante")
    parser.add_argument("--log")
    parser.add_argument("--referencia")
    parser.add_argument("--seguir", type=float)
    parser.add_argument("--eventos", type=float)
    parser.add_argument("--rodadas", nargs="+", choices=RUNS)
    parser.add_argument("--arquivo")
    args = parser.parse_args()
    if args.rodadas:
        STEPS[:] = [k for k in STEPS if k[0] in args.rodadas]
    ref = reference(args.referencia)
    log = Path(args.log) if args.log else find_log(args.variante)
    if log is None:
        print(f"nenhum execucao_*.log menciona a variante {args.variante}")
        return 1
    if args.arquivo:
        return write_file(args, log, ref)
    if args.seguir:
        try:
            while True:
                s = status(args.variante, log, ref)
                sys.stdout.write("\r" + s["line"].ljust(200)[:250]); sys.stdout.flush()
                if s["done"]:
                    print(); return 0
                time.sleep(args.seguir)
        except KeyboardInterrupt:
            print(); return 0
    if args.eventos:
        last_key, last_time, missing = None, 0.0, 0
        while True:
            s = status(args.variante, log, ref)
            if s["key"] != last_key or time.time() - last_time >= args.eventos or s["done"]:
                print(s["line"], flush=True)
                last_key, last_time = s["key"], time.time()
            if s["done"]:
                return 0
            missing = 0 if alive(args.variante) else missing + 1
            if missing >= 3:
                print(f"[{datetime.now():%H:%M:%S}] {args.variante}: o processo da rodada não está mais em execução e o log não marca o fim",
                      flush=True)
                return 2
            time.sleep(20)
    print(status(args.variante, log, ref)["line"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
