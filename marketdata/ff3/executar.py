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
REFERENCIA = "v2_08_serie_referencia"      # do pacote (não vem do FF3): usa os eventos que o e02 grava e alimenta só o mktcap_serie_v2 do e04
ORDEM = [("camada", e) for e in CAMADA] + [("etapas", e) for e in ETAPAS]
ORDEM.insert(ORDEM.index(("etapas", "e02_documentos_acoes")) + 1, ("camada", REFERENCIA))
NOMES = [e for _p, e in ORDEM]


def script(pasta: str, etapa: str) -> Path:
    return PASTA / pasta / f"{etapa}.py"


def ambiente(c, etapa: str, exigir: bool) -> dict:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.pop("FF3_CRITERIO", None)  # o critério vem da configuração
    env["MARKETDATA_FF3_CAMINHOS"] = json.dumps(c.caminhos(), ensure_ascii=False)
    conf_rad = [c.caminhos()["rad_conferencia"] + "/"] if c.dados.get("rad_conferencia") else []     # curada no checkout
    vigia = {"declarados": c.declarados() + [str(c.arquivo), str(c.saida) + "/"] + conf_rad + [str(p) for p in c.curados()], "codigo": [str(PASTA.parent)],
             "registro": str(c.saida / "aberturas" / f"{etapa}.csv"), "exigir": exigir}
    arquivo = c.saida / "aberturas" / f"{etapa}.vigia.json"
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(vigia, ensure_ascii=False), encoding="utf8")
    env["MARKETDATA_FF3_VIGIA"] = str(arquivo)
    return env


