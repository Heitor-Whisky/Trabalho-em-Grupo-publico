"""E20 (revisão v11.2): conversões de PN em ON da mesma companhia em que a ON já negociava (pouco) antes da troca.

Casos (varredura (b) do E19, data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos/LEIA_ME.md):
  E20-01 Ultrapar    BR_CVM_018465  UGPA4 (PN) -> UGPA3 (ON) em 17/08/2011
  E20-02 Eletropaulo BR_CVM_014176  ELPL4 (PN) -> ELPL3 (ON) em 27/11/2017
  E20-03 GPA         BR_CVM_014826  PCAR4 (PN) -> PCAR3 (ON) em 02/03/2020

Executar da raiz do projeto, depois de extrair_ipe.py, baixar_lote.py e extrair_textos.py (ambiente P314, um processo;
PYTHONUTF8=1, MKL_THREADING_LAYER=sequential, PYTHONDONTWRITEBYTECODE=1):
  python data/audits/revisao_v11_2_20261005/evidencias/E20_conversoes_pn_on/analisar_decidir.py

Só lê (fora desta pasta):
  - candidatos da formação v11.1 (data/audits/formacao_v11_1_20261004/candidatos_formacao_v11_1.csv);
  - calendário, painel e retornos sem correções da formação v11.1 (resultado_sem_correcoes/);
  - COTAHIST à vista v11 (data/research/cotahist_vista_v11_20261004/anos, mercado 010, BDI v2) e os arquivos brutos
    COTAHIST_A<ano>.ZIP do manifest dela (sha256 conferido), todos os mercados, 40 pregões de cada lado da troca;
  - proventos e eventos em ações da B3 (data/research/eventos_b3_20261002);
  - séries B3 (data/research/serie_b3_20261002/series_b3.parquet), só para o segmento de ajuste nas pontas (informativo);
  - correções de retorno da v11.1 (data/audits/revisao_v11_1_20261004/retornos/correcoes_v11_1.parquet), para conferir que
    nenhuma chave se repete;
  - fontes.json do E08 da revisão v11 (os três fatos relevantes principais já estavam lá).
Grava nesta pasta: juncoes.csv, pregoes_juncoes.csv, negocios_on_antes.csv, cotahist_bruto_juncoes.csv, liquidez_formacoes.csv,
candidatos.csv, sucessoes_v11_2.csv, decisoes.csv, correcoes.csv, autoconferencia_correcoes.json e resultado.json.

Regras (as do E19, com a data da sucessão explícita):
  - "ligar": mesmo emissor (código CVM), conversão compulsória da totalidade das PN em ON documentada antes da troca, sem
    pregão entre o último negócio da PN e o primeiro da ON como sucessora, PN sem negócio depois (em nenhum mercado) e ON com
    negócios só esporádicos antes (volume desprezível perto do da PN), para não cair na recusa JPSA4/JPSA3 (classes que
    negociaram juntas);
  - data_sucessao = data efetiva do documento, conferida na COTAHIST: primeiro pregão em que a ON negocia no Novo Mercado
    (especificação "NM") e primeiro pregão sem a PN. Como a ON já negociava antes, a regra "antigo até o primeiro pregão do novo"
    (montar_volumes.py) cortaria a PN no primeiro negócio esparso da ON; por isso a data precisa ser explícita;
  - liquidez (regra nova da v11.2): a partir da data da sucessão, a ON é medida com os pregões da PN antes da data e os seus
    depois; antes da data, a ON continua com os próprios pregões. Presença pela regra E14: pregões com negócio / pregões do
    calendário em [year_before(f), f - 1 dia];
  - retorno documental (convenção do E03b/E19, correction_type "succession_documental"): (fechamento bruto de saída do código
    novo x proporção + proventos em dinheiro da B3 por ação antiga com data ex em (entrada, saída], somados em caixa, sem
    reinvestimento) / fechamento bruto de entrada do código antigo - 1; pontas da janela na formação v11.1 sem correções, com
    volume B3 (quantidade da COTAHIST) positivo nas duas; antes da sucessão contam os proventos da classe antiga, a partir dela
    os da nova (x proporção); evento em ações só com registro da B3 e documento (não há nenhum nas janelas).
"""
import calendar as calmod
import hashlib
import io
import json
import math
import zipfile
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import apply_return_corrections, load_return_corrections

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
REL = str(O.relative_to(ROOT)).replace("\\", "/")
FORM = ROOT / "data/audits/formacao_v11_1_20261004"
CAND = FORM / "candidatos_formacao_v11_1.csv"
RES = FORM / "resultado_sem_correcoes"
RET = RES / "retornos_formacao.parquet"
CAL = RES / "calendario.parquet"
PAINEL = RES / "painel_formacao.parquet"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004"
EVT = ROOT / "data/research/eventos_b3_20261002"
SERIE = ROOT / "data/research/serie_b3_20261002/series_b3.parquet"
V11_1_CORR = ROOT / "data/audits/revisao_v11_1_20261004/retornos/correcoes_v11_1.parquet"
E19_CORR = ROOT / "data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos/correcoes.csv"
E08 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa"
BDI_V2 = ["02", "05", "06", "07", "08", "58"]
CUTOFF = "2026-10-01"
RAW_WINDOW = 40
COLUNAS_CORR = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment",
                "exit_segment", "evidence", "return", "provider_symbol", "correction_type"]
COLUNAS_SUC = ["company_id", "ticker_antigo", "simbolo_antigo", "ticker_novo", "simbolo_novo", "data_sucessao", "proporcao", "tipo", "documento",
               "documento_sha256", "documento_publicado_em", "novo_negociava_antes", "pregoes_novo_antes", "observacao"]

