"""Passo 4b (só na regra b, comum.REGRA_MARCA = "b"): a camada de marcas da base viva com a capitalização única, numa pasta nova do staging
(C:/motor_execucoes/vivo_capunica/marcas), no molde de data/research/base_viva_auditoria_20261128/montar.py, que fez o mesmo com o log da auditoria.

Executar da raiz, depois de comparar_formacao.py e antes de configurar_base.py: python data/audits/base_capunica_20261204/marcas.py
O mecanismo, em português simples. A marca capitalizacao_viva_corrigida diz que o valor de mercado da linha veio de uma correção da curadoria viva da capitalização. Ela não
tira a linha da amostra: alimenta só cenários (scenario_flags) e a exportação (base_gretl, o resumo row_flags). marketdata/live/base.row_flags liga a marca, por OU com o que já
está ligado, em toda linha da formação cujo mês da data do valor de mercado (market_value_date) está num log de live_capitalization (company_id, ano_mes), e nenhuma outra
marca lê esses logs. Na regra b, o log ganha as linhas mensais com correcao_unica cujo me_documental mudou (comum.mark_log), além das 22 da auditoria que a rodada3 já marcava.
Por isso a camada nova é a da rodada3 (o row_flags que a viva_20261125_rodada3 leu) com a marca ligada, pela mesma regra (base._flag, pelo mês de market_value_date), nas
linhas que o log novo acerta. As outras camadas (linhagem, revisões, regra B3) não leem o valor de mercado e ficam as da rodada3.
Conferências (qualquer uma que falhe para a execução):
- a capitalização, a formação e o preflight aprovados; a pasta das marcas não existe;
- o marcas.csv da rodada3 é o que a viva_20261125_rodada3 leu (sha256 do manifest), e regravado pelo polars dá o mesmo texto (a cópia não muda nada além da marca);
- as chaves da camada da rodada3 são as linhas da formação B nova;
- as linhas acertadas pelo log sobre a formação A são as mesmas da B (como no montar.py da auditoria);
- as linhas acertadas pelas correções da única são exatamente as linhas com célula de market_value em formacao/celulas_B.csv (comparar_formacao.py): toda linha que mudou o
  valor ganha a marca e nenhuma outra. Um desencontro (por exemplo, market_value_date noutro mês que a data de formação, ou vazio) para a execução, para o pesquisador conferir;
- as linhas da auditoria acertadas pelo log já estão marcadas na rodada3;
- contra o marcas.csv da rodada3: mesmas linhas e colunas, e célula diferente só em capitalizacao_viva_corrigida, de false para true, exatamente nas linhas previstas.
Saídas: C:/motor_execucoes/vivo_capunica/marcas/{marcas.csv, log_marca.csv, marcas_novas.csv} (marcas_novas.csv é a fonte da causa marca:capitalizacao_unica da trava) e,
nesta pasta, marcas/camada.json (contagens, fontes e o sha256 de cada saída) e cópias de log_marca.csv e marcas_novas.csv. comum.approved_marks confere tudo pelo sha256.
"""
import io
import json
import shutil
import sys
from pathlib import Path

import polars as pl

from comum import (AUDIT_LOG, FORMATION, KEY, MARK, MARK_CAUSE, MARKS, MARKS_FILES, MARKS_OUT, O, OLD_BASE, OLD_BASE_SHA, PANEL_TABLE, REGRA_MARCA, approved_capitalization,
                   approved_formation, assert_writable, guard_published, mark_log, norm, old_base_inputs, read_json, rel, require_snapshot, sha, write_json)

from marketdata.live import base

QUARTER_MONTHS = ("03", "06", "09", "12")


def months(panel) -> pl.DataFrame:
    """company_id, formation_date e ano_mes (o mês de market_value_date), como base.row_flags casa os logs de live_capitalization."""
    f = pl.read_parquet(panel, columns=[*KEY, "market_value_date"])
    return f.select("company_id", base._day("formation_date").alias("formation_date"), base._day("market_value_date").str.slice(0, 7).alias("ano_mes"))


def hits(rows: pl.DataFrame, log: pl.DataFrame) -> pl.DataFrame:
    """As linhas da formação acertadas pelo log, com as origens (uma linha por chave)."""
    k = log.group_by("company_id", "ano_mes").agg(pl.col("origem").unique().sort().str.join("|").alias("origem"))
    return rows.join(k, on=["company_id", "ano_mes"], how="inner").sort(KEY)


