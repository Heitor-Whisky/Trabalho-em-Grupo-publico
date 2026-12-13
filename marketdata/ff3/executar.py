"""``python -m marketdata ff3 <configuração> <etapa|cadeia|plano|conferir>``: a cadeia da capitalização da FF3 pelo pacote.

A cadeia é a parte da FF3 que a base consome (decisão do pesquisador de 13/12/2026, "Só a cadeia da capitalização"): a camada de quantidades
(``camada/``: universo, pregões, fontes da CVM, eventos, ações por dia e montagem) e as etapas que levam aos documentos de ações e à capitalização
documental (``etapas/``: COTAHIST bruta, inventário, base mestre, curadorias, eventos, documentos de ações, instrumentos, sucessões e capitalização).
Ficam fora o que só diagnostica (eB1, eB3, eB4) e o que vem depois da capitalização (retornos, carteiras, fatores, regressões, relatórios).

Os scripts são os do FF3 2.24, sem mudança de cálculo: só ``comum.py`` (os dois) e ``versao.py`` mudaram, para ler os caminhos da configuração e gravar
fora da pasta da versão. Cada etapa roda num processo próprio (como o ``run_all.py`` do FF3), pelo ``lancar.py``, com a vigia dos insumos declarados.
``conferir`` compara cada tabela gravada com a da rodada de referência pelo sha256 de conteúdo exato do FF3 (independente da ordem das linhas).
"""
import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from marketdata.ff3.config import PASTA, load

CAMADA = ["v2_01_universo", "v2_03_pregoes", "v2_04_fontes_cvm", "v2_05_eventos", "v2_06_acoes", "v2_07_montar"]
ETAPAS = ["eB2_cotahist_todos_mercados", "eA2_inventario_b3", "eA4_base_mestre", "eA5_recuperacoes", "e01_eventos", "e02_documentos_acoes",
          "e03_instrumentos", "e05_sucessoes", "e04_capitalizacao"]
ORDEM = [("camada", e) for e in CAMADA] + [("etapas", e) for e in ETAPAS]
NOMES = [e for _p, e in ORDEM]


def script(pasta: str, etapa: str) -> Path:
    return PASTA / pasta / f"{etapa}.py"


def ambiente(c, etapa: str, exigir: bool) -> dict:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.pop("FF3_CRITERIO", None)  # o critério vem da configuração
    env["MARKETDATA_FF3_CAMINHOS"] = json.dumps(c.caminhos(), ensure_ascii=False)
    vigia = {"declarados": c.declarados() + [str(c.arquivo), str(c.saida)], "codigo": [str(PASTA)],
             "registro": str(c.saida / "aberturas" / f"{etapa}.csv"), "exigir": exigir}
    env["MARKETDATA_FF3_VIGIA"] = json.dumps(vigia, ensure_ascii=False)
    return env


