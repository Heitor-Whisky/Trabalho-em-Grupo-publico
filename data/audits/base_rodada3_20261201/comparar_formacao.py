"""Passo 4: a trava das formações A e B refeitas sobre o painel da rodada3, cada uma contra a formação da auditoria (C:/motor_execucoes/auditoria_20261128_formacao), arquivo
por arquivo e sem tolerância.

Executar da raiz, depois das duas formações: python data/audits/base_rodada3_20261201/comparar_formacao.py
O mecanismo: em cada data, a formação copia para a linha (companhia, data) as colunas da demonstração escolhida no painel, na reference_date dela; o mercado não vem do painel.
Então uma célula da formação só pode mudar por uma de duas vias:
- a célula do painel na mesma (company_id, reference_date, coluna) mudou: a célula da formação tem de ser cópia fiel (antes = painel do bloco8_3, depois = painel da rodada3) e
  herda a classe da célula do painel (comum.panel_cells): a regra do release que a explica (recalculada com marketdata/live/rules.py, como release.py faz, e conferida contra
  mudancas_vs_bloco8_3.parquet e o recibo), o resumo, a Smart Fit (entrada nova ou versão retirada) ou o ruido_herdado_do_painel (abaixo de 1e-9, que o release aceitou ao
  travar o painel: contado e listado, aceito só porque a célula do painel difere por esse ruído);
- a demonstração escolhida mudou: só na Smart Fit, e só quando uma versão retirada deixou de valer na data. Prova, linha a linha: a demonstração antiga lia a versão retirada
  (observation_document), no painel novo lê a substituta, entregue (documentos.parquet da rodada3) depois da data de formação, e a escolha refeita por
  formation_panel.select_statements sobre os dois painéis dá as duas reference_date. A linha muda inteira: classe smartfit_versao_retirada, regra troca_de_referencia.
Colunas novas na formação só se forem colunas novas do painel da rodada3 que uma regra nomeia (caixa_aplicacoes e companheiras), com cada célula igual à do painel novo.
Arquivos que só dependem das chaves (retornos, candidatos, calendário, por_data, correções de retorno, instrumentos sem Yahoo) têm de sair iguais byte a byte; se não, cada
diferença tem de estar numa linha da Smart Fit que trocou de demonstração. Um arquivo fora dessas tabelas com bytes diferentes reprova, mesmo com o quadro igual (campo
iguais_so_no_quadro de comparacao.json): o código e os insumos são os mesmos, então os bytes também têm de ser.
A célula da Smart Fit só é smartfit_entrada_nova com prova (comum.smartfit_proof): o painel ou a linhagem da rodada3 cita, na referência ou 12 meses antes, a substituta de uma
versão retirada ou um documento ausente da lista do bloco8_3; a prova vai na coluna prova. Sem ela, a célula segue as classes de qualquer companhia.
A formação de base (a da auditoria) tem de ser a que a base A consumiu: o painel_formacao.parquet da B tem o sha256 painel_B que
data/audits/auditoria_20261128/base_viva/formacao/comparacao.json (versionado) registrou. No manifesto, só mudam o painel (caminho e sha256, o antigo com o sha256 do painel do bloco8_3) e a
saída, e as contagens statements_serving_two_dates e instrument_carried_rows só se recontadas nos dois painéis e iguais fora da Smart Fit. Qualquer outra diferença é sem_causa
e reprova.
Saídas em formacao/: comparacao.json, celulas_painel.csv (as células do painel que mudaram, com classe e regra), celulas_<A|B>.csv (tabela, chave, reference_date, coluna,
classe, regra, antes, depois, prova) e linhas_<A|B>.csv (linhas novas, retiradas ou que trocaram de demonstração), que as camadas, a configuração da base e a trava leem.
"""
import json
import sys
from datetime import date
from pathlib import Path

import polars as pl