# Casos, documentos e citações literais dos textos extraídos em textos/.
CASOS = {
    "E20-01": dict(
        empresa="Ultrapar", company_id="BR_CVM_018465", cvm="18465", antigo="UGPA4", novo="UGPA3", classe_antiga="PN", classe_nova="ON",
        proporcao=1.0, data_sucessao="2011-08-17", tipo="conversao_compulsoria", decisao="ligar", formacao_atravessada="2011-06-30",
        e08="E08-018465-2011-06-30",
        natureza=("Conversão compulsória da totalidade das PN em ON, 1 ON por PN, aprovada na AGE e na AGESP de 28/06/2011 (adesão ao Novo "
                  "Mercado); encerrado o prazo do direito de retirada em 01/08/2011, cada PN foi convertida em uma ON a partir de 17/08/2011, "
                  "quando as ON passaram a ser negociadas no Novo Mercado."),
        documento="CVM_ULTRAPAR_2011-08-01_FR_data_conversao.pdf",
        complementares=["CVM_ULTRAPAR_2011-06-28_AGE_ata.pdf", "CVM_ULTRAPAR_2011-06-28_AGESP_ata.pdf", "CVM_ULTRAPAR_2011-06-28_Aviso_conversao_retirada.pdf",
                        "CVM_ULTRAPAR_2011-04-04_FR_proposta_conversao.pdf", "CVM_ULTRAPAR_2011-08-17_CM_custodia.pdf",
                        "CVM_ULTRAPAR_2011-08-10_Aviso_dividendos.pdf", "CVM_ULTRAPAR_2011-08-10_RCA_ata_dividendos.pdf"],
        citacoes=["Fato relevante de 01/08/2011 (protocolo 299526): 'a partir de 17 de agosto de 2011, cada ação preferencial de sua emissão será "
                  "convertida em uma ação ordinária, e as ações ordinárias de emissão Ultrapar passarão a ser negociadas no segmento de listagem "
                  "Novo Mercado da BM&FBOVESPA'.",
                  "Ata da AGE de 28/06/2011: 'Foi aprovada por unanimidade dos detentores das ações votantes presentes a conversão da totalidade "
                  "de ações preferenciais da Companhia em ações ordinárias, na proporção de 1 (uma) ação preferencial para 1 (uma) ação ordinária'.",
                  "Ata da AGESP de 28/06/2011: 'Foi aprovada por detentores de 65,20% do total das ações preferenciais de emissão da Companhia a "
                  "conversão da totalidade de ações preferenciais da Companhia em ações ordinárias, na proporção de 1 (uma) ação preferencial "
                  "para 1 (uma) ação ordinária'."],
        proventos_doc=("Aviso aos acionistas de 10/08/2011 (protocolo 301144): dividendo de R$ 0,47 por ação, 'conforme Fato Relevante divulgado "
                       "em 1º de agosto de 2011, todas as ações preferenciais de emissão da Ultrapar serão convertidas em ações ordinárias em 17 "
                       "de agosto de 2011'; 'data base ... 17 de agosto de 2011 no Brasil' e 'ex-dividendos a partir de 18 de agosto de 2011'. "
                       "Confere com o registro da B3 (ON, R$ 0,47, data com 17/08/2011) e com a marca ED do UGPA3 a partir de 18/08/2011.")),
    "E20-02": dict(
        empresa="Eletropaulo", company_id="BR_CVM_014176", cvm="14176", antigo="ELPL4", novo="ELPL3", classe_antiga="PN", classe_nova="ON",
        proporcao=1.0, data_sucessao="2017-11-27", tipo="conversao_compulsoria", decisao="ligar", formacao_atravessada="2017-09-30",
        e08="E08-014176-2017-09-30",
        natureza=("Conversão compulsória da totalidade das PN em ON, 1 ON por PN, aprovada na AGE de 12/09/2017 e ratificada na AGESP dos "
                  "titulares de PN da mesma data (migração ao Novo Mercado); as PN deixaram de ser negociadas a partir de 27/11/2017, quando "
                  "as ON passaram ao Novo Mercado."),
        documento="CVM_ELETROPAULO_2017-11-22_FR_conversao.pdf",
        complementares=["CVM_ELETROPAULO_2017-09-12_AGE_ata.pdf", "CVM_ELETROPAULO_2017-09-12_AGESP_ata.pdf", "CVM_ELETROPAULO_2017-09-12_FR_aprovacao_AGE.pdf",
                        "CVM_ELETROPAULO_2017-09-28_Aviso_retirada.pdf", "CVM_ELETROPAULO_2017-11-01_Aviso_retirada.pdf",
                        "CVM_ELETROPAULO_2017-11-06_Aviso_migracao.pdf", "CVM_ELETROPAULO_2017-12-13_Aviso_dividendos_JCP.pdf"],
        citacoes=["Fato relevante de 22/11/2017 (protocolo 587312): 'a partir de 27 de novembro de 2017 as ações preferenciais deixarão de ser "
                  "negociadas em virtude de sua conversão em ações ordinárias (na proporção de uma ação ordinária para cada preferencial), que "
                  "passarão a ser negociadas no segmento especial de listagem da B3 ... denominado Novo Mercado'.",
                  "Ata da AGE de 12/09/2017, item 6.3: 'a conversão da totalidade das ações preferenciais de emissão da Companhia em ações "
                  "ordinárias, na proporção de uma ação preferencial para cada uma ação ordinária', sujeita à ratificação em assembleia especial.",
                  "Ata da AGESP de 12/09/2017, item 6.2: 'Ratificar, por maioria dos acionistas presentes, tendo sido computados 67.344.532 votos "
                  "favoráveis, 28.660 votos contrários e 2.242.726 abstenções, a deliberação ... que aprovou a conversão da totalidade das ações "
                  "preferenciais da Companhia em ações ordinárias'."],
        proventos_doc=("Nenhum provento com data ex na janela: a B3 não registra provento do ELPL entre 08/2017 e 03/2018, a COTAHIST não tem "
                       "marca ex (E*) do ELPL4 nem do ELPL3 na janela, e o único aviso de proventos do período (13/12/2017, protocolo 590272) "
                       "só marca o pagamento, em 19/12/2017, dos dividendos de 2016 aprovados na AGO/E de 20/04/2017 'aos acionistas titulares "
                       "de ações da Companhia na data-base de 20 de abril de 2017', fora da janela.")),
    "E20-03": dict(
        empresa="GPA", company_id="BR_CVM_014826", cvm="14826", antigo="PCAR4", novo="PCAR3", classe_antiga="PN", classe_nova="ON",
        proporcao=1.0, data_sucessao="2020-03-02", tipo="conversao_compulsoria", decisao="ligar", formacao_atravessada="2019-12-31",
        e08="E08-014826-2019-12-31",
        natureza=("Conversão compulsória da totalidade das PN em ON, 1 ON por PN, aprovada na AGE de 30/12/2019 e ratificada na AGESP dos "
                  "titulares de PN da mesma data (migração ao Novo Mercado); as PN deixaram de ser negociadas a partir de 02/03/2020, quando "
                  "só as ON passaram a ser negociadas, no Novo Mercado."),
        documento="CVM_GPA_2020-02-21_FR_data_migracao.pdf",
        complementares=["CVM_GPA_2019-12-30_AGE_ata.pdf", "CVM_GPA_2019-12-30_AGESP_ata.pdf", "CVM_GPA_2019-12-30_FR_aprovacao_migracao.pdf",
                        "CVM_GPA_2019-11-28_FR_proposta_novo_mercado.pdf", "CVM_GPA_2020-01-03_Aviso_recesso.pdf", "CVM_GPA_2020-02-06_Aviso_resultado_recesso.pdf",
                        "CVM_GPA_2020-02-14_FR_admissao_novo_mercado.pdf", "CVM_GPA_2020-03-02_CM_migracao.pdf",
                        "CVM_GPA_2020-02-19_Aviso_aumento_capital.pdf"],
        citacoes=["Fato relevante de 21/02/2020 (protocolo 740566): 'a partir do dia 2 de março de 2020 as ações preferenciais de emissão do GPA "
                  "deixarão de ser negociadas, em virtude da conversão de cada ação preferencial em uma ação ordinária, e serão negociadas apenas "
                  "ações ordinárias de sua emissão no Novo Mercado a partir dessa data'.",
                  "Ata da AGE de 30/12/2019, item 6.3: 'foi aprovada a conversão da totalidade das ações preferenciais de emissão da Companhia em "
                  "ações ordinárias, na proporção de 1 (uma) ação ordinária para cada 1 (uma) ação preferencial'.",
                  "Ata da AGESP de 30/12/2019, item 6.1: 'Aprovar, por maioria de votos, tendo sido computados 90.291.307 votos a favor, 2.236 votos "
                  "contrários e 977.729 abstenções, a conversão da totalidade das ações preferenciais'.",
                  "Comunicado de 02/03/2020: 'a partir da presente data, todas as ações do GPA são negociadas em mercado como ações ordinárias'."],
        proventos_doc=("Nenhum provento com data ex na janela: o único provento da B3 próximo é o dividendo das ON com data com 30/04/2020 (depois "
                       "da saída de 31/03/2020), e a COTAHIST não tem marca ex (E*) do PCAR4 nem do PCAR3 na janela. O aviso de aumento de capital "
                       "de 19/02/2020 (protocolo 739469) é exercício do plano de opções ('decorrente do exercício de opções outorgadas a "
                       "determinados colaboradores', 37.777 PN), sem direito de preferência aos acionistas.")),
}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def br(x, n=2):
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x):
    return "n/d" if x is None else br(100 * x, 4) + " %"


