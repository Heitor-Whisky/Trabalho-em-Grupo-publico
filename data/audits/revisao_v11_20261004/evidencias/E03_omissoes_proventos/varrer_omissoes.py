"""E03: varredura das omissões de proventos em dinheiro pelo Yahoo nas janelas da formação v9 (revisão v11).

Executar da raiz do projeto (P314):
    python data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/varrer_omissoes.py

Roda metricas.py (que refaz tmp/serie_b3_v11.parquet só se faltar) e grava nesta pasta:
- janelas_com_evento.csv: toda janela Yahoo da formação v9 com provento em dinheiro da B3 em (entrada, saída], com a
  classificação da omissão (total, parcial, nenhuma);
- eventos_janela.csv: um provento por linha, com os critérios por evento;
- omissoes.csv: as janelas com omissão total ou parcial (e as 5 citadas na tarefa), com os seis critérios e a decisão;
- correcoes_omissoes.parquet / .csv: as janelas "corrigir" no formato de correcoes.parquet da revisão v9, com
  correction_type = b3_series;
- resumo.json.

Classificação (por trecho de evento: dias depois do pregão anterior da B3 até o pregão do evento):
- omitido: o fator do Yahoo fica constante no trecho, |c_y| <= 1e-6;
- refletido: |c_y - c_b3| <= max(1e-5; 2% de c_b3) (a calibração mostra 99% dos refletidos dentro de 1,5%);
- excedente: c_y acima disso; parcial: o resto (o Yahoo aplica valor menor).
Na janela: "nenhuma" quando nenhum trecho fica abaixo da B3, ou quando a soma da janela confere (o Yahoo aplicou em
outro dia: "deslocada"); "total" quando os trechos são só omitidos ou refletidos, há ao menos um omitido e o fator do
Yahoo não muda fora dos trechos; "parcial" nos demais casos.

Critérios fechados da via documental (todos mecânicos; um booleano por critério):
- C1 evento registrado pela B3 (GetListedCashDividends), ligado à companhia por um código de 4 letras dos seus tickers ou
  antecessores, sem repetição no mesmo código (k = 1) e somado uma vez pela série;
- C2 marca ex da COTAHIST com a letra do provento (D dividendo, J JCP, R restituição; rendimento D, J ou R) e mudança do
  número de distribuição no mesmo pregão em que a série aplica o evento;
- C3 fechamento anterior ao ex informado pela B3 igual ao da COTAHIST no pregão anterior usado pela série (mesma data e
  mesmo preço);
- C4 fator do Yahoo constante no trecho do evento (|c_y| <= 1e-6);
- C5 resíduo em log da janela, ln(1+R_B3) - ln(1+R_Yahoo) - soma de c_b3 dos omitidos, <= 1e-6;
- C6 série inteira conferida = C6a e C6b. C6a (série B3): barras da janela na COTAHIST (sha256 e linha), um só segmento
  de ajuste, sem quebra, toda marca ex com mudança de distribuição explicada por evento ligado. C6b (lado Yahoo): as duas
  séries ajustadas iguais (<= 1e-6 em log) em todos os dias fora dos trechos, o fator do Yahoo constante fora dos trechos
  e o lado de preço de cada trecho igual (<= 1e-6). detalhe_c6 diz qual parte falhou (serie_b3, fator_yahoo_fora_do_evento
  ou barras_yahoo_fora_da_cotahist).
Decisão: "corrigir" quando a omissão é total, os seis critérios valem e há volume B3 nas duas pontas (exigência da
formação); CPFE3 31/03/2025, MEAL3 31/12/2018 e TAEE11 30/06/2014 são "corrigir" pela fonte primária do E15 e JHSF3
30/09/2014 pela fonte primária desta pasta (fonte_jhsf3.py: ata do CA de 07/11/2014, RAD/CVM). As já corrigidas na v9
ficam "ja_corrigida_v9"; as demais omissões ficam "manter_com_alerta" (o Yahoo continua, com alerta).
Rodar antes fonte_jhsf3.py (não baixa de novo o que já está em fontes/).
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import polars as pl

sys.stdout.reconfigure(encoding="utf-8")
O = Path(__file__).resolve().parent
ROOT = Path.cwd()
sys.path.insert(0, str(O))
sys.path.insert(0, str(ROOT))

import metricas as M  # noqa: E402
from marketdata.utils.files import compute_file_sha256  # noqa: E402

TMP = O / "tmp"
K = M.K
TOL = 1e-6
EVENTS_DIRS = {"eventos_b3_20261002": ROOT / "data/research/eventos_b3_20261002",
               "eventos_b3_recuperadas_20261003": ROOT / "data/research/eventos_b3_recuperadas_20261003"}
E15 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias"
E02_LIST = ROOT / "data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator/varredura_janelas_com_padrao.csv"
INCONCLUSIVOS = ROOT / "data/audits/revisao_periodos_v9_20261004/mercado/9_inconclusivos_avaliacao.csv"
FORM_RAW = ROOT / "data/audits/formacao_v9_20261003/resultado_sem_correcoes/retornos_formacao.parquet"
V9_CORRECTIONS = ROOT / "data/audits/revisao_v9_20261003/retornos/correcoes.parquet"
# Janelas citadas na tarefa: as três já comprovadas por fonte primária (E15) e NATU3 e JHSF3.
COMPROVADAS = {("BR_CVM_018660", "2025-03-31"): "CPFE3", ("BR_CVM_023574", "2018-12-31"): "MEAL3", ("BR_CVM_020257", "2014-06-30"): "TAEE11"}
CITADAS = {**COMPROVADAS, ("BR_CVM_019550", "2017-09-30"): "NATU3", ("BR_CVM_020605", "2014-09-30"): "JHSF3"}
# Fonte primária obtida nesta pasta (fonte_jhsf3.py): ata do CA da JHSF de 07/11/2014 (RAD/CVM, protocolo 445182).
FONTE_E03 = {("BR_CVM_020605", "2014-09-30"): "JHSF3"}
FONTE_JHSF3 = O / "fonte_jhsf3.json"
REF_PRIMARIA = {
    "CPFE3": "E15_fontes_primarias: aviso aos acionistas de 29/04/2025 (RI e RAD/CVM protocolo 1367234): R$ 2,794176750 por ON, com 29/04, ex 30/04/2025",
    "MEAL3": "E15_fontes_primarias: anúncios IPE de 22/01 e 28/01/2019 e DFP 2018 nota 35: restituição de R$ 0,6313917 por ação, com 28/01, ex 29/01/2019",
    "TAEE11": "E15_fontes_primarias: aviso de 26/09/2014 e DF 2014: R$ 0,38703557725 por ON/PN (R$ 1,16110673175 por Unit), com 26/09, ex 29/09/2014",
    "JHSF3": "E03 fontes/JHSF3_RAD_IPE_445182_ata_rca_20141107.pdf (sha256 639a4ebb…): ata do CA de 07/11/2014, dividendos intermediários de "
             "R$ 5.000.000,00, R$ 0,011570416 por ação, posição 07/11/2014, ex a partir de 10/11/2014, pagamento 19/11/2014",
}
# Escopo de outras pastas de evidência (não decididas aqui; só marcadas).
E04 = [("BRAP3", "2014-03-31"), ("BRAP3", "2020-09-30"), ("CSNA3", "2013-09-30"), ("VLID3", "2024-12-31"), ("TPIS3", "2023-03-31"),
       ("GRND3", "2017-03-31"), ("CYRE3", "2015-03-31"), ("LEVE3", "2014-03-31"), ("HBOR3", "2025-12-31"), ("LUPA3", "2014-06-30")]
E01 = [("JFEN3", "2026-06-30")]
LETTER = {"DIVIDENDO": "D", "JRS CAP PROPRIO": "J", "REST CAP DIN": "R", "RENDIMENTO": "[DJR]"}
ACAO_PT = {"DIVIDENDO": "dividendo", "JRS CAP PROPRIO": "JCP", "REST CAP DIN": "restituição de capital", "RENDIMENTO": "rendimento"}


def fmt(x, d=4):
    return "—" if x is None else f"{x:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def br(d):
    return d.strftime("%d/%m/%Y") if d is not None else "—"


def load():
    M.main()
    return (pl.read_parquet(TMP / "janelas_metricas.parquet"), pl.read_parquet(TMP / "trechos_evento.parquet"),
            pl.read_parquet(TMP / "eventos_metricas.parquet"), pl.read_parquet(TMP / "diario_janelas.parquet"))


def classify_spans(sp):
    tol_r = pl.max_horizontal(pl.lit(1e-5), 0.02 * pl.col("c_b3"))
    return sp.with_columns(
        pl.when(pl.col("c_y").abs() <= TOL).then(pl.lit("omitido"))
        .when((pl.col("c_y") - pl.col("c_b3")).abs() <= tol_r).then(pl.lit("refletido"))
        .when(pl.col("c_y") > pl.col("c_b3")).then(pl.lit("excedente"))
        .otherwise(pl.lit("parcial")).alias("situacao_trecho"),
        (pl.col("c_y") / pl.col("c_b3")).alias("razao_yahoo_b3"))


def event_criteria(ev, sp):
    """Critérios C1 a C3 por provento dos trechos das janelas."""
    keys = sp.select(K + ["b3_symbol", "data_evento", "situacao_trecho", "c_b3", "c_y", "razao_yahoo_b3"])
    e = ev.join(keys, left_on=["provider_symbol", "date"], right_on=["b3_symbol", "data_evento"], how="inner")
    letter_ok = pl.col("ex_marks").fill_null("").str.contains(pl.col("label").replace_strict(LETTER, default="^$"))
    pre_price = ((pl.col("_pre_close") - pl.col("prev_close")).abs() <= 1e-9) | ((pl.col("_pre_close") - pl.col("prev_close_raw")).abs() <= 1e-9)
    return e.with_columns(
        ((pl.col("registros_b3") >= 1) & (pl.col("k_mesmo_codigo") == 1) & (pl.col("contagem_serie") == 1)).fill_null(False).alias("c1_evento_b3"),
        (letter_ok & pl.col("distribution_changed")).fill_null(False).alias("c2_marca_ex_distribuicao"),
        ((pl.col("_nd") == 1) & (pl.col("_nc") == 1) & (pl.col("_pre_date") == pl.col("prev_date")) & pre_price).fill_null(False)
        .alias("c3_pre_ex_cotahist"),
        pl.col("date").alias("data_ex_b3"))


def window_bars_ok(w, series_path=TMP / "serie_b3_v11.parquet"):
    """C6 (parte da série B3): barras de (entrada, saída] com origem na COTAHIST, sem quebra e com marcas explicadas."""
    syms = w["b3_symbol"].unique().to_list()
    s = pl.scan_parquet(series_path).filter(pl.col("provider_symbol").is_in(syms)).select(
        pl.col("provider_symbol").alias("b3_symbol"), "date", "source_sha256", "source_line", "break_reason", "ex_marks", "distribution_changed",
        "cash_event", "ratio_event").collect()
    s = s.join(w.select(K + ["b3_symbol", "entry", "exit"]), on="b3_symbol", how="inner").filter(pl.col("date").is_between(pl.col("entry"), pl.col("exit")))
    marks = pl.col("ex_marks").fill_null("")
    explained = (~(pl.col("distribution_changed").fill_null(False) & (marks != ""))
                 | (~marks.str.contains("[SC]")
                    & (~marks.str.contains("[DJR]") | pl.col("cash_event"))
                    & (~marks.str.contains("[BG]") | pl.col("ratio_event"))
                    & (pl.col("cash_event") | pl.col("ratio_event"))))
    inner = pl.col("date") > pl.col("entry")
    return s.group_by(K).agg(
        pl.len().alias("barras_b3_janela"),
        pl.col("source_sha256").is_null().sum().alias("barras_sem_cotahist"),
        (pl.col("break_reason").is_not_null() & inner).sum().alias("quebras_b3"),
        (~explained & inner).sum().alias("marcas_nao_explicadas"))


def b3_response_files():
    """Respostas brutas da B3 por código: arquivo e sha256 dos manifestos das duas coletas."""
    out = {}
    for name, d in EVENTS_DIRS.items():
        man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        for f, h in man.get("files", {}).items():
            if f.startswith("cash_"):
                code = f.split("_")[1]
                out.setdefault((name, code), []).append((f, h))
    return out


def main():
    pw, sp, ev, g = load()
    sp = classify_spans(sp.join(pw.select(K + ["b3_symbol"]), on=K, how="left"))
    ec = event_criteria(ev, sp)
    # Critérios por trecho (todos os proventos do trecho).
    sp_c = ec.group_by(K + ["data_ex_b3"]).agg(
        pl.col("c1_evento_b3").all(), pl.col("c2_marca_ex_distribuicao").all(), pl.col("c3_pre_ex_cotahist").all(),
        pl.col("label").unique().sort().str.join("+").alias("acoes"),
        pl.col("value_per_old_share").sum().alias("provento_por_acao"),
        pl.col("com_date").unique().sort().cast(pl.String).str.join(";").alias("datas_com"),
        pl.col("codigos_b3").unique().sort().str.join(";").alias("codigos_b3"),
        pl.col("coleta_b3").unique().sort().str.join(";").alias("coleta_b3"),
        pl.col("ex_marks").first(), pl.col("dist_number").first(), pl.col("source_file").first(), pl.col("source_line").first(),
        pl.col("source_sha256").first(), pl.col("prev_date").first(), pl.col("prev_close").first(), pl.col("b3_fechamento_pre_ex").first(),
        pl.col("b3_data_aprovacao").unique().sort().str.join(";").alias("b3_data_aprovacao"))
    sp = sp.join(sp_c.rename({"data_ex_b3": "data_evento"}), on=K + ["data_evento"], how="left", validate="1:1")
    if sp["acoes"].null_count():
        raise ValueError("trecho de evento sem provento ligado")
    sp = sp.with_columns((pl.col("c_y").abs() <= TOL).alias("c4_fator_yahoo_constante"))

    # Janelas com provento da B3 em (entrada, saída].
    tol_w = pl.max_horizontal(pl.lit(1e-5), 0.02 * pl.col("C_b3"))
    agg = sp.group_by(K).agg(
        (pl.col("situacao_trecho") == "omitido").sum().alias("trechos_omitidos"),
        (pl.col("situacao_trecho") == "parcial").sum().alias("trechos_parciais"),
        (pl.col("situacao_trecho") == "excedente").sum().alias("trechos_excedentes"),
        (pl.col("situacao_trecho") == "refletido").sum().alias("trechos_refletidos"),
        pl.col("c_b3").filter(pl.col("situacao_trecho") == "omitido").sum().alias("C_b3_omitido"),
        pl.col("c1_evento_b3").filter(pl.col("situacao_trecho").is_in(["omitido", "parcial"])).all().alias("c1_evento_b3"),
        pl.col("c2_marca_ex_distribuicao").filter(pl.col("situacao_trecho").is_in(["omitido", "parcial"])).all().alias("c2_marca_ex_distribuicao"),
        pl.col("c3_pre_ex_cotahist").filter(pl.col("situacao_trecho").is_in(["omitido", "parcial"])).all().alias("c3_pre_ex_cotahist"),
        pl.col("c4_fator_yahoo_constante").filter(pl.col("situacao_trecho").is_in(["omitido", "parcial"])).all().alias("c4_fator_yahoo_constante"),
        pl.col("acoes").filter(pl.col("situacao_trecho").is_in(["omitido", "parcial"])).str.join(" | ").alias("acoes_omitidas"),
        pl.col("data_evento").filter(pl.col("situacao_trecho").is_in(["omitido", "parcial"])).cast(pl.String).str.join(";").alias("datas_ex_omitidas"),
        pl.col("acoes").str.join(" | ").alias("acoes_na_janela"))
    w = pw.filter(pl.col("pregoes_com_provento") > 0).join(agg, on=K, how="left", validate="1:1")
    w = w.join(window_bars_ok(w), on=K, how="left", validate="1:1")
    gap = pl.col("C_b3") - pl.col("C_y")
    under = (pl.col("trechos_omitidos") + pl.col("trechos_parciais")) > 0
    w = w.with_columns(
        pl.when(~under).then(pl.lit("nenhuma"))
        .when(gap.abs() <= tol_w).then(pl.lit("nenhuma"))
        .when((pl.col("trechos_parciais") == 0) & (pl.col("trechos_excedentes") == 0) & (pl.col("dias_fator_yahoo_fora_evento") == 0))
        .then(pl.lit("total")).otherwise(pl.lit("parcial")).alias("omissao"),
        pl.when(~under & (pl.col("trechos_excedentes") > 0)).then(pl.lit("yahoo_aplica_mais"))
        .when(~under).then(pl.lit("refletido"))
        .when(gap.abs() <= tol_w).then(pl.lit("deslocada_na_janela"))
        .when(pl.col("trechos_parciais") > 0).then(pl.lit("yahoo_aplica_menos"))
        .when(pl.col("trechos_excedentes") > 0).then(pl.lit("omitido_com_excedente"))
        .when(pl.col("dias_fator_yahoo_fora_evento") > 0).then(pl.lit("omitido_com_fator_fora_do_evento"))
        .otherwise(pl.lit("omitido")).alias("detalhe_omissao"),
        gap.alias("lacuna_log"),
        ((pl.col("retorno_b3") - pl.col("retorno_yahoo")) * 100).alias("dif_pp"))
    comparable = (pl.col("entry_segment") == pl.col("exit_segment")) & pl.col("retorno_b3").is_not_null()
    w = w.with_columns(
        (comparable & ((pl.col("D_log") - pl.col("C_b3_omitido")).abs() <= TOL)).fill_null(False).alias("c5_residuo_log"),
        (pl.col("D_log") - pl.col("C_b3_omitido")).alias("residuo_log"),
        # C6 = C6a (série B3 da janela: COTAHIST, segmento único, sem quebra, marcas explicadas) e C6b (Yahoo igual à B3 fora dos
        # trechos de evento, fator do Yahoo constante fora deles e lado de preço de cada trecho nulo).
        (comparable & ~pl.col("quebra_b3_na_janela").fill_null(True) & (pl.col("barras_sem_cotahist") == 0) & (pl.col("quebras_b3") == 0)
         & (pl.col("marcas_nao_explicadas") == 0)).fill_null(False).alias("c6a_serie_b3"),
        ((pl.col("dias_divergentes_fora_evento") == 0) & (pl.col("dias_fator_yahoo_fora_evento") == 0)
         & (pl.col("max_preco_trecho").fill_null(0) <= TOL)).fill_null(False).alias("c6b_yahoo_fora_evento"),
        ((pl.col("entry_volume_b3") > 0) & (pl.col("exit_volume_b3") > 0)).fill_null(False).alias("volume_b3_nas_pontas"))
    w = w.with_columns((pl.col("c6a_serie_b3") & pl.col("c6b_yahoo_fora_evento")).alias("c6_serie_conferida"),
                       pl.when(pl.col("c6a_serie_b3") & pl.col("c6b_yahoo_fora_evento")).then(pl.lit("ok"))
                       .when(~pl.col("c6a_serie_b3")).then(pl.lit("serie_b3"))
                       .when(pl.col("dias_fator_yahoo_fora_evento") > 0).then(pl.lit("fator_yahoo_fora_do_evento"))
                       .otherwise(pl.lit("barras_yahoo_fora_da_cotahist")).alias("detalhe_c6"))
    crit = ["c1_evento_b3", "c2_marca_ex_distribuicao", "c3_pre_ex_cotahist", "c4_fator_yahoo_constante", "c5_residuo_log", "c6_serie_conferida"]
    w = w.with_columns([pl.col(c).fill_null(False) for c in crit]).with_columns(
        pl.concat_str([pl.when(pl.col(c)).then(pl.lit(c.split("_")[0].upper())) for c in crit], separator=";", ignore_nulls=True).alias("criterios_atendidos"),
        pl.concat_str([pl.when(~pl.col(c)).then(pl.lit(c.split("_")[0].upper())) for c in crit], separator=";", ignore_nulls=True).alias("criterios_falhos"),
        pl.all_horizontal(crit).alias("todos_criterios"))

    # Sobreposições com outras pastas e janelas citadas.
    e02 = pl.read_csv(E02_LIST, infer_schema_length=0).select("company_id", pl.col("formation_date").str.to_date()).unique()
    over = (pl.DataFrame({"ticker": [t for t, _ in E04 + E01], "formation_date": [d for _, d in E04 + E01],
                          "sobreposicao": ["E04_inconclusivos_parciais_lupa"] * len(E04) + ["E01_jfen3_grupamento"] * len(E01)})
            .with_columns(pl.col("formation_date").str.to_date()))
    w = (w.join(over, on=["ticker", "formation_date"], how="left")
         .join(e02.with_columns(pl.lit("E02_distribuicoes_sem_fator").alias("_e02")), on=K, how="left")
         .with_columns(pl.coalesce("sobreposicao", "_e02").alias("sobreposicao")).drop("_e02"))
    cited = pl.DataFrame({"company_id": [k[0] for k in CITADAS], "formation_date": [k[1] for k in CITADAS], "citada": list(CITADAS.values())}).with_columns(
        pl.col("formation_date").str.to_date(), pl.col("citada").is_in(list(COMPROVADAS.values())).alias("comprovada_e15"))
    w = w.join(cited, on=K, how="left").with_columns(pl.col("comprovada_e15").fill_null(False))
    # Fonte primária desta pasta: só vale se fonte_jhsf3.py conferiu valor, posição, ex e pagamento no texto da ata.
    jh = json.loads(FONTE_JHSF3.read_text(encoding="utf-8")) if FONTE_JHSF3.exists() else {"baixados": []}
    jh_ok = any(all(v for k, v in b["conferencias"].items() if isinstance(v, bool)) for b in jh["baixados"] if "conferencias" in b)
    e03 = pl.DataFrame({"company_id": [k[0] for k in FONTE_E03], "formation_date": [k[1] for k in FONTE_E03]}).with_columns(
        pl.col("formation_date").str.to_date(), pl.lit(jh_ok).alias("comprovada_e03"))
    w = w.join(e03, on=K, how="left").with_columns(
        pl.col("comprovada_e03").fill_null(False),
        pl.col("citada").replace_strict(REF_PRIMARIA, default=None).alias("fonte_primaria"))
    w = w.with_columns(pl.when(pl.col("comprovada_e15") | pl.col("comprovada_e03")).then(pl.col("fonte_primaria")).alias("fonte_primaria"))

    corrigivel = (pl.col("omissao") == "total") & pl.col("todos_criterios") & pl.col("volume_b3_nas_pontas")
    primaria = (pl.col("comprovada_e15") | pl.col("comprovada_e03")) & pl.col("volume_b3_nas_pontas") & comparable
    w = w.with_columns(
        pl.when(pl.col("ja_corrigida_v9")).then(pl.lit("ja_corrigida_v9"))
        .when(primaria).then(pl.lit("corrigir"))
        .when(pl.col("omissao") == "nenhuma").then(pl.lit("sem_omissao"))
        .when(corrigivel).then(pl.lit("corrigir"))
        .otherwise(pl.lit("manter_com_alerta")).alias("decisao"),
        pl.when(pl.col("ja_corrigida_v9")).then(pl.lit("janela já corrigida para a B3 na revisão v9"))
        .when(pl.col("comprovada_e15") & pl.col("c6a_serie_b3") & ~pl.col("c6b_yahoo_fora_evento"))
        .then(pl.lit("fonte primária do E15 (aviso aos acionistas / DF) e série B3; C6 falso só pelo lado Yahoo (C6b)"))
        .when(pl.col("comprovada_e15")).then(pl.lit("fonte primária do E15 (aviso aos acionistas / DF) e série B3"))
        .when(pl.col("comprovada_e03")).then(pl.lit("fonte primária desta pasta (ata do CA de 07/11/2014, RAD/CVM) e série B3; C1 a C5 atendidos, "
                                                    "C6 falso só pelo lado Yahoo (barras fora da COTAHIST que voltam)"))
        .when(pl.col("omissao") == "nenhuma").then(pl.lit("o Yahoo reflete os proventos da B3 na janela"))
        .when(pl.col("omissao") == "parcial").then(pl.lit("omissão parcial: o Yahoo aplica valor diferente ou em outro dia; não atende C4"))
        .when(~comparable).then(pl.lit("sem retorno B3 comparável (quebra de segmento ou ponta ausente)"))
        .when(~pl.col("todos_criterios")).then(pl.lit("critério(s) não atendido(s): ") + pl.col("criterios_falhos")
                                               + pl.when(~pl.col("c6_serie_conferida")).then(pl.lit(" (C6: ") + pl.col("detalhe_c6") + pl.lit(")"))
                                               .otherwise(pl.lit("")))
        .when(~pl.col("volume_b3_nas_pontas")).then(pl.lit("sem volume B3 numa ponta (a formação exige volume B3 nas duas pontas)"))
        .otherwise(pl.lit("todos os critérios atendidos")).alias("motivo"),
        pl.col("exit").alias("return_known_date"))

    # Evidência textual das janelas a corrigir.
    files = b3_response_files()
    sp_ev = sp.filter(pl.col("situacao_trecho").is_in(["omitido", "parcial"]))

    def evidence(row):
        parts = []
        for t in sp_ev.filter((pl.col("company_id") == row["company_id"]) & (pl.col("formation_date") == row["formation_date"])).iter_rows(named=True):
            refs = []
            for col in (t["coleta_b3"] or "").split(";"):
                for code in (t["codigos_b3"] or "").replace(";", "/").split("/"):
                    refs += [f"{col}/respostas/{f} (sha256 {h[:16]}…)" for f, h in files.get((col, code), [])]
            parts.append(
                f"{', '.join(ACAO_PT.get(a, a) for a in t['acoes'].split('+'))} de R$ {fmt(t['provento_por_acao'], 8)} por ação, data com {t['datas_com']}, "
                f"registrado pela B3 (GetListedCashDividends, código {t['codigos_b3']}; {'; '.join(refs[:3])}); "
                f"COTAHIST {t['source_file']} linha {t['source_line']} (sha256 {str(t['source_sha256'])[:16]}…) com marca E{t['ex_marks']} e distribuição "
                f"{t['dist_number']} em {br(t['data_evento'])}; fechamento anterior R$ {fmt(t['prev_close'], 2)} em {br(t['prev_date'])} igual ao da B3; "
                f"fator do Yahoo {'constante' if abs(t['c_y']) <= TOL else 'com variação ' + fmt(t['c_y'], 8)} no trecho")
        return (f"Omissão de provento pelo Yahoo ({row['provider_symbol']}): " + " || ".join(parts)
                + f". Yahoo {fmt(row['retorno_yahoo'] * 100, 4)}%; série B3 {fmt(row['retorno_b3'] * 100 if row['retorno_b3'] is not None else None, 4)}%; "
                f"resíduo em log {('%.2e' % row['residuo_log']) if row['residuo_log'] is not None else '—'}; critérios {row['criterios_atendidos'] or '—'}."
                + (f" Fonte primária: {row['fonte_primaria']}." if row["fonte_primaria"] else ""))

    w = w.with_columns(pl.Series("evidencia", [evidence(r) for r in w.iter_rows(named=True)], dtype=pl.String))

    out_cols = K + ["empresa", "ticker", "provider_symbol", "b3_symbol", "grupo_empresa", "na_base_v9", "temporal_47", "falsa_ausencia_13", "return_status",
                    "entry", "exit", "return_known_date", "entry_adjusted_b3", "exit_adjusted_b3", "entry_volume_b3", "exit_volume_b3",
                    "entry_segment", "exit_segment", "retorno_yahoo", "retorno_b3", "dif_pp", "pregoes_com_provento", "acoes_na_janela",
                    "acoes_omitidas", "datas_ex_omitidas", "datas_evento", "C_b3", "C_y", "lacuna_log", "C_b3_omitido", "D_log", "residuo_log",
                    "trechos_omitidos", "trechos_parciais", "trechos_excedentes", "trechos_refletidos", "omissao", "detalhe_omissao"] + crit + [
        "criterios_atendidos", "criterios_falhos", "volume_b3_nas_pontas", "dias_divergentes_fora_evento", "max_dif_fora_evento",
        "c6a_serie_b3", "c6b_yahoo_fora_evento", "detalhe_c6",
        "dias_fator_yahoo_fora_evento", "max_preco_trecho", "barras_sem_cotahist", "quebras_b3", "marcas_nao_explicadas", "ja_corrigida_v9",
        "v9_faixa", "v9_dif_pp", "v9_return_cross_check", "sobreposicao", "citada", "comprovada_e15", "comprovada_e03", "fonte_primaria",
        "decisao", "motivo", "evidencia"]
    nomes = pl.read_parquet(ROOT / "data/audits/formacao_v9_20261003/resultado/painel_formacao.parquet", columns=K + ["name"]).rename({"name": "empresa"})
    w = w.join(nomes, on=K, how="left", validate="1:1").select(out_cols).sort(K)
    w.write_csv(O / "janelas_com_evento.csv")
    om = w.filter(pl.col("omissao").is_in(["total", "parcial"]) | pl.col("citada").is_not_null())
    om.write_csv(O / "omissoes.csv")
    ev_out = ec.join(sp.select(K + ["data_evento", "c4_fator_yahoo_constante", "dias_trecho", "preco_trecho"]),
                     left_on=K + ["data_ex_b3"], right_on=K + ["data_evento"], how="left").select(
        K + ["provider_symbol", "data_ex_b3", "label", "com_date", "value_per_share", "value_per_old_share", "cash_scale", "contagem_serie",
             "registros_b3", "k_mesmo_codigo", "codigos_b3", "coleta_b3", "b3_data_aprovacao", "b3_data_pre_ex", "b3_fechamento_pre_ex", "prev_date",
             "prev_close", "prev_close_raw", "quote_factor", "ex_marks", "dist_number", "distribution_changed", "bdi_code", "source_ticker", "isin",
             "source_file", "source_line", "source_sha256", "c_b3", "c_y", "razao_yahoo_b3", "situacao_trecho", "dias_trecho", "preco_trecho",
             "c1_evento_b3", "c2_marca_ex_distribuicao", "c3_pre_ex_cotahist", "c4_fator_yahoo_constante"]).sort(K + ["data_ex_b3", "label"])
    ev_out.write_csv(O / "eventos_janela.csv")

    corr = om.filter(pl.col("decisao") == "corrigir").select(
        *K, "entry", "exit", pl.col("entry_adjusted_b3").alias("entry_adjusted"), pl.col("exit_adjusted_b3").alias("exit_adjusted"),
        pl.col("entry_volume_b3").cast(pl.Int64).alias("entry_volume"), pl.col("exit_volume_b3").cast(pl.Int64).alias("exit_volume"),
        pl.col("entry_segment").cast(pl.Int64), pl.col("exit_segment").cast(pl.Int64), pl.col("evidencia").alias("evidence"),
        (pl.col("exit_adjusted_b3") / pl.col("entry_adjusted_b3") - 1).alias("return"), "provider_symbol",
        pl.lit("b3_series").alias("correction_type"))
    corr.write_parquet(O / "correcoes_omissoes.parquet")
    corr.write_csv(O / "correcoes_omissoes.csv")
    check = self_check(corr)

    def counts(df, by):
        return {str(k[0] if isinstance(k, tuple) else k): v for k, v in df.group_by(by).len().sort(by).iter_rows()}

    obs = om.filter(pl.col("return_status") == "observed")
    resumo = {
        "gerado_em": datetime.now(timezone.utc).isoformat(),
        "janelas_yahoo": pw.height,
        "janelas_com_provento_b3": w.height,
        "omissao_por_classe": counts(w, "omissao"),
        "detalhe_por_classe": counts(w, "detalhe_omissao"),
        "decisao_nas_omissoes": counts(om, "decisao"),
        "omissoes_por_grupo": {f"{a}|base_v9={b}": c for a, b, c in om.group_by("grupo_empresa", "na_base_v9").len().sort("grupo_empresa", "na_base_v9").iter_rows()},
        "omissao_total_1_5pp_observadas_277": obs.filter((pl.col("omissao") == "total") & (pl.col("grupo_empresa") == "277")
                                                         & pl.col("dif_pp").abs().is_between(1, 5)).height,
        "omissao_total_1_5pp_observadas_todas": obs.filter((pl.col("omissao") == "total") & pl.col("dif_pp").abs().is_between(1, 5)).height,
        "omissao_total_ate_1pp": om.filter((pl.col("omissao") == "total") & (pl.col("dif_pp").abs() < 1)).height,
        "omissao_total_acima_5pp": om.filter((pl.col("omissao") == "total") & (pl.col("dif_pp").abs() > 5)).height,
        "temporal_47_com_omissao": om.filter(pl.col("temporal_47")).height,
        "falsa_ausencia_13_com_omissao": om.filter(pl.col("falsa_ausencia_13")).height,
        "corrigir": corr.height,
        "autoconferencia_formacao": check,
        "tolerancias": {"fator_constante": TOL, "residuo_log": TOL, "refletido": "max(1e-5; 2% de c_b3)"},
    }
    (O / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(resumo, ensure_ascii=False, indent=2, default=str))


def self_check(corr):
    """Aplica as correções na memória sobre os retornos sem correções da formação v9, com as funções da própria formação."""
    from marketdata.services.formation_panel import apply_return_corrections, load_return_corrections
    raw = pl.read_parquet(FORM_RAW)
    tmp = TMP / "_correcoes_autoconferencia.parquet"
    corr.drop("correction_type").write_parquet(tmp)
    c = load_return_corrections(tmp)
    out = apply_return_corrections(raw, c)
    hit = out.join(c.select(K), on=K, how="inner")
    ok_ret = hit.join(c.select(K + ["return"]), on=K).filter((pl.col("return_yahoo_adj") - pl.col("return")).abs() > 1e-12).height
    v9 = load_return_corrections(V9_CORRECTIONS)
    both = pl.concat([v9.select(c.columns), c], how="vertical_relaxed")
    apply_return_corrections(raw, both)  # junto com as 23 da v9: falha se houver chave repetida
    tmp.unlink()
    return {"linhas_corrigidas": hit.height, "retorno_diferente_do_b3": ok_ret, "status": hit["return_status"].unique().to_list(),
            "juntas_com_v9": both.height}


if __name__ == "__main__":
    main()