from comum import (ACCEPTED, CHANGES, DOCUMENTS, FORMATION, KEY, NO_CAUSE, O, OLD_FORMATION, OLD_PANEL, OLD_PANEL_SHA, PANEL, REFERENCE_CHANGE, ROOT, SF_OUT, SMARTFIT,
                   _text, approved_preflight, canonical, changed_sources, check_against_release, exact_differs, formation_digests, guard_published, load_rules, new_entry,
                   norm, panel_cells, read_json, read_panels, receipt, relative, sha, smartfit_lineage, smartfit_proof, withdrawn, withdrawn_keys, withdrawn_rows,
                   write_json)

from marketdata.live import rules as rule_files

PANEL_TABLE = "painel_formacao.parquet"
PREVIOUS = "demonstracoes_anteriores.parquet"
STATEMENT_TABLES = {PANEL_TABLE: KEY, PREVIOUS: ["formation_date", "company_id", "reference_date"]}
KEYED = {"retornos_formacao.parquet": KEY, "candidatos_liquidez.parquet": ["company_id", "formation_date", "instrument_id"], "selecao_instrumentos.csv": KEY}
MANIFEST_CHANGES = {"config.inputs.panel", "config.output"}
RECOUNTED = ("statements_serving_two_dates", "instrument_carried_rows")
PANEL_NAME = "painel_fundamentos.parquet"
# A comparação versionada da formação da auditoria: o sha256 do painel_formacao.parquet da B que a viva_20261125_auditoria leu.
OLD_COMPARISON = ROOT / "data/audits/auditoria_20261128/base_viva/formacao/comparacao.json"
CELL_COLUMNS = {"tabela": pl.String, "company_id": pl.String, "formation_date": pl.String, "reference_date": pl.String, "referencia_antes": pl.String, "coluna": pl.String,
                "coluna_painel": pl.String, "classe": pl.String, "regra": pl.String, "antes": pl.String, "depois": pl.String, "prova": pl.String}
ROW_COLUMNS = {"tabela": pl.String, "company_id": pl.String, "formation_date": pl.String, "direcao": pl.String, "referencia_antes": pl.String,
               "referencia_depois": pl.String, "classe": pl.String, "regra": pl.String, "prova": pl.String}
REFERENCE_SCHEMA = {"company_id": pl.String, "formation_date": pl.String, "referencia_antes": pl.String, "referencia_depois": pl.String, "provada": pl.Boolean,
                    "prova": pl.String}


def read(path: Path) -> pl.DataFrame:
    """Uma tabela da formação; as chaves de data (formation_date, reference_date) como texto do dia, as outras colunas como gravadas."""
    frame = pl.read_parquet(path) if path.suffix == ".parquet" else pl.read_csv(path, infer_schema_length=0)
    return frame.with_columns(pl.col(c).cast(pl.String).str.slice(0, 10) for c in ("formation_date", "reference_date") if c in frame.columns)


def table_diff(old: pl.DataFrame, new: pl.DataFrame, key: list, columns: list) -> tuple:
    """(linhas só na antiga, linhas só na nova, células diferentes: chave, coluna, antes, depois, rel), nas colunas dadas, pela comparação exata de comum.exact_differs."""
    only_old = old.join(new, on=key, how="anti", nulls_equal=True)
    only_new = new.join(old, on=key, how="anti", nulls_equal=True)
    both = old.select(key + columns).join(new.select(key + columns), on=key, how="inner", suffix="@novo", nulls_equal=True)
    parts = []
    for c in columns:
        d = both.filter(exact_differs(c, f"{c}@novo", old.schema[c], new.schema[c]))
        if d.height:
            parts.append(d.select(*[pl.col(k).cast(pl.String) for k in key], pl.lit(c).alias("coluna"), _text(c, old.schema[c]).alias("antes"),
                                  _text(f"{c}@novo", new.schema[c]).alias("depois"), relative(c, f"{c}@novo", old.schema[c], new.schema[c]).alias("rel")))
    schema = {**{k: pl.String for k in key}, "coluna": pl.String, "antes": pl.String, "depois": pl.String, "rel": pl.Float64}
    return only_old, only_new, pl.concat(parts) if parts else pl.DataFrame(schema=schema)


