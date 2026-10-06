"""E21: proventos em dinheiro do SMLE3 (Smiles S.A., CVM 23140) de 2013 a 10/2017, documentados pelos avisos aos acionistas e
atas do IPE da CVM (fontes/, textos/), no MESMO esquema dos eventos em dinheiro da B3 que a série de retorno total consome
(data/research/eventos_b3_v11_20261004/eventos_dinheiro.parquet, lido por marketdata.services.b3_total_return.cash_events).

Executar da raiz do projeto (depois de baixar_lote.py e extrair_textos.py):
  python data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/proventos.py
A B3 não devolve esses proventos: a consulta "SMILES" (código SMLS) só tem os da Smiles Fidelidade, com data com a partir de
04/12/2017 (data/research/eventos_b3_v11_20261004/LEIA_ME.md).

Colunas 1 a 13: esquema da B3 (texto, números com vírgula decimal, datas dd/mm/aaaa), com code SMLE, trading_name SMILES,
typeStock ON, quotedPerShares 1 e ratio 1. Diferença de origem: closingPricePriorExDate e corporateActionPrice não vêm da B3; são
o fechamento bruto da COTAHIST na data com (o último pregão antes do ex) e valor/fechamento x 100. Por isso a conferência de
identidade pelo fechamento anterior da B3 (usada nas séries das 32 e da Fictor) seria circular e não se aplica; no lugar dela,
confere-se aqui, para cada provento: (a) o valor por ação aparece literalmente no texto do documento-fonte; (b) a data ex do
documento é um pregão do SMLE3 em que o número de distribuição da COTAHIST muda e a marca ex contém a letra do tipo
(D dividendo, J JCP, R restituição de capital); (c) a data com (data base) do documento fica entre o pregão anterior, inclusive,
e a data ex (30/12/2016, data base do JCP com ex em 02/01/2017, não teve pregão: o pregão anterior é 29/12/2016, e é o fechamento
dele que vai para closingPricePriorExDate e dateClosingPricePriorExDate); (d) todas as mudanças do número
de distribuição do SMLE3 têm provento documentado. Colunas seguintes: documentação (tipo, valor, datas, documento, protocolo,
sha256 e fechamentos da COTAHIST).
Saídas: proventos_documentados.csv e proventos_documentados.parquet (mesmo conteúdo), proventos_conferencia.json.
"""
import json
from datetime import date
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004"
B3_COLUMNS = ["code", "trading_name", "typeStock", "dateApproval", "valueCash", "ratio", "corporateAction", "lastDatePriorEx",
              "dateClosingPricePriorExDate", "closingPricePriorExDate", "quotedPerShares", "corporateActionPrice", "lastDateTimePriorEx"]
