"""Piloto da v17: o PIT de 16 companhias com todos os insumos de preparar_v17.py, contra a curadoria e contra o PIT reintegrado da v16.2.

Executar da raiz:
    python data/audits/v17_20261030/piloto_v17.py configurar   # seleção e configurações do piloto em configs/
    sh data/audits/v17_20261030/rodar_piloto_v17.sh > data/audits/v17_20261030/rodar_piloto_v17.log 2>&1
    python data/audits/v17_20261030/piloto_v17.py conferir     # conferencia_piloto_v17.json (depois da rodada; nunca durante)

Camadas do gate, por companhia:
1. simulacao: cada célula de curadoria/escopo/simfinal_<companhia>.json contra o estágio do piloto (current; basic para a variável que só
   existe nele). A simulação rodou sem soma aceita, então esta camada lê o estágio, não o painel reintegrado;
2. valores: os valores previstos no plano da Fase 3, no painel reintegrado;
3. linhas: as variáveis de cada linha de curadoria/escopo/linhas_recuperadas.csv têm de estar preenchidas no painel reintegrado;
4. causas: cada célula que mudou contra a v16.2 tem causa da lista fechada do comparador; "outra" reprova;
5. conta: equity_noncontrolling e equity_controlling contra equity_total, célula por célula;
6. decisoes: cada linha de curadoria/escopo/decisoes.csv das companhias do piloto: o documento da entrada ou a regra aparece na trilha?
Reapresentado (risco 2 da curadoria): reapresentado configurar, sh rodar_piloto_reapresentado_v17.sh e reapresentado conferir: Petz, Locamerica e
Armac contra o reapresentado da v16.2 (conferencia_piloto_reapresentado_v17.json).
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
if not (ROOT / "marketdata").is_dir() or HERE != ROOT / "data/audits/v17_20261030":
    raise SystemExit("execute da raiz do projeto")
EXEC = Path("C:/motor_execucoes/v17_piloto")
V162 = ROOT / "data/audits/v16_2_20261030/pit/reintegrado"
CUR = HERE / "curadoria/escopo"
PILOTO = {"BR_CVM_005380": "Altona", "BR_CVM_022691": "Locamerica", "BR_CVM_025089": "Petz", "BR_CVM_011258": "Telebras", "BR_CVM_005258": "Raia Drogasil",
          "BR_CVM_025690": "Mater Dei", "BR_CVM_026069": "Armac", "BR_CVM_020184": "CCX", "BR_CVM_025232": "Méliuz", "BR_CVM_018368": "Rio Paranapanema",
          "BR_CVM_010960": "Springer", "BR_CVM_006815": "IGB", "BR_CVM_022330": "RJ Capital", "BR_CVM_008656": "Gerdau (GOAU)", "BR_CVM_020575": "JBS", "BR_CVM_014664": "Schulz"}
VALORES = [("BR_CVM_026069", "2022-03-31", "revenue_ttm", 533415000.0), ("BR_CVM_026069", "2022-03-31", "cfo_ttm", -599726000.0), ("BR_CVM_026069", "2022-03-31", "ebit_ttm", 173157000.0),
           ("BR_CVM_018368", "2023-12-31", "assets", 3689053000.0), ("BR_CVM_018368", "2023-12-31", "equity_total", 1822144000.0),
           ("BR_CVM_022691", "2017-06-30", "cfo_ttm", 247234000.0), ("BR_CVM_022691", "2017-09-30", "cfo_ttm", 227522000.0), ("BR_CVM_022691", "2018-03-31", "cfo_ttm", 103334000.0)]
TOLERANCE = 1e-9


def close(a, b):
    return a is not None and b is not None and abs(a - b) <= TOLERANCE * max(abs(a), abs(b), 1.0)


def configurar():
    sel = pl.read_parquet(ROOT / "data/research/round19/selecao_v16.parquet")
    selection = sel.filter(pl.col("company_id").is_in(sorted(PILOTO))).sort("company_id")
    if selection.height != len(PILOTO) or len(PILOTO) != 16:
        raise SystemExit("companhia do piloto fora da seleção v16")
    target = HERE / "piloto_empresas_v17.parquet"
    selection.write_parquet(target)
    cfg = json.loads((HERE / "configs/run_pit_v17.json").read_text("utf8"))
    (HERE / "configs/run_pit_piloto_v17.json").write_text(json.dumps(
        cfg | {"selection": str(target), "output": str(EXEC / "pit/regeneracao")}, ensure_ascii=False, indent=2), encoding="utf8")
    reint = json.loads((HERE / "configs/reintegrar_pit_v17.json").read_text("utf8"))
    reint.update(source_partitions=str(EXEC / "pit/regeneracao/integration_partitions"), output=str(EXEC / "pit/reintegrado"))
    (HERE / "configs/reintegrar_pit_piloto_v17.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"piloto": selection["company_id"].to_list()}))


def stage_values(company):
    """(referência, variável) -> valor nos estágios do piloto, com o current valendo sobre o basic."""
    out = {}
    for stage in ("basic", "current"):
        path = EXEC / "pit/regeneracao" / stage / "companies" / f"{company}.parquet"
        for r in pl.scan_parquet(path).select("reference_date", "variable", "value", "reasons").collect().iter_rows(named=True):
            out[(r["reference_date"], r["variable"])] = r
    return out


def simulacao(company):
    path = CUR / f"simfinal_{company}.json"
    if not path.exists():
        return {"celulas": 0, "iguais": 0, "diferentes": []}
    cells = json.loads(path.read_text("utf8"))
    values, wrong = stage_values(company), []
    for c in cells:
        got = values.get((c["reference_date"], c["variable"]))
        value = got["value"] if got else None
        same = (value is None and c["depois"] is None) or close(value, c["depois"])
        if not same:
            wrong.append({"referencia": c["reference_date"], "variavel": c["variable"], "antes": c["antes"], "simulado": c["depois"], "estagio": value, "razoes": (got or {}).get("reasons")})
    return {"celulas": len(cells), "iguais": len(cells) - len(wrong), "diferentes": wrong}


def valores(wide):
    out = []
    for company, date, variable, expected in VALORES:
        row = wide.filter((pl.col("company_id") == company) & (pl.col("reference_date") == date))
        got = row[variable].item() if row.height else None
        out.append({"companhia": PILOTO[company], "referencia": date, "variavel": variable, "previsto": expected, "obtido": got, "ok": close(got, expected)})
    return out


def linhas(wide, old):
    rows = pl.read_csv(CUR / "linhas_recuperadas.csv", infer_schema_length=0).filter(pl.col("company_id").is_in(sorted(PILOTO)))
    out = []
    for r in rows.iter_rows(named=True):
        new = wide.filter((pl.col("company_id") == r["company_id"]) & (pl.col("reference_date") == r["reference_date"]))
        before = old.filter((pl.col("company_id") == r["company_id"]) & (pl.col("reference_date") == r["reference_date"]))
        for variable in r["mudancas"].split(";"):
            got = new[variable].item() if new.height else None
            was = before[variable].item() if before.height else None
            out.append({"companhia": PILOTO[r["company_id"]], "referencia": r["reference_date"], "variavel": variable, "v16_2": was, "v17": got, "preenchida": got is not None})
    return out


def conta(wide, long):
    """A conta nova contra equity_total. O sentido certo: controladores = total − não controladores, com o sinal que a linha tiver."""
    scope = long.filter(pl.col("variable") == "equity_total").select("company_id", "reference_date", "source_consolidated", "scope_inherited")
    w = wide.select("company_id", "reference_date", "equity_total", "equity_noncontrolling", "equity_controlling", "equity_noncontrolling_gate").join(
        scope, on=["company_id", "reference_date"], validate="1:1")
    t, n, c = pl.col("equity_total"), pl.col("equity_noncontrolling"), pl.col("equity_controlling")
    case = (pl.when(n.is_not_null() & t.is_not_null() & ((c - (t - n)).abs() <= 1.0)).then(pl.lit("consolidado_com_linha_confere"))
            .when(n.is_not_null() & t.is_null() & c.is_null()).then(pl.lit("com_linha_sem_total_na"))
            .when(n.is_null() & ~pl.col("source_consolidated") & t.is_not_null() & ((c - t).abs() <= 1.0)).then(pl.lit("individual_igual_ao_total"))
            .when(n.is_null() & pl.col("source_consolidated") & c.is_null()).then(pl.lit("consolidado_sem_linha_na"))
            .when(n.is_null() & pl.col("source_consolidated") & t.is_not_null() & ((c - t).abs() <= 1.0)).then(pl.lit("linha_individual_por_entrada_de_escopo"))
            .when(n.is_null() & t.is_null() & c.is_null()).then(pl.lit("sem_patrimonio"))
            .otherwise(pl.lit("erro")).alias("caso"))
    w = w.with_columns(case)
    wrong_side = w.filter(n.is_not_null() & c.is_not_null() & (((n > 0) & (c >= t)) | ((n < 0) & (c <= t))))
    gate = w.filter(pl.col("equity_noncontrolling_gate").ne_missing(n))
    nonzero = w.filter(n.is_not_null() & (n != 0)).height
    return {"por_caso": dict(w.group_by("caso").len().sort("caso").iter_rows()), "por_companhia": [
        {"companhia": PILOTO[c_], **dict(g.group_by("caso").len().sort("caso").iter_rows())} for (c_,), g in w.partition_by("company_id", as_dict=True).items()],
        "linhas_com_nao_controladores_diferente_de_zero": nonzero, "direcao_errada": wrong_side.height, "erros": w.filter(pl.col("caso") == "erro").head(20).to_dicts(),
        "gate_diferente_de_equity_noncontrolling": gate.height, "ultrapassa_total": w.filter((c > t) & (n >= 0)).height,
        "negativos_nao_controladores": w.filter(n < 0).select("company_id", "reference_date", "equity_total", "equity_noncontrolling", "equity_controlling").head(10).to_dicts()}, w


def decisoes():
    """Linha por linha: entrada lida (o documento nas hipóteses da trilha) ou regra aplicada (o prefixo do documento na trilha). Uma janela que
    nenhuma célula lê não é erro; fica "nao_lida" para leitura."""
    rows = pl.read_csv(CUR / "decisoes.csv", infer_schema_length=0).filter(pl.col("company_id").is_in(sorted(PILOTO)))
    out = []
    for (company,), group in rows.partition_by("company_id", as_dict=True).items():
        text = []
        for stage in ("basic", "current"):
            frame = pl.scan_parquet(EXEC / "pit/regeneracao" / stage / "companies" / f"{company}.parquet").select("hypotheses_json", "calculation_json").collect()
            text += [x for c in frame.columns for x in frame[c].unique().drop_nulls().to_list()]
        blob = "\n".join(text)
        for r in group.iter_rows(named=True):
            doc = (r["document_key"] or "").rsplit("|", 1)[-1]
            if r["decisao"] == "entrada" and r["categoria"] == "regra_fator_escala":
                seen = f"-SCALE-{doc}-" in blob
            elif r["decisao"] == "entrada":
                seen = f"|{doc}" in blob
            elif r["decisao"] == "regra_zero":
                seen = f"MECHANICAL_ZERO_WINDOW_{doc}_" in blob
            else:
                seen = None
            out.append({"companhia": PILOTO[company], "documento": doc, "decisao": r["decisao"], "categoria": r["categoria"], "na_trilha": seen,
                        "situacao": {True: "lida", False: "nao_lida", None: "sem_efeito_esperado"}[seen]})
    return out


def causas(refs, cmp):
    frames, only_a, only_b = [], 0, 0
    long_a, long_b = V162 / "analytical_long.parquet", EXEC / "pit/reintegrado/analytical_long.parquet"
    for company in sorted(PILOTO):
        d, oa, ob = cmp.compare_company(company, V162 / "analytical_wide.parquet", EXEC / "pit/reintegrado/analytical_wide.parquet", long_a, long_b, refs)
        only_a, only_b = only_a + oa, only_b + ob
        if d is not None:
            frames.append(d)
    gone, extra = cmp.columns(V162 / "analytical_wide.parquet", EXEC / "pit/reintegrado/analytical_wide.parquet")
    a_rows = pl.scan_parquet(V162 / "analytical_wide.parquet").filter(pl.col("company_id").is_in(sorted(PILOTO))).select(pl.len()).collect().item()
    b_rows = pl.scan_parquet(EXEC / "pit/reintegrado/analytical_wide.parquet").select(pl.len()).collect().item()
    return cmp.summarize(frames, only_a, only_b, a_rows, b_rows, gone, extra, EXEC / "pit/reintegrado/analytical_wide.parquet")


def conferir():
    import importlib.util
    spec = importlib.util.spec_from_file_location("comparar_v17", HERE / "comparar_v17_v16_2.py")
    cmp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cmp)
    refs = cmp.references()
    cols = ["company_id", "reference_date"]
    wide = pl.read_parquet(EXEC / "pit/reintegrado/analytical_wide.parquet").with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    old = pl.scan_parquet(V162 / "analytical_wide.parquet").filter(pl.col("company_id").is_in(sorted(PILOTO))).collect().with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    long = pl.scan_parquet(EXEC / "pit/reintegrado/analytical_long.parquet").filter(pl.col("variable") == "equity_total").select(
        cols + ["variable", "source_consolidated", "scope_inherited"]).collect().with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    d, v, resumo = causas(refs, cmp)
    d.sort("company_id", "reference_date", "variable").write_parquet(HERE / "piloto_celulas_v17.parquet")
    equity, w = conta(wide, long)
    rio = w.filter((pl.col("company_id") == "BR_CVM_018368") & (pl.col("reference_date") == "2023-12-31")).to_dicts()
    result = {"companhias": PILOTO, "simulacao": {PILOTO[c]: simulacao(c) for c in sorted(PILOTO)}, "valores": valores(wide), "linhas": linhas(wide, old), "causas": resumo, "conta": equity, "rio_2023_12": rio, "decisoes": decisoes()}
    cells = v.group_by("company_id", "variable", "causa", "sentido").len().sort("company_id", "variable").to_dicts()
    result["causas_por_companhia"] = [{"companhia": PILOTO[r["company_id"]], **{k: r[k] for k in ("variable", "causa", "sentido", "len")}} for r in cells]
    result["veredito"] = {
        "valores": all(r["ok"] for r in result["valores"]), "linhas": all(r["preenchida"] for r in result["linhas"]),
        "simulacao_diferencas": sum(len(s["diferentes"]) for s in result["simulacao"].values()), "outra": resumo["outra"], "fora_da_lista": resumo["fora_da_lista"],
        "observacoes_novas_ou_perdidas": resumo["observacoes_so_em_A"] + resumo["observacoes_so_em_B"], "colunas": [resumo["colunas_so_em_A"], resumo["colunas_novas_fora_da_lista"]],
        "conta_erros": equity["por_caso"].get("erro", 0), "conta_direcao_errada": equity["direcao_errada"], "gate_diferente": equity["gate_diferente_de_equity_noncontrolling"]}
    (HERE / "conferencia_piloto_v17.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(result["veredito"], ensure_ascii=False, default=str))


REAPRESENTADO = {"BR_CVM_025089": "Petz", "BR_CVM_022691": "Locamerica", "BR_CVM_026069": "Armac"}


def reapresentado_configurar():
    sel = pl.read_parquet(ROOT / "data/research/round19/selecao_v16.parquet")
    target = HERE / "piloto_reapresentado_empresas_v17.parquet"
    sel.filter(pl.col("company_id").is_in(sorted(REAPRESENTADO))).sort("company_id").write_parquet(target)
    cfg = json.loads((HERE / "configs/run_restated_v17.json").read_text("utf8"))
    (HERE / "configs/run_restated_piloto_v17.json").write_text(json.dumps(
        cfg | {"selection": str(target), "output": str(EXEC / "restated/regeneracao")}, ensure_ascii=False, indent=2), encoding="utf8")
    reint = json.loads((HERE / "configs/reintegrar_restated_v17.json").read_text("utf8"))
    reint.update(source_partitions=str(EXEC / "restated/regeneracao/integration_partitions"), output=str(EXEC / "restated/reintegrado"))
    (HERE / "configs/reintegrar_restated_piloto_v17.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")


def reapresentado_conferir():
    import importlib.util
    spec = importlib.util.spec_from_file_location("comparar_v17", HERE / "comparar_v17_v16_2.py")
    cmp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cmp)
    refs = cmp.references()
    a, b = ROOT / "data/audits/v16_2_20261030/restated/reintegrado", EXEC / "restated/reintegrado"
    frames, only = [], 0
    for company in sorted(REAPRESENTADO):
        d, oa, ob = cmp.compare_company(company, a / "analytical_wide.parquet", b / "analytical_wide.parquet", a / "analytical_long.parquet", b / "analytical_long.parquet", refs)
        only += oa + ob
        if d is not None:
            frames.append(d)
    gone, extra = cmp.columns(a / "analytical_wide.parquet", b / "analytical_wide.parquet")
    d, v, resumo = cmp.summarize(frames, 0, only, 0, 0, gone, extra, b / "analytical_wide.parquet")
    wide = pl.read_parquet(b / "analytical_wide.parquet")
    old = pl.scan_parquet(a / "analytical_wide.parquet").filter(pl.col("company_id").is_in(sorted(REAPRESENTADO))).collect()
    pick = lambda f: f.filter((pl.col("company_id") == "BR_CVM_025089") & (pl.col("reference_date").cast(pl.String).str.slice(0, 10) == "2021-09-30"))["cfo_ttm"].to_list()
    result = {"resumo": resumo, "petz_3t21_cfo_ttm": {"v16_2": pick(old), "v17": pick(wide)},
              "conta": wide.select(pl.col("equity_controlling").is_not_null().sum().alias("equity_controlling"), pl.col("equity_noncontrolling").is_not_null().sum().alias("equity_noncontrolling"), pl.len().alias("linhas")).to_dicts()[0],
              "direcao_errada": wide.filter((pl.col("equity_noncontrolling") > 0) & (pl.col("equity_controlling") >= pl.col("equity_total"))).height}
    (HERE / "conferencia_piloto_reapresentado_v17.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: result[k] for k in ("petz_3t21_cfo_ttm", "conta", "direcao_errada")}, ensure_ascii=False), json.dumps({k: resumo[k] for k in ("outra", "por_causa", "observacoes_so_em_B", "colunas_so_em_A", "colunas_novas_fora_da_lista")}, ensure_ascii=False))


if __name__ == "__main__":
    if sys.argv[1] == "reapresentado":
        {"configurar": reapresentado_configurar, "conferir": reapresentado_conferir}[sys.argv[2]]()
    else:
        {"configurar": configurar, "conferir": conferir}[sys.argv[1]]()