def panel_sources(formation_columns: list, panel_columns: list) -> dict:
    """{coluna da formação: coluna do painel de onde ela é copiada, ou None}. Com candidatos, as colunas de mercado do painel (e as que colidem com a seleção) entram como
    v10d_<coluna> (formation_panel.assemble), e a coluna sem prefixo vem da seleção, não do painel."""
    panel, formation = set(panel_columns), set(formation_columns)
    out = {}
    for c in formation_columns:
        if c.startswith("v10d_") and c[5:] in panel:
            out[c] = c[5:]
        elif f"v10d_{c}" in formation or c not in panel or c in ("company_id", "formation_date"):
            out[c] = None
        else:
            out[c] = c
    return out


def classify_cells(diff: pl.DataFrame, cells: pl.DataFrame, sources: dict, rows: pl.DataFrame, table: str) -> pl.DataFrame:
    """As células diferentes de uma tabela de demonstrações da formação (diff: company_id, formation_date, reference_date da linha, coluna, antes, depois), com a classe:
    - linha da Smart Fit que trocou de demonstração, provada (``rows``: company_id, formation_date): smartfit_versao_retirada, regra troca_de_referencia;
    - coluna copiada do painel cuja célula (company_id, reference_date, coluna do painel) está em ``cells`` (comum.panel_cells), com antes e depois iguais aos do painel:
      a classe e a regra da célula do painel;
    - o resto, sem_causa (coluna fora do painel, célula do painel igual, ou cópia infiel)."""
    mapping = pl.DataFrame({"coluna": list(sources), "coluna_painel": list(sources.values())}, schema={"coluna": pl.String, "coluna_painel": pl.String})
    d = diff.join(mapping, on="coluna", how="left").join(rows.select(KEY).unique().with_columns(pl.lit(True).alias("@linha")), on=KEY, how="left")
    p = cells.select("company_id", "reference_date", pl.col("coluna").alias("coluna_painel"), pl.col("antes").alias("@antes"), pl.col("depois").alias("@depois"),
                     pl.col("classe").alias("@classe"), pl.col("regra").alias("@regra"),
                     (pl.col("prova") if "prova" in cells.columns else pl.lit(None, pl.String)).alias("@prova"))
    d = d.join(p, on=["company_id", "reference_date", "coluna_painel"], how="left")
    faithful = (canonical(pl.col("antes")).eq_missing(canonical(pl.col("@antes"))) & canonical(pl.col("depois")).eq_missing(canonical(pl.col("@depois")))
                & pl.col("@classe").is_not_null())
    line = pl.col("@linha").fill_null(False)
    accepted = faithful & pl.col("@classe").is_in(list(ACCEPTED))
    cls = pl.when(line).then(pl.lit(SF_OUT)).when(accepted).then(pl.col("@classe")).otherwise(pl.lit(NO_CAUSE))
    regra = pl.when(line).then(pl.lit(REFERENCE_CHANGE)).when(accepted).then(pl.col("@regra")).otherwise(pl.lit(None, pl.String))
    proof = (pl.when(line).then(pl.lit("linha que trocou de demonstração (linhas)")).when(pl.col("coluna_painel").is_null()).then(pl.lit("coluna fora do painel"))
             .when(pl.col("@classe").is_null()).then(pl.lit("célula do painel igual nos dois releases")).when(~faithful).then(pl.lit("cópia infiel da célula do painel"))
             .otherwise(pl.concat_str(pl.lit("painel "), pl.col("company_id"), pl.lit(" "), pl.col("reference_date"), pl.lit(" "), pl.col("coluna_painel"),
                                      pl.when(pl.col("@prova").is_not_null()).then(pl.concat_str(pl.lit(": "), pl.col("@prova"))).otherwise(pl.lit("")))))
    return d.with_columns(cls.alias("classe"), regra.alias("regra"), proof.alias("prova"), pl.lit(table).alias("tabela"),
                          pl.col("reference_date").alias("referencia_antes")).select(list(CELL_COLUMNS))