def conferir_insumos(c) -> dict:
    """Etapa ``insumos``: cada arquivo declarado existe, com os bytes e o sha256 do CSV. A cadeia não anda sem ela aprovada (``cadeia`` a roda antes)."""
    linhas = []
    for r in c.declarados_csv():
        p = c.caminho(r["caminho"])
        if r["caminho"].endswith("/"):
            situacao, sha = ("ok" if p.is_dir() else "falta"), ""
        elif not p.is_file():
            situacao, sha = "falta", ""
        else:
            sha = _sha256(p)
            situacao = "ok" if not r.get("sha256") or sha == r["sha256"] else "sha256_diferente"
        linhas.append({"caminho": r["caminho"], "resolvido": str(p), "sha256_esperado": r.get("sha256", ""), "sha256": sha, "situacao": situacao})
    out = c.saida / "insumos"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "conferencia.csv", "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=["caminho", "resolvido", "sha256_esperado", "sha256", "situacao"])
        w.writeheader()
        w.writerows(linhas)
    contagem = {s: sum(1 for x in linhas if x["situacao"] == s) for s in ("ok", "falta", "sha256_diferente")}
    resumo = {"config": str(c.arquivo), "declarados": len(linhas), **contagem, "aprovado": contagem["ok"] == len(linhas),
              "sem_sha256_esperado": sum(1 for x in linhas if not x["sha256_esperado"])}
    (out / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    return resumo


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def declarar(c) -> dict:
    """Etapa ``declarar``: a lista de insumos que a rodada de fato leu (``<saída>/aberturas/*.csv``), com sha256 e bytes, no formato de ``insumos_declarados``
    (``<saída>/insumos/declarados_da_rodada.csv``). Serve para declarar uma versão que ainda não tem a lista (a 2.25 nunca rodou inteira): roda-se a cadeia
    com uma declaração larga (pastas) e ``--so-registrar``, e a lista lida vira a declaração da rodada seguinte. Fora: a saída, a configuração, os curados do checkout e pastas."""
    raiz = Path(c.dados["raiz"]).resolve()
    espelhos = sorted(((Path(d).resolve(), pre) for pre, d in c.dados.get("espelhos", {}).items()), key=lambda x: -len(str(x[0])))
    saida, curados = c.saida.resolve(), {p.resolve() for p in c.curados()}
    lidos = set()
    for arq in sorted((c.saida / "aberturas").glob("*.csv")):
        with open(arq, encoding="utf8", newline="") as f:
            lidos |= {r["caminho"] for r in csv.DictReader(f)}
    linhas = []
    for texto in sorted(lidos):
        p = Path(texto).resolve()
        if not p.is_file() or p == c.arquivo or p in curados or saida in p.parents:
            continue
        rel = None
        for destino, pre in espelhos:
            if destino == p or destino in p.parents:
                rel = (Path(pre) / p.relative_to(destino)).as_posix()
                break
        if rel is None:
            rel = p.relative_to(raiz).as_posix() if raiz in p.parents else p.as_posix()
        linhas.append({"caminho": rel, "sha256": _sha256(p), "bytes": p.stat().st_size})
    linhas.sort(key=lambda r: r["caminho"])
    out = c.saida / "insumos" / "declarados_da_rodada.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=["caminho", "sha256", "bytes"], lineterminator="\n")
        w.writeheader()
        w.writerows(linhas)
    return {"arquivo": str(out), "insumos": len(linhas)}


def registrar_codigo(c, etapa: str, feita: bool = True) -> None:
    """``<saída>/codigo_da_rodada.json``: o código do pacote e as regras com que cada etapa rodou, lidos por ``live/capitalizacao``. ``completa`` diz que toda etapa
    da cadeia tem registro. ``feita`` falso retira o registro: antes de a etapa rodar, para a que falha não ficar com o da vez anterior.
    ``curados``, à parte porque é dado e não método, traz por etapa o sha256 (com fim de linha LF) dos curados do checkout que ela podia ler."""
    arquivo = c.saida / "codigo_da_rodada.json"
    antes = json.loads(arquivo.read_text("utf8")) if arquivo.is_file() else {}
    etapas, curados = antes.get("etapas", {}), antes.get("curados", {})
    etapas.pop(etapa, None)
    curados.pop(etapa, None)
    h = hashlib.sha256()
    for p in sorted(PASTA.rglob("*.py"), key=lambda p: p.relative_to(PASTA).as_posix()):
        h.update(p.relative_to(PASTA).as_posix().encode() + b"\0" + p.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    if feita:
        etapas[etapa] = {"codigo": h.hexdigest(), "regras": c.dados["regras"], "criterio": c.dados["criterio"]}
        curados[etapa] = {p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in c.curados()}
    arquivo.write_text(json.dumps({"completa": set(etapas) >= set(NOMES), "etapas": etapas, "curados": curados}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")


def rodar(c, etapas: list, exigir: bool = True) -> int:
    """Roda as etapas na ordem da cadeia; para na primeira que falhar. O log de cada uma fica em <saída>/logs/pacote/<etapa>.log."""
    py = c.python or sys.executable
    logs = c.saida / "logs" / "pacote"
    logs.mkdir(parents=True, exist_ok=True)
    for pasta, etapa in [(p, e) for p, e in ORDEM if e in etapas]:
        t = time.time()
        registrar_codigo(c, etapa, feita=False)
        r = subprocess.run([py, str(PASTA / "lancar.py"), str(script(pasta, etapa))], cwd=PASTA / pasta, env=ambiente(c, etapa, exigir),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        (logs / f"{etapa}.log").write_text(r.stdout + "\n--- stderr ---\n" + r.stderr, "utf8")
        print(f"{etapa}: saída {r.returncode} ({time.time() - t:.0f}s)", flush=True)
        if r.returncode != 0:
            print(r.stderr[-3000:])
            return r.returncode
        registrar_codigo(c, etapa)
    return 0


def plano(c, config: Path) -> list:
    return [f"python -m marketdata ff3 {config.as_posix()} {e}" for e in ["insumos", *NOMES]] + [f"python -m marketdata ff3 {config.as_posix()} conferir"]


def hash_conteudo(df, exato: bool = True) -> str:
    """O sha256 de conteúdo do FF3 (``comum.hash_conteudo``): colunas em ordem alfabética, valores como texto, linhas ordenadas; exato = floats bit a bit."""
    import polars as pl

    cols = sorted(df.columns)
    t = df.select([(pl.col(c).list.eval(pl.element().cast(pl.String)).list.join("|") if isinstance(df.schema[c], pl.List)
                    else pl.col(c).map_batches(lambda s: s.round_sig_figs(12), return_dtype=pl.Float64) if (df.schema[c] in (pl.Float64, pl.Float32) and not exato)
                    else pl.col(c)).cast(pl.String).fill_null("<nulo>").alias(c) for c in cols])
    linhas = t.select(pl.concat_str(cols, separator="\x1f").alias("_l"))["_l"].sort().to_list() if cols else []
    return hashlib.sha256(("\x1e".join(cols) + "\n" + "\n".join(linhas)).encode("utf-8")).hexdigest()


def _hash_arquivo(p: Path, exato: bool = True):
    import polars as pl

    if p.suffix == ".parquet":
        return hash_conteudo(pl.read_parquet(p), exato=exato)
    if p.suffix == ".csv":
        return hash_conteudo(pl.read_csv(p, infer_schema_length=0), exato=exato)
    return hashlib.sha256(p.read_bytes()).hexdigest()


def declarados_nao_lidos(c) -> list:
    """Os arquivos declarados que nenhuma etapa abriu (pelas aberturas da vigia). A declaração vem do que a rodada de referência leu, então um declarado
    não lido quer dizer que a cadeia do pacote procurou o insumo em outro lugar (foi assim que um espelho fora do alcance do comum apareceu, 13/12/2026)."""
    from marketdata.ff3.lancar import _norm
    lidos = set()
    for arq in (c.saida / "aberturas").glob("*.csv"):
        with open(arq, encoding="utf8", newline="") as f:
            lidos |= {_norm(r["caminho"]) for r in csv.DictReader(f)}
    return sorted(r["caminho"] for r in c.declarados_csv() if not r["caminho"].endswith("/") and _norm(c.caminho(r["caminho"])) not in lidos)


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
            situacao = "igual" if a == b else ("so_no_pacote" if b is None else "diferente")
            if situacao == "diferente" and _hash_arquivo(p, exato=False) == _hash_arquivo(q, exato=False):
                # os floats só diferem depois do 12º algarismo significativo (o hash_conteudo do FF3 com exato=False). Na prova de 13/12/2026, o fator de
                # ajuste da base_diaria saiu diferente da 2.24 no último bit (1e-15) em 8 papéis, com o mesmo script, os mesmos insumos na mesma ordem e
                # o pacote determinístico entre execuções: o ambiente da camada da 2.24 não foi registrado. Conta como igual, listada à parte.
                situacao = "igual_12_algarismos"
            linhas.append({"lado": lado, "tabela": p.name, "pacote": a, "referencia": b, "situacao": situacao})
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
    contagem = {s: sum(1 for x in linhas if x["situacao"] == s) for s in ("igual", "igual_12_algarismos", "diferente", "so_no_pacote")}
    nao_lidos = declarados_nao_lidos(c)
    with open(out / "declarados_nao_lidos.csv", "w", newline="", encoding="utf8") as f:
        f.write("caminho\n" + "".join(f"{x}\n" for x in nao_lidos))
    resumo = {"config": str(c.arquivo), "tabelas": contagem, "vigia_limpa": all(v and v.get("limpa") for v in vigia.values()), "vigia": vigia,
              "declarados_nao_lidos": len(nao_lidos), "iguais_so_ate_12_algarismos": [x["tabela"] for x in linhas if x["situacao"] == "igual_12_algarismos"],
              "tudo_ok": bool(linhas) and contagem["diferente"] == 0 and contagem["so_no_pacote"] == 0 and all(v and v.get("limpa") for v in vigia.values())
              and not nao_lidos}
    (out / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    return resumo


def _ler_tabela(p: Path):
    import polars as pl
    return pl.read_parquet(p) if p.suffix == ".parquet" else pl.read_csv(p, infer_schema_length=0)


def conferir_linhas(c) -> dict:
    """Etapa ``linhas``: para cada tabela que ``conferir`` achou diferente, as linhas que só estão no pacote e as que só estão na referência (comparação de
    todas as colunas comuns, sem depender da ordem; linhas repetidas contam pelo número de vezes). Grava ``<saída>/conferencia/linhas/<tabela>.parquet``
    (coluna ``lado``) e ``linhas.csv`` (contagem por tabela e as colunas que só um lado tem). É a base da prova linha a linha das regras da 2.25: cada linha
    diferente precisa de uma causa (a regra que a mudou)."""
    import polars as pl
    tab = c.saida / "conferencia" / "tabelas.csv"
    if not tab.exists():
        raise SystemExit(f"rode 'conferir' antes: {tab} não existe")
    with open(tab, encoding="utf8", newline="") as f:
        dif = [r for r in csv.DictReader(f) if r["situacao"] == "diferente"]
    ref = c.dados["referencia"]
    out = c.saida / "conferencia" / "linhas"
    out.mkdir(parents=True, exist_ok=True)
    resumo = []
    for r in dif:
        nossa = (c.saida / "camada_dados" / "dados" if r["lado"] == "camada" else c.saida / "dados") / r["tabela"]
        a, b = _ler_tabela(nossa), _ler_tabela(c.caminho(ref[r["lado"]]) / r["tabela"])
        comuns = [x for x in a.columns if x in b.columns]
        b = b.select(comuns).cast(a.select(comuns).schema, strict=False) if a.height else b.select(comuns)
        a = a.select(comuns)
        if not comuns:
            raise SystemExit(f"{r['tabela']}: nenhuma coluna em comum com a referência")
        k = "__ocorrencia"
        a_, b_ = (x.with_columns(pl.int_range(pl.len()).over(comuns).alias(k)) for x in (a, b))
        so_a = a_.join(b_, on=comuns + [k], how="anti", nulls_equal=True).drop(k)
        so_b = b_.join(a_, on=comuns + [k], how="anti", nulls_equal=True).drop(k)
        pl.concat([so_a.with_columns(pl.lit("so_no_pacote").alias("lado")), so_b.with_columns(pl.lit("so_na_referencia").alias("lado"))],
                  how="vertical_relaxed").write_parquet(out / f"{r['lado']}__{Path(r['tabela']).stem}.parquet")
        resumo.append({"lado": r["lado"], "tabela": r["tabela"], "linhas_pacote": a.height, "linhas_referencia": b.height, "so_no_pacote": so_a.height,
                       "so_na_referencia": so_b.height, "colunas_so_no_pacote": " ".join(x for x in _ler_tabela(nossa).columns if x not in comuns),
                       "colunas_so_na_referencia": " ".join(x for x in _ler_tabela(c.caminho(ref[r["lado"]]) / r["tabela"]).columns if x not in comuns)})
    with open(c.saida / "conferencia" / "linhas.csv", "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=["lado", "tabela", "linhas_pacote", "linhas_referencia", "so_no_pacote", "so_na_referencia", "colunas_so_no_pacote",
                                          "colunas_so_na_referencia"], lineterminator="\n")
        w.writeheader()
        w.writerows(resumo)
    return {"tabelas_diferentes": len(dif), "linhas_diferentes": sum(x["so_no_pacote"] + x["so_na_referencia"] for x in resumo)}


def adicionar_argumentos(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("config", type=Path, help="a configuração da rodada (config/ff3/<rótulo>.json)")
    parser.add_argument("etapa", choices=["insumos", *NOMES, "cadeia", "plano", "conferir", "linhas", "declarar"],
                        help="uma etapa; 'insumos' confere o sha256 de cada insumo declarado; 'cadeia' roda insumos e todas as etapas na ordem; "
                             "'plano' imprime os comandos; 'conferir' compara com a referência; 'linhas' lista as linhas que diferem; 'declarar' lista com sha256 o que a rodada leu")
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
    if args.etapa == "linhas":
        print(json.dumps(conferir_linhas(c), ensure_ascii=False))
        return 0
    if args.etapa == "declarar":
        print(json.dumps(declarar(c), ensure_ascii=False))
        return 0
    if args.etapa == "insumos":
        r = conferir_insumos(c)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["aprovado"] else 1
    if args.etapa == "cadeia":
        r = conferir_insumos(c)
        print(json.dumps(r, ensure_ascii=False), flush=True)
        if not r["aprovado"]:
            print(f"insumos reprovados: ver {c.saida / 'insumos' / 'conferencia.csv'}")
            return 1
        etapas = NOMES[NOMES.index(args.desde):] if args.desde else NOMES
    else:
        etapas = [args.etapa]
    return rodar(c, etapas, exigir=not args.so_registrar)
