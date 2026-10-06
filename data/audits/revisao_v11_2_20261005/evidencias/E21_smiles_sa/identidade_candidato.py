"""E21: identidade da Smiles S.A. ORIGINAL (CVM 23140) e o candidato de instrumento SMLE3 montado à mão.

Executar da raiz do projeto (depois de documentos.py):
  python data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/identidade_candidato.py
Insumos (somente leitura): cadastro da CVM de 04/10/2026 guardado na E11
(data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts/fontes/cad_cia_aberta_20261004.csv, ';' latin-1), a
COTAHIST à vista da v11 (data/research/cotahist_vista_v11_20261004/anos/*.parquet), os candidatos da formação v11.1
(data/audits/formacao_v11_1_20261004/candidatos_formacao_v11_1.csv), os descartes da v11, as séries B3 já construídas e os textos
dos fatos relevantes da reorganização (textos/).
Saídas: identidade.json (as chaves nome_empresarial, setor_atividade_cvm e data_registro_cvm são lidas por
data/audits/v11_2_20261005/montar_universo_v11_2.py), candidato_smle3.csv (esquema exato de candidatos_formacao_v11_1.csv),
colisoes_candidato.json e fontes_locais.json (insumos locais com sha256).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.instrument_candidates import candidate_instrument_id
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CAD = ROOT / "data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts/fontes/cad_cia_aberta_20261004.csv"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004"
CANDIDATES = ROOT / "data/audits/formacao_v11_1_20261004/candidatos_formacao_v11_1.csv"
DISCARDED = ROOT / "data/audits/formacao_v11_20261004/candidatos/descartados_v11.csv"
BASE = ROOT / "data/exports/mestrado_didatico_v11_1_20261004/base_principal.parquet"
SERIES = sorted((ROOT / "data/research").glob("serie_b3_*/series_b3.parquet"))
COMPANY, TICKER, ISIN, CNPJ = "BR_CVM_023140", "SMLE3", "BRSMLEACNOR1", "15.912.764/0001-20"
FINANCIAL = ("Bancos", "Intermediação Financeira", "Seguradoras", "Arrendamento", "Securitização", "Emp. Adm. Part.", "Bolsa")


def main():
    cad = pl.read_csv(CAD, separator=";", encoding="latin1", infer_schema_length=0)
    rows = {r["CD_CVM"].lstrip("0"): r for r in cad.filter(pl.col("CNPJ_CIA").is_in([CNPJ, "05.730.375/0001-20"])).iter_rows(named=True)}
    s, f = rows["23140"], rows["24252"]
    if s["CNPJ_CIA"] != CNPJ:
        raise SystemExit("CNPJ da 23140 diverge")
    sector_financial = any(k.lower() in (s["SETOR_ATIV"] or "").lower() for k in FINANCIAL)
    bars = (pl.scan_parquet(VISTA / "anos" / "*.parquet").filter(pl.col("isin") == ISIN).select(
        "date", "ticker", "bdi_code", "market_type_code", "short_name", "share_spec", "quantity", "trades_count").collect().sort("date"))
    if set(bars["ticker"].unique().to_list()) != {TICKER} or set(bars["market_type_code"].unique().to_list()) != {"010"} or bars["date"].is_duplicated().any():
        raise SystemExit("ISIN do SMLE3 com outro código, outro mercado ou pregão duplicado")
    other = pl.scan_parquet(VISTA / "anos" / "*.parquet").filter((pl.col("ticker") == TICKER) & (pl.col("isin") != ISIN)).select(pl.len()).collect().item()
    if other:
        raise SystemExit(f"{other} pregões do SMLE3 com outro ISIN")
    first, last = bars["date"].min(), bars["date"].max()
    smls = pl.scan_parquet(VISTA / "anos" / "*.parquet").filter(pl.col("ticker") == "SMLS3").select(pl.col("date").min().alias("a"), pl.col("isin").first().alias("isin")).collect().row(0, named=True)
    base = pl.scan_parquet(BASE).filter(pl.col("company_id").is_in(["BR_CVM_024252", COMPANY])).select("company_id", "formation_date", "ticker").collect()
    in_window = base.filter((pl.col("company_id") == "BR_CVM_024252") & pl.col("formation_date").cast(pl.Date).is_between(pl.date(2015, 6, 30), pl.date(2017, 6, 30)))
    identity = {
        "company_id": COMPANY, "codigo_cvm": "023140", "cnpj": CNPJ, "cnpj_digits": CNPJ.replace(".", "").replace("/", "").replace("-", ""),
        "nome_empresarial": s["DENOM_SOCIAL"], "denominacao_comercial": s["DENOM_COMERC"] or None,
        "data_registro_cvm": s["DT_REG"], "data_constituicao": s["DT_CONST"], "data_cancelamento_cvm": s["DT_CANCEL"], "motivo_cancelamento": s["MOTIVO_CANCEL"],
        "situacao_registro_cvm": s["SIT"], "data_inicio_situacao": s["DT_INI_SIT"], "categoria_registro": s["CATEG_REG"], "tipo_mercado": s["TP_MERC"],
        "situacao_emissor": s["SIT_EMISSOR"], "setor_atividade_cvm": s["SETOR_ATIV"], "setor_financeiro": sector_financial,
        "controle_acionario": s["CONTROLE_ACIONARIO"], "auditor": s["AUDITOR"], "fonte_cadastro": str(CAD.relative_to(ROOT)).replace("\\", "/"),
        "fonte_cadastro_sha256": compute_file_sha256(CAD),
        "instrumento": {"ticker": TICKER, "isin": ISIN, "especificacao": sorted(bars["share_spec"].str.split(" ").list.first().unique().to_list()),
                        "segmento": "Novo Mercado (NM na especificação da COTAHIST)", "nome_pregao_cotahist": sorted(bars["short_name"].unique().to_list()),
                        "primeiro_pregao": first, "ultimo_pregao": last, "pregoes": bars.height, "bdi": sorted(bars["bdi_code"].unique().to_list()),
                        "pregoes_do_codigo_com_outro_isin": other},
        "sucessora": {"company_id": "BR_CVM_024252", "codigo_cvm": "024252", "cnpj": f["CNPJ_CIA"], "nome_empresarial": f["DENOM_SOCIAL"],
                      "denominacao_anterior": "Webjet Participações S.A. (fatos relevantes de 06/06/2017 e 01/07/2017)",
                      "data_constituicao": f["DT_CONST"], "data_registro_cvm": f["DT_REG"], "data_cancelamento_cvm": f["DT_CANCEL"],
                      "motivo_cancelamento": f["MOTIVO_CANCEL"], "setor_atividade_cvm": f["SETOR_ATIV"], "ticker": "SMLS3", "isin": smls["isin"],
                      "primeiro_pregao_smls3": smls["a"]},
        "reorganizacao_2017": {
            "operacao": "incorporação da Smiles S.A. (023140, incorporada, extinta) pela Webjet Participações S.A., renomeada Smiles Fidelidade S.A. "
                        "(024252, incorporadora), subsidiária integral da GOL Linhas Aéreas S.A.; objetivo declarado: aproveitar prejuízos fiscais acumulados do Grupo GOL",
            "quem_incorporou_quem": "a Smiles Fidelidade (024252, ex-Webjet Participações) incorporou a Smiles S.A. (023140)",
            "datas": {"rca_e_fato_relevante_proposta": "2017-06-06", "fato_relevante_relacao_de_troca": "2017-06-09",
                      "age_smiles_sa_aprovacao": "2017-06-30", "age_incorporadora_eficacia": "2017-07-01",
                      "cancelamento_registro_023140": s["DT_CANCEL"], "fim_prazo_retirada": "2017-08-03 (nenhum acionista exerceu, FR de 04/08/2017)",
                      "listagem_novo_mercado_024252": "2017-09-27", "registro_cvm_024252": f["DT_REG"],
                      "ultimo_pregao_smle3": last, "primeiro_pregao_smls3": smls["a"]},
            "troca_de_acoes": "1 ação ordinária da Smiles Fidelidade para cada 1 ação ordinária da Smiles S.A.; 123.856.952 ações novas; relação fixada sem "
                              "atribuir valor à Webjet (sem diluição; GOL com 1 ação após grupamento prévio); substituição na B3 em 23/10/2017 "
                              "(SMLE3 -> SMLS3), nome de pregão SMILES mantido",
            "recesso": "reembolso de R$ 3,17 (patrimônio contábil) ou R$ 9,346871381 (patrimônio a mercado) por ação; não exercido",
            "nota_entre_01_07_e_20_10_2017": "a 023140 já estava extinta e com registro cancelado (01/07/2017), mas as ações seguiram negociadas na B3 como "
                                             "'ações de emissão da Smiles' sob SMLE3 até 20/10/2017 (FR de 18/10/2017); o JCP com ex em 05/10/2017 foi "
                                             "declarado pela Smiles Fidelidade e pago aos titulares do SMLE3",
            "documentos": ["textos/SMLE_2017-06-06_FR_reorganizacao_v2.txt", "textos/SMLE_2017-06-09_FR_reorganizacao.txt",
                           "textos/SMLE_2017-06-30_AGE_ata.txt", "textos/SMLE_2017-06-30_FR_reorganizacao.txt",
                           "textos/SMLE_2017-07-01_FR_aprovacao_incorporacao.txt", "textos/SMLE_2017-08-04_FR_termino_retirada.txt",
                           "textos/SMLE_2017-10-18_FR_novo_ticker.txt", "textos/SMLS_2017-07-01_AGE_ata_abertura_capital.txt"]},
        "base_principal_v11_1": {"arquivo": str(BASE.relative_to(ROOT)).replace("\\", "/"), "sha256": compute_file_sha256(BASE),
                                 "linhas_024252": base.filter(pl.col("company_id") == "BR_CVM_024252").height,
                                 "primeira_formacao_024252": str(base.filter(pl.col("company_id") == "BR_CVM_024252")["formation_date"].min())[:10],
                                 "linhas_024252_formacoes_2015_06_30_a_2017_06_30": in_window.height,
                                 "linhas_023140": base.filter(pl.col("company_id") == COMPANY).height},
    }
    if sector_financial:
        raise SystemExit("setor financeiro: " + s["SETOR_ATIV"])
    (O / "identidade.json").write_text(json.dumps(identity, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    # Candidato, esquema exato da formação v11.1.
    existing = pl.read_csv(CANDIDATES, infer_schema_length=0)
    short = bars["short_name"].unique().to_list()
    candidate = pl.DataFrame([{"company_id": COMPANY, "ticker": TICKER, "isin": ISIN, "share_class": "ON", "valid_from": str(first), "valid_to": str(last),
                               "left_censored": "false", "provider_symbol": TICKER + ".B3", "predecessor_ticker": None,
                               "issuer_name": short[0].strip() if len(short) == 1 else None, "instrument_id": candidate_instrument_id(COMPANY, TICKER, ISIN),
                               "price_source": "b3_cotahist_total_return"}], schema={c: pl.String for c in existing.columns})
    if candidate.columns != existing.columns:
        raise SystemExit("esquema diferente")
    candidate.write_csv(O / "candidato_smle3.csv")
    series_symbols = {str(p.relative_to(ROOT)).replace("\\", "/"): sorted(set(pl.read_parquet(p, columns=["provider_symbol"])["provider_symbol"].unique().to_list()) & {TICKER + ".B3"})
                      for p in SERIES if "smiles" not in p.parent.name}
    collisions = {"candidatos": str(CANDIDATES.relative_to(ROOT)).replace("\\", "/"), "candidatos_sha256": compute_file_sha256(CANDIDATES),
                  "candidatos_linhas": existing.height,
                  **{f"mesmo_{c}": existing.filter(pl.col(c) == candidate[c][0]).to_dicts() for c in ("company_id", "ticker", "isin", "provider_symbol", "instrument_id")},
                  "series_b3_com_SMLE3.B3": series_symbols,
                  "descartado_v11": pl.read_csv(DISCARDED, infer_schema_length=0).filter(pl.col("ticker") == TICKER).to_dicts(),
                  "intervalo_sobrepoe_SMLS3": bool(existing.filter(pl.col("ticker") == "SMLS3")["valid_from"][0] <= str(last))}
    clash = [k for k in collisions if k.startswith("mesmo_") and collisions[k]] + [k for k, v in series_symbols.items() if v]
    collisions["colide"] = bool(clash or collisions["intervalo_sobrepoe_SMLS3"])
    (O / "colisoes_candidato.json").write_text(json.dumps(collisions, ensure_ascii=False, indent=1), encoding="utf8")
    if collisions["colide"]:
        raise SystemExit("colisão: " + ", ".join(clash))
    local = [CAD, VISTA / "manifest.json", CANDIDATES, DISCARDED, BASE, *[p for p in SERIES if "smiles" not in p.parent.name]]
    local += sorted(p for p in (ROOT / "data/research/round3/raw").glob("*_cia_aberta_201[1-7].zip"))
    (O / "fontes_locais.json").write_text(json.dumps([{"arquivo": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": compute_file_sha256(p),
                                                       "bytes": p.stat().st_size} for p in local if p.exists()], ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: identity[k] for k in ("nome_empresarial", "cnpj", "data_registro_cvm", "data_cancelamento_cvm", "setor_atividade_cvm", "situacao_registro_cvm")},
                     ensure_ascii=False))
    print(candidate.to_dicts(), "colide:", collisions["colide"])


if __name__ == "__main__":
    main()