def new_column_mismatches(frame: pl.DataFrame, columns: list, sources: dict, panel: pl.DataFrame, panel_added: list) -> dict:
    """Colunas só na formação nova: cada uma tem de vir de uma coluna nova do painel, com toda célula igual à do painel novo na reference_date da linha.
    {coluna: células diferentes, ou -1 se a coluna não é coluna nova do painel}."""
    out = {}
    for c in columns:
        p = sources.get(c)
        if p is None or p not in panel_added:
            out[c] = -1
            continue
        j = frame.select("company_id", "reference_date", _text(c, frame.schema[c]).alias("@f")).join(
            panel.select("company_id", "reference_date", _text(p, panel.schema[p]).alias("@p")), on=["company_id", "reference_date"], how="left")
        out[c] = int(j.filter(~canonical(pl.col("@f")).eq_missing(canonical(pl.col("@p")))).height)
    return out


def reference_changes(old: pl.DataFrame, new: pl.DataFrame) -> pl.DataFrame:
    """As linhas (company_id, formation_date) dos dois lados cuja demonstração escolhida mudou."""
    j = old.select(*KEY, pl.col("reference_date").alias("referencia_antes")).join(new.select(*KEY, pl.col("reference_date").alias("referencia_depois")), on=KEY)
    return j.filter(pl.col("referencia_antes").ne_missing(pl.col("referencia_depois"))).sort(KEY)


def choose(panel: pl.DataFrame, when: date, maximum_age: int) -> dict:
    """{companhia: reference_date} escolhida em ``when`` pela regra da formação (formation_panel.select_statements, o código que a formação roda)."""
    from marketdata.services.formation_panel import select_statements

    chosen = select_statements(panel, [when], maximum_age)
    return {c: str(r)[:10] for c, r in chosen.select("company_id", "reference_date").iter_rows()}


def prove_reference_changes(changed: pl.DataFrame, old_panel: pl.DataFrame, new_panel: pl.DataFrame, documents: pl.DataFrame, entries: list, maximum_age: int,
                            chooser=choose) -> pl.DataFrame:
    """``changed`` (reference_changes) com ``provada`` e ``prova``. Uma linha que trocou de demonstração só é provada na Smart Fit, quando: a demonstração antiga lia uma versão
    retirada (observation_document no painel do bloco8_3); no painel da rodada3 a mesma demonstração lê a substituta e tem knowledge_date igual à entrega da substituta
    (documentos da rodada3), depois da data de formação; e a escolha refeita (``chooser``) sobre cada painel dá a reference_date de cada formação."""
    gone = withdrawn_keys(entries)
    substitute = {**{e["document_key"]: e["substituta"] for e in entries}, **{str(e["document_id"]): e["substituta"] for e in entries}}
    filed = {k: str(f)[:10] for k, f in documents.select("document_key", "filing_date").iter_rows()}
    row = lambda panel, company, ref: next(iter(panel.filter((pl.col("company_id") == company) & (pl.col("reference_date") == ref)).iter_rows(named=True)), None)
    out = []
    for r in changed.iter_rows(named=True):
        company, when, before, after = r["company_id"], r["formation_date"], r["referencia_antes"], r["referencia_depois"]
        if company != SMARTFIT:
            out.append({**r, "provada": False, "prova": "troca de demonstração fora da Smart Fit"})
            continue
        day = date.fromisoformat(when)
        old_choice = chooser(old_panel.filter(pl.col("company_id") == company), day, maximum_age).get(company)
        new_choice = chooser(new_panel.filter(pl.col("company_id") == company), day, maximum_age).get(company)
        o, n = row(old_panel, company, before), row(new_panel, company, before)
        observed_old = str(o["observation_document"]) if o else None
        observed_new = str(n["observation_document"]) if n else None
        known_new = str(n["knowledge_date"])[:10] if n and n["knowledge_date"] is not None else None
        sub = substitute.get(observed_old)
        ok = (old_choice == before and new_choice == after and observed_old in gone and sub is not None and observed_new in (sub, sub.rsplit("|", 1)[-1])
              and filed.get(sub) == known_new and known_new is not None and known_new > when)
        proof = (f"{company} {when}: a demonstração de {before} lia {observed_old} (versão retirada); no painel da rodada3 lê {observed_new}, entregue em {known_new}, "
                 f"depois da formação; a escolha refeita dá {old_choice} no bloco8_3 e {new_choice} na rodada3")
        out.append({**r, "provada": ok, "prova": proof})
    return pl.DataFrame(out, schema=REFERENCE_SCHEMA) if out else pl.DataFrame(schema=REFERENCE_SCHEMA)