def old_layer() -> tuple:
    """(caminho, texto) do row_flags que a viva_20261125_rodada3 leu, conferido pelo sha256 do manifest dela."""
    cfg_path = OLD_BASE / "base_rodada.json"
    if sha(cfg_path) != OLD_BASE_SHA["base_rodada.json"]:
        raise SystemExit("base_rodada.json da viva_20261125_rodada3 difere da lista versionada")
    path = read_json(cfg_path)["inputs"].get("row_flags")
    if not path:
        raise SystemExit("a configuração da rodada3 não lê row_flags: a regra b não tem camada a refazer")
    path = Path(path)
    recorded = old_base_inputs()
    if (recorded.get(norm(path)) or recorded.get(norm(path.resolve()))) != sha(path):
        raise SystemExit(f"o row_flags da rodada3 ({path}) difere do sha256 que a viva_20261125_rodada3 leu")
    return path, path.read_bytes().decode("utf8")  # sem tradução de fim de linha: o texto tem de voltar igual


def build(old_text: str, rows_b: pl.DataFrame, rows_a: pl.DataFrame, log: pl.DataFrame, cells: pl.DataFrame) -> dict:
    """A camada nova e as provas, sem gravar nada (testável com quadros sintéticos). ``cells``: as chaves com célula de market_value em celulas_B.csv."""
    old = pl.read_csv(io.StringIO(old_text), infer_schema_length=0)
    problems = []
    if old.write_csv() != old_text:
        problems.append("o marcas.csv da rodada3 regravado pelo polars não dá o mesmo texto")
    if MARK not in old.columns:
        problems.append(f"o marcas.csv da rodada3 não tem a coluna {MARK}")
        return {"problemas": problems}
    if not old.select(KEY).sort(KEY).equals(rows_b.select(KEY).sort(KEY)):
        problems.append("as chaves do marcas.csv da rodada3 não são as linhas da formação B nova")
    hb, ha = hits(rows_b, log), hits(rows_a, log)
    if not hb.equals(ha):
        problems.append("as linhas acertadas pelo log na formação A diferem das da B")
    unica = hb.filter(pl.col("origem").str.contains("unica:"))
    audit = hb.filter(pl.col("origem").str.contains("auditoria_20261128"))
    missing = cells.join(unica, on=KEY, how="anti")
    extra = unica.select(KEY).join(cells, on=KEY, how="anti")
    if missing.height or extra.height:
        problems.append(f"as linhas da única acertadas pelo log não são as de celulas_B.csv: {missing.height} células sem marca ({missing.head(10).rows()}), "
                        f"{extra.height} marcas sem célula ({extra.head(10).rows()})")
    was = old.filter(pl.col(MARK) == "true").select(KEY)
    audit_unmarked = audit.select(KEY).join(was, on=KEY, how="anti")
    if audit_unmarked.height:
        problems.append(f"linhas da auditoria sem a marca na rodada3: {audit_unmarked.rows()[:10]}")
    new = base._flag(old, hb.select(KEY), MARK)
    expected = hb.select(*KEY, "origem").join(was, on=KEY, how="anti").sort(KEY)
    if new.columns != old.columns or new.height != old.height:
        problems.append("a camada nova mudou de colunas ou de linhas")
    else:
        j = old.join(new, on=KEY, how="full", coalesce=True, suffix="__novo")
        changed = {c: j.filter(pl.col(c).ne_missing(pl.col(f"{c}__novo"))) for c in old.columns if c not in KEY}
        changed = {c: f for c, f in changed.items() if f.height}
        flips = changed.get(MARK)
        if set(changed) - {MARK}:
            problems.append(f"a camada nova difere da rodada3 fora de {MARK}: {sorted(changed)}")
        if flips is None and expected.height:
            problems.append("nenhuma marca nova, mas o log prevê linhas")
        elif flips is not None and (not flips.select(KEY).sort(KEY).equals(expected.select(KEY))
                                    or not ((flips[MARK] == "false") & (flips[f"{MARK}__novo"] == "true")).all()):
            problems.append(f"{MARK} mudou além das linhas previstas, ou não de false para true")
    log_keys = log.select("company_id", "ano_mes").unique()
    quarterly = log_keys.filter(pl.col("ano_mes").str.slice(5, 2).is_in(QUARTER_MONTHS))
    unread = quarterly.join(rows_b.select("company_id", "ano_mes").unique(), on=["company_id", "ano_mes"], how="anti").sort("company_id", "ano_mes")
    by_origin = (expected.with_columns(pl.col("origem").str.split("|")).explode("origem").group_by("origem").len().sort("origem"))
    return {"problemas": problems, "camada": new, "novas": expected, "acertadas": hb,
            "contagens": {"log_linhas": log.height, "log_fim_de_trimestre": quarterly.height, "log_fim_de_trimestre_sem_linha_na_formacao": unread.height,
                          "acertadas_pelo_log": hb.height, "acertadas_pela_unica": unica.height, "acertadas_pela_auditoria": audit.height,
                          "marcadas_na_rodada3": was.height, "marcas_novas": expected.height, "marcadas_depois": was.height + expected.height,
                          "novas_por_origem": dict(by_origin.iter_rows()), "celulas_B_market_value": cells.height},
            "log_sem_linha_na_formacao": unread.rows()}


