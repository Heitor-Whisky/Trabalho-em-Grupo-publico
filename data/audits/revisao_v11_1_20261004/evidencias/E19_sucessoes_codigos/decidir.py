"""E19 (revisão v11.1): decisão de cada troca de código, lista de sucessões, retornos documentais das janelas que atravessam as
sucessões ligadas e resultado.json.

Executar da raiz do projeto, depois de extrair_ipe.py, baixar_lote.py, extrair_textos.py e analisar.py (um processo; PYTHONUTF8=1):
  python data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos/decidir.py
Só lê (fora desta pasta): candidatos e retornos da formação v11 (resultado_sem_correcoes/retornos_formacao.parquet), COTAHIST à
vista v11, proventos e eventos em ações da B3 (data/research/eventos_b3_20261002), séries B3 oficiais (serie_b3_20261002, só para
o segmento de ajuste nas pontas, informativo), correções de retorno da v11 (para conferir que não há chave repetida).
Grava nesta pasta: sucessoes_v11_1.csv, decisoes.csv, correcoes.csv, autoconferencia_correcoes.json e resultado.json.

Regras:
  - "ligar": mesmo emissor (código CVM), mesma ação econômica, conversão ou reclassificação compulsória documentada, sem negociação
    simultânea relevante dos dois códigos; "nao_ligar" caso contrário (emissores diferentes, como SMLE3 -> SMLS3; ou classes que
    negociaram juntas, como JPSA4/JPSA3);
  - data_sucessao = primeiro pregão com negócio do código novo como sucessor (COTAHIST à vista, BDI v2); a liquidez antes dessa data
    vem do código antigo e a do código novo só conta a partir dela;
  - retorno documental (convenção do E03b; correction_type "succession_documental", tipo da formação v11.1 com fonte de preço
    documental_code_succession, que aceita a saída depois do fim da ocorrência do código antigo): (fechamento bruto de saída do código novo x proporção + proventos em dinheiro da B3 por
    ação antiga com data ex em (entrada, saída], somados em caixa, sem reinvestimento) / fechamento bruto de entrada do código antigo
    - 1; as pontas são as da janela na formação v11 e precisam de volume B3 (quantidade da COTAHIST) positivo; evento em ações só
    com registro da B3 e documento (não há nenhum nas janelas tratadas).
"""
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import apply_return_corrections, load_return_corrections

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
REL = str(O.relative_to(ROOT)).replace("\\", "/")
FORM = ROOT / "data/audits/formacao_v11_20261004"
CAND = FORM / "candidatos/candidatos_formacao_v11.csv"
RET = FORM / "resultado_sem_correcoes/retornos_formacao.parquet"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
EVT = ROOT / "data/research/eventos_b3_20261002"
SERIE = ROOT / "data/research/serie_b3_20261002/series_b3.parquet"
V11_CORR = ROOT / "data/audits/revisao_v11_20261004/retornos/correcoes_v11.parquet"
E03B = ROOT / "data/audits/revisao_v11_20261004/evidencias/E03b_pendencias_proventos/correcoes.csv"
BDI_V2 = ["02", "05", "06", "07", "08", "58"]
COLUNAS_CORR = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment",
                "exit_segment", "evidence", "return", "provider_symbol", "correction_type"]

