"""Travas de regressão em paralelo (16/10/2026): o mesmo conjunto das travas das melhorias, com cada formação e base num processo próprio.

Executar da raiz, fora de rodadas pesadas:
    python data/audits/desempenho_20261016/rodar_travas_paralelo.py [rótulo] [--processos N] [--manter-saidas]
Conjunto:
- formações v5 a v11.1, cada uma contra todas as tabelas Parquet da sua saída oficial;
- bases v4 a v11.4, cada uma contra todas as tabelas Parquet da sua exportação oficial.
Regras e checagens de chaves antigas: as de data/audits/revisao_v11_2_20261005/travas/rodar_travas_v11_2.py. As bases v11.2, v11.3,
v11.3.1 e v11.4 usam as chaves novas e entram sem essa checagem, como em rodar_travas_melhorias.py.
Diferenças em relação à execução serial:
- as configurações relocadas e as saídas ficam no staging (C:/motor_execucoes/travas_<rótulo>), fora do OneDrive, que trava a remoção
  das pastas;
- 3 processos por padrão; as formações, mais pesadas, saem primeiro.
Ficam nesta pasta, em travas_<rótulo>/: resultado.json (com o tempo de cada trava) e os manifestos. O staging é apagado ao fim, salvo
com --manter-saidas.
"""
import argparse
import importlib.util
import json
import shutil
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
STAGING = Path("C:/motor_execucoes")
NEW_KEY_BASES = [("v11_2", "examples/prepare_didactic_panel_v11_2.json", "data/exports/mestrado_didatico_v11_2_20261005"),
                 ("v11_3", "examples/prepare_didactic_panel_v11_3.json", "data/exports/mestrado_didatico_v11_3_20261006"),
                 ("v11_3_1", "examples/prepare_didactic_panel_v11_3_1.json", "data/exports/mestrado_didatico_v11_3_1_20261016"),
                 ("v11_4", "examples/prepare_didactic_panel_v11_4.json", "data/exports/mestrado_didatico_v11_4_20261016")]
# Exceção conhecida desde a v11.1 (data/audits/revisao_v11_2_20261005/LEIA_ME.md): a saída oficial é anterior à entrada da Atom/Fictor
# nos candidatos e nas séries B3; essas duas tabelas têm de continuar diferentes e todas as outras, idênticas.
KNOWN = {"formacao_v11a_sem_correcoes": {"candidatos_liquidez", "retornos_formacao"}}


