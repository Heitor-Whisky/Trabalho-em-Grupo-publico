"""Passo 4a: o painel da rodada4 contra o do latest (capunica_base, que é o painel da rodada3), célula a célula, com o recibo, o manifest, a fila de curadoria e a convenção do TTM.
Grava conferencia_painel.json (tudo_ok e os sha256 dos arquivos conferidos) e painel/celulas_painel.csv (as células que mudaram, com a classe). O nome do CSV vem de --saida
(comum.cells_name): a conferência do registrado grava painel/celulas_painel_registrado.csv e não toca a evidência da do staging.

Executar da raiz, depois de publicar --so-montar: python data/audits/rodada4_20261205/conferir_painel.py
Depois do registro (só com a confirmação do pesquisador), de novo sobre o release registrado: ... conferir_painel.py --release data/live/rodada4 --saida conferencia_painel_registrado.json

O que tem de dar (qualquer outra coisa para a cadeia):
- preparo.json da rodada4: a mesma safra e o mesmo ponto de partida da rodada3, os mesmos documentos novos, as mesmas versões retiradas, as mesmas quebras, e 5 exceções a mais;
- recibo (release.json): anterior capunica_base, nenhuma companhia com entrada nova nem com leitura mudada, nenhuma chave nova, o mesmo número de linhas e de companhias,
  só a regra quebras_excecoes_20261205 (com o sha256 do arquivo), 0 reescritas do PIT fora dela, o corte do reapresentado igual, o registro de curadoria com o sha256 de agora;
- manifest: dropped_columns com ticker retirada do painel anterior e do dicionário;
- esquema: as colunas do anterior menos ticker, na mesma ordem; o dicionário igual menos a linha de ticker; documentos e assinaturas iguais (fora a ordem das linhas);
- células (comum.panel_cells): só excecao (as células de EXPECTED, com o valor provado na unidade do painel), acompanha, derivada, companheira e resumo; ruído abaixo de 1e-9
  é contado e não para; nenhuma inesperada; e cada célula de EXPECTED com o valor provado;
- um único ttm_policy_sha256 em cada visão da trilha da rodada4 (e diferente do da rodada3, porque a versão da trava mudou: só informativo);
- fila (comum.queue_check): as 4 escala_suspeita da Revee fora por decisão, decisoes_sem_achado vazio, as outras escala_suspeita iguais e nenhum achado novo de documento.
"""
import argparse
import json
import sys
from pathlib import Path

import polars as pl

from comum import (DECISIONS, DROPPED, EXCEPTIONS, LIVE, NEW_EXCEPTIONS, O, OLD_RUN, PREVIOUS, ROOT, RULE_FILE, RULE_ID, RUN, STAGED, UNIT_ANCHOR,
                   approved, approved_preflight, cells_name, expected_check, panel_cells, queue_check, read_json, rel, require_snapshot, schema_check, sha, single_ttm, unit_factor, write_json)

KEYS = pl.DataFrame([{"company_id": e["company_id"], "reference_date": e["reference_date"]} for e in NEW_EXCEPTIONS]).unique()
CHECKED_FILES = ("painel_fundamentos.parquet", "dicionario.parquet", "documentos.parquet", "linhagem_pit.parquet", "linhagem_reapresentado.parquet",
                 "curadoria_pendente.parquet", "assinaturas_companhias.parquet", "manifest.json")


def panel(path: Path) -> pl.DataFrame:
    return pl.read_parquet(path).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))


def check_preparo() -> dict:
    new, old = read_json(RUN / "preparo.json"), read_json(OLD_RUN / "preparo.json")
    name = lambda x: str(x or "").replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    q_new, q_old = new.get("quebras_receita") or {}, old.get("quebras_receita") or {}
    added = len([e for e in read_json(EXCEPTIONS)["excecoes"]]) - (q_old.get("excecoes") or 0)
    out = {"safra": [name(old.get("safra")), name(new.get("safra"))], "a_partir": [old.get("a_partir"), new.get("a_partir")],
           "novos": [old.get("novos"), new.get("novos")], "reversionados": [old.get("reversionados"), new.get("reversionados")],
           "sumidos": [len(old.get("sumidos") or []), len(new.get("sumidos") or [])], "corte_reapresentado": [old.get("corte_reapresentado"), new.get("corte_reapresentado")],
           "versoes_fora": [(old.get("versoes_fora") or {}).get("versoes"), (new.get("versoes_fora") or {}).get("versoes")],
           "quebras": [q_old.get("quebras"), q_new.get("quebras")], "excecoes": [q_old.get("excecoes"), q_new.get("excecoes")], "excecoes_a_mais_no_arquivo": added}
    same = ("safra", "a_partir", "novos", "reversionados", "sumidos", "corte_reapresentado", "versoes_fora", "quebras")
    out["ok"] = all(out[k][0] == out[k][1] for k in same) and q_new.get("excecoes") == (q_old.get("excecoes") or 0) + len(NEW_EXCEPTIONS) and added == len(NEW_EXCEPTIONS)
    return out