def year_before(day):  # marketdata.services.liquidity.year_before
    d = date.fromisoformat(day)
    return d.replace(year=d.year - 1, day=min(d.day, calmod.monthrange(d.year - 1, d.month)[1])).isoformat()


def vista_bars(tickers):
    """Uma linha por código e pregão (mercado 010, BDI v2, a primeira do arquivo), como montar_volumes.py da formação v11."""
    return (pl.scan_parquet(VISTA / "anos/*.parquet")
            .filter(pl.col("ticker").is_in(tickers) & (pl.col("market_type_code") == "010") & pl.col("bdi_code").is_in(BDI_V2)
                    & (pl.col("date") <= CUTOFF))
            .select("ticker", "date", "bdi_code", "share_spec", "isin", "quote_factor", "dist_number", "open", "close_raw", "close_per_unit",
                    "trades_count", "quantity", "volume", "source_file", "source_line")
            .collect().sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True)
            .with_columns(pl.col("date").str.to_date()))


def raw_scan(years, windows):
    """Linhas brutas (todos os mercados) cujo código começa por um dos radicais, em pregões dentro da janela do radical."""
    manifest = json.loads((VISTA / "manifest.json").read_text("utf8"))
    paths = {Path(k.replace("\\", "/")).name: (ROOT / k.replace("\\", "/"), v) for k, v in manifest["source_files_sha256"].items()}
    rows, checked = [], {}
    for y in sorted(years):
        name = f"COTAHIST_A{y}.ZIP"
        path, expected = paths[name]
        got = sha(path)
        if got != expected:
            raise SystemExit(f"sha256 do bruto diverge: {name}")
        checked[name] = got
        with zipfile.ZipFile(path) as z:
            member = [n for n in z.namelist() if n.upper().endswith(".TXT")][0]
            with z.open(member) as fh:
                for i, raw in enumerate(io.TextIOWrapper(fh, encoding="latin1"), start=1):
                    if not raw.startswith("01"):
                        continue
                    code = raw[12:24].strip()
                    if code[:4] not in windows:
                        continue
                    d = f"{raw[2:6]}-{raw[6:8]}-{raw[8:10]}"
                    lo, hi = windows[code[:4]]
                    if not lo <= d <= hi:
                        continue
                    fat = int(raw[210:217])
                    rows.append({"date": d, "codneg": code, "tpmerc": raw[24:27], "bdi": raw[10:12], "especi": raw[39:49].strip(),
                                 "isin": raw[230:242], "dismes": int(raw[242:245]), "fatcot": fat,
                                 "abertura": int(raw[56:69]) / 100, "fechamento": int(raw[108:121]) / 100,
                                 "fechamento_por_acao": int(raw[108:121]) / 100 / fat, "negocios": int(raw[147:152]),
                                 "quantidade": int(raw[152:170]), "volume": int(raw[170:188]) / 100, "arquivo": name, "linha": i})
    return pl.DataFrame(rows).sort("codneg", "date", "tpmerc"), checked


def presence(chain, sessions, f):
    start, end = date.fromisoformat(year_before(f)), date.fromisoformat(f) - timedelta(days=1)
    s = sessions.filter((pl.col("date") >= start) & (pl.col("date") <= end))
    traded = s.join(chain.filter(pl.col("trades_count") > 0).select("date").unique(), on="date", how="inner").height
    return s.height, traded, (traded / s.height if s.height else None), str(start), str(end)