def rodar(c, etapas: list, exigir: bool = True) -> int:
    """Roda as etapas na ordem da cadeia; para na primeira que falhar. O log de cada uma fica em <saída>/logs/pacote/<etapa>.log."""
    py = c.python or sys.executable
    logs = c.saida / "logs" / "pacote"
    logs.mkdir(parents=True, exist_ok=True)
    for pasta, etapa in [(p, e) for p, e in ORDEM if e in etapas]:
        t = time.time()
        r = subprocess.run([py, str(PASTA / "lancar.py"), str(script(pasta, etapa))], cwd=PASTA / pasta, env=ambiente(c, etapa, exigir),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        (logs / f"{etapa}.log").write_text(r.stdout + "\n--- stderr ---\n" + r.stderr, "utf8")
        print(f"{etapa}: saída {r.returncode} ({time.time() - t:.0f}s)", flush=True)
        if r.returncode != 0:
            print(r.stderr[-3000:])
            return r.returncode
    return 0


def plano(c, config: Path) -> list:
    return [f"python -m marketdata ff3 {config.as_posix()} {e}" for e in NOMES] + [f"python -m marketdata ff3 {config.as_posix()} conferir"]


def hash_conteudo(df, exato: bool = True) -> str:
    """O sha256 de conteúdo do FF3 (``comum.hash_conteudo``): colunas em ordem alfabética, valores como texto, linhas ordenadas; exato = floats bit a bit."""
    import polars as pl

    cols = sorted(df.columns)
    t = df.select([(pl.col(c).list.eval(pl.element().cast(pl.String)).list.join("|") if isinstance(df.schema[c], pl.List)
                    else pl.col(c).map_batches(lambda s: s.round_sig_figs(12), return_dtype=pl.Float64) if (df.schema[c] in (pl.Float64, pl.Float32) and not exato)
                    else pl.col(c)).cast(pl.String).fill_null("<nulo>").alias(c) for c in cols])
    linhas = t.select(pl.concat_str(cols, separator="\x1f").alias("_l"))["_l"].sort().to_list() if cols else []
    return hashlib.sha256(("\x1e".join(cols) + "\n" + "\n".join(linhas)).encode("utf-8")).hexdigest()


def _hash_arquivo(p: Path):
    import polars as pl

    if p.suffix == ".parquet":
        return hash_conteudo(pl.read_parquet(p))
    if p.suffix == ".csv":
        return hash_conteudo(pl.read_csv(p, infer_schema_length=0))
    return hashlib.sha256(p.read_bytes()).hexdigest()


def conferir(c) -> dict:
    """Cada tabela que a cadeia do pacote gravou contra a mesma tabela da rodada de referência (``referencia``: ``camada`` e ``dados``)."""
    ref = c.dados.get("referencia") or {}
    linhas = []
    for lado, nossa in (("camada", c.saida / "camada_dados" / "dados"), ("dados", c.saida / "dados")):
        if lado not in ref:
            continue
        deles = c.caminho(ref[lado])
        for p in sorted(nossa.glob("*")):
            if p.suffix not in (".parquet", ".csv"):
                continue
            q = deles / p.name
            a = _hash_arquivo(p)
            b = _hash_arquivo(q) if q.exists() else None
            linhas.append({"lado": lado, "tabela": p.name, "pacote": a, "referencia": b,
                           "situacao": "igual" if a == b else ("so_no_pacote" if b is None else "diferente")})
    out = c.saida / "conferencia"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "tabelas.csv", "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=["lado", "tabela", "pacote", "referencia", "situacao"])
        w.writeheader()
        w.writerows(linhas)
    vigia = {}
    for e in NOMES:
        j = c.saida / "aberturas" / f"{e}.json"
        vigia[e] = json.loads(j.read_text("utf8")) if j.exists() else None
    contagem = {s: sum(1 for x in linhas if x["situacao"] == s) for s in ("igual", "diferente", "so_no_pacote")}
    resumo = {"config": str(c.arquivo), "tabelas": contagem, "vigia_limpa": all(v and v.get("limpa") for v in vigia.values()), "vigia": vigia,
              "tudo_ok": bool(linhas) and contagem["diferente"] == 0 and contagem["so_no_pacote"] == 0 and all(v and v.get("limpa") for v in vigia.values())}
    (out / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    return resumo


def adicionar_argumentos(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("config", type=Path, help="a configuração da rodada (config/ff3/<rótulo>.json)")
    parser.add_argument("etapa", choices=[*NOMES, "cadeia", "plano", "conferir"],
                        help="uma etapa; 'cadeia' roda todas na ordem; 'plano' imprime os comandos; 'conferir' compara com a referência")
    parser.add_argument("--desde", choices=NOMES, help="cadeia: começa nesta etapa (retomada)")
    parser.add_argument("--so-registrar", action="store_true", help="a vigia registra as aberturas fora da declaração sem parar a etapa")


def executar(args) -> int:
    c = load(args.config)
    if args.etapa == "plano":
        print("\n".join(plano(c, args.config)))
        return 0
    if args.etapa == "conferir":
        r = conferir(c)
        print(json.dumps({k: r[k] for k in ("tabelas", "vigia_limpa", "tudo_ok")}, ensure_ascii=False))
        return 0 if r["tudo_ok"] else 1
    if args.etapa == "cadeia":
        etapas = NOMES[NOMES.index(args.desde):] if args.desde else NOMES
    else:
        etapas = [args.etapa]
    return rodar(c, etapas, exigir=not args.so_registrar)