# Decisões e documentos de cada caso (citações literais dos textos extraídos em textos/).
CASOS = {
    "E19-01": dict(
        tipo="unificacao_classes_preferenciais", decisao="ligar", data_efetiva_doc=None,
        natureza=("Reforma estatutária aprovada na AGE de 18/01/2012: as ações preferenciais classe A (46.796) e classe B (22.997.658) foram "
                  "unificadas numa única classe de ação preferencial, sem distinção de classe e com os mesmos direitos; cada PNB passou a ser "
                  "uma PN (1 por 1). O código CLSC6 (PNB, BRCLSCACNPB7) deu lugar ao CLSC4 (PN, BRCLSCACNPR3) a partir de 20/01/2012; a data "
                  "vem da COTAHIST (os documentos da CVM não trazem o código novo)."),
        documento="CVM_CELESC_2012-02-28_AGE_ata_2012-01-18.pdf",
        complementares=["CVM_CELESC_2012-01-02_AGE_proposta.pdf", "CVM_CELESC_2012-01-19_CM_reforma_aprovada.pdf",
                        "CVM_CELESC_2011-12-12_FR_reforma_estatutaria.pdf", "CVM_CELESC_2011-12-19_CM_dispositivos_reforma.doc"],
        citacoes=["Ata da AGE de 18/01/2012: '5 – Unificar as ações preferenciais das classes A e B, em uma única classe de ação preferencial'; "
                  "capital de 38.571.591 ações, 15.527.137 ON e 23.044.454 PN.",
                  "Proposta da administração (entregue em 02/01/2012), Anexo 17: 'Unificação de 46.796 ações Preferenciais Nominativas da Classe A "
                  "e 22.997.658 ações Preferenciais da Classe B em única espécie de ações preferenciais, sem distinção de classe' e 'todos os "
                  "direitos das ações preferenciais ficarão com as mesmas características e vantagens'.",
                  "Comunicado de 19/01/2012: reforma estatutária aprovada pela AGE de 18/01/2012."],
        motivo=("Mesmo emissor (CVM 2461) e mesma ação: a PNB foi reclassificada em PN 1 por 1, por deliberação da AGE (compulsória para todas "
                "as PNB). Nenhum pregão entre o último CLSC6 (19/01/2012) e o primeiro CLSC4 (20/01/2012); o CLSC4 não negociou antes e o "
                "CLSC6 não negociou depois (COTAHIST à vista, mercado 010, desde 2010; arquivos brutos, todos os mercados, nos 40 pregões de cada lado); salto na junção ln -0,003. A ata só foi entregue à CVM em 28/02/2012, depois da "
                "troca; a proposta com a unificação estava publicada desde 02/01/2012.")),
    "E19-02": dict(
        tipo="conversao_compulsoria", decisao="ligar", data_efetiva_doc="2017-11-10",
        natureza=("Migração ao Novo Mercado com conversão compulsória da totalidade das PN (classes A e B) em ON, 1 ON por PN, aprovada na AGE "
                  "e nas assembleias especiais de 29/09/2017 e operacionalizada em 10/11/2017, quando começaram os negócios no Novo Mercado."),
        documento="CVM_SUZANO_2017-11-06_FR_listagem_novo_mercado.pdf",
        complementares=["CVM_SUZANO_2017-09-29_FR_conversao_PN_ON.pdf", "CVM_SUZANO_2017-10-03_AGE_ata.pdf", "CVM_SUZANO_2017-10-03_AGESP_PNA_ata.pdf",
                        "CVM_SUZANO_2017-10-03_Aviso_recesso.pdf", "CVM_SUZANO_2017-07-31_FR_proposta_novo_mercado.pdf",
                        "CVM_SUZANO_2017-08-28_FR_aprovacao_proposta.pdf"],
        citacoes=["Fato relevante de 06/11/2017: 'no dia 10 de novembro de 2017 será operacionalizada a conversão de cada ação preferencial "
                  "classe A ou B em uma ação ordinária e serão iniciados os negócios das ações de sua emissão no segmento de listagem do Novo Mercado'.",
                  "Fato relevante de 29/09/2017: 'a conversão da totalidade das ações preferenciais de emissão da Companhia em ações ordinárias, "
                  "na proporção de 1 (uma) ação preferencial, classes A ou B, para cada 1 (uma) ação ordinária'."],
        motivo=("Mesmo emissor (CVM 13986), conversão compulsória de todas as PNA em ON 1 por 1, documentada antes da troca. Nenhum pregão entre "
                "o último SUZB5 (09/11/2017) e o primeiro SUZB3 (10/11/2017); a ON antiga não negociou antes e o SUZB5 "
                "não negociou depois (COTAHIST à vista, mercado 010, desde 2010; arquivos brutos, todos os mercados, nos 40 pregões de cada lado); salto ln -0,027.")),
    "E19-03": dict(
        tipo="conversao_compulsoria_e_cancelamento_de_units", decisao="ligar", data_efetiva_doc="2016-08-22",
        natureza=("Migração ao Novo Mercado: conversão da totalidade das PN em ON (1 por 1), aprovada na AGE e na AGESP de 17/06/2016, e "
                  "cancelamento das units; cada unit (5 ações) passou a ser 5 ON negociadas avulsas como STBP3 a partir de 22/08/2016; "
                  "19/08/2016 foi o último pregão das units e das PN."),
        documento="CVM_STBP_2016-08-16_FR_migracao_novo_mercado.pdf",
        complementares=["CVM_STBP_2016-06-17_AGE_ata.pdf", "CVM_STBP_2016-06-17_AGESP_ata.pdf", "CVM_STBP_2016-06-20_Aviso_recesso.pdf",
                        "CVM_STBP_2016-01-19_CM_novo_mercado.pdf", "CVM_STBP_2016-04-20_CM_novo_mercado.pdf"],
        citacoes=["Fato relevante de 16/08/2016: 'a partir do próximo dia 22 de agosto de 2016, inclusive, as ações ordinárias de emissão da "
                  "Companhia, passarão a ser negociadas no segmento do Novo Mercado da BM&FBovespa, sob o ticker STBP3. O pregão do dia 19 de "
                  "agosto de 2016 será o último no qual as Units e as ações preferenciais poderão ser, ainda, negociadas.'",
                  "Mesmo documento: 'Com a conversão da totalidade das ações preferenciais em ações ordinárias, à razão de 1 (uma) ação "
                  "preferencial para cada 1 (uma) ação ordinária, ... as Units ... serão canceladas e as 5 (cinco) ações que integravam as Units, "
                  "todas elas agora ordinárias, passarão a ser negociadas unitariamente.'"],
        motivo=("Mesmo emissor (CVM 17892) e o mesmo direito econômico: cada unit virou exatamente 5 ON por conversão compulsória e cancelamento "
                "das units. Nenhum pregão entre o último STBP11 (19/08/2016) e o primeiro STBP3 (22/08/2016); a ON e a PN avulsas não "
                "negociavam antes e o STBP11 não negociou depois (COTAHIST à vista, mercado 010, desde 2010; arquivos brutos, todos os mercados, nos 40 pregões de cada lado); salto ln(5 x 2,76 / 14,40) = -0,043.")),
    "E19-04": dict(
        tipo="incorporacao_com_troca_de_acoes", decisao="nao_ligar", data_efetiva_doc="2016-01-04",
        natureza=("Reorganização societária: a AES Tietê S.A. (CVM 18350, CNPJ 02.998.609/0001-27, emissora do GETI3 e do GETI4, registro "
                  "cancelado em 31/12/2015 por incorporação) foi incorporada pela Companhia Brasiliana de Energia, renomeada AES Tietê Energia "
                  "(CVM 18970, CNPJ 04.128.563/0001-10). Cada ação da AES Tietê, ON ou PN, foi substituída por 1 ON e 4 PN da incorporadora, "
                  "entregues como 1 unit TIET11; último pregão do GETI3 e do GETI4 em 30/12/2015, units negociadas desde 04/01/2016."),
        documento="CVM_AESTIETE_SA_2015-12-28_CM_condicoes.pdf",
        complementares=["CVM_AESTIETE_ENERGIA_2016-01-05_CM_units.pdf", "CVM_AESTIETE_SA_2015-09-22_FR_incorporacao_v5.pdf",
                        "CVM_AESTIETE_SA_2015-10-26_FR_incorporacao.pdf", "CVM_AESTIETE_SA_2015-10-26_AGE_ata.pdf"],
        citacoes=["Comunicado conjunto de 28/12/2015: 'o último dia de negociação das ações ordinárias e preferenciais da AES Tietê ... será no "
                  "dia 30 de dezembro de 2015' e 'cada ação de emissão da AES Tietê (ordinária ou preferencial) será substituída por 4 (quatro) "
                  "novas ações preferenciais e 1 (uma) ação ordinária de emissão da AES Tietê Energia S.A.'.",
                  "Comunicado de 05/01/2016: os titulares de ações ordinárias ou preferenciais da AES Tietê 'receberão ... 1 (um) certificado de "
                  "depósito de ações (\"Unit\") para cada ação ordinária ou preferencial', units 'sob o código \"TIET11\" desde o pregão do dia 4 de "
                  "janeiro de 2016'."],
        motivo=("Não ligar. (1) Emissores diferentes: é incorporação com troca de ações da AES Tietê S.A. (CVM 18350) pela AES Tietê Energia "
                "(CVM 18970), o mesmo caso recusado em SMLE3 -> SMLS3; o E08 já classificou GETI3 2015-09-30 como incorporação com troca de "
                "ações. (2) Não é a mesma ação: a unit é uma cesta de 1 ON + 4 PN da incorporadora. (3) O GETI4 recebeu a mesma unit 1 por 1, "
                "então dois códigos que negociavam juntos até 30/12/2015 convergem para o TIET11 e a escolha do GETI3 como antecessor seria "
                "arbitrária. A mecânica, por si, seria limpa: nenhum pregão entre 30/12/2015 e 04/01/2016, salto ln -0,017.")),
    "E19-05": dict(
        tipo="conversao_compulsoria", decisao="ligar", data_efetiva_doc="2019-12-23",
        natureza=("Conversão compulsória da totalidade das PN em ON, 1 por 1, aprovada na AGE e na AGESP de 13/11/2019; sem reconsideração após "
                  "o recesso (167 PN), a companhia passou a ter só ON a partir de 23/12/2019."),
        documento="CVM_CAMBUCI_2019-12-18_CM_conversao.pdf",
        complementares=["CVM_CAMBUCI_2019-12-17_CM_conversao.pdf", "CVM_CAMBUCI_2019-11-13_AGE_ata.pdf", "CVM_CAMBUCI_2019-11-13_AGESP_ata.pdf",
                        "CVM_CAMBUCI_2019-11-22_Aviso_recesso.pdf", "CVM_CAMBUCI_2019-10-10_FR_proposta_conversao.pdf"],
        citacoes=["Comunicado de 17/12/2019 (versão 2 entregue em 18/12/2019): 'a administração da Companhia passará a tomar as medidas "
                  "necessárias para implementar a Conversão de Ações e, a partir de 23 de dezembro de 2019, a Companhia passará a contar somente "
                  "com ações ordinárias' e 'conversão da totalidade das ações preferenciais da Companhia em ações ordinárias, na proporção de 1:1'."],
        motivo=("Mesmo emissor (CVM 2100), conversão compulsória 1 por 1 documentada antes da troca. Nenhum pregão entre o último CAMB4 "
                "(20/12/2019) e o primeiro CAMB3 (23/12/2019); o CAMB3 não negociou antes e o CAMB4 não negociou "
                "depois (COTAHIST à vista, mercado 010, desde 2010; arquivos brutos, todos os mercados, nos 40 pregões de cada lado); salto ln +0,039.")),
    "E19-06": dict(
        tipo="conversao_compulsoria", decisao="ligar", data_efetiva_doc="2011-01-10",
        natureza=("Adesão ao Novo Mercado com conversão das 18.193.197 PN em ON, 1 por 1, aprovada na AGE e na AGESP de 30/11/2010; último "
                  "pregão das PN em 07/01/2011 e, a partir de 10/01/2011, só ON (LEVE3), já ex-subscrição (aumento de capital com preferência "
                  "de 40,441662505% a R$ 49,81353418, todo subscrito pela controladora)."),
        documento="CVM_LEVE_2011-01-05_Aviso_recesso_PN_preferencia.doc",
        complementares=["CVM_LEVE_2010-11-30_FR_novo_mercado.doc", "CVM_LEVE_2010-12-03_AGE_ata.doc", "CVM_LEVE_2010-12-03_AGESP_ata.doc",
                        "CVM_LEVE_2010-12-03_Aviso_retirada.doc", "CVM_LEVE_2010-11-10_FR_reorganizacao.pdf"],
        citacoes=["Aviso aos acionistas de 06/01/2011 (entregue em 05/01/2011): 'O último dia de negociação com as ações preferenciais de emissão "
                  "da Companhia será 7 de janeiro de 2011, sendo que a partir do pregão de 10 de janeiro de 2011 somente serão negociadas ações "
                  "ordinárias de emissão da Companhia, sob o código LEVE3.'",
                  "Mesmo aviso: 'a conversão de todas as 18.193.197 ... ações preferenciais ... em ações ordinárias, na proporção de 1 (uma) ação "
                  "preferencial para cada 1 (uma) ação ordinária'; 'A partir do dia 10 de janeiro de 2011, as ações de emissão da Companhia "
                  "serão negociadas ex-subscrição.'"],
        motivo=("Mesmo emissor (CVM 8575), conversão compulsória 1 por 1 documentada antes da troca. Dois pregões sem negócio do LEVE3 em "
                "nenhum mercado (10 e 11/01/2011); o primeiro negócio foi em 12/01/2011. A ON antiga não negociou antes e o "
                "LEVE4 não negociou depois (COTAHIST à vista, mercado 010, desde 2010; arquivos brutos, todos os mercados, nos 40 pregões de cada lado). Salto ln +0,022: o direito de subscrição a R$ 49,81 estava fora do dinheiro (LEVE4 a R$ 44,49) e "
                "nenhum código de direito negociou.")),
    "E19-07": dict(
        tipo="renomeacao_de_classe", decisao="ligar", data_efetiva_doc="2011-04-01",
        natureza=("A AGO/E de 31/03/2011 extinguiu as PNB (a última parcela fora convertida em PNA em 07/01/2011) e mudou a denominação de "
                  "'ações preferenciais classe A' para 'ações preferenciais': cada PNA passou a ser uma PN (1 por 1). O PCAR5 deu lugar ao PCAR4 "
                  "em 01/04/2011, já ex-subscrição (aumento de capital de 0,52580194% a R$ 62,43, direito PCAR2)."),
        documento="CVM_GPA_2011-03-31_AGOE_ata.pdf",
        complementares=["CVM_GPA_2011-03-31_Aviso_subscricao.pdf", "CVM_GPA_2011-01-04_CM_conversao_PNB_PNA.pdf"],
        citacoes=["Ata da AGO/E de 31/03/2011, item 6.9: 'deliberou-se neste ato a sua extinção, bem como a alteração da denominação de "
                  "\"ações preferenciais classe A\" para simplesmente \"ações preferenciais\"'.",
                  "Aviso aos acionistas (entregue em 31/03/2011): 'todos os acionistas detentores de ações preferenciais classe \"A\" em 31 de "
                  "março de 2011 passaram a ser detentores de ações preferenciais, na proporção de uma ação preferencial classe \"A\" para uma ação "
                  "preferencial' e 'ações preferenciais classe A da Companhia, PCAR5, que tiveram sua denominação alterada para Ações "
                  "Preferenciais'."],
        motivo=("Mesmo emissor (CVM 14826) e mesma ação, só renomeada; documento publicado no dia anterior à troca. Nenhum pregão entre o último "
                "PCAR5 (31/03/2011) e o primeiro PCAR4 (01/04/2011); o PCAR4 não negociou antes e o PCAR5 não "
                "negociou depois (COTAHIST à vista, mercado 010, desde 2010; arquivos brutos, todos os mercados, nos 40 pregões de cada lado); salto ln +0,028 (inclui o ex-subscrição de 0,53%).")),
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def br(x, n=2):
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x):
    return "n/d" if x is None else br(100 * x, 4) + " %"