def _rules():
    spec = importlib.util.spec_from_file_location("travas_v11_2", ROOT / "data/audits/revisao_v11_2_20261005/travas/rodar_travas_v11_2.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def relocate(cfg, base):
    """Input paths (relative to ``base``, single or in lists) made absolute, so the copy can live elsewhere."""
    rel = lambda v: [str((base / x).resolve()) for x in v] if isinstance(v, list) else str((base / v).resolve())
    return {**cfg, "inputs": {k: rel(v) for k, v in cfg["inputs"].items()}}


def jobs(work):
    """(tipo, rótulo, configuração relocada em ``work``, saída oficial, pasta da formação) de cada trava; as chaves antigas são conferidas aqui."""
    from marketdata.utils.config_files import load_config_file
    R = _rules()
    T, V11 = R.T, R.V11
    out = []
    for label, folder, name, official in R.FORMATIONS:
        cfg = R.old_keys(label, T.relocate(json.loads((folder / name).read_text("utf8")), folder))
        if not label.startswith(("v9", "v11")):
            T.without_new_keys(cfg)
        if not label.startswith("v11"):
            V11.no_v11_keys(cfg)
        path = work / f"formacao_{label}.json"
        path.write_text(json.dumps(cfg | {"output": f"saida_formacao_{label}"}, ensure_ascii=False, indent=2), encoding="utf8")
        out.append(("formacao", f"formacao_{label}", str(path), str(folder / official), str(folder)))
    for label, config, export in R.BASES + NEW_KEY_BASES:
        base = (ROOT / config).parent
        c = relocate(load_config_file(ROOT / config), base)
        if label not in {x[0] for x in NEW_KEY_BASES}:
            c = R.old_keys(label, c)
            if not label.startswith(("v9", "v11")):
                T.without_new_keys(c)
            if not label.startswith("v11"):
                V11.no_v11_keys(c)
        path = work / f"config_{label}.json"
        path.write_text(json.dumps(c | {"output": f"saida_{label}"}, ensure_ascii=False, indent=2), encoding="utf8")
        out.append(("base", label, str(path), str(ROOT / export), str(base)))
    return out


def same(label, comparison):
    """Todas as tabelas iguais, salvo exatamente as da exceção conhecida (que têm de diferir)."""
    expected = KNOWN.get(label, set())
    return all((x is False) if name in expected else (x is True or x == "identica_exceto_caminho_relocado") for name, x in comparison.items())


def run(kind, label, config, official, folder, keep, records):
    """Executa uma trava e compara; devolve (rótulo, comparação por tabela, segundos)."""
    import polars as pl
    started = time.perf_counter()
    config, official, folder = Path(config), Path(official), Path(folder)
    if kind == "formacao":
        from marketdata.services import formation_panel
        formation_panel.execute(config)
        T = _rules().T
        produced = config.parent / ("saida_" + label)
        result = {p.stem: T.same_formation_table(p, produced / p.name, folder) for p in sorted(official.glob("*.parquet"))}
    else:
        from marketdata.services import estimation_preparation
        estimation_preparation.execute(config)
        produced = config.parent / ("saida_" + label)
        result = {p.stem: pl.read_parquet(p).equals(pl.read_parquet(produced / p.name)) for p in sorted(official.glob("*.parquet"))}
    target = Path(records) / "manifestos" / produced.name
    target.mkdir(parents=True, exist_ok=True)
    for m in ["manifest.json", "summary.json"]:
        if (produced / m).exists():
            shutil.copy2(produced / m, target / m)
    if not keep:
        shutil.rmtree(produced)
    return label, result, round(time.perf_counter() - started, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("rotulo", nargs="?", default="atual")
    parser.add_argument("--processos", type=int, default=3)
    parser.add_argument("--manter-saidas", action="store_true")
    parser.add_argument("--so", nargs="*", help="rótulos a rodar (padrão: todos)")
    args = parser.parse_args()
    work = STAGING / f"travas_{args.rotulo}"
    records = HERE / f"travas_{args.rotulo}"
    if work.exists():
        raise SystemExit(f"{work} já existe: apague-o ou escolha outro rótulo")
    work.mkdir(parents=True)
    records.mkdir(exist_ok=True)
    started = time.perf_counter()
    todo = [j for j in jobs(work) if not args.so or j[1] in args.so]
    result, seconds = {}, {}
    with ProcessPoolExecutor(max_workers=args.processos) as pool:
        futures = [pool.submit(run, *job, args.manter_saidas, str(records)) for job in todo]
        for future in as_completed(futures):
            label, comparison, took = future.result()
            result[label], seconds[label] = comparison, took
            print(label, took, "s", "ok" if same(label, comparison) else comparison, flush=True)
    ordered = {j[1]: result[j[1]] for j in todo}
    ordered["todas_identicas_salvo_excecao_conhecida"] = all(same(label, v) for label, v in result.items())
    ordered["excecao_conhecida"] = {k: sorted(v) for k, v in KNOWN.items()}
    ordered["segundos_por_trava"] = {j[1]: seconds[j[1]] for j in todo}
    ordered["segundos_total"] = round(time.perf_counter() - started, 1)
    ordered["processos"] = args.processos
    (records / "resultado.json").write_text(json.dumps(ordered, ensure_ascii=False, indent=2), encoding="utf8")
    if not args.manter_saidas:
        shutil.rmtree(work)
    print(json.dumps({"todas_identicas_salvo_excecao_conhecida": ordered["todas_identicas_salvo_excecao_conhecida"], "segundos_total": ordered["segundos_total"]}, ensure_ascii=False))
    if not ordered["todas_identicas_salvo_excecao_conhecida"]:
        raise SystemExit("travas: há tabela diferente da saída oficial")


if __name__ == "__main__":
    main()