MARK = {"DIVIDENDO": "D", "JRS CAP PROPRIO": "J", "REST CAP DIN": "R"}
TIPO = {"DIVIDENDO": "dividendo", "JRS CAP PROPRIO": "juros sobre capital próprio", "REST CAP DIN": "restituição de capital em dinheiro (redução de capital)"}
# (ação B3, valor bruto por ação como no documento, aprovação, data com, data ex, documento-fonte (stem em fontes/), órgão e observação)
EVENTS = [
    ("DIVIDENDO", "0,1540984037", "2013-08-08", "2013-08-08", "2013-08-09", "SMLE_2013-08-08_Aviso_dividendos_jcp",
     "RCA de 08/08/2013: dividendos intermediários (lucro estimado de 2013, balanço de 30/06/2013); pagos em 02/09/2013"),
    ("JRS CAP PROPRIO", "0,1496964426", "2013-08-08", "2013-08-08", "2013-08-09", "SMLE_2013-08-08_Aviso_dividendos_jcp",
     "RCA de 08/08/2013: JCP (resultado acumulado até 31/08/2013), bruto, IRRF 15%; pagos em 02/09/2013"),
    ("DIVIDENDO", "1,3124657076", "2014-04-30", "2014-04-30", "2014-05-02", "SMLE_2014-04-30_Aviso_dividendos",
     "AGO/E de 30/04/2014: dividendos do exercício de 2013 (0,1002434893 mínimo obrigatório + 1,2122222183 adicional, conforme a ata); pagos em 14/05/2014"),
    ("REST CAP DIN", "8,170105919", "2014-07-03", "2014-07-03", "2014-07-04", "SMLE_2014-07-03_FR_pagamento_reducao_capital",
     "Redução de capital de R$ 1 bilhão sem cancelamento de ações, aprovada na AGO/E de 30/04/2014 (FR de 30/04/2014; a ata cita R$ 8,1850534507 "
     "por ação antes do exercício de opções) e efetivada pela RCA de 03/07/2014 a R$ 8,170105919 por ação; ex-direito em 04/07/2014; sem IRRF; paga em 15/07/2014"),
    ("JRS CAP PROPRIO", "0,263067100", "2014-12-18", "2014-12-22", "2014-12-23", "SMLE_2014-12-18_Aviso_jcp",
     "RCA de 18/12/2014: JCP de 2014, bruto, IRRF 15%; data base 22/12/2014; pagos em 09/01/2015"),
    ("DIVIDENDO", "1,935115208", "2015-04-17", "2015-04-17", "2015-04-20", "SMLE_2015-04-17_Aviso_dividendos",
     "AGO/E de 17/04/2015: dividendos do exercício de 2014; pagos em 17/08/2015"),
    ("JRS CAP PROPRIO", "0,05741663", "2015-06-29", "2015-06-29", "2015-06-30", "SMLE_2015-06-29_Aviso_jcp",
     "RCA de 29/06/2015: JCP de 2015, bruto, IRRF 15%; data base 29/06/2015; pagos em 17/07/2015"),
    ("JRS CAP PROPRIO", "0,152283140", "2015-12-08", "2015-12-09", "2015-12-10", "SMLE_2015-12-08_Aviso_jcp",
     "RCA de 08/12/2015: JCP referentes a 2013 e 2014, bruto, IRRF 15%; data base 09/12/2015; pagos em 28/12/2015"),
    ("JRS CAP PROPRIO", "0,033535847", "2015-12-14", "2015-12-15", "2015-12-16", "SMLE_2015-12-14_Aviso_jcp",
     "RCA de 14/12/2015: JCP de 2015, bruto, IRRF 15%; data base 15/12/2015; pagos em 29/12/2015"),
    ("DIVIDENDO", "2,72114093", "2016-04-29", "2016-04-29", "2016-05-02", "SMLE_2016-04-29_Aviso_dividendos",
     "AGO/E de 29/04/2016: dividendos do exercício de 2015; pagos em 12/05/2016"),
    ("JRS CAP PROPRIO", "0,152397249", "2016-09-05", "2016-09-30", "2016-10-03", "SMLE_2016-09-05_Aviso_jcp",
     "RCA de 05/09/2016: JCP de 2016, bruto, IRRF 15%; data base 30/09/2016; pagos em 14/10/2016"),
    ("JRS CAP PROPRIO", "0,030269443", "2016-12-26", "2016-12-30", "2017-01-02", "SMLE_2016-12-26_Aviso_jcp",
     "RCA de 26/12/2016: JCP de 2016, bruto, IRRF 15%; data base 30/12/2016; pagos em 11/01/2017"),
    ("DIVIDENDO", "4,186773376", "2017-03-17", "2017-03-17", "2017-03-20", "SMLE_2017-03-21_Aviso_dividendos_v3",
     "AGO/E de 17/03/2017: dividendos do exercício de 2016 (aviso versão 3, valor efetivo após a variação de ações em circulação; as versões 1 e 2 "
     "não estão no IPE aberto); pagos em 29/03/2017"),
    ("JRS CAP PROPRIO", "0,118672651", "2017-06-06", "2017-06-30", "2017-07-03", "SMLE_2017-06-06_Aviso_jcp",
     "RCA de 06/06/2017 (Smiles S.A.): JCP de 2017, bruto, IRRF 15%; data base 30/06/2017; pagos em 20/07/2017"),
    ("JRS CAP PROPRIO", "0,074013382", "2017-09-29", "2017-10-04", "2017-10-05", "SMLE_2017-09-29_Aviso_jcp",
     "RCA de 29/09/2017 da Smiles Fidelidade S.A. (CNPJ 05.730.375/0001-20, incorporadora desde 01/07/2017), pagos aos acionistas das ações "
     "negociadas sob o código SMLE3; JCP de 2017, bruto, IRRF 15%; data base 04/10/2017; pagos em 20/10/2017"),
]


def br_date(iso):
    return date.fromisoformat(iso).strftime("%d/%m/%Y")