def main():
    fontes = {r["arquivo"].split("/", 1)[1]: r for r in json.loads((O / "fontes.json").read_text("utf8"))}
    ipe = pl.read_csv(O / "ipe_casos_e19.csv", infer_schema_length=0)
    j = {r["id"]: r for r in pl.read_csv(O / "juncoes.csv", try_parse_dates=True).iter_rows(named=True)}
    liq = pl.read_csv(O / "liquidez_formacoes.csv", infer_schema_length=0)
    yah = {r["id"]: r for r in pl.read_csv(O / "yahoo_pre_troca.csv", infer_schema_length=0).iter_rows(named=True)}
    cand = pl.read_csv(CAND, infer_schema_length=0)

    def doc(name):
        f = fontes[name]
        return {"arquivo": f"{REL}/{f['arquivo']}", "url": f["url"], "sha256": f["sha256"], "publicado_em": f["data_disponibilidade"]}

    def sym(company, ticker):
        s = cand.filter((pl.col("company_id") == company) & (pl.col("ticker") == ticker))["provider_symbol"].unique().to_list()
        if len(s) != 1:
            raise SystemExit(f"símbolo ambíguo ou ausente: {company} {ticker} {s}")
        return s[0]

    # ---------------- decisões
    dec_rows, suc_rows, itens = [], [], []
    for cid, c in CASOS.items():
        jj = j[cid]
        d0 = doc(c["documento"])
        comps = [doc(x) for x in c["complementares"]]
        succ = str(jj["primeiro_pregao_novo"])
        l = liq.filter(pl.col("id") == cid)
        recup = l.filter((pl.col("v11_selection_reason").is_in(["history_incomplete", "below_threshold"])) & (pl.col("ligada_passa_95") == "true"))
        presos = l.filter((pl.col("v11_selection_reason").is_in(["history_incomplete", "below_threshold"])) & (pl.col("ligada_passa_95") != "true"))
        y = yah.get(cid)
        if y:
            ytxt = (f"{y['provider_symbol']}: primeira barra {y['primeira_barra_yahoo']}; antes da troca {y['barras_antes_da_troca']} barras, "
                    f"{y['barras_com_volume_antes']} com volume e {y['fechamentos_distintos_antes']} fechamentos distintos; no ano anterior à troca "
                    f"{y['barras_ano_anterior']} barras de {y['pregoes_ano_anterior']} pregões, {y['barras_com_volume_ano_anterior']} com volume")
        else:
            ytxt = f"{sym(jj['company_id'], jj['ticker_novo'])}: série B3 que começa na troca"
        liq_txt = "; ".join(f"{r['formation_date']}: v11 {r['v11_selection_reason']} ({r['v11_candidate_ticker']}), presença ligada "
                            f"{br(float(r['presenca_ligada']), 3)} ({r['pregoes_negociados_ligada']}/{r['pregoes']})" for r in l.iter_rows(named=True)
                            if r["v11_selection_reason"] in ("history_incomplete", "below_threshold"))
        efeito = (f"recupera {recup.height} formação(ões) ({', '.join(recup['formation_date'].to_list())})" if recup.height else "não recupera formação")
        if presos.height:
            efeito += f"; continuam abaixo de 95%: {', '.join(presos['formation_date'].to_list())}"
        if c["decisao"] == "nao_ligar":
            efeito = "nada muda: sem ligação, as formações " + ", ".join(l.filter(pl.col("v11_selection_reason").is_in(["history_incomplete", "below_threshold"]))["formation_date"].to_list()) + " continuam sem instrumento"
        row = {"id": cid, "company_id": jj["company_id"], "empresa": {"E19-01": "Celesc", "E19-02": "Suzano", "E19-03": "Santos Brasil", "E19-04": "AES Tietê",
                                                                  "E19-05": "Cambuci", "E19-06": "Metal Leve", "E19-07": "GPA"}[cid],
               "ticker_antigo": jj["ticker_antigo"], "simbolo_antigo": sym(jj["company_id"], jj["ticker_antigo"]), "isin_antigo": jj["isin_antigo"],
               "ticker_novo": jj["ticker_novo"], "simbolo_novo": sym(jj["company_id"], jj["ticker_novo"]), "isin_novo": jj["isin_novo"],
               "decisao": c["decisao"], "tipo": c["tipo"], "proporcao": jj["proporcao"], "natureza": c["natureza"],
               "data_efetiva_documento": c["data_efetiva_doc"] or "", "ultimo_pregao_antigo": str(jj["ultimo_pregao_antigo"]),
               "primeiro_pregao_novo": succ, "pregoes_entre": jj["pregoes_entre"], "datas_entre": jj["datas_entre"] or "",
               "novo_negociava_antes": jj["novo_negociava_antes"], "antigo_negociou_depois": jj["antigo_negociou_depois"],
               "bruto_antigo_depois_todos_mercados": jj["bruto_antigo_depois"], "bruto_novo_antes_todos_mercados": jj["bruto_novo_antes"],
               "fech_antigo": jj["fech_antigo"], "fech_novo": jj["fech_novo"], "ln_salto_fechamento": round(jj["ln_salto_fechamento"], 6),
               "ln_salto_abertura": round(jj["ln_salto_abertura"], 6), "cotacoes": f"{jj['linha_antigo']} / {jj['linha_novo']}",
               "documento": d0["arquivo"], "documento_url": d0["url"], "documento_sha256": d0["sha256"], "documento_publicado_em": d0["publicado_em"],
               "documento_antes_da_troca": d0["publicado_em"] < succ,
               "documentos_complementares": "; ".join(f"{x['arquivo']} ({x['publicado_em']}, {x['sha256']})" for x in comps),
               "citacoes": " | ".join(c["citacoes"]), "motivo": c["motivo"], "efeito_liquidez": efeito, "liquidez_detalhe": liq_txt,
               "historico_preco_simbolo_novo": ytxt}
        dec_rows.append(row)
        obs = (f"{c['natureza']} Junção na COTAHIST: último {jj['ticker_antigo']} {jj['ultimo_pregao_antigo']} (R$ {br(jj['fech_antigo'])}), primeiro "
               f"{jj['ticker_novo']} {succ} (R$ {br(jj['fech_novo'])}), {jj['pregoes_entre']} pregão(ões) entre, ln do salto {br(jj['ln_salto_fechamento'], 4)} "
               f"(abertura {br(jj['ln_salto_abertura'], 4)}). Liquidez: {efeito}. Preço do símbolo novo antes da troca: {ytxt}; a ligação precisa de "
               f"série emendada (pregões do {jj['ticker_antigo']} até {jj['ultimo_pregao_antigo']} e do {jj['ticker_novo']} depois, com {br(jj['proporcao'], 0)} "
               f"ação(ões) nova(s) por antiga), como a serie_b3_sucessoes_v11 do E09.")
        if c["decisao"] == "ligar":
            suc_rows.append({"company_id": jj["company_id"], "ticker_antigo": jj["ticker_antigo"], "simbolo_antigo": row["simbolo_antigo"],
                             "ticker_novo": jj["ticker_novo"], "simbolo_novo": row["simbolo_novo"], "data_sucessao": succ, "proporcao": jj["proporcao"],
                             "tipo": c["tipo"], "documento": d0["arquivo"], "documento_sha256": d0["sha256"], "documento_publicado_em": d0["publicado_em"],
                             "novo_negociava_antes": bool(jj["novo_negociava_antes"]), "observacao": obs})
        itens.append({"id": cid, "company_id": jj["company_id"], "decisao": c["decisao"],
                      "achado": f"{jj['ticker_antigo']} -> {jj['ticker_novo']}: {c['natureza']} {c['motivo']} Efeito na liquidez: {efeito}.",
                      "evidencias": {"documento": d0, "complementares": comps, "citacoes": c["citacoes"],
                                     "cotahist": {k: (str(v) if isinstance(v, date) else v) for k, v in jj.items()},
                                     "liquidez": l.to_dicts(), "preco_simbolo_novo": y or ytxt}})
    pl.DataFrame(dec_rows).write_csv(O / "decisoes.csv")
    suc = pl.DataFrame(suc_rows)
    suc.write_csv(O / "sucessoes_v11_1.csv")

    # ---------------- janelas que atravessam as sucessões ligadas: retorno documental
    ret = pl.read_parquet(RET)
    vista = (pl.scan_parquet(VISTA / "*.parquet").filter(pl.col("bdi_code").is_in(BDI_V2) & (pl.col("market_type_code") == "010")
                                                        & pl.col("ticker").is_in(list(suc["ticker_antigo"]) + list(suc["ticker_novo"])))
             .select("ticker", pl.col("date").str.to_date(), "share_spec", "close_per_unit", "quantity", "source_file", "source_line")
             .collect().sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True))
    cash = pl.read_parquet(EVT / "eventos_dinheiro.parquet").with_columns(
        pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("data_com"),
        (pl.col("valueCash").str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)
         / pl.col("quotedPerShares").str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)).alias("valor_por_acao"))
    stock = pl.read_parquet(EVT / "eventos_acoes.parquet").with_columns(pl.col("lastDatePrior").str.to_date("%d/%m/%Y", strict=False).alias("data_com"))
    serie = pl.scan_parquet(SERIE).select("provider_symbol", "date", "adjustment_segment").collect()
    sessions = sorted(set(pl.read_parquet(FORM / "resultado/calendario.parquet")["date"].to_list()) | set(vista["date"].to_list()))
    janelas, corr, auto = [], [], []
    for s in suc.iter_rows(named=True):
        jj = next(v for v in j.values() if v["company_id"] == s["company_id"] and v["ticker_novo"] == s["ticker_novo"])
        last_old, succ = jj["ultimo_pregao_antigo"], date.fromisoformat(s["data_sucessao"])
        w = ret.filter((pl.col("company_id") == s["company_id"]) & (pl.col("provider_symbol") == s["simbolo_antigo"]) & (pl.col("exit") > last_old))
        for r in w.iter_rows(named=True):
            janelas.append({"company_id": s["company_id"], "formation_date": str(r["formation_date"]), "provider_symbol": r["provider_symbol"],
                            "entry": str(r["entry"]), "exit": str(r["exit"]), "return_status": r["return_status"]})
            e0 = vista.filter((pl.col("ticker") == s["ticker_antigo"]) & (pl.col("date") == r["entry"]))
            e1 = vista.filter((pl.col("ticker") == s["ticker_novo"]) & (pl.col("date") == r["exit"]))
            if e0.height != 1 or e1.height != 1 or not r["entry"] < succ <= r["exit"]:
                raise SystemExit(f"ponta sem negócio ou janela que não atravessa: {s['company_id']} {r['formation_date']}")
            c0, c1 = e0.row(0, named=True), e1.row(0, named=True)
            if c0["quantity"] <= 0 or c1["quantity"] <= 0:
                raise SystemExit("volume B3 nulo numa ponta")
            code = s["ticker_antigo"][:4]
            cls_old = {"CLSC6": "PNB", "SUZB5": "PNA", "STBP11": "UNT", "CAMB4": "PN", "LEVE4": "PN", "PCAR5": "PNA"}[s["ticker_antigo"]]
            cls_new = {"CLSC4": "PN", "SUZB3": "ON", "STBP3": "ON", "CAMB3": "ON", "LEVE3": "ON", "PCAR4": "PN"}[s["ticker_novo"]]
            def ex_date(d):  # o evento vale no primeiro pregão depois da data com (regra da série B3)
                return min(x for x in sessions if x > d)
            ev = cash.filter(pl.col("code") == code).with_columns(pl.col("data_com").map_elements(ex_date, return_dtype=pl.Date).alias("data_ex"))
            na_entrada = ev.filter((pl.col("data_ex") == r["entry"]) & (pl.col("typeStock") == cls_old))
            na_entrada_txt = "; ".join(f"{k} R$ {br(v, 9)} por ação (data com {dc}, ex {dx})" for k, v, dc, dx in na_entrada.select(
                "corporateAction", "valor_por_acao", pl.col("data_com").cast(pl.String), pl.col("data_ex").cast(pl.String)).rows())
            ev = ev.filter((pl.col("data_ex") > r["entry"]) & (pl.col("data_ex") <= r["exit"]))
            ev = ev.filter(((pl.col("data_ex") < succ) & (pl.col("typeStock") == cls_old)) | ((pl.col("data_ex") >= succ) & (pl.col("typeStock") == cls_new)))
            ev = ev.unique(["typeStock", "corporateAction", "dateApproval", "lastDatePriorEx", "valueCash"], maintain_order=True)  # duplicata da fonte
            ev = ev.with_columns(pl.when(pl.col("data_ex") >= succ).then(pl.col("valor_por_acao") * s["proporcao"]).otherwise(pl.col("valor_por_acao")).alias("por_acao_antiga"))
            st = stock.filter((pl.col("code") == code) & (pl.col("data_com") >= r["entry"]) & (pl.col("data_com") < r["exit"]))
            if st.height:
                raise SystemExit(f"evento em ações da B3 na janela, tratar com documento: {st}")
            prov = float(ev["por_acao_antiga"].sum()) if ev.height else 0.0
            ent = c0["close_per_unit"]
            sai = c1["close_per_unit"] * s["proporcao"] + prov
            marks = (vista.filter(pl.col("ticker").is_in([s["ticker_antigo"], s["ticker_novo"]]) & (pl.col("date") > r["entry"]) & (pl.col("date") <= r["exit"]))
                     .with_columns(pl.col("share_spec").str.extract(r"^\S+\s+(E[A-Z]{0,2})(?:\s|$)", 1).alias("_m")))
            marks = marks.filter(pl.col("_m").str.starts_with("E")).group_by("ticker", "_m").agg(pl.col("date").min().alias("de"), pl.col("date").max().alias("ate"))
            marks_txt = "; ".join(f"{t} {m} de {a} a {b}" for t, m, a, b in marks.sort("de").rows()) or "nenhuma"
            seg0 = serie.filter((pl.col("provider_symbol") == s["simbolo_antigo"].replace(".SA", ".B3")) & (pl.col("date") == r["entry"]))["adjustment_segment"]
            seg1 = serie.filter((pl.col("provider_symbol") == s["ticker_novo"] + ".B3") & (pl.col("date") == r["exit"]))["adjustment_segment"]
            prov_txt = "; ".join(f"{a} {t} {k}: R$ {br(v, 9)} por ação {'nova x ' + br(s['proporcao'], 0) if dx >= str(succ) else 'antiga'} = R$ {br(p, 9)} (data com {dc}, ex {dx})"
                                 for a, t, k, v, p, dc, dx in ev.select("code", "typeStock", "corporateAction", "valor_por_acao", "por_acao_antiga",
                                                                         pl.col("data_com").cast(pl.String), pl.col("data_ex").cast(pl.String)).rows()) or "nenhum"
            retorno = sai / ent - 1
            evid = (f"E19 {next(k for k, v in CASOS.items() if j[k]['ticker_antigo'] == s['ticker_antigo'])}, {s['ticker_antigo']} {r['formation_date']}, janela "
                    f"{r['entry']} a {r['exit']}: a janela atravessa a sucessão {s['ticker_antigo']} -> {s['ticker_novo']} ({s['tipo']}, "
                    f"{br(s['proporcao'], 0)} ação(ões) nova(s) por antiga, primeiro pregão do novo {s['data_sucessao']}; documento "
                    f"{s['documento'].split('/')[-1]}, publicado em {s['documento_publicado_em']}, sha256 {s['documento_sha256'][:16]}…). A série "
                    f"{s['simbolo_antigo']} acaba em {last_old} e a janela ficou sem retorno na v11 ({r['return_status']}). Retorno documental "
                    f"(convenção E03b, sem reinvestimento): entrada R$ {br(ent)} ({s['ticker_antigo']}, COTAHIST {c0['source_file']} linha "
                    f"{c0['source_line']}, {c0['quantity']} ações); saída R$ {br(c1['close_per_unit'])} ({s['ticker_novo']}, {c1['source_file']} linha "
                    f"{c1['source_line']}, {c1['quantity']} ações) x {br(s['proporcao'], 0)} + proventos da B3 em caixa R$ {br(prov, 9)} ({prov_txt}); "
                    f"sem evento em ações da B3 na janela"
                    + (f"; com ex na própria entrada, já fora do fechamento de entrada e por isso não somados: {na_entrada_txt}" if na_entrada.height else "")
                    + f". Marcas ex na COTAHIST da janela: {marks_txt}. Retorno {pct(retorno)}; conhecido na saída "
                    f"({r['exit']}). Segmentos: série B3 {s['simbolo_antigo'].replace('.SA', '.B3')} na entrada e {s['ticker_novo']}.B3 na saída (informativo).")
            corr.append({"company_id": s["company_id"], "formation_date": str(r["formation_date"]), "entry": str(r["entry"]), "exit": str(r["exit"]),
                         "entry_adjusted": ent, "exit_adjusted": sai, "entry_volume": c0["quantity"], "exit_volume": c1["quantity"],
                         "entry_segment": int(seg0[0]) if seg0.len() else None, "exit_segment": int(seg1[0]) if seg1.len() else None,
                         "evidence": evid, "return": retorno, "provider_symbol": r["provider_symbol"], "correction_type": "succession_documental"})
            auto.append({"company_id": s["company_id"], "formation_date": str(r["formation_date"]), "entrada": str(r["entry"]), "saida": str(r["exit"]),
                         "fech_entrada": ent, "fech_saida_novo": c1["close_per_unit"], "proporcao": s["proporcao"], "proventos": prov,
                         "proventos_detalhe": prov_txt, "marcas_ex": marks_txt, "retorno": retorno})
    cdf = pl.DataFrame(corr, schema_overrides={"entry_segment": pl.Int64, "exit_segment": pl.Int64}).select(COLUNAS_CORR)
    ref_cols = pl.read_csv(E03B, n_rows=1).columns
    if ref_cols != COLUNAS_CORR:
        raise SystemExit("colunas diferentes das do E03b")
    cdf.write_csv(O / "correcoes.csv")

    # conferência: aplica sobre os retornos sem correções da formação v11 (só leitura), sem chave repetida com a v11
    c_loaded = load_return_corrections(O / "correcoes.csv")
    applied = apply_return_corrections(ret, c_loaded, strict=True)
    hit = applied.join(c_loaded.select("company_id", "formation_date"), on=["company_id", "formation_date"], how="semi")
    v11 = pl.read_parquet(V11_CORR).select("company_id", pl.col("formation_date").cast(pl.Date))
    dup = c_loaded.select("company_id", "formation_date").join(v11, on=["company_id", "formation_date"], how="semi")
    janelas_nao_ligadas = (ret.filter(pl.col("provider_symbol").is_in(["GETI3.B3"]) & (pl.col("return_status") != "observed"))
                           .select("company_id", pl.col("formation_date").cast(pl.String), "provider_symbol", "entry", "exit", "return_status"))
    conf = {"linhas": cdf.height, "aplicadas_strict": hit.height, "status_depois": hit["return_status"].to_list(),
            "retornos_depois": hit["return_yahoo_adj"].to_list(), "tipo": hit["return_correction_type"].to_list(),
            "chaves_ja_corrigidas_na_v11": dup.height, "janelas_atravessadas": janelas, "detalhe": auto,
            "janelas_atravessadas_sem_ligacao": [{k: str(v) for k, v in x.items()} for x in janelas_nao_ligadas.to_dicts()],
            "retornos_lidos": str(RET.relative_to(ROOT)).replace("\\", "/"), "retornos_sha256": sha(RET)}
    if hit.height != cdf.height or set(conf["status_depois"]) != {"observed"} or dup.height:
        raise SystemExit(f"conferência falhou: {conf}")
    (O / "autoconferencia_correcoes.json").write_text(json.dumps(conf, ensure_ascii=False, indent=1, default=str), encoding="utf8")

    # ---------------- varredura
    var = pl.read_csv(O / "varredura.csv", infer_schema_length=0)
    va = var.filter(pl.col("criterio") == "a_janelas_da_aba")
    vb = var.filter((pl.col("criterio") == "b_cotahist") & (pl.col("entre_os_sete") == "false"))
    material = vb.filter((pl.col("presenca_antigo_250_antes").cast(pl.Float64) >= 0.95) & (pl.col("presenca_novo_250_depois").cast(pl.Float64) >= 0.95)
                         & (pl.col("formacoes_v11_sem_instrumento_12m_depois") != ""))
    varredura = {
        "criterio_a": "janelas da aba: o antigo termina (valid_to) e o novo começa (valid_from) até 3 pregões depois, novo sem antecessor e "
                      "antigo que não é antecessor de ninguém",
        "criterio_a_pares": va.height, "criterio_a_fora_dos_sete": va.filter(pl.col("entre_os_sete") == "false").height,
        "criterio_b": "COTAHIST: o antigo para de negociar e um código da mesma companhia negocia até 3 pregões depois, sem ser ativo antes "
                      "(presença < 50% nos 250 pregões anteriores); pega trocas em que o código novo já existia e negociava pouco",
        "criterio_b_pares_fora_dos_sete": vb.height,
        "criterio_b_materiais": [
            {"company_id": r["company_id"], "par": f"{r['ticker_antigo']} -> {r['ticker_novo']}", "fim_antigo": r["fim_antigo"], "inicio_novo": r["inicio_novo"],
             "pregoes_entre": int(r["pregoes_entre"]), "pregoes_do_novo_antes": int(r["novo_negociou_antes_cotahist"]),
             "presenca_novo_antes": float(r["presenca_novo_250_antes"]), "presenca_antigo_antes": float(r["presenca_antigo_250_antes"]),
             "presenca_novo_depois": float(r["presenca_novo_250_depois"]), "formacoes_v11_sem_instrumento": r["formacoes_v11_sem_instrumento_12m_depois"]}
            for r in material.iter_rows(named=True)],
        "nota": ("Pelo critério do enunciado (a), os sete casos são todos os pares dos 645 candidatos. O critério (b) acha 23 pares fora dos sete; "
                 "em 20 o código que continua já negociava ou continuou ilíquido (classes que negociaram juntas, ou fim de uma classe sem "
                 "sucessão: a regra JPSA4/JPSA3 recusa), ou é o CLSC6 -> CLSC3, sombra do caso E19-01. Três têm o antigo líquido, o novo líquido "
                 "depois e formações perdidas na v11: UGPA4 -> UGPA3 (2011), ELPL4 -> ELPL3 (2017) e PCAR4 -> PCAR3 (2020), conversões de PN em "
                 "ON com a ON antiga pouco negociada antes. Não foram documentados aqui; nelas a liquidez antes da troca tem de vir do código "
                 "antigo e não dos negócios esparsos do novo (a regra de montar_volumes.py, 'antigo até o primeiro pregão do novo', cortaria o "
                 "antigo no primeiro negócio esparso do novo). O E08 já tem o fato relevante do PCAR4 -> PCAR3 (fontes/PCAR4_2020-02-21_fr_740566.pdf)."),
    }

    # ---------------- resultado.json
    lig = [r for r in dec_rows if r["decisao"] == "ligar"]
    resumo = ("Sete trocas de código sem pregão (ou com 2, na Metal Leve) entre o antigo e o novo, todas documentadas no RAD/CVM. Ligar seis: "
              "Celesc CLSC6 -> CLSC4 (unificação PNA/PNB em PN, AGE de 18/01/2012, 1:1, 20/01/2012), Suzano SUZB5 -> SUZB3 (conversão PN em ON "
              "no Novo Mercado, 1:1, 10/11/2017), Santos Brasil STBP11 -> STBP3 (conversão PN em ON e cancelamento das units, 5 ON por unit, "
              "22/08/2016), Cambuci CAMB4 -> CAMB3 (conversão PN em ON, 1:1, 23/12/2019), Metal Leve LEVE4 -> LEVE3 (conversão PN em ON no Novo "
              "Mercado, 1:1, efetiva em 10/01/2011, primeiro negócio em 12/01/2011) e GPA PCAR5 -> PCAR4 (renomeação de PNA para PN, 1:1, "
              "01/04/2011). Não ligar AES Tietê GETI3 -> TIET11: incorporação da AES Tietê S.A. (CVM 18350) pela AES Tietê Energia (CVM 18970), "
              "com 1 unit (1 ON + 4 PN) por ação ON ou PN. Em nenhum caso o código novo negociou antes da troca nem o antigo depois (COTAHIST "
              "à vista, mercado 010, desde 2010; arquivos brutos em todos os mercados nos 40 pregões de cada lado da troca). Liquidez ligada: recuperam 4 formações a Celesc, a Suzano, a Santos Brasil e o "
              "GPA, 2 a Cambuci e nenhuma a Metal Leve (PN já ilíquida), desde que o símbolo ligado tenha série de preço emendada: o histórico do "
              "Yahoo antes da troca é cotação parada (SUZB3.SA, LEVE3.SA), inexistente (CLSC4.SA) ou esparso (CAMB3.SA). Retornos documentais de "
              "três janelas que atravessam a sucessão: " + "; ".join(f"{a['company_id']} {a['formation_date']} {pct(a['retorno'])}" for a in auto) + ".")
    for it in itens:
        if it["decisao"] == "ligar":
            k = [a for a in auto if a["company_id"] == it["company_id"]]
            it["evidencias"]["retornos_documentais"] = k
    res = {"tema": "E19_sucessoes_codigos", "revisao": "v11.1", "data": "2026-10-04", "resumo": resumo, "itens": itens,
           "retornos_documentais": auto, "correcoes_conferencia": {k: v for k, v in conf.items() if k not in ("detalhe",)},
           "varredura": varredura,
           "observacoes_fora_do_escopo": [
               ("AES Tietê (BR_CVM_018970): a linhagem GETI4 -> TIET4 aceita em bloco na v6 ('mesma classe, 5 dias') contradiz o documento: cada "
                "GETI4 virou 1 unit TIET11 (1 ON + 4 PN da incorporadora), não 1 TIET4; a junção tem ln -1,53. Ela faz o TIET4 passar na liquidez "
                "de 2015-12-31 com os negócios do GETI4 (formação v11: pn_fallback TIET4). Recomenda-se rever."),
               ("AES Tietê (BR_CVM_018970): GETI3 e GETI4 são da AES Tietê S.A. (CVM 18350), outro emissor; pela regra da v11 (exclusão do SMLE3) "
                "não seriam candidatos da Brasiliana/AES Tietê Energia. A base v11 tem 10 linhas de 2013-03-31 a 2015-06-30 com GETI3 e a de "
                "2015-12-31 com TIET4. Recomenda-se rever."),
               ("Implementação: o candidato ligado (apply_lineages) herda o símbolo do código novo e vale desde o início do antigo. Com o Yahoo, "
                "o preço antes da troca seria o da ON antiga parada (SUZB3.SA a R$ 20,01 e LEVE3.SA a R$ 16,67, sem volume) ou faltaria "
                "(CLSC4.SA começa em 20/01/2012; CAMB3.SA esparso), e as formações antes da troca perderiam o instrumento ou teriam retorno "
                "zero. As séries B3 do código novo (STBP3.B3, PCAR4.B3) também começam na troca. Seguir o E09: série B3 emendada '<novo>.B3' "
                "com os pregões do antigo até a véspera da sucessão (idêntica à série do antigo) e o fator da proporção na junção."),
           ],
           "insumos": {str(p.relative_to(ROOT)).replace("\\", "/"): sha(p) for p in [CAND, RET, SERIE, V11_CORR, E03B, EVT / "eventos_dinheiro.parquet",
                                                                                   EVT / "eventos_acoes.parquet"]},
           "saidas": {p.name: sha(p) for p in [O / "sucessoes_v11_1.csv", O / "decisoes.csv", O / "correcoes.csv", O / "autoconferencia_correcoes.json"]},
           "codigo": {f"{REL}/{p.name}": sha(p) for p in sorted(O.glob("*.py"))}}
    (O / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(resumo)
    print(json.dumps({k: conf[k] for k in ("linhas", "aplicadas_strict", "status_depois", "retornos_depois", "chaves_ja_corrigidas_na_v11")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