def check_receipt(receipt: dict, old_rows: int, old_companies: int) -> dict:
    rules = receipt.get("regras") or []
    out = {"anterior": receipt.get("anterior"), "companhias_com_entrada_nova": receipt.get("companhias_com_entrada_nova"),
           "companhias_com_leitura_mudada": receipt.get("companhias_com_leitura_mudada"), "chaves_novas": receipt.get("chaves_novas"),
           "linhas": [old_rows, receipt.get("linhas")], "companhias": [old_companies, receipt.get("companhias")],
           "regras": [{k: r.get(k) for k in ("id", "sha256", "reescritas_pit", "linhas_de_colunas_mudadas", "colunas_mudadas")} for r in rules],
           "pit_no_rewrite": receipt.get("pit_no_rewrite"), "versoes_fora": receipt.get("versoes_fora"), "companhias_pelo_corte": receipt.get("companhias_pelo_corte"),
           "curadoria_decisoes": receipt.get("curadoria_decisoes")}
    gate = receipt.get("pit_no_rewrite") or {}
    decisions = receipt.get("curadoria_decisoes") or {}
    out["ok"] = (receipt.get("anterior") == PREVIOUS and not receipt.get("companhias_com_entrada_nova") and not receipt.get("companhias_com_leitura_mudada")
                 and receipt.get("chaves_novas") == 0 and receipt.get("linhas") == old_rows and receipt.get("companhias") == old_companies
                 and [r.get("id") for r in rules] == [RULE_ID] and rules[0].get("sha256") == sha(RULE_FILE) and gate.get("reescritas") == 0
                 and not receipt.get("companhias_pelo_corte") and decisions.get("sha256") == sha(DECISIONS)
                 and (receipt.get("versoes_fora") or {}).get("reescritas_pit", 0) == 0)
    return out


def check_manifest(folder: Path) -> dict:
    dropped = read_json(folder / "manifest.json").get("dropped_columns") or {}
    out = {"dropped_columns": dropped}
    out["ok"] = (dropped.get("colunas") == DROPPED and dropped.get("retiradas_do_anterior") == DROPPED and dropped.get("retiradas_do_dicionario") == DROPPED
                 and not dropped.get("ausentes_do_anterior"))
    return out


def same_rows(a: pl.DataFrame, b: pl.DataFrame) -> bool:
    """As mesmas linhas, fora a ordem (listas comparadas como texto, na ordem em que estão)."""
    if a.columns != b.columns or a.schema != b.schema:
        return False
    flat = lambda f: f.with_columns(pl.col(c).list.eval(pl.element().cast(pl.String)).list.join("|") if isinstance(t, pl.List) else pl.col(c).cast(pl.String)
                                    for c, t in f.schema.items())
    x, y = flat(a), flat(b)
    return x.sort(x.columns, nulls_last=True).equals(y.sort(y.columns, nulls_last=True))


def check_tables(old: Path, new: Path) -> dict:
    da, db = pl.read_parquet(old / "dicionario.parquet"), pl.read_parquet(new / "dicionario.parquet")
    gone = sorted(set(da["variable"].to_list()) - set(db["variable"].to_list()))
    extra = sorted(set(db["variable"].to_list()) - set(da["variable"].to_list()))
    dictionary_same = same_rows(da.filter(~pl.col("variable").is_in(DROPPED)), db)
    out = {"dicionario": {"retiradas": gone, "novas": extra, "resto_igual": dictionary_same}}
    for name in ("documentos.parquet", "assinaturas_companhias.parquet"):
        out[name] = same_rows(pl.read_parquet(old / name), pl.read_parquet(new / name))
    ca, cb = (pl.read_csv(p / "colunas.csv", infer_schema_length=0) for p in (old, new))
    first = ca.columns[0]
    out["colunas.csv"] = same_rows(ca.filter(~pl.col(first).is_in(DROPPED)), cb)
    out["ok"] = gone == DROPPED and not extra and dictionary_same and out["documentos.parquet"] and out["assinaturas_companhias.parquet"] and out["colunas.csv"]
    return out