def main():
    reg = {Path(r["arquivo"]).stem: r for r in json.loads((O / "fontes.json").read_text("utf8"))}
    ipe = pl.read_csv(O / "ipe_smiles.csv", infer_schema_length=0)
    bars = (pl.scan_parquet(VISTA / "anos" / "*.parquet").filter((pl.col("ticker") == "SMLE3") & (pl.col("market_type_code") == "010") & (pl.col("bdi_code") == "02"))
            .select("date", "share_spec", "dist_number", "close_raw").collect().sort("date"))
    if bars["date"].is_duplicated().any():
        raise SystemExit("pregão duplicado do SMLE3")
    bars = bars.with_columns(pl.col("date").shift(1).alias("prev_date"), pl.col("close_raw").shift(1).alias("prev_close"),
                             (pl.col("dist_number") != pl.col("dist_number").shift(1)).fill_null(False).alias("dist_changed"),
                             pl.col("share_spec").str.split(" ").list.eval(pl.element().filter(pl.element().str.contains(r"^E[DJRBGSCX]+$")).str.slice(1)).list.join("").alias("marks"))
    by_date = {r["date"]: r for r in bars.iter_rows(named=True)}
    rows, checks = [], []
    for action, value, approved, com, ex, stem, note in EVENTS:
        src = reg[stem]
        text = (O / "textos" / f"{stem}.txt").read_text("utf8")
        proto = src["url"].split("numProtocolo=")[1].split("&")[0]
        ipe_row = ipe.filter(pl.col("Link_Download").str.contains(f"numProtocolo={proto}&", literal=True)).row(0, named=True)
        bar = by_date.get(ex)
        check = {"data_ex": ex, "acao": action, "valor_no_texto": value in text, "ex_e_pregao": bar is not None,
                 "mudanca_distribuicao": bool(bar and bar["dist_changed"]), "marca_ex": bar["marks"] if bar else None,
                 "marca_confere": bool(bar and MARK[action] in bar["marks"]), "data_com_entre_pregao_anterior_e_ex": bool(bar and bar["prev_date"] <= com < ex)}
        checks.append(check)
        if not all(v for k, v in check.items() if k not in ("data_ex", "acao", "marca_ex")):
            raise SystemExit("conferência falhou: " + json.dumps(check, ensure_ascii=False))
        v = float(value.replace(",", "."))
        rows.append({"code": "SMLE", "trading_name": "SMILES", "typeStock": "ON", "dateApproval": br_date(approved), "valueCash": value, "ratio": "1",
                     "corporateAction": action, "lastDatePriorEx": br_date(com), "dateClosingPricePriorExDate": br_date(bar["prev_date"]),
                     "closingPricePriorExDate": f"{bar['prev_close']:.2f}".replace(".", ","), "quotedPerShares": "1",
                     "corporateActionPrice": f"{100 * v / bar['prev_close']:.6f}".replace(".", ","), "lastDateTimePriorEx": f"{com}T00:00:00",
                     # documentação
                     "company_id": "BR_CVM_023140", "ticker": "SMLE3", "isin": "BRSMLEACNOR1", "tipo": TIPO[action], "valor_bruto_por_acao": v,
                     "data_aprovacao": approved, "data_com": com, "data_ex": ex, "marca_ex_cotahist": bar["marks"], "dist_number_antes": None,
                     "dist_number_ex": bar["dist_number"], "fechamento_data_com": bar["prev_close"], "fechamento_data_ex": bar["close_raw"],
                     "ln_bruto_ex": None, "origem_fechamento": "COTAHIST à vista (close_raw), não B3", "documento": src["arquivo"],
                     "documento_sha256": src["sha256"], "documento_url": src["url"], "ipe_protocolo": ipe_row["Protocolo_Entrega"] or proto,
                     "ipe_versao": ipe_row["Versao"], "ipe_categoria": ipe_row["Categoria"], "ipe_data_entrega": ipe_row["Data_Entrega"][:10],
                     "texto": f"textos/{stem}.txt", "observacao": note})
    df = pl.DataFrame(rows, infer_schema_length=None)
    # Cash per bar (two events on 2013-08-09) and the gross return of the ex bar: close_ex / (close_com - cash).
    per_bar = df.group_by("data_ex").agg(pl.col("valor_bruto_por_acao").sum().alias("_cash"))
    prev_dist = bars.select(pl.col("date").alias("data_ex"), pl.col("dist_number").shift(1).alias("_prev_dist"))
    df = (df.join(per_bar, on="data_ex").join(prev_dist, on="data_ex", how="left")
          .with_columns(pl.col("_prev_dist").alias("dist_number_antes"),
                        (pl.col("fechamento_data_ex") / (pl.col("fechamento_data_com") - pl.col("_cash"))).log().alias("ln_bruto_ex"))
          .drop("_cash", "_prev_dist").sort("data_ex", "corporateAction"))
    changed = set(bars.filter(pl.col("dist_changed"))["date"].to_list())
    documented = set(df["data_ex"].to_list())
    summary = {"proventos": df.height, "datas_ex": len(documented), "mudancas_distribuicao_smle3": len(changed),
               "mudancas_sem_provento_documentado": sorted(changed - documented), "proventos_fora_de_mudanca": sorted(documented - changed),
               "por_tipo": {r["corporateAction"]: r["len"] for r in df.group_by("corporateAction").len().iter_rows(named=True)},
               "soma_valor_bruto_por_acao": round(df["valor_bruto_por_acao"].sum(), 10), "max_abs_ln_bruto_ex": float(df["ln_bruto_ex"].abs().max()),
               "conferencias": checks}
    if summary["mudancas_sem_provento_documentado"] or summary["proventos_fora_de_mudanca"]:
        raise SystemExit("marca sem provento ou provento sem marca: " + json.dumps(summary, ensure_ascii=False, default=str))
    df = df.select(B3_COLUMNS + [c for c in df.columns if c not in B3_COLUMNS])
    df.write_csv(O / "proventos_documentados.csv")
    df.write_parquet(O / "proventos_documentados.parquet")
    (O / "proventos_conferencia.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "conferencias"}, ensure_ascii=False, default=str))
    print(df.select("data_com", "data_ex", "corporateAction", "valueCash", "marca_ex_cotahist", "fechamento_data_com", "fechamento_data_ex", "ln_bruto_ex"))


if __name__ == "__main__":
    main()