def main():
    fontes = {r["arquivo"].split("/", 1)[1]: r for r in json.loads((O / "fontes.json").read_text("utf8"))}
    for name, f in fontes.items():  # os textos/ e as fontes conferem com o manifesto
        if sha(O / f["arquivo"]) != f["sha256"]:
            raise SystemExit(f"sha256 diverge: {name}")
    cand = pl.read_csv(CAND, infer_schema_length=0)
    sessions = pl.read_parquet(CAL).select("date").sort("date")
    sl = sessions["date"].to_list()
    pos = {d: i for i, d in enumerate(sl)}
    painel = pl.read_parquet(PAINEL, columns=["company_id", "formation_date", "selection_reason", "ticker", "candidate_ticker", "presence",
                                              "liquidity_95", "full_history", "coverage_fraction"]).with_columns(pl.col("formation_date").cast(pl.Date))

    def doc(name):
        f = fontes[name]
        d = {"arquivo": f"{REL}/{f['arquivo']}", "url": f["url"], "sha256": f["sha256"], "publicado_em": f["data_disponibilidade"]}
        if "conferencia_e08" in f:
            d["conferencia_e08"] = f["conferencia_e08"]
        return d

    def sym(company, ticker):
        s = cand.filter((pl.col("company_id") == company) & (pl.col("ticker") == ticker))["provider_symbol"].unique().to_list()
        if len(s) != 1:
            raise SystemExit(f"símbolo ambíguo ou ausente: {company} {ticker} {s}")
        return s[0]

    tickers = sorted({c[k] for c in CASOS.values() for k in ("antigo", "novo")})
    bars = vista_bars(tickers)

    # ---------------- candidatos atuais (formação v11.1)
    cand_rows = cand.filter(pl.col("company_id").is_in([c["company_id"] for c in CASOS.values()]) & pl.col("ticker").is_in(tickers))
    cand_rows.write_csv(O / "candidatos.csv")

    # ---------------- junções na COTAHIST à vista
    juncs, near, before_rows = {}, [], []
    for cid, c in CASOS.items():
        d = date.fromisoformat(c["data_sucessao"])
        o = bars.filter(pl.col("ticker") == c["antigo"]).sort("date")
        n = bars.filter(pl.col("ticker") == c["novo"]).sort("date")
        last_old = o.filter(pl.col("date") < d)["date"].max()
        lo = o.filter(pl.col("date") == last_old).row(0, named=True)
        first_new = n.filter(pl.col("date") >= d)["date"].min()
        fn = n.filter(pl.col("date") == first_new).row(0, named=True)
        between = sessions.filter((pl.col("date") > last_old) & (pl.col("date") < first_new))
        new_before = n.filter(pl.col("date") < d)
        old_after = o.filter(pl.col("date") >= d)
        i_last = pos[last_old]
        w250 = sessions.filter((pl.col("date") <= last_old) & (pl.col("date") > sl[max(i_last - 250, 0)]))
        nb250 = new_before.join(w250, on="date", how="semi")
        ob250 = o.join(w250, on="date", how="semi")
        spec_before = sorted(set(new_before["share_spec"].str.split(" ").list.last()))
        spec_after = n.filter((pl.col("date") >= d) & (pl.col("date") <= sl[min(pos[first_new] + 20, len(sl) - 1)]))["share_spec"].str.split(" ").list.last()
        prop = c["proporcao"]
        juncs[cid] = {
            "id": cid, "company_id": c["company_id"], "empresa": c["empresa"], "ticker_antigo": c["antigo"], "ticker_novo": c["novo"], "proporcao": prop,
            "data_sucessao_documento": d, "isin_antigo": lo["isin"], "isin_novo": fn["isin"], "espec_antigo_ultimo": lo["share_spec"],
            "espec_novo_primeiro": fn["share_spec"], "segmentos_novo_antes": "; ".join(spec_before),
            "segmentos_novo_20_pregoes_depois": "; ".join(sorted(set(spec_after))),
            "ultimo_pregao_antigo": last_old, "primeiro_pregao_novo_sucessor": first_new, "primeiro_pregao_novo_igual_data": first_new == d,
            "pregoes_entre": between.height, "datas_entre": "; ".join(between["date"].cast(pl.String).to_list()),
            "antigo_negociou_depois": old_after.height > 0, "antigo_pregoes_depois": old_after.height,
            "novo_negociava_antes": new_before.height > 0, "novo_pregoes_antes": new_before.height,
            "novo_primeiro_negocio_antes": new_before["date"].min(), "novo_ultimo_negocio_antes": new_before["date"].max(),
            "novo_quantidade_antes": int(new_before["quantity"].sum()), "novo_volume_antes": float(new_before["volume"].sum()),
            "novo_negocios_antes": int(new_before["trades_count"].sum()), "novo_quantidade_mediana_por_pregao_antes": float(new_before["quantity"].median()),
            "pregoes_250": w250.height, "novo_pregoes_250_antes": nb250.height, "novo_presenca_250_antes": nb250.height / w250.height,
            "novo_volume_250_antes": float(nb250["volume"].sum()), "novo_quantidade_250_antes": int(nb250["quantity"].sum()),
            "antigo_pregoes_250_antes": ob250.height, "antigo_presenca_250_antes": ob250.height / w250.height,
            "antigo_volume_250_antes": float(ob250["volume"].sum()), "antigo_quantidade_250_antes": int(ob250["quantity"].sum()),
            "razao_volume_novo_antigo_250": float(nb250["volume"].sum()) / float(ob250["volume"].sum()),
            "fech_antigo": lo["close_per_unit"], "fech_novo": fn["close_per_unit"], "abert_novo": fn["open"] / fn["quote_factor"],
            "ln_salto_fechamento": math.log(fn["close_per_unit"] * prop / lo["close_per_unit"]),
            "ln_salto_abertura": math.log(fn["open"] / fn["quote_factor"] * prop / lo["close_per_unit"]),
            "linha_antigo": f"{lo['source_file']} linha {lo['source_line']}", "linha_novo": f"{fn['source_file']} linha {fn['source_line']}",
            "volume_antigo_ultimo": lo["volume"], "volume_novo_primeiro": fn["volume"], "quantidade_novo_primeiro": fn["quantity"],
            "primeiro_negocio_novo_cotahist": n["date"].min(),
        }
        if not juncs[cid]["primeiro_pregao_novo_igual_data"]:
            raise SystemExit(f"{cid}: o primeiro pregão da ON como sucessora não é a data do documento")
        lo_s, hi_s = sl[max(i_last - 15, 0)], sl[min(pos[first_new] + 15, len(sl) - 1)]
        near.append(bars.filter(pl.col("ticker").is_in([c["antigo"], c["novo"]]) & (pl.col("date") >= lo_s) & (pl.col("date") <= hi_s))
                    .with_columns(pl.lit(cid).alias("caso")))
        before_rows.append(new_before.with_columns(pl.lit(cid).alias("caso"), pl.lit(c["company_id"]).alias("company_id")))
    pl.concat(near).select("caso", "date", "ticker", "isin", "share_spec", "bdi_code", "quote_factor", "dist_number", "open", "close_per_unit",
                           "trades_count", "quantity", "volume", "source_file", "source_line").sort("caso", "date", "ticker").write_csv(O / "pregoes_juncoes.csv")
    pl.concat(before_rows).select("caso", "company_id", "date", "ticker", "isin", "share_spec", "close_per_unit", "trades_count", "quantity", "volume",
                                  "source_file", "source_line").sort("caso", "date").write_csv(O / "negocios_on_antes.csv")

    # ---------------- arquivos brutos: todos os mercados, 40 pregões de cada lado
    windows, years = {}, set()
    for cid, j in juncs.items():
        lo_s = sl[max(pos[j["ultimo_pregao_antigo"]] - RAW_WINDOW, 0)]
        hi_s = sl[min(pos[j["primeiro_pregao_novo_sucessor"]] + RAW_WINDOW, len(sl) - 1)]
        windows[j["ticker_antigo"][:4]] = (str(lo_s), str(hi_s))
        years |= set(range(lo_s.year, hi_s.year + 1))
    raw, raw_sha = raw_scan(years, windows)
    raw.write_csv(O / "cotahist_bruto_juncoes.csv")
    r = raw.with_columns(pl.col("date").str.to_date())
    base = pl.col("codneg").str.replace(r"^([A-Z]{4}\d{1,2})[A-Z]$", "${1}")  # fracionário (F) e termo (T) contam como o código
    for cid, j in juncs.items():
        lo_s, hi_s = (date.fromisoformat(x) for x in windows[j["ticker_antigo"][:4]])
        old_after = r.filter((base == j["ticker_antigo"]) & (pl.col("date") > j["ultimo_pregao_antigo"]))
        new_before = r.filter((base == j["ticker_novo"]) & (pl.col("date") < j["primeiro_pregao_novo_sucessor"]))
        nb_vista = bars.filter((pl.col("ticker") == j["ticker_novo"]) & (pl.col("date") < j["primeiro_pregao_novo_sucessor"]) & (pl.col("date") >= lo_s))
        j.update({"bruto_janela": f"{lo_s} a {hi_s}", "bruto_antigo_depois": old_after.height,
                  "bruto_antigo_depois_mercados": ", ".join(sorted(set(old_after["tpmerc"]))) if old_after.height else "",
                  "bruto_novo_antes_linhas": new_before.height,
                  "bruto_novo_antes_mercados": ", ".join(sorted(set(new_before["codneg"] + " " + new_before["tpmerc"]))),
                  "bruto_novo_antes_quantidade": int(new_before["quantidade"].sum()) if new_before.height else 0,
                  "bruto_novo_antes_volume": float(new_before["volume"].sum()) if new_before.height else 0.0,
                  "vista_novo_antes_na_janela_bruta": nb_vista.height})
    pl.DataFrame(list(juncs.values())).write_csv(O / "juncoes.csv")

    # ---------------- liquidez por formação: v11.1 (só a ON) e regra nova (PN antes da data, ON a partir dela)
    lrows = []
    for cid, c in CASOS.items():
        j = juncs[cid]
        d = date.fromisoformat(c["data_sucessao"])
        o = bars.filter((pl.col("ticker") == c["antigo"]) & (pl.col("date") < d))
        n_all = bars.filter(pl.col("ticker") == c["novo"])
        n = n_all.filter(pl.col("date") >= d)
        fd = painel.filter(pl.col("company_id") == c["company_id"]).sort("formation_date")["formation_date"].to_list()
        prev = [f for f in fd if f <= d][-1:]  # última formação antes da troca (a ON continua com os próprios pregões)
        after = [f for f in fd if f > d][:6]
        for f in prev + after:
            fs = str(f)
            exp, t_new, p_new, ws, we = presence(n_all, sessions, fs)
            if f > d:
                _, t_link, p_link, _, _ = presence(pl.concat([o, n]), sessions, fs)
            else:
                t_link, p_link = t_new, p_new  # antes da data a regra nova não muda nada
            _, t_old, p_old, _, _ = presence(o, sessions, fs)
            pv = painel.filter((pl.col("company_id") == c["company_id"]) & (pl.col("formation_date") == f)).row(0, named=True)
            lrows.append({"id": cid, "company_id": c["company_id"], "formation_date": fs, "antes_da_sucessao": f <= d, "janela": f"{ws} a {we}",
                          "pregoes": exp, "v11_1_selection_reason": pv["selection_reason"], "v11_1_ticker": pv["ticker"],
                          "v11_1_candidate_ticker": pv["candidate_ticker"], "v11_1_presence": pv["presence"], "v11_1_full_history": pv["full_history"],
                          "v11_1_liquidity_95": pv["liquidity_95"],
                          "presenca_so_on": p_new, "pregoes_negociados_so_on": t_new, "presenca_pn": p_old, "pregoes_negociados_pn": t_old,
                          "presenca_regra_nova": p_link, "pregoes_negociados_regra_nova": t_link, "regra_nova_passa_95": (p_link or 0) >= 0.95,
                          "janela_comeca_antes_da_sucessao": date.fromisoformat(ws) < d})
    liq = pl.DataFrame(lrows)
    liq.write_csv(O / "liquidez_formacoes.csv")

    # ---------------- retornos documentais das janelas que atravessam a sucessão
    ret = pl.read_parquet(RET)
    cash = pl.read_parquet(EVT / "eventos_dinheiro.parquet").with_columns(
        pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("data_com"),
        (pl.col("valueCash").str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)
         / pl.col("quotedPerShares").str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)).alias("valor_por_acao"))
    stock = pl.read_parquet(EVT / "eventos_acoes.parquet").with_columns(pl.col("lastDatePrior").str.to_date("%d/%m/%Y", strict=False).alias("data_com"))
    serie = pl.scan_parquet(SERIE).select("provider_symbol", "date", "adjustment_segment").collect()
    all_sessions = sorted(set(sl) | set(bars["date"].to_list()))

    def ex_date(x):  # o evento vale no primeiro pregão depois da data com (regra da série B3)
        return min(s for s in all_sessions if s > x)

    corr, auto, janelas = [], [], []
    for cid, c in CASOS.items():
        j = juncs[cid]
        d = date.fromisoformat(c["data_sucessao"])
        s_old, s_new = sym(c["company_id"], c["antigo"]), sym(c["company_id"], c["novo"])
        w = ret.filter((pl.col("company_id") == c["company_id"]) & (pl.col("provider_symbol") == s_old) & (pl.col("exit") > j["ultimo_pregao_antigo"]))
        if w.height != 1 or str(w["formation_date"][0]) != c["formacao_atravessada"]:
            raise SystemExit(f"{cid}: janelas que atravessam a sucessão diferentes do esperado: {w.select('formation_date').rows()}")
        rr = w.row(0, named=True)
        janelas.append({"id": cid, "company_id": c["company_id"], "formation_date": str(rr["formation_date"]), "provider_symbol": rr["provider_symbol"],
                        "entry": str(rr["entry"]), "exit": str(rr["exit"]), "return_status": rr["return_status"],
                        "entry_close_v11_1": rr["entry_close"], "exit_close_v11_1": rr["exit_close"]})
        if rr["return_status"] != "adjusted_close_missing_at_endpoint":
            raise SystemExit(f"{cid}: status inesperado {rr['return_status']}")
        e0 = bars.filter((pl.col("ticker") == c["antigo"]) & (pl.col("date") == rr["entry"]))
        e1 = bars.filter((pl.col("ticker") == c["novo"]) & (pl.col("date") == rr["exit"]))
        if e0.height != 1 or e1.height != 1 or not rr["entry"] < d <= rr["exit"]:
            raise SystemExit(f"{cid}: ponta sem negócio ou janela que não atravessa")
        c0, c1 = e0.row(0, named=True), e1.row(0, named=True)
        if c0["quantity"] <= 0 or c1["quantity"] <= 0:
            raise SystemExit("volume B3 nulo numa ponta")
        if abs(c0["close_per_unit"] - rr["entry_close"]) > 1e-9:
            raise SystemExit(f"{cid}: fechamento de entrada diverge do da formação v11.1")
        code = c["antigo"][:4]
        ev_all = cash.filter(pl.col("code") == code).with_columns(pl.col("data_com").map_elements(ex_date, return_dtype=pl.Date).alias("data_ex"))
        na_entrada = ev_all.filter((pl.col("data_ex") == rr["entry"]) & (pl.col("typeStock") == c["classe_antiga"]))
        ev = ev_all.filter((pl.col("data_ex") > rr["entry"]) & (pl.col("data_ex") <= rr["exit"]))
        ev_janela_todas = ev.select("typeStock", "corporateAction", "valueCash", pl.col("data_com").cast(pl.String), pl.col("data_ex").cast(pl.String)).to_dicts()
        ev = ev.filter(((pl.col("data_ex") < d) & (pl.col("typeStock") == c["classe_antiga"])) | ((pl.col("data_ex") >= d) & (pl.col("typeStock") == c["classe_nova"])))
        ev = ev.unique(["typeStock", "corporateAction", "dateApproval", "lastDatePriorEx", "valueCash"], maintain_order=True)  # duplicata da fonte
        ev = ev.with_columns(pl.when(pl.col("data_ex") >= d).then(pl.col("valor_por_acao") * c["proporcao"]).otherwise(pl.col("valor_por_acao")).alias("por_acao_antiga"))
        st = stock.filter((pl.col("code") == code) & (pl.col("data_com") >= rr["entry"]) & (pl.col("data_com") < rr["exit"]))
        if st.height:
            raise SystemExit(f"evento em ações da B3 na janela, tratar com documento: {st}")
        rw = r.filter(pl.col("codneg").str.starts_with(code) & (pl.col("date") > rr["entry"]) & (pl.col("date") <= rr["exit"]))
        bw = windows[code]
        if not (bw[0] <= str(rr["entry"]) and str(rr["exit"]) <= bw[1]):
            raise SystemExit(f"{cid}: a janela de retorno não está dentro do recorte bruto")
        rw_other = rw.filter(~pl.col("tpmerc").is_in(["070", "080", "012", "013"]) & ~base.is_in([c["antigo"], c["novo"]]))
        rw_marks = rw.filter(pl.col("especi").str.contains(r"^\S+\s+E[A-Z]{0,2}(?:\s|$)"))
        bruto_txt = (f"brutos (todos os mercados) de {rr['entry']} a {rr['exit']}: códigos do radical {code} fora de opções e de "
                     f"{c['antigo']}/{c['novo']} (fracionário e termo incluídos): {rw_other.height}; marcas ex: "
                     + ("; ".join(sorted(set(rw_marks["codneg"] + " " + rw_marks["especi"] + " " + rw_marks["date"].cast(pl.String).str.slice(0, 7)))) or "nenhuma"))
        # conferência independente das pontas nos arquivos brutos (mercado 010)
        b0 = r.filter((pl.col("codneg") == c["antigo"]) & (pl.col("tpmerc") == "010") & (pl.col("date") == rr["entry"]))
        b1 = r.filter((pl.col("codneg") == c["novo"]) & (pl.col("tpmerc") == "010") & (pl.col("date") == rr["exit"]))
        if (b0.height != 1 or b1.height != 1 or abs(b0["fechamento_por_acao"][0] - c0["close_per_unit"]) > 1e-9
                or abs(b1["fechamento_por_acao"][0] - c1["close_per_unit"]) > 1e-9 or b0["quantidade"][0] != c0["quantity"] or b1["quantidade"][0] != c1["quantity"]):
            raise SystemExit(f"{cid}: pontas da COTAHIST à vista divergem dos arquivos brutos")
        prov = float(ev["por_acao_antiga"].sum()) if ev.height else 0.0
        ent = c0["close_per_unit"]
        sai = c1["close_per_unit"] * c["proporcao"] + prov
        marks = (bars.filter(pl.col("ticker").is_in([c["antigo"], c["novo"]]) & (pl.col("date") > rr["entry"]) & (pl.col("date") <= rr["exit"]))
                 .with_columns(pl.col("share_spec").str.extract(r"^\S+\s+(E[A-Z]{0,2})(?:\s|$)", 1).alias("_m")))
        marks = marks.filter(pl.col("_m").str.starts_with("E")).group_by("ticker", "_m").agg(pl.col("date").min().alias("de"), pl.col("date").max().alias("ate"))
        marks_txt = "; ".join(f"{t} {m} de {a} a {b}" for t, m, a, b in marks.sort("de").rows()) or "nenhuma"
        seg0 = serie.filter((pl.col("provider_symbol") == s_old.replace(".SA", ".B3")) & (pl.col("date") == rr["entry"]))["adjustment_segment"]
        seg1 = serie.filter((pl.col("provider_symbol") == c["novo"] + ".B3") & (pl.col("date") == rr["exit"]))["adjustment_segment"]
        prov_txt = "; ".join(f"{a} {t} {k}: R$ {br(v, 9)} por ação {'nova x ' + br(c['proporcao'], 0) if dx >= str(d) else 'antiga'} = R$ {br(p, 9)} (data com {dc}, ex {dx})"
                             for a, t, k, v, p, dc, dx in ev.select("code", "typeStock", "corporateAction", "valor_por_acao", "por_acao_antiga",
                                                                     pl.col("data_com").cast(pl.String), pl.col("data_ex").cast(pl.String)).rows()) or "nenhum"
        na_entrada_txt = "; ".join(f"{k} R$ {br(v, 9)} por ação (data com {dc}, ex {dx})" for k, v, dc, dx in na_entrada.select(
            "corporateAction", "valor_por_acao", pl.col("data_com").cast(pl.String), pl.col("data_ex").cast(pl.String)).rows())
        retorno = sai / ent - 1
        d0 = doc(c["documento"])
        evid = (f"E20 {cid}, {c['antigo']} {rr['formation_date']}, janela {rr['entry']} a {rr['exit']}: a janela atravessa a sucessão "
                f"{c['antigo']} -> {c['novo']} ({c['tipo']}, {br(c['proporcao'], 0)} ação(ões) nova(s) por antiga, data da sucessão {c['data_sucessao']}; "
                f"a ON já negociava antes, {j['novo_pregoes_antes']} pregões desde 2010; documento {c['documento']}, publicado em {d0['publicado_em']}, "
                f"sha256 {d0['sha256'][:16]}…). A série {s_old} acaba em {j['ultimo_pregao_antigo']} e a janela ficou sem retorno na v11.1 "
                f"({rr['return_status']}). Retorno documental (convenção E03b, sem reinvestimento): entrada R$ {br(ent)} ({c['antigo']}, COTAHIST "
                f"{c0['source_file']} linha {c0['source_line']}, {c0['quantity']} ações); saída R$ {br(c1['close_per_unit'])} ({c['novo']}, "
                f"{c1['source_file']} linha {c1['source_line']}, {c1['quantity']} ações) x {br(c['proporcao'], 0)} + proventos da B3 em caixa "
                f"R$ {br(prov, 9)} ({prov_txt}); sem evento em ações da B3 na janela"
                + (f"; com ex na própria entrada, já fora do fechamento de entrada e por isso não somados: {na_entrada_txt}" if na_entrada.height else "")
                + f". Marcas ex na COTAHIST da janela: {marks_txt}. Retorno {pct(retorno)}; conhecido na saída ({rr['exit']}). "
                f"Segmentos: série B3 {s_old.replace('.SA', '.B3')} na entrada e {c['novo']}.B3 na saída (informativo).")
        corr.append({"company_id": c["company_id"], "formation_date": str(rr["formation_date"]), "entry": str(rr["entry"]), "exit": str(rr["exit"]),
                     "entry_adjusted": ent, "exit_adjusted": sai, "entry_volume": c0["quantity"], "exit_volume": c1["quantity"],
                     "entry_segment": int(seg0[0]) if seg0.len() else None, "exit_segment": int(seg1[0]) if seg1.len() else None,
                     "evidence": evid, "return": retorno, "provider_symbol": rr["provider_symbol"], "correction_type": "succession_documental"})
        auto.append({"id": cid, "company_id": c["company_id"], "formation_date": str(rr["formation_date"]), "provider_symbol": rr["provider_symbol"],
                     "entrada": str(rr["entry"]), "saida": str(rr["exit"]), "fech_entrada": ent, "linha_entrada": f"{c0['source_file']} linha {c0['source_line']}",
                     "quantidade_entrada": c0["quantity"], "fech_saida_novo": c1["close_per_unit"], "linha_saida": f"{c1['source_file']} linha {c1['source_line']}",
                     "quantidade_saida": c1["quantity"], "proporcao": c["proporcao"], "proventos": prov, "proventos_detalhe": prov_txt,
                     "proventos_b3_na_janela_todas_as_classes": ev_janela_todas, "proventos_documento": c["proventos_doc"],
                     "marcas_ex": marks_txt, "brutos_na_janela": bruto_txt, "brutos_outros_codigos": rw_other.height,
                     "eventos_acoes_b3_na_janela": st.height, "retorno": retorno})
    cdf = pl.DataFrame(corr, schema_overrides={"entry_segment": pl.Int64, "exit_segment": pl.Int64}).select(COLUNAS_CORR)
    if pl.read_csv(E19_CORR, n_rows=1).columns != COLUNAS_CORR:
        raise SystemExit("colunas diferentes das do E19")
    cdf.write_csv(O / "correcoes.csv")

    # conferência: aplica sobre os retornos sem correções da formação v11.1 (só leitura), sem chave repetida com a v11.1
    c_loaded = load_return_corrections(O / "correcoes.csv")
    applied = apply_return_corrections(ret, c_loaded, strict=True)
    hit = applied.join(c_loaded.select("company_id", "formation_date"), on=["company_id", "formation_date"], how="semi")
    v11_1 = pl.read_parquet(V11_1_CORR).select("company_id", pl.col("formation_date").cast(pl.Date))
    dup = c_loaded.select("company_id", "formation_date").join(v11_1, on=["company_id", "formation_date"], how="semi")
    conf = {"linhas": cdf.height, "aplicadas_strict": hit.height, "status_depois": hit["return_status"].to_list(),
            "retornos_depois": hit["return_yahoo_adj"].to_list(), "tipo": hit["return_correction_type"].to_list(),
            "fonte_preco_depois": hit["entry_price_source"].to_list(),
            "chaves_ja_corrigidas_na_v11_1": dup.height, "correcoes_v11_1_lidas": str(V11_1_CORR.relative_to(ROOT)).replace("\\", "/"),
            "correcoes_v11_1_sha256": sha(V11_1_CORR), "janelas_atravessadas": janelas,
            "retornos_lidos": str(RET.relative_to(ROOT)).replace("\\", "/"), "retornos_sha256": sha(RET)}
    if hit.height != cdf.height or set(conf["status_depois"]) != {"observed"} or dup.height:
        raise SystemExit(f"conferência falhou: {conf}")
    for a in auto:
        x = hit.filter((pl.col("company_id") == a["company_id"]) & (pl.col("formation_date").cast(pl.String) == a["formation_date"])).row(0, named=True)
        if abs(x["return_yahoo_adj"] - a["retorno"]) > 1e-12 or x["provider_symbol"] != a["provider_symbol"]:
            raise SystemExit(f"conferência falhou: {a['id']}")
    elpl_opa = (pl.read_parquet(V11_1_CORR).filter((pl.col("company_id") == "BR_CVM_014176") & (pl.col("formation_date").cast(pl.String) == "2019-09-30"))
                .select("provider_symbol", "correction_type").to_dicts())
    conf["outra_correcao_v11_1_mesmas_companhias"] = {"BR_CVM_014176 2019-09-30": elpl_opa}
    (O / "autoconferencia_correcoes.json").write_text(json.dumps(conf, ensure_ascii=False, indent=1, default=str), encoding="utf8")

    # ---------------- decisões, sucessões e resultado
    dec_rows, suc_rows, itens = [], [], []
    for cid, c in CASOS.items():
        j = juncs[cid]
        d0 = doc(c["documento"])
        comps = [doc(x) for x in c["complementares"]]
        l = liq.filter(pl.col("id") == cid)
        lost = l.filter(~pl.col("antes_da_sucessao") & pl.col("v11_1_selection_reason").is_in(["history_incomplete", "below_threshold"]))
        recup = lost.filter(pl.col("regra_nova_passa_95"))
        presos = lost.filter(~pl.col("regra_nova_passa_95"))
        efeito = (f"recupera {recup.height} formação(ões) ({', '.join(recup['formation_date'].to_list())})" if recup.height else "não recupera formação")
        if presos.height:
            efeito += f"; continuam abaixo de 95%: {', '.join(presos['formation_date'].to_list())}"
        liq_txt = "; ".join(f"{r['formation_date']}: v11.1 {r['v11_1_selection_reason']} ({r['v11_1_candidate_ticker']}, presença {br(r['v11_1_presence'], 3)}, "
                            f"full_history {str(r['v11_1_full_history']).lower()}), regra nova {br(r['presenca_regra_nova'], 3)} ({r['pregoes_negociados_regra_nova']}/{r['pregoes']})"
                            for r in lost.iter_rows(named=True))
        cands = cand_rows.filter(pl.col("company_id") == c["company_id"]).sort("ticker")
        cand_txt = "; ".join(f"{r['provider_symbol']} ({r['share_class']}) válido de {r['valid_from']} a {r['valid_to'] or 'hoje'}"
                             f"{', censurado à esquerda' if r['left_censored'] == 'true' else ''}, antecessor '{r['predecessor_ticker'] or ''}'"
                             for r in cands.iter_rows(named=True))
        a = next(x for x in auto if x["id"] == cid)
        mot = (f"Mesmo emissor (CVM {c['cvm']}); conversão compulsória da totalidade das PN em ON, {br(c['proporcao'], 0)} por 1, aprovada em AGE e "
               f"ratificada pelos preferencialistas, com a data documentada antes da troca ({d0['publicado_em']}). Nenhum pregão entre o último "
               f"{c['antigo']} ({j['ultimo_pregao_antigo']}) e a ON como sucessora ({j['primeiro_pregao_novo_sucessor']}); o {c['antigo']} não negociou "
               f"depois em nenhum mercado (COTAHIST à vista desde 2010; arquivos brutos, todos os mercados, {j['bruto_janela']}). A ON já existia e "
               f"negociava pouco: {j['novo_pregoes_antes']} pregões com negócio desde 2010 (mediana de {br(j['novo_quantidade_mediana_por_pregao_antes'], 0)} "
               f"ações por pregão), {j['novo_pregoes_250_antes']} nos 250 pregões antes da troca (presença {br(j['novo_presenca_250_antes'], 3)}), com "
               f"volume de R$ {br(j['novo_volume_250_antes'], 0)} contra R$ {br(j['antigo_volume_250_antes'], 0)} da PN "
               f"({br(100 * j['razao_volume_novo_antigo_250'], 5)} %); não são classes que negociaram juntas no sentido da recusa JPSA4/JPSA3. "
               f"Na data da sucessão a ON passa de '{j['segmentos_novo_antes']}' para 'NM' (Novo Mercado). Salto na junção ln "
               f"{br(j['ln_salto_fechamento'], 4)} (fechamento) e {br(j['ln_salto_abertura'], 4)} (abertura).")
        row = {"id": cid, "company_id": c["company_id"], "empresa": c["empresa"], "ticker_antigo": c["antigo"], "simbolo_antigo": sym(c["company_id"], c["antigo"]),
               "isin_antigo": j["isin_antigo"], "ticker_novo": c["novo"], "simbolo_novo": sym(c["company_id"], c["novo"]), "isin_novo": j["isin_novo"],
               "decisao": c["decisao"], "tipo": c["tipo"], "proporcao": c["proporcao"], "data_sucessao": c["data_sucessao"], "natureza": c["natureza"],
               "ultimo_pregao_antigo": str(j["ultimo_pregao_antigo"]), "primeiro_pregao_novo_sucessor": str(j["primeiro_pregao_novo_sucessor"]),
               "pregoes_entre": j["pregoes_entre"], "antigo_negociou_depois": j["antigo_negociou_depois"], "bruto_antigo_depois_todos_mercados": j["bruto_antigo_depois"],
               "novo_negociava_antes": j["novo_negociava_antes"], "pregoes_novo_antes": j["novo_pregoes_antes"], "novo_primeiro_negocio_antes": str(j["novo_primeiro_negocio_antes"]),
               "novo_volume_antes": j["novo_volume_antes"], "novo_pregoes_250_antes": j["novo_pregoes_250_antes"], "novo_presenca_250_antes": round(j["novo_presenca_250_antes"], 6),
               "novo_volume_250_antes": j["novo_volume_250_antes"], "antigo_volume_250_antes": j["antigo_volume_250_antes"],
               "razao_volume_novo_antigo_250": j["razao_volume_novo_antigo_250"], "fech_antigo": j["fech_antigo"], "fech_novo": j["fech_novo"],
               "ln_salto_fechamento": round(j["ln_salto_fechamento"], 6), "ln_salto_abertura": round(j["ln_salto_abertura"], 6),
               "cotacoes": f"{j['linha_antigo']} / {j['linha_novo']}", "documento": d0["arquivo"], "documento_url": d0["url"], "documento_sha256": d0["sha256"],
               "documento_publicado_em": d0["publicado_em"], "documento_antes_da_troca": d0["publicado_em"] < c["data_sucessao"],
               "documento_igual_ao_e08": d0.get("conferencia_e08", {}).get("mesmo_sha256"), "item_e08": c["e08"],
               "documentos_complementares": "; ".join(f"{x['arquivo']} ({x['publicado_em']}, {x['sha256']})" for x in comps),
               "citacoes": " | ".join(c["citacoes"]), "motivo": mot, "candidatos_v11_1": cand_txt, "efeito_liquidez": efeito, "liquidez_detalhe": liq_txt,
               "formacao_atravessada": c["formacao_atravessada"], "retorno_documental": a["retorno"]}
        dec_rows.append(row)
        obs = (f"{c['natureza']} A ON já negociava antes: {j['novo_pregoes_antes']} pregões desde 2010 (primeiro {j['novo_primeiro_negocio_antes']}), "
               f"{j['novo_pregoes_250_antes']} nos 250 pregões antes da troca, R$ {br(j['novo_volume_250_antes'], 0)} contra R$ {br(j['antigo_volume_250_antes'], 0)} "
               f"da PN. Regra: a partir de {c['data_sucessao']} a liquidez da ON usa os pregões do {c['antigo']} antes da data e os seus depois; antes da "
               f"data, a ON continua com os próprios pregões. Junção na COTAHIST: último {c['antigo']} {j['ultimo_pregao_antigo']} (R$ {br(j['fech_antigo'])}), "
               f"primeiro {c['novo']} como sucessora {j['primeiro_pregao_novo_sucessor']} (R$ {br(j['fech_novo'])}, especificação '{j['espec_novo_primeiro'].split()[-1]}'), "
               f"{j['pregoes_entre']} pregão(ões) entre, ln do salto {br(j['ln_salto_fechamento'], 4)}. Liquidez: {efeito}.")
        suc_rows.append({"company_id": c["company_id"], "ticker_antigo": c["antigo"], "simbolo_antigo": row["simbolo_antigo"], "ticker_novo": c["novo"],
                         "simbolo_novo": row["simbolo_novo"], "data_sucessao": c["data_sucessao"], "proporcao": c["proporcao"], "tipo": c["tipo"],
                         "documento": d0["arquivo"], "documento_sha256": d0["sha256"], "documento_publicado_em": d0["publicado_em"],
                         "novo_negociava_antes": bool(j["novo_negociava_antes"]), "pregoes_novo_antes": j["novo_pregoes_antes"], "observacao": obs})
        itens.append({"id": cid, "company_id": c["company_id"], "data_formacao": c["formacao_atravessada"], "decisao": c["decisao"],
                      "achado": (f"{c['antigo']} -> {c['novo']} em {c['data_sucessao']}: {c['natureza']} {mot} Efeito na liquidez pela regra nova: {efeito}. "
                                 f"Janela {a['entrada']} a {a['saida']} da formação {c['formacao_atravessada']} ({a['provider_symbol']}): retorno documental "
                                 f"{pct(a['retorno'])} (succession_documental). Fecha o item {c['e08']} do E08, que deixou o caso para a continuidade de "
                                 f"instrumento."),
                      "evidencias": {"documento": d0, "complementares": comps, "citacoes": c["citacoes"],
                                     "cotahist": {k: (str(v) if isinstance(v, date) else v) for k, v in j.items()},
                                     "candidatos_v11_1": cands.to_dicts(), "liquidez": l.to_dicts(), "retorno_documental": a,
                                     "item_e08": {"id": c["e08"], "arquivo": "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/verificacao.json"}}})
    pl.DataFrame(dec_rows).write_csv(O / "decisoes.csv")
    suc = pl.DataFrame(suc_rows).select(COLUNAS_SUC)
    suc.write_csv(O / "sucessoes_v11_2.csv")

    resumo = ("Três conversões compulsórias da totalidade das PN em ON (1 ON por PN), todas no RAD/CVM com fato relevante da data publicado antes "
              "da troca e atas de AGE e AGESP: Ultrapar UGPA4 -> UGPA3 em 17/08/2011, Eletropaulo ELPL4 -> ELPL3 em 27/11/2017 e GPA PCAR4 -> "
              "PCAR3 em 02/03/2020. Decisão: ligar as três. Nenhum pregão entre a PN e a ON sucessora, a PN não negociou depois em nenhum "
              "mercado, e a ON, que já existia, negociava pouco (" + "; ".join(
                  f"{juncs[k]['ticker_novo']}: {juncs[k]['novo_pregoes_antes']} pregões desde 2010, {br(100 * juncs[k]['razao_volume_novo_antigo_250'], 5)} % "
                  f"do volume da PN nos 250 pregões antes" for k in CASOS) + "). A data da sucessão é explícita: pela regra 'antigo até o primeiro "
              "pregão do novo' a PN seria cortada no primeiro negócio esparso da ON. Liquidez pela regra nova: " + "; ".join(
                  f"{CASOS[r['id']]['empresa']} {r['efeito_liquidez']}" for r in dec_rows) + ". Retornos documentais das janelas que atravessam a "
              "troca: " + "; ".join(f"{a['provider_symbol']} {a['formation_date']} {pct(a['retorno'])}" for a in auto) + ".")
    res = {"tema": "E20_conversoes_pn_on", "revisao": "v11.2", "data": "2026-10-05", "resumo": resumo, "itens": itens,
           "retornos_documentais": auto, "correcoes_conferencia": conf,
           "regra_liquidez": ("A partir da data da sucessão, a liquidez da ON é medida com os pregões da PN antes da data e os da ON depois; antes "
                              "da data, a ON continua com os próprios pregões. O início do histórico para a liquidez vem da PN (UGPA4.B3 válido desde "
                              "2011-01-03, censurado à esquerda), não do valid_from da ON."),
           "observacoes": [
               ("UGPA3.SA tem valid_from 2011-08-05 nos candidatos da v11.1 (um negócio de 100 ações oito pregões antes da troca), e não 2010: "
                "por isso, na v11.1, " + "; ".join(f"{r['formation_date']} ficou {r['v11_1_selection_reason']} com presença {br(r['v11_1_presence'], 3)} "
                                                  f"(full_history {str(r['v11_1_full_history']).lower()})"
                                                  for r in liq.filter((pl.col("id") == "E20-01") & ~pl.col("antes_da_sucessao")).iter_rows(named=True)
                                                  if r["v11_1_selection_reason"] == "history_incomplete") +
                ". A ligação precisa herdar o início da PN (2011-01-03, censurado à esquerda), não só os pregões."),
               ("Não é preciso série de preço emendada: as janelas de retorno da ON ligada começam depois da data (a última formação antes da troca "
                "continua com a PN, que era a classe líquida), e a única janela que atravessa a troca em cada caso recebe o retorno documental "
                "sobre o símbolo da PN."),
               ("GPA: cadeia de sucessões. sucessoes_liquidez_v11_1.csv já tem PCAR5.B3 -> PCAR4.B3 (E19-07, 2011-04-01) e o E20 acrescenta "
                "PCAR4.B3 -> PCAR3.SA (2020-03-02). A versão em curso de liquidity_successions (marketdata/services/formation_panel.py) recusa "
                "símbolo que seja sucessor numa linha e antecessor noutra ('Sucessão repetida ou encadeada para o mesmo símbolo'); juntar os dois "
                "arquivos sem tratar a cadeia dá ValueError. Para a presença das formações recuperadas do GPA (2020-03-31 a 2020-12-31, janelas "
                "desde 2019-03-31) só os pregões do PCAR4 importam; a cadeia afeta a trava e o início do histórico (liquidity_alias_start = "
                "valid_from do PCAR4, 2011-04-01, ou o do PCAR5 se a cadeia for seguida), não os números de presença."),
               ("Eletropaulo: ELPL3.B3 2019-09-30 também fica sem ponta de saída na v11.1 sem correções, mas é a saída por OPA de 2019, já "
                f"tratada pelo E08 (correções da v11.1: {elpl_opa}); fora deste tema."),
           ],
           "insumos": {str(p.relative_to(ROOT)).replace("\\", "/"): sha(p) for p in [CAND, CAL, PAINEL, RET, VISTA / "manifest.json", SERIE, V11_1_CORR,
                                                                                   EVT / "eventos_dinheiro.parquet", EVT / "eventos_acoes.parquet",
                                                                                   E08 / "fontes.json", E08 / "verificacao.json", E19_CORR]},
           "brutos_conferidos": raw_sha, "linhas_brutas": raw.height,
           "saidas": {p: sha(O / p) for p in ["juncoes.csv", "pregoes_juncoes.csv", "negocios_on_antes.csv", "cotahist_bruto_juncoes.csv", "liquidez_formacoes.csv",
                                              "candidatos.csv", "sucessoes_v11_2.csv", "decisoes.csv", "correcoes.csv", "autoconferencia_correcoes.json"]},
           "codigo": {f"{REL}/{p.name}": sha(p) for p in sorted(O.glob("*.py"))}}
    (O / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(resumo)
    print(json.dumps({k: conf[k] for k in ("linhas", "aplicadas_strict", "status_depois", "retornos_depois", "chaves_ja_corrigidas_na_v11_1")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