def main():
    guard_published()
    if REGRA_MARCA != "b":
        sys.exit(f"REGRA_MARCA = {REGRA_MARCA!r}: a camada de marcas fica a da rodada3 e este passo não roda")
    cap = approved_capitalization()
    formation = approved_formation()
    require_snapshot()
    assert_writable(MARKS, MARKS_OUT)
    if MARKS.exists():
        sys.exit(f"{MARKS} já existe (apague-o com autorização do pesquisador: é staging)")
    (MARKS_OUT / "camada.json").unlink(missing_ok=True)  # uma aprovação anterior nunca sobrevive a esta execução
    old_path, old_text = old_layer()
    log = mark_log()
    panel_b, panel_a = (FORMATION / run / "resultado" / PANEL_TABLE for run in ("B", "A"))
    if sha(panel_b) != formation["sha256"]["painel_B"] or sha(panel_a) != formation["sha256"]["painel_A"]:
        sys.exit("os painéis da formação não são os aprovados por comparar_formacao.py")
    cells = pl.read_csv(O / "formacao/celulas_B.csv", infer_schema_length=0).filter(
        (pl.col("tabela") == PANEL_TABLE) & (pl.col("coluna") == "market_value")).select(KEY).unique().sort(KEY)
    out = build(old_text, months(panel_b), months(panel_a), log, cells)
    if out["problemas"]:
        sys.exit(f"a camada de marcas não passou: {out['problemas']}")
    MARKS.mkdir(parents=True)
    MARKS_OUT.mkdir(exist_ok=True)
    (MARKS / "marcas.csv").write_text(out["camada"].write_csv(), encoding="utf8", newline="")
    (MARKS / "log_marca.csv").write_text(log.write_csv(), encoding="utf8", newline="")
    (MARKS / "marcas_novas.csv").write_text(out["novas"].write_csv(), encoding="utf8", newline="")
    for n in MARKS_FILES:
        if n != "marcas.csv":
            shutil.copyfile(MARKS / n, MARKS_OUT / n)
    result = {"tudo_ok": True, "regra": REGRA_MARCA, "coluna": MARK, "causa": MARK_CAUSE, "capitalizacao_sha256": cap["sha256"],
              "painel_B": formation["sha256"]["painel_B"], "painel_A": formation["sha256"]["painel_A"],
              "fontes": {"marcas_rodada3": {"caminho": rel(old_path), "lido": str(old_path), "sha256": sha(old_path)}, "log_auditoria": {"caminho": rel(AUDIT_LOG), "sha256": sha(AUDIT_LOG)},
                         "celulas_B.csv": sha(O / "formacao/celulas_B.csv")},
              "contagens": out["contagens"], "log_sem_linha_na_formacao": out["log_sem_linha_na_formacao"],
              "pasta": str(MARKS).replace("\\", "/"), "sha256": {n: sha(MARKS / n) for n in MARKS_FILES}}
    write_json(MARKS_OUT / "camada.json", result)
    print(json.dumps({"marcas_novas": out["contagens"]["marcas_novas"], "marcadas_depois": out["contagens"]["marcadas_depois"],
                      "novas_por_origem": out["contagens"]["novas_por_origem"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