def check_ttm() -> dict:
    per = {}
    for name, folder in (("rodada4", RUN), ("rodada3", OLD_RUN)):
        for view in ("pit", "restated"):
            path = folder / view / "reintegrado/analytical_long.parquet"
            if not path.exists():
                per[f"{name}_{view}"] = None
                continue
            if "ttm_policy_sha256" not in pl.read_parquet_schema(path):
                per[f"{name}_{view}"] = []
                continue
            per[f"{name}_{view}"] = pl.scan_parquet(path).select("ttm_policy_sha256").unique().collect()["ttm_policy_sha256"].sort(nulls_last=True).to_list()
    out = single_ttm({v: per[f"rodada4_{v}"] or [] for v in ("pit", "restated")})
    out["rodada3"] = {v: per[f"rodada3_{v}"] for v in ("pit", "restated")}
    out["mudou_contra_a_rodada3"] = {v: per[f"rodada3_{v}"] != per[f"rodada4_{v}"] for v in ("pit", "restated")}
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", type=Path, default=STAGED)
    parser.add_argument("--saida", default="conferencia_painel.json")
    args = parser.parse_args()
    new_dir, old_dir = (args.release if args.release.is_absolute() else ROOT / args.release), LIVE / PREVIOUS
    staged = new_dir.resolve() == STAGED.resolve()
    if not staged and args.saida == "conferencia_painel.json":
        sys.exit("a conferência de outro release que não o montado grava noutro arquivo: use --saida conferencia_painel_registrado.json")
    approved_preflight()
    if not staged:
        approved("conferencia_painel.json")  # o registrado só se confere depois de o montado ter aprovado
    require_snapshot()
    cells_csv = cells_name(args.saida)
    receipt = read_json(new_dir / "release.json")
    old, new = panel(old_dir / "painel_fundamentos.parquet"), panel(new_dir / "painel_fundamentos.parquet")
    anchor = old.filter((pl.col("company_id") == UNIT_ANCHOR["company_id"]) & (pl.col("reference_date") == UNIT_ANCHOR["reference_date"]))
    factor = unit_factor(anchor[UNIT_ANCHOR["coluna"]][0] if anchor.height == 1 else None)
    from marketdata.live import rules

    rule = rules.load([RULE_FILE], ROOT)[0]
    res = {"release": rel(new_dir), "anterior": rel(old_dir), "unidade": {"fator_sobre_reais": factor, "ancora": UNIT_ANCHOR}}
    res["preparo"] = check_preparo()
    res["recibo"] = check_receipt(receipt, old.height, old["company_id"].n_unique())
    res["manifest"] = check_manifest(new_dir)
    res["esquema"] = schema_check(old.columns, new.columns, DROPPED)
    res["tabelas"] = check_tables(old_dir, new_dir)
    cells = panel_cells(old.drop(DROPPED, strict=False), new, rule, KEYS, factor)
    out = O / "painel"
    out.mkdir(exist_ok=True)
    cells.write_csv(out / cells_csv)
    by_class = {c: n for c, n in cells.group_by("classe").len().sort("classe").iter_rows()}
    unexpected = cells.filter(pl.col("classe") == "inesperada")
    expected = expected_check(new, old, factor)
    res["celulas"] = {"por_classe": by_class, "por_coluna_e_classe": cells.group_by("coluna", "classe").len().sort("coluna", "classe").rows(),
                      "companhias": sorted(cells.filter(pl.col("classe") != "ruido")["company_id"].unique().to_list()),
                      "inesperadas": unexpected.head(50).rows(), "esperadas": expected,
                      "ok": not unexpected.height and all(e["ok"] for e in expected)}
    res["ttm_policy_sha256"] = check_ttm()
    queue_file = (receipt.get("arquivos") or {}).get("curation", "curadoria_pendente.parquet")
    old_queue = read_json(old_dir / "release.json")["arquivos"]["curation"]
    res["fila"] = queue_check(pl.read_parquet(old_dir / old_queue), pl.read_parquet(new_dir / queue_file), receipt, read_json(DECISIONS)["decisoes"])
    require_snapshot()
    parts = ("preparo", "recibo", "manifest", "esquema", "tabelas", "celulas", "ttm_policy_sha256", "fila")
    res["tudo_ok"] = all(res[k]["ok"] for k in parts)
    res["sha256"] = {n: sha(new_dir / n) for n in CHECKED_FILES if (new_dir / n).exists()} | {cells_csv: sha(out / cells_csv)}
    write_json(O / args.saida, res)
    print(json.dumps({k: res[k]["ok"] for k in parts} | {"celulas": by_class}, ensure_ascii=False, default=str))
    if not res["tudo_ok"]:
        sys.exit(f"o painel da rodada4 difere do esperado: veja {args.saida} (partes com ok falso) e painel/{cells_csv} (classe inesperada)")


if __name__ == "__main__":
    main()
