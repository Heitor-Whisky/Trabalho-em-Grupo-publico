"""Listas de chaves dos três cenários de sensibilidade na formação v12.1 (cópia de data/audits/didatico_v12_20261017/cenarios/
montar_cenarios_v12.py, sem mudança de regra; executada com a formação e os volumes da v12.1 e a entrega da base v12, saídas nesta pasta):
    python data/audits/didatico_v12_1_20261017/cenarios/montar_cenarios_v12_1.py data/audits/formacao_v12_1_20261017/resultado data/audits/formacao_v12_1_20261017/volumes_liquidez_v12_1.parquet data/exports/mestrado_didatico_v12_20261017

Texto original:
Listas de chaves dos três cenários de sensibilidade na formação v12 (cópia de data/audits/formacao_v12_20261017/pendencias/
cenarios_sensibilidade/montar_cenarios.py, sem mudança de regra; executada com a formação e os volumes da v12, saídas nesta pasta).

Origem: as pendências de docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md (plano v12, fase 3, item 3).

Executar da raiz (P314, PYTHONUTF8=1):
    python data/audits/formacao_v12_20261017/pendencias/cenarios_sensibilidade/montar_cenarios.py [formacao] [volumes] [base]
Padrão: formação v11.2 (data/audits/formacao_v11_2_20261005/resultado), volumes da liquidez v11.2 (COTAHIST, mercado 010, BDI v2, por
provider_symbol e linhagem) e entrega didática v11.4. Para a v12, rodar de novo com a formação, os volumes e a entrega da fase 4/5: as
chaves do E14 dependem da formação; as do E10/E17c e da Azul são fixas.

Cenários:
1. E14, regra completa (a + b): a parte (a), presença da liquidez pela COTAHIST, já está na formação desde a v11
   (inputs.liquidity_volumes). Falta a parte (b): negócio nas pontas da janela pela COTAHIST, e não pelo volume do Yahoo. Para as
   janelas do Yahoo sem correção, a ponta conta como negociada quando a COTAHIST tem quantidade > 0 no pregão (mesma tabela de volumes
   da liquidez). Janelas da série B3 e janelas corrigidas ficam como estão (o volume delas já é da B3). Saída: as linhas que entram e
   as que saem da base, e a marca ponta_sem_negocio_cotahist (linhas com retorno e alguma ponta sem negócio pela regra completa).
2. Direito no preço mínimo com banda até 1 pp: os 12 casos da ressalva (b) da verificação do E10 (9) e do E17c (3), deduplicados
   contra as 22 linhas "mantido com alerta: direito no piso" do resultado.json do E10, que são outra população (banda > 1 pp).
3. Azul 30/09/2025 (−92,62%): janela suspensa pelo E09; o cenário registrado é incluí-la com o retorno só de preço.
Saídas nesta pasta: e14_regra_completa_linhas.csv, marcas_cenarios.csv, direito_no_piso.csv, direito_no_piso_22_resultado_e10.csv,
azul_20250930.csv e resultado.json. Não usa a rede; só leitura fora desta pasta.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
args = sys.argv[1:]
FORMATION = ROOT / (args[0] if len(args) > 0 else "data/audits/formacao_v11_2_20261005/resultado")
VOLUMES = ROOT / (args[1] if len(args) > 1 else "data/audits/formacao_v11_2_20261005/volumes_liquidez_v11_2.parquet")
EXPORT = ROOT / (args[2] if len(args) > 2 else "data/exports/mestrado_didatico_v11_4_20261016")
E10 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos"
E17C = ROOT / "data/audits/revisao_v11_1_20261004/evidencias/E17c_subscricoes_auditoria"
E14 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo"
E09 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul"
KEY = ["company_id", "formation_date"]
YAHOO = "yahoo_chart_adjusted_close"
# Ressalva (b) da verificação do E10 (parecer, item 7): "as 9 corrigir com direito no piso e banda até 1 pp".
E10_RESSALVA_B = ["BR_CVM_011312|2018-09-30", "BR_CVM_018414|2015-03-31", "BR_CVM_019569|2014-03-31", "BR_CVM_019569|2022-03-31",
                  "BR_CVM_019569|2023-06-30", "BR_CVM_020354|2014-09-30", "BR_CVM_021482|2013-09-30", "BR_CVM_022500|2014-03-31",
                  "BR_CVM_027740|2021-09-30"]
AZUL = ("BR_CVM_024112", date(2025, 9, 30))


def keyed(frame, column="formation_date"):
    return frame.with_columns(pl.col(column).cast(pl.Date).alias("formation_date") if column != "formation_date" else pl.col(column).cast(pl.Date))


def load():
    returns = (pl.scan_parquet(FORMATION / "retornos_formacao.parquet").filter(pl.col("horizon_months") == 3)
               .select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj", "return_status", "entry_traded", "exit_traded",
                              "technical_available", "entry_price_source", "entry_close", "exit_close", "return_correction_type", "return_suspension"])
               .collect())
    audit = (pl.scan_parquet(EXPORT / "observacoes_auditadas.parquet").select("company_id", "signal_date", "exclusion_reasons", "primary_exclusion")
             .collect().pipe(keyed, "signal_date").drop("signal_date"))
    base = pl.scan_parquet(EXPORT / "base_principal.parquet").select(KEY + ["return_future_pct"]).collect().pipe(keyed)
    return returns, audit, base


def e14(returns, audit, base):
    """Parte (b) do E14 sobre a formação: negócio nas pontas pela COTAHIST nas janelas do Yahoo sem correção."""
    w = returns.filter(pl.col("return_yahoo_adj").is_not_null())
    symbols = w["provider_symbol"].unique().to_list()
    vol = (pl.scan_parquet(VOLUMES).filter(pl.col("provider_symbol").is_in(symbols)).select("provider_symbol", "date", "quantity").collect()
           .group_by("provider_symbol", "date").agg((pl.col("quantity") > 0).any().alias("_q")))
    for end in ["entry", "exit"]:
        w = w.join(vol.rename({"date": end, "_q": f"{end}_negocio_cotahist"}), on=["provider_symbol", end], how="left").with_columns(
            pl.col(f"{end}_negocio_cotahist").fill_null(False))
    rule = (pl.col("entry_price_source") == YAHOO) & pl.col("return_correction_type").is_null()
    w = w.with_columns(*[pl.when(rule).then(pl.col(f"{e}_negocio_cotahist")).otherwise(pl.col(f"{e}_traded")).alias(f"{e}_regra_completa")
                         for e in ["entry", "exit"]])
    w = w.with_columns((~(pl.col("entry_regra_completa") & pl.col("exit_regra_completa"))).alias("ponta_sem_negocio_cotahist"),
                       (pl.col("entry_traded") & pl.col("exit_traded")).alias("pontas_principal"))
    a = audit.with_columns(pl.col("exclusion_reasons").list.join(";").alias("motivos"),
                           pl.col("exclusion_reasons").list.set_difference(["endpoint_not_observed"]).list.len().alias("_outros"))
    x = w.join(a.select(KEY + ["motivos", "_outros", "primary_exclusion"]), on=KEY, how="left").join(
        base.select(KEY).with_columns(pl.lit(True).alias("in_base_v11_4")), on=KEY, how="left").with_columns(pl.col("in_base_v11_4").fill_null(False))
    gains = x.filter(~pl.col("pontas_principal") & ~pl.col("ponta_sem_negocio_cotahist") & (pl.col("_outros") == 0)).with_columns(pl.lit("entra").alias("efeito"))
    losses = x.filter(pl.col("in_base_v11_4") & pl.col("ponta_sem_negocio_cotahist")).with_columns(pl.lit("sai").alias("efeito"))
    changed = (pl.concat([gains, losses]).with_columns((pl.col("return_yahoo_adj") * 100).alias("retorno_pct"))
               .select(KEY + ["efeito", "provider_symbol", "entry", "exit", "entry_traded", "exit_traded", "entry_negocio_cotahist", "exit_negocio_cotahist",
                              "retorno_pct", "return_status", "motivos", "in_base_v11_4"]).rename(
                   {"entry_traded": "entry_volume_yahoo", "exit_traded": "exit_volume_yahoo"}).sort(KEY))
    only_endpoint = a.filter(pl.col("exclusion_reasons").list.len().gt(0) & (pl.col("_outros") == 0)).height
    yahoo_missing = x.filter(~pl.col("pontas_principal") & rule)
    stats = {"janelas_com_retorno": w.height, "janelas_yahoo_sem_correcao": w.filter(rule).height,
             "janelas_yahoo_sem_volume_numa_ponta": yahoo_missing.height,
             "dessas_com_negocio_cotahist_nas_duas": yahoo_missing.filter(~pl.col("ponta_sem_negocio_cotahist")).height,
             "linhas_fora_so_por_ponta_v11_4": only_endpoint,
             "entram": gains.height, "saem": losses.height, "companhias_afetadas": changed["company_id"].n_unique(),
             "base_v11_4": base.height, "base_cenario": base.height + gains.height - losses.height,
             "marca_ponta_sem_negocio_cotahist": w.filter(pl.col("ponta_sem_negocio_cotahist")).height}
    marks = w.filter(pl.col("ponta_sem_negocio_cotahist")).select(KEY + ["ponta_sem_negocio_cotahist"])
    return changed, marks, stats


def piso(returns, base):
    """Os 12 casos de direito no preço mínimo com banda até 1 pp e, à parte, as 22 linhas do resultado.json do E10."""
    rec = pl.read_csv(E10 / "reconstrucoes.csv", infer_schema_length=0).with_columns((pl.col("company_id") + "|" + pl.col("formation_date")).alias("k"))
    nine = rec.filter(pl.col("k").is_in(E10_RESSALVA_B)).select(
        "company_id", "formation_date", pl.lit("E10_verificacao_ressalva_b").alias("origem"), pl.col("banda_um_tick_pp").cast(pl.Float64),
        (pl.col("direito_no_piso") == "true").alias("direito_no_piso"), "ticker", pl.col("direitos").alias("direito"), pl.col("decisao").alias("decisao_tema"))
    if nine.height != 9 or nine["banda_um_tick_pp"].max() > 1 or nine["direito_no_piso"].any():
        raise ValueError("ressalva (b) do E10: esperava 9 corrigir com banda até 1 pp fora da marca de piso")
    e = pl.read_csv(E17C / "decisoes.csv", infer_schema_length=0).filter(pl.col("direito_no_preco_minimo") == "true")
    e = e.filter(pl.col("banda_um_tick_pp").cast(pl.Float64) <= 1).select(
        "company_id", "formation_date", (pl.lit("E17c_") + pl.col("id")).alias("origem"), pl.col("banda_um_tick_pp").cast(pl.Float64),
        (pl.col("direito_no_piso") == "true").alias("direito_no_piso"), "ticker", pl.col("ticker_direito").alias("direito"), pl.col("decisao").alias("decisao_tema"))
    if e.height != 3:
        raise ValueError("E17c: esperava 3 casos de preço mínimo com banda até 1 pp")
    twelve = pl.concat([nine, e]).with_columns(pl.col("formation_date").str.to_date())
    if twelve.select(KEY).is_duplicated().any():
        raise ValueError("chave repetida nos 12")
    r = returns.select(KEY + [pl.col("return_correction_type").alias("correcao_tipo_formacao"), pl.col("return_status").alias("status_formacao"),
                              (pl.col("return_yahoo_adj") * 100).alias("retorno_formacao_pct")])
    inb = base.select(KEY).with_columns(pl.lit(True).alias("in_base_v11_4"))
    twelve = twelve.join(r, on=KEY, how="left").join(inb, on=KEY, how="left").with_columns(pl.col("in_base_v11_4").fill_null(False)).sort(KEY)
    res = json.loads((E10 / "resultado.json").read_text("utf8"))
    rows = []
    for it in res["itens"]:
        v = it.get("valor_proposto") or ""
        if "direito no piso" in v:
            m = re.search(r"limite superior com o direito a um tique: (-?[\d.,]+)%", v)
            rows.append({"company_id": it["company_id"], "formation_date": it["data_formacao"], "id_e10": it["id"], "decisao_e10": it["decisao"],
                         "valor_proposto": v, "limite_superior_um_tique_pct": float(m.group(1).replace(".", "").replace(",", ".")) if m else None})
    t22 = pl.DataFrame(rows).with_columns(pl.col("formation_date").str.to_date())
    t22 = (t22.join(rec.select("company_id", pl.col("formation_date").str.to_date(), pl.col("banda_um_tick_pp").cast(pl.Float64),
                               (pl.col("direito_no_piso") == "true").alias("direito_no_piso")), on=KEY, how="left")
           .join(r, on=KEY, how="left").join(inb, on=KEY, how="left").with_columns(pl.col("in_base_v11_4").fill_null(False)).sort(KEY))
    overlap = t22.join(twelve, on=KEY, how="semi").height
    return twelve, t22, overlap


def azul(returns, audit, base):
    c, d = AZUL
    r = returns.filter((pl.col("company_id") == c) & (pl.col("formation_date") == d))
    a = audit.filter((pl.col("company_id") == c) & (pl.col("formation_date") == d))
    vol = (pl.scan_parquet(VOLUMES).filter((pl.col("provider_symbol") == r["provider_symbol"][0]) & pl.col("date").is_in([r["entry"][0], r["exit"][0]]))
           .select("date", "quantity", "source_ticker", "bdi_code").collect().sort("date"))
    price_only = r["exit_close"][0] / r["entry_close"][0] - 1
    row = {"company_id": c, "formation_date": d, "provider_symbol": r["provider_symbol"][0], "entry": r["entry"][0], "exit": r["exit"][0],
           "entry_close": r["entry_close"][0], "exit_close": r["exit_close"][0], "retorno_so_preco_pct": round(price_only * 100, 4),
           "status_formacao": r["return_status"][0], "correcao_tipo_formacao": r["return_correction_type"][0],
           "motivos_v11_4": ";".join(a["exclusion_reasons"][0]), "in_base_v11_4": base.filter((pl.col("company_id") == c) & (pl.col("formation_date") == d)).height > 0,
           "negocio_b3_entrada": f"{vol['source_ticker'][0]} qtd {vol['quantity'][0]} BDI {vol['bdi_code'][0]}",
           "negocio_b3_saida": f"{vol['source_ticker'][1]} qtd {vol['quantity'][1]} BDI {vol['bdi_code'][1]}",
           "cenario": "incluir_azul_20250930",
           "motivo": ("E09: janela suspensa (oferta com prioridade não negociável, até 478,627089 PN por PN a R$ 0,01014509; junção AZUL4->AZUL54 "
                      "de 23/12/2025 com ln −0,868 > 0,3). Sensibilidade registrada (decisão do usuário): incluir com o retorno só de preço, "
                      "1,22 -> 0,09 por ação original da cadeia, porque a B3 não ajusta o preço.")}
    if not (abs(row["retorno_so_preco_pct"] + 92.623) < 0.001 and row["status_formacao"] == "suspended_by_review" and not row["in_base_v11_4"]):
        raise ValueError(f"Azul 30/09/2025 diferente do esperado: {row}")
    return pl.DataFrame([row])


def main():
    returns, audit, base = load()
    changed, e14_marks, e14_stats = e14(returns, audit, base)
    twelve, t22, overlap = piso(returns, base)
    az = azul(returns, audit, base)
    changed.write_csv(O / "e14_regra_completa_linhas.csv")
    marks = (pl.concat([e14_marks, twelve.select(KEY).with_columns(pl.lit(True).alias("direito_no_preco_minimo_ate_1pp"))], how="diagonal")
             .group_by(KEY).agg(pl.col("ponta_sem_negocio_cotahist").any(), pl.col("direito_no_preco_minimo_ate_1pp").any())
             .with_columns(pl.col("ponta_sem_negocio_cotahist").fill_null(False), pl.col("direito_no_preco_minimo_ate_1pp").fill_null(False)).sort(KEY))
    marks.write_csv(O / "marcas_cenarios.csv")
    twelve.select(["company_id", "formation_date", "origem", "banda_um_tick_pp", "direito_no_piso", "in_base_v11_4", "ticker", "direito", "decisao_tema",
                   "correcao_tipo_formacao", "status_formacao", "retorno_formacao_pct"]).write_csv(O / "direito_no_piso.csv")
    t22.write_csv(O / "direito_no_piso_22_resultado_e10.csv")
    az.write_csv(O / "azul_20250930.csv")
    e14_ref = json.loads((E14 / "resultado.json").read_text("utf8"))["itens"]
    ref = next(i for i in e14_ref if i["item"] == "base_v9")["numeros"]
    result = {
        "tema": "Cenários de sensibilidade pendentes: E14 regra completa, direito no preço mínimo com banda até 1 pp, Azul 30/09/2025",
        "insumos": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [FORMATION / "retornos_formacao.parquet", VOLUMES,
                    EXPORT / "observacoes_auditadas.parquet", EXPORT / "base_principal.parquet", E10 / "reconstrucoes.csv", E10 / "resultado.json",
                    E17C / "decisoes.csv"]},
        "e14_regra_completa": {
            "origem_8886_8827": {"medido_contra": "formação v9 congelada (base 8.679)", "so_a_v2": ref["so_a_v2"]["incluidas"],
                                 "a_mais_b_v2": ref["a_mais_b"]["v2_todas"]["incluidas"],
                                 "explicacao": "8.827 = só (a), presença da liquidez pela COTAHIST, BDI v2, adotada na v11. 8.886 = (a) + (b), também o negócio nas "
                                               "pontas pela COTAHIST. Os +59 vêm de (b) sobre as linhas que (a) acrescenta (58 linhas acrescentadas com ponta que só "
                                               "a COTAHIST valida) e das 9 de (b) sozinha. A lista por linha da variante v2 não foi gravada pelo E14 "
                                               "(só a contagem em variantes_bdi_regra_completa); ela também não serve à v12, porque é relativa à v9."},
            "sobre_a_formacao": e14_stats,
            "conferencia": "sem_exigencia_negociacao_nos_extremos da v11.4 = 9.308 = 9.211 + 97 (linhas fora só pela ponta): toda linha que falha só na "
                           "ponta entra quando a exigência cai; as que entram são subconjunto das 97. repeated_investment_window e another_signal_in_quarter "
                           "removem 0 linhas na v11.4 (filtros_perdas.csv): sem cascata.",
            "mecanismo": "Cenário sobre a base, sem formação alternativa: inputs.row_flags com a coluna ponta_sem_negocio_cotahist e uma entrada de "
                         "sensitivity_scenarios ['regra_completa_cotahist', {'require_endpoints_observed': false, 'exclusion_flags': [{'column': "
                         "'ponta_sem_negocio_cotahist', 'code': 'ponta_sem_negocio_cotahist', 'return_dependent': true, 'explanation': 'Ponta da janela sem "
                         "negócio na COTAHIST (regra completa do E14)'}]}]. A configuração v11.4 não tem exclusion_flags no topo, então o patch não apaga nada. "
                         "Alternativa equivalente: endpoint_observed_columns apontando para colunas completas entry/exit_regra_completa (arquivo denso).",
        },
        "direito_no_preco_minimo_ate_1pp": {
            "chaves": twelve.height, "na_base_v11_4": int(twelve["in_base_v11_4"].sum()),
            "com_tique_no_retorno_usado": int(twelve["correcao_tipo_formacao"].is_not_null().sum()),
            "deduplicacao": "As 22 ocorrências do resultado.json do E10 ('mantido com alerta: direito no piso') e os 12 casos são populações diferentes, "
                            f"sem chave em comum ({overlap} em comum). As 22 têm banda > 1 pp (piso censurado); a verificação do E10 as refutou (ressalva a) "
                            "e a v11 as suspendeu. Os 12 são a ressalva (b): 9 corrigir do E10 com o direito a R$ 0,01 e banda até 1 pp, mais E17c-09, -10 e -11.",
            "as_22_na_base_v11_4": int(t22["in_base_v11_4"].sum()), "as_22_status_formacao": dict(t22.group_by("status_formacao").len().iter_rows()),
            "mecanismo": "inputs.row_flags, coluna direito_no_preco_minimo_ate_1pp, e scenario_flags ['sem_direito_no_preco_minimo', "
                         "'direito_no_preco_minimo_ate_1pp', 'Sem as janelas de subscrição em que o direito fecha no preço mínimo com banda de um tique até 1 pp "
                         "(ressalva b do E10 e E17c)'], como sem_subscricoes_incertas.",
        },
        "azul_20250930": {
            "chave": f"{AZUL[0]}|{AZUL[1]}", "na_base_v11_4": False, "retorno_so_preco_pct": az["retorno_so_preco_pct"][0],
            "direcao": "incluir (a janela está suspensa na principal); um cenário que a retire não muda nada",
            "mecanismo": "Nenhum mecanismo atual serve: extra_row_scenarios só tem delisting e e10_bounds, e e10_rows exige suspensão com evidência 'E10' "
                         "e linha em reconstrucoes.csv (a da Azul é 'E09'). Fase 5: estender extra_row_scenarios com linhas de retorno fixo (insumo "
                         "com company_id, formation_date, return_pct e nota), ou reverter o E09 com uma correção documental e usar scenario_flags "
                         "sem_azul_20250930 (muda a principal, contra a decisão registrada).",
        },
        "usou_rede": False, "code": compute_file_sha256(Path(__file__)),
    }
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("insumos",)}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