def flat(value, prefix=""):
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            out |= flat(v, f"{prefix}.{k}" if prefix else str(k))
        return out
    return {prefix: value}


def recount(frame: pl.DataFrame, field: str, exclude: str = None) -> int:
    f = frame.filter(pl.col("company_id") != exclude) if exclude else frame
    if field == "statements_serving_two_dates":
        return int(f.group_by("company_id", "reference_date").len().filter(pl.col("len") > 1).height)
    return int(f["instrument_carried_from"].is_not_null().sum()) if "instrument_carried_from" in f.columns else 0


def manifest_check(old: dict, new: dict, old_panel_frame: pl.DataFrame, new_panel_frame: pl.DataFrame, new_sha: str) -> dict:
    """Os campos do manifesto que mudaram: só o painel e a saída podem, e as contagens RECOUNTED quando recontadas nas duas formações e iguais fora da Smart Fit. inputs é
    comparado por sha256: o painel antigo com o sha256 do painel do bloco8_3, o novo com o do recibo da rodada3, e os outros iguais."""
    a, b = flat({k: v for k, v in old.items() if k != "inputs"}), flat({k: v for k, v in new.items() if k != "inputs"})
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    identity = [k for k in changed if k == "code" or k.startswith("code_identity")]
    recounted = {}
    for field in RECOUNTED:
        if field in changed:
            recounted[field] = {"antes": a.get(field), "depois": b.get(field), "recontado_antes": recount(old_panel_frame, field), "recontado_depois": recount(new_panel_frame, field),
                                "fora_da_smartfit": [recount(old_panel_frame, field, SMARTFIT), recount(new_panel_frame, field, SMARTFIT)]}
            x = recounted[field]
            x["ok"] = x["antes"] == x["recontado_antes"] and x["depois"] == x["recontado_depois"] and x["fora_da_smartfit"][0] == x["fora_da_smartfit"][1]
    loose = [k for k in changed if k not in MANIFEST_CHANGES and k not in identity and not recounted.get(k, {}).get("ok")]
    ia, ib = ({norm(k): v for k, v in m["inputs"].items()} for m in (old, new))
    pa, pb = ([k for k in i if k.endswith("/" + PANEL_NAME)] for i in (ia, ib))
    inputs_ok = len(pa) == 1 and len(pb) == 1 and ia[pa[0]] == OLD_PANEL_SHA and ib[pb[0]] == new_sha and \
        {k: v for k, v in ia.items() if k != pa[0]} == {k: v for k, v in ib.items() if k != pb[0]}
    return {"campos_mudados": changed, "fora_do_esperado": loose, "recontados": recounted, "insumos_ok": inputs_ok, "painel": {"antes": pa, "depois": pb},
            "identidade_do_codigo_igual": not identity, "ok": not loose and inputs_ok}


def compare(run: str, ctx: dict) -> tuple:
    """(resumo, células, linhas) de uma formação contra a da auditoria."""
    old_dir, new_dir = OLD_FORMATION / run / "resultado", FORMATION / run / "resultado"
    files_old = {p.relative_to(old_dir).as_posix() for p in old_dir.rglob("*") if p.is_file()}
    files_new = {p.relative_to(new_dir).as_posix() for p in new_dir.rglob("*") if p.is_file()}
    out = {"so_na_antiga": sorted(files_old - files_new), "so_na_nova": sorted(files_new - files_old), "iguais": [], "por_tabela": {}, "diferentes": [],
           "iguais_so_no_quadro": []}
    cfg = json.loads((FORMATION / run / "formacao.json").read_text("utf8"))
    old_f, new_f = read(old_dir / PANEL_TABLE), read(new_dir / PANEL_TABLE)
    changed = reference_changes(old_f, new_f)
    proven = prove_reference_changes(changed, ctx["old_panel_sf"], ctx["new_panel_sf"], ctx["documents"], ctx["entries"], cfg["maximum_statement_age_days"])
    rows_ok = proven.filter("provada").select(KEY)
    out["trocas_de_demonstracao"] = proven.rows(named=True)
    cell_frames, row_frames = [], [proven.select(pl.lit(PANEL_TABLE).alias("tabela"), *KEY, pl.lit(REFERENCE_CHANGE).alias("direcao"), "referencia_antes", "referencia_depois",
                                                 pl.when(pl.col("provada")).then(pl.lit(SF_OUT)).otherwise(pl.lit(NO_CAUSE)).alias("classe"),
                                                 pl.lit(REFERENCE_CHANGE).alias("regra"), "prova")]
    for name in sorted(files_old & files_new):
        a, b = old_dir / name, new_dir / name
        if sha(a) == sha(b):
            out["iguais"].append(name)
            continue
        if name == "manifest.json":
            out["manifesto"] = manifest_check(json.loads(a.read_text("utf8")), json.loads(b.read_text("utf8")), old_f, new_f, ctx["panel_sha"])
            continue
        if Path(name).suffix not in (".parquet", ".csv") or (name not in STATEMENT_TABLES and name not in KEYED):
            fa, fb = (read(p) for p in (a, b)) if Path(name).suffix in (".parquet", ".csv") else (None, None)
            # bytes diferentes reprovam; o quadro igual só diz onde procurar
            out["iguais_so_no_quadro" if fa is not None and fa.equals(fb) else "diferentes"].append(name)
            continue
        fa, fb = (old_f, new_f) if name == PANEL_TABLE else (read(a), read(b))
        key = STATEMENT_TABLES.get(name) or KEYED[name]
        removed = [c for c in fa.columns if c not in fb.columns]
        added = [c for c in fb.columns if c not in fa.columns]
        common = [c for c in fa.columns if c in fb.columns and c not in key]
        only_old, only_new, diff = table_diff(fa, fb, key, common)
        summary = {"colunas_retiradas": removed, "colunas_novas": {}, "linhas_so_na_antiga": only_old.height, "linhas_so_na_nova": only_new.height}
        if name in STATEMENT_TABLES:
            sources = panel_sources(fb.columns, ctx["panel_columns"])
            summary["colunas_novas"] = new_column_mismatches(fb, added, sources, ctx["new_panel"], ctx["panel_added"])
            if name == PANEL_TABLE:
                diff = diff.join(new_f.select(*KEY, "reference_date"), on=KEY, how="left")
            tagged = classify_cells(diff, ctx["cells"], sources, rows_ok, name)
        else:
            summary["colunas_novas"] = {c: -1 for c in added}
            diff = diff.join(rows_ok.unique().with_columns(pl.lit(True).alias("@linha")), on=KEY, how="left", maintain_order="left")
            line = pl.col("@linha").fill_null(False)
            tagged = diff.with_columns(pl.lit(name).alias("tabela"), pl.lit(None, pl.String).alias("reference_date"), pl.lit(None, pl.String).alias("referencia_antes"),
                                       pl.lit(None, pl.String).alias("coluna_painel"), pl.when(line).then(pl.lit(SF_OUT)).otherwise(pl.lit(NO_CAUSE)).alias("classe"),
                                       pl.when(line).then(pl.lit(REFERENCE_CHANGE)).otherwise(pl.lit(None, pl.String)).alias("regra"),
                                       pl.when(line).then(pl.lit("linha que trocou de demonstração (linhas)")).otherwise(pl.lit("fora do painel e da Smart Fit")).alias("prova")
                                       ).select(list(CELL_COLUMNS))
        for direction, frame in (("retirada", only_old), ("nova", only_new)):
            if frame.height:
                keys = frame.select(pl.col("company_id").cast(pl.String), pl.col("formation_date").cast(pl.String),
                                    (pl.col("reference_date").cast(pl.String) if "reference_date" in frame.columns else pl.lit(None, pl.String)).alias("@ref")).unique()
                keys = keys.join(rows_ok.unique().with_columns(pl.lit(True).alias("@linha")), on=KEY, how="left", maintain_order="left")
                hit = pl.col("@linha").fill_null(False)
                row_frames.append(keys.select(pl.lit(name).alias("tabela"), *KEY, pl.lit(direction).alias("direcao"),
                                              (pl.col("@ref") if direction == "retirada" else pl.lit(None, pl.String)).alias("referencia_antes"),
                                              (pl.col("@ref") if direction == "nova" else pl.lit(None, pl.String)).alias("referencia_depois"),
                                              pl.when(hit).then(pl.lit(SF_OUT)).otherwise(pl.lit(NO_CAUSE)).alias("classe"),
                                              pl.when(hit).then(pl.lit(REFERENCE_CHANGE)).otherwise(pl.lit(None, pl.String)).alias("regra"),
                                              pl.when(hit).then(pl.lit("linha da Smart Fit numa data que trocou de demonstração")).otherwise(pl.lit("sem prova")).alias("prova")))
        summary["celulas"] = diff.height
        summary["por_classe"] = dict(sorted(tagged.group_by("classe").len().iter_rows())) if tagged.height else {}
        summary["colunas_novas_ok"] = all(v == 0 for v in summary["colunas_novas"].values())
        out["por_tabela"][name] = summary
        cell_frames.append(tagged)
    cells = pl.concat(cell_frames).sort("tabela", *KEY, "coluna") if cell_frames else pl.DataFrame(schema=CELL_COLUMNS)
    rows = pl.concat(row_frames).sort("tabela", *KEY) if row_frames else pl.DataFrame(schema=ROW_COLUMNS)
    loose_cells, loose_rows = cells.filter(pl.col("classe") == NO_CAUSE), rows.filter(pl.col("classe") == NO_CAUSE)
    out["sem_causa"] = {"celulas": loose_cells.height, "linhas": loose_rows.height, "exemplos_celulas": loose_cells.head(50).rows(), "exemplos_linhas": loose_rows.head(20).rows()}
    out["ruido_herdado_do_painel"] = cells.filter(pl.col("classe") == "ruido_herdado_do_painel").select("tabela", *KEY, "coluna", "antes", "depois").head(200).rows()
    out["ok"] = (not out["so_na_antiga"] and not out["so_na_nova"] and not out["diferentes"] and not out["iguais_so_no_quadro"]
                 and out.get("manifesto", {}).get("ok", False) and not loose_cells.height
                 and not loose_rows.height and all(not t["colunas_retiradas"] and t["colunas_novas_ok"] for t in out["por_tabela"].values()))
    return out, cells, rows


def baseline() -> dict:
    """A formação da auditoria é a que a viva_20261125_auditoria leu: o painel da B com o sha256 painel_B da comparação versionada da auditoria."""
    recorded = (read_json(OLD_COMPARISON).get("sha256") or {}).get("painel_B")
    found = sha(OLD_FORMATION / "B/resultado" / PANEL_TABLE)
    if not recorded or found != recorded:
        raise SystemExit(f"a formação B da auditoria não é a que a base da auditoria leu: {found} contra {recorded} ({OLD_COMPARISON.name})")
    return {"painel_B_auditoria": found}


def main():
    guard_published()
    approved_preflight()
    release = receipt()
    old_baseline = baseline()
    out = O / "formacao"
    out.mkdir(exist_ok=True)
    for name in ("comparacao.json", "celulas_painel.csv", "celulas_A.csv", "celulas_B.csv", "linhas_A.csv", "linhas_B.csv"):  # um resultado anterior nunca sobrevive
        (out / name).unlink(missing_ok=True)
    panel_sha = sha(PANEL)
    if panel_sha != release["sha256"][PANEL_NAME] or sha(OLD_PANEL) != OLD_PANEL_SHA:
        raise SystemExit("os painéis diferem do recibo da rodada3 ou do sha256 protegido do bloco8_3")
    rules, entries, entry = load_rules(release), withdrawn(), new_entry(release)
    old_panel, new_panel = read_panels()
    out_rows = withdrawn_rows(old_panel.filter(pl.col("company_id") == SMARTFIT), smartfit_lineage(), entries)
    proven, proof_documents = smartfit_proof()
    cells, added, new_keys = panel_cells(old_panel, new_panel, rules, changed_sources(), entry, out_rows, proven)
    cells.write_csv(out / "celulas_painel.csv")
    against = check_against_release(cells, old_panel, new_panel, rules, pl.read_parquet(CHANGES), release, entry)
    unnamed = [c for c in added if rule_files.rule_of(c, rules, "colunas") is None]
    loose = cells.filter(pl.col("classe") == NO_CAUSE)
    painel = {"celulas": cells.height, "por_classe": dict(sorted(cells.group_by("classe").len().iter_rows())),
              "por_regra": dict(sorted(cells.filter(pl.col("regra").is_not_null()).group_by("regra").len().iter_rows())),
              "colunas_novas": added, "colunas_novas_sem_regra": unnamed, "chaves_novas": new_keys.rows(), "linhas_que_liam_versao_retirada": out_rows.rows(),
              "smartfit_documentos_de_prova": sorted(proof_documents), "smartfit_referencias_provadas": proven.rows(),
              "ruido_herdado_do_painel": cells.filter(pl.col("classe") == "ruido_herdado_do_painel").height, "sem_causa": loose.head(50).rows(),
              "contra_o_release": against, "maior_reference_date": [old_panel["reference_date"].max(), new_panel["reference_date"].max()]}
    painel["ok"] = not loose.height and not unnamed and against["ok"]
    documents = pl.read_parquet(DOCUMENTS).filter(pl.col("company_id") == SMARTFIT).select("document_key", "filing_date")
    ctx = {"old_panel_sf": old_panel.filter(pl.col("company_id") == SMARTFIT), "new_panel_sf": new_panel.filter(pl.col("company_id") == SMARTFIT), "documents": documents,
           "entries": entries, "panel_sha": panel_sha, "panel_columns": new_panel.columns, "panel_added": added, "new_panel": new_panel, "cells": cells}
    result = {"painel": painel, "formacao_de_base": old_baseline}
    for run in ("A", "B"):
        result[run], found, rows = compare(run, ctx)
        found.write_csv(out / f"celulas_{run}.csv")
        rows.write_csv(out / f"linhas_{run}.csv")
    result["tudo_ok"] = painel["ok"] and result["A"]["ok"] and result["B"]["ok"]
    result["sha256"] = formation_digests()
    write_json(out / "comparacao.json", result)
    print(json.dumps({"tudo_ok": result["tudo_ok"], "painel": {k: painel[k] for k in ("celulas", "por_classe", "ok")},
                      **{r: {k: result[r][k] for k in ("ok", "sem_causa", "diferentes")} for r in ("A", "B")}}, ensure_ascii=False, default=str)[:6000])
    if not result["tudo_ok"]:
        sys.exit("a formação nova difere da da auditoria além do que o painel da rodada3 explica (formacao/comparacao.json)")


if __name__ == "__main__":
    main()
