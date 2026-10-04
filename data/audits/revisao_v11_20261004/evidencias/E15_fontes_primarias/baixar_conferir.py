"""E15 - fontes primarias de proventos para CPFE3 2025, MEAL3 2018 e TAEE11 2014.

Rodar da raiz do projeto (interpretador P314):
    python data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias/baixar_conferir.py

O que faz (grava somente nesta pasta):
1. baixa as tres fontes listadas em data/audits/revisao_periodos_v9_20261004/mercado/fontes_primarias.json
   (sites de RI) e, como fontes contemporaneas, os anuncios IPE correspondentes no RAD da CVM
   (localizados pelos metadados abertos ipe_cia_aberta_<ano>.zip de dados.cvm.gov.br);
2. registra cada arquivo em fontes.json (url, sha256, consultado_em UTC, data_disponibilidade);
3. extrai o texto (pdftotext -layout), procura os valores/datas esperados, grava as paginas com
   acerto em trechos/ (texto e PDF de uma pagina) e a tabela conferencia_valores.csv;
4. confere aritmetica (total / valor por acao; Unit = 1 ON + 2 PN), cache B3 de proventos e marcas
   ex do COTAHIST (leitura filtrada, nada pesado) e monta datas_evento.csv e resultado.json.
Arquivos ja baixados nao sao baixados de novo (o sha256 e recalculado a cada execucao).
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import zipfile
from decimal import ROUND_DOWN, Decimal, getcontext
from pathlib import Path

import polars as pl

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum_e15 as c  # noqa: E402

getcontext().prec = 40
RAIZ = Path.cwd()
AUD = RAIZ / "data/audits/revisao_periodos_v9_20261004/mercado"
FONTES_AUDITORIA = AUD / "fontes_primarias.json"
INCONCLUSIVOS = AUD / "9_inconclusivos_avaliacao.csv"
EVENTOS_CACHE = AUD / "inconclusivos_eventos_caches.csv"
B3_DINHEIRO = RAIZ / "data/research/eventos_b3_20261002/eventos_dinheiro.parquet"
COTAHIST = RAIZ / "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{ano}.parquet"
DOCS_V10G = RAIZ / "data/audits/v10g_20261003/documents_v10g.parquet"
BASE_V9 = RAIZ / "data/exports/mestrado_didatico_v9_20261003/base_principal.parquet"
RAD = ("https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE"
       "&CodigoInstituicao=1")
IPE_URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip"

# --------------------------------------------------------------------------------------
# Casos
# --------------------------------------------------------------------------------------
CASOS = {
    "CPFE3": {
        "empresa": "CPFL Energia S.A.", "company_id": "BR_CVM_018660", "cd_cvm": 18660,
        "formacao": "2025-03-31", "ano_ipe": 2025, "janela_ipe": ("2025-04-01", "2025-05-15"),
        "ano_cotahist": 2025, "isin": "BRCPFEACNOR0", "b3_code": "CPFE", "b3_tipo": "ON",
        "b3_aprovacao": "29/04/2025", "data_com": "2025-04-29", "data_ex": "2025-04-30",
        "data_aprovacao": "2025-04-29", "data_pagamento": "até 2025-12-31 (data a informar)",
        "marca_ex": "ED", "valor_doc": "2.794176750",
    },
    "MEAL3": {
        "empresa": "International Meal Company Alimentação S.A. (IMC)", "company_id": "BR_CVM_023574",
        "cd_cvm": 23574, "formacao": "2018-12-31", "ano_ipe": 2019,
        "janela_ipe": ("2018-12-15", "2019-02-28"), "ano_cotahist": 2019, "isin": "BRMEALACNOR9",
        "b3_code": "MEAL", "b3_tipo": "ON", "b3_aprovacao": "22/01/2019",
        "data_com": "2019-01-28", "data_ex": "2019-01-29", "data_aprovacao": "2019-01-22",
        "data_pagamento": "2019-02-08", "marca_ex": "ER", "valor_doc": "0.6313917",
    },
    "TAEE11": {
        "empresa": "Transmissora Aliança de Energia Elétrica S.A. (Taesa)", "company_id": "BR_CVM_020257",
        "cd_cvm": 20257, "formacao": "2014-06-30", "ano_ipe": 2014,
        "janela_ipe": ("2014-09-01", "2014-10-31"), "ano_cotahist": 2014, "isin": "BRTAEECDAM10",
        "b3_code": "TAEE", "b3_tipo": "UNT", "b3_aprovacao": "26/09/2014",
        "data_com": "2014-09-26", "data_ex": "2014-09-29", "data_aprovacao": "2014-09-26",
        "data_pagamento": "2014-10-06", "marca_ex": "ED", "valor_doc": "1.16110673175",
    },
}

# Documentos contemporaneos no RAD/CVM (numProtocolo do Link_Download do IPE)
RAD_DOCS = [
    {"ticker": "TAEE11", "num_protocolo": "440454", "ano_ipe": 2014,
     "arquivo": "TAEE11_RAD_IPE_440454_aviso_acionistas_20140926.pdf",
     "descricao": "Taesa - Aviso aos Acionistas de 26/09/2014 (RAD/CVM, IPE): dividendos intercalares "
                  "R$ 400 milhões, R$ 0,38703557725 por ação e R$ 1,16110673175 por Unit TAEE11; "
                  "posição 26/09/2014, ex 29/09/2014, pagamento 06/10/2014."},
    {"ticker": "MEAL3", "num_protocolo": "661695", "ano_ipe": 2019,
     "arquivo": "MEAL3_RAD_IPE_661695_comunicado_homologacao_reducao_capital_20190122.pdf",
     "descricao": "IMC - Comunicado ao Mercado de 22/01/2019 (RAD/CVM, IPE): homologação da redução "
                  "de capital de R$ 100 milhões sem cancelamento de ações; R$ 0,6328581 por ação "
                  "(valor inicial); data de referência 28/01/2019, ex 29/01/2019, pagamento 08/02/2019."},
    {"ticker": "MEAL3", "num_protocolo": "662123", "ano_ipe": 2019,
     "arquivo": "MEAL3_RAD_IPE_662123_comunicado_alteracao_preco_reducao_capital_20190128.pdf",
     "descricao": "IMC - Comunicado ao Mercado de 28/01/2019 (RAD/CVM, IPE): valor por ação da "
                  "restituição de capital atualizado para R$ 0,6313917 (antes R$ 0,6328581); prazos "
                  "do comunicado de 22/01/2019 inalterados."},
    {"ticker": "CPFE3", "num_protocolo": "1367234", "ano_ipe": 2025,
     "arquivo": "CPFE3_RAD_IPE_1367234_aviso_acionistas_20250429.pdf",
     "descricao": "CPFL Energia - Aviso aos Acionistas de 29/04/2025 (RAD/CVM, IPE; versão PT+EN): "
                  "dividendos R$ 3.219.602.566,81, R$ 2,794176750 por ON; posição 29/04/2025, "
                  "ex 30/04/2025."},
]

PRINCIPAIS = {
    "CPFE3": {"arquivo": "CPFE3_CPFL_aviso_acionistas_dividendos_20250429.pdf",
              "descricao": "CPFL Energia - Aviso aos Acionistas de 29/04/2025 (site de RI; arquivo "
                           "'CPFL Energia_Aviso aos Acionistas_Dividendos_29 Abril de 2025.pdf'): "
                           "R$ 2,794176750 por ON, posição 29/04/2025, ex 30/04/2025."},
    "MEAL3": {"arquivo": "MEAL3_IMC_DFP_2018.pdf",
              "descricao": "IMC - DFP 31/12/2018 (formulário CVM, versão 1; site de RI, arquivo "
                           "'DFP 2018.pdf'): nota 35 Eventos Subsequentes, página impressa 88 de 98 "
                           "(página 89 do PDF): redução de capital R$ 100.000 mil, pagamento em "
                           "08/02/2019 de R$ 0,6313917 por ação."},
    "TAEE11": {"arquivo": "TAEE11_Taesa_DFs_2014_pt.pdf",
               "descricao": "Taesa - Demonstrações financeiras 2014 (site de RI): nota 18 p. 109 "
                            "(dividendos intercalares aprovados 26/09/2014, R$ 400.000 mil, R$ 0,38703 "
                            "por ação ON e PN, pagos 06/10/2014); capital e Units nas p. 105-107."},
}

# Verificacoes de texto: (ticker, arquivo, rotulo, regex sobre o texto com espacos normalizados)
VERIF = [
    # CPFE3 - RI e RAD (mesmo texto em portugues)
    *[(t, a, r, p) for a in ("CPFE3_CPFL_aviso_acionistas_dividendos_20250429.pdf",
                              "CPFE3_RAD_IPE_1367234_aviso_acionistas_20250429.pdf")
      for (t, r, p) in [
          ("CPFE3", "valor_por_acao", r"R\$ ?2,794176750 por ação ordinária"),
          ("CPFE3", "valor_total", r"R\$ ?3\.219\.602\.566,81"),
          ("CPFE3", "aprovacao_AGO", r"Assembleia Geral Ordinária \(AGO\), realizada em 29 de abril de 2025"),
          ("CPFE3", "data_com", r"detentores de ações em 29 de abril de 2025"),
          ("CPFE3", "data_ex", r"a partir de 30 de abril de 2025 as ações serão negociadas .ex-dividendo."),
          ("CPFE3", "pagamento", r"efetuado até 31 de dezembro de 2025"),
          ("CPFE3", "data_documento", r"Campinas, 29 de abril de 2025"),
      ]],
    # MEAL3 - DFP 2018 nota 35
    ("MEAL3", "MEAL3_IMC_DFP_2018.pdf", "nota_35", r"35\. Eventos Subsequentes Redução de Capital"),
    ("MEAL3", "MEAL3_IMC_DFP_2018.pdf", "ratificacao_22jan2019",
     r"em 22 de janeiro de 2019 ratificou a redução do capital social da Companhia em R\$ ?100\.000, sem o cancelamento de ações"),
    ("MEAL3", "MEAL3_IMC_DFP_2018.pdf", "pagamento_e_valor",
     r"O pagamento foi efetivado em 8 de fevereiro de 2019 no montante de R\$ ?0,6313917 por ação"),
    ("MEAL3", "MEAL3_IMC_DFP_2018.pdf", "acoes_capital_31dez2018", r"Ordinárias 166\.531\.600"),
    ("MEAL3", "MEAL3_IMC_DFP_2018.pdf", "acoes_tesouraria_31dez2018", r"Em Tesouraria Ordinárias 8\.557\.600"),
    # MEAL3 - comunicado 22/01/2019
    ("MEAL3", "MEAL3_RAD_IPE_661695_comunicado_homologacao_reducao_capital_20190122.pdf", "valor_total",
     r"redução do capital social da Companhia em R\$ ?100\.000\.000,00 \(cem milhões de reais\), sem o cancelamento de ações"),
    ("MEAL3", "MEAL3_RAD_IPE_661695_comunicado_homologacao_reducao_capital_20190122.pdf", "valor_inicial_por_acao",
     r"montante de R\$ ?0,6328581 por ação"),
    ("MEAL3", "MEAL3_RAD_IPE_661695_comunicado_homologacao_reducao_capital_20190122.pdf", "data_com",
     r"28 de janeiro de 2019: data de referência para determinar a base acionária"),
    ("MEAL3", "MEAL3_RAD_IPE_661695_comunicado_homologacao_reducao_capital_20190122.pdf", "data_ex",
     r"29 de janeiro de 2019: data em que as ações de emissão da Companhia serão negociadas ex-redução de capital"),
    ("MEAL3", "MEAL3_RAD_IPE_661695_comunicado_homologacao_reducao_capital_20190122.pdf", "pagamento",
     r"08 de fevereiro de 2019: data em que será efetivado o pagamento da restituição"),
    # MEAL3 - comunicado 28/01/2019
    ("MEAL3", "MEAL3_RAD_IPE_662123_comunicado_alteracao_preco_reducao_capital_20190128.pdf", "valor_por_acao",
     r"montante atualizado de R\$ ?0,6313917 por ação \(anteriormente o valor era de R\$ ?0,6328581 por ação\)"),
    ("MEAL3", "MEAL3_RAD_IPE_662123_comunicado_alteracao_preco_reducao_capital_20190128.pdf", "prazos_inalterados",
     r"Todos os prazos e procedimentos informados no comunicado ao mercado divulgado pela Companhia em 22 de janeiro de 2019 permanecem inalterados"),
    ("MEAL3", "MEAL3_RAD_IPE_662123_comunicado_alteracao_preco_reducao_capital_20190128.pdf", "data_documento",
     r"São Paulo, 28 de janeiro de 2019"),
    # TAEE11 - DF 2014
    ("TAEE11", "TAEE11_Taesa_DFs_2014_pt.pdf", "aprovacao_valor_por_acao",
     r"em 26 de setembro de 2014, o Conselho de Administração da Companhia aprovou a distribuição de R\$ ?400\.000 \(R\$ ?0,38703 por ação ON e PN\) a título de dividendos intercalares"),
    ("TAEE11", "TAEE11_Taesa_DFs_2014_pt.pdf", "pagamento", r"intercalares, com base nos resultados apurados em 31 de julho de 2014\. O pagamento ocorreu no dia 6 de outubro de 2014"),
    ("TAEE11", "TAEE11_Taesa_DFs_2014_pt.pdf", "pagamento_nota19",
     r"em 6 de outubro de 2014, a Companhia pagou a título de dividendos intercalares, com base nos resultados apurados em 31 de julho de 2014, o total de R\$ ?400\.000 \(R\$ ?0,38703 por ação ON e PN\)"),
    ("TAEE11", "TAEE11_Taesa_DFs_2014_pt.pdf", "acoes_31dez2014",
     r"representado por 640\.714\.069 ações ordinárias e 392\.782\.652 ações preferenciais"),
    ("TAEE11", "TAEE11_Taesa_DFs_2014_pt.pdf", "acoes_31dez2013",
     r"representado por 691\.553\.133 ações ordinárias e 341\.943\.588 ações preferenciais"),
    ("TAEE11", "TAEE11_Taesa_DFs_2014_pt.pdf", "composicao_unit",
     r"emissão de 25\.419\.532 Units da Taesa em favor do FIP Resling, mediante o grupamento das 50\.839\.064 ações preferenciais convertidas às 25\.419\.532 ações ordinárias"),
    # TAEE11 - aviso 26/09/2014
    ("TAEE11", "TAEE11_RAD_IPE_440454_aviso_acionistas_20140926.pdf", "valor_total",
     r"distribuição de R\$ ?400\.000\.000,00 \(quatrocentos milhões de reais\) a título de Dividendos intercalares"),
    ("TAEE11", "TAEE11_RAD_IPE_440454_aviso_acionistas_20140926.pdf", "valor_por_acao", r"R\$ ?0,38703557725"),
    ("TAEE11", "TAEE11_RAD_IPE_440454_aviso_acionistas_20140926.pdf", "valor_por_unit", r"UNIT TAEE11 \(R\$\).*R\$ ?1,16110673175"),
    ("TAEE11", "TAEE11_RAD_IPE_440454_aviso_acionistas_20140926.pdf", "pagamento",
     r"pagamento de dividendos intercalares ocorrerá no dia 06 de outubro de 2014"),
    ("TAEE11", "TAEE11_RAD_IPE_440454_aviso_acionistas_20140926.pdf", "data_com",
     r"base na posição acionária do dia 26 de setembro de 2014"),
    ("TAEE11", "TAEE11_RAD_IPE_440454_aviso_acionistas_20140926.pdf", "data_ex",
     r"A partir do dia 29 de setembro de 2014 as ações passarão a ser negociadas .ex-dividendos."),
    ("TAEE11", "TAEE11_RAD_IPE_440454_aviso_acionistas_20140926.pdf", "data_documento",
     r"Rio de Janeiro, 26 de setembro de 2014"),
]


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip()


def pagina_impressa(t: str) -> str:
    m = re.search(r"PÁGINA:\s*(\d+)\s*de\s*(\d+)", t)
    if m:
        return f"{m.group(1)} de {m.group(2)}"
    linhas = [x.strip() for x in t.splitlines() if x.strip()]
    if linhas and re.fullmatch(r"\d{1,3}", linhas[-1]):
        return linhas[-1]
    return ""


def ler_ipe(ano: int) -> pl.DataFrame:
    z = zipfile.ZipFile(c.FONTES / f"ipe_cia_aberta_{ano}.zip")
    nome = z.namelist()[0]
    texto = z.read(nome).decode("latin1")
    linhas = list(csv.reader(io.StringIO(texto), delimiter=";", quotechar='"'))
    cab = linhas[0]
    ok = [r for r in linhas[1:] if len(r) == len(cab)]
    if len(ok) != len(linhas) - 1:
        print(f"aviso: ipe {ano}: {len(linhas) - 1 - len(ok)} linhas com colunas fora do padrão ignoradas")
    return pl.DataFrame(ok, schema=cab, orient="row")


def acoes_cpfl_cvm() -> dict:
    """Quantidade de acoes da CPFL na composicao do capital do ITR (dados abertos CVM ja no projeto).

    Usada apenas como conferencia aritmetica do aviso (total / valor por acao); nao entra na formacao.
    """
    arq = RAIZ / "data/raw/cvm/itr/itr_cia_aberta_2026.zip"
    z = zipfile.ZipFile(arq)
    texto = z.read("itr_cia_aberta_composicao_capital_2026.csv").decode("latin1")
    linhas = [r for r in csv.reader(io.StringIO(texto), delimiter=";")
              if r and r[0] == "02.429.144/0001-93"]
    r = sorted(linhas, key=lambda x: x[1])[0]  # referencia mais antiga disponivel localmente
    return {"dt_refer": r[1], "acoes": int(r[6]), "tesouraria": int(r[9]),
            "arquivo": "data/raw/cvm/itr/itr_cia_aberta_2026.zip"}


def main() -> None:
    c.FONTES.mkdir(exist_ok=True)
    c.TRECHOS.mkdir(exist_ok=True)
    aud = json.loads(FONTES_AUDITORIA.read_text(encoding="utf-8"))

    # ---- 1. datas de disponibilidade das DFP (open data CVM via documents_v10g) ----
    dfp = (pl.scan_parquet(DOCS_V10G)
           .filter(((pl.col("company_id") == "BR_CVM_023574") & (pl.col("reference_date") == "2018-12-31"))
                   | ((pl.col("company_id") == "BR_CVM_020257") & (pl.col("reference_date") == "2014-12-31")))
           .filter(pl.col("document_type") == "DFP")
           .select("company_id", "reference_date", "filing_version", "document_id", "filing_date")
           .collect())
    dfp_rec = {r["company_id"]: r for r in dfp.to_dicts()}

    # ---- 2. metadados IPE (CVM) ----
    ipe_rows = []
    ipe = {}
    for ano in sorted({v["ano_ipe"] for v in CASOS.values()}):
        c.baixar(IPE_URL.format(ano=ano), f"ipe_cia_aberta_{ano}.zip",
                 f"CVM dados abertos - IPE (documentos eventuais) {ano}: metadados com Data_Entrega, "
                 f"Protocolo e Link_Download do RAD; usado para localizar e datar os anúncios.",
                 None, extras={"tipo": "metadados"})
        ipe[ano] = ler_ipe(ano)
    for tk, cs in CASOS.items():
        d = (ipe[cs["ano_ipe"]]
             .filter(pl.col("Codigo_CVM").cast(pl.Int64, strict=False) == cs["cd_cvm"])
             .filter((pl.col("Data_Entrega") >= cs["janela_ipe"][0]) & (pl.col("Data_Entrega") <= cs["janela_ipe"][1]))
             .sort("Data_Entrega"))
        for r in d.to_dicts():
            m = re.search(r"numProtocolo=(\d+)", r["Link_Download"])
            r["num_protocolo"] = m.group(1) if m else ""
            r["ticker"] = tk
            r["baixado_em_fontes"] = any(x["num_protocolo"] == r["num_protocolo"] for x in RAD_DOCS)
            ipe_rows.append(r)
    ipe_df = pl.DataFrame(ipe_rows)
    cols = ["ticker", "Codigo_CVM", "Nome_Companhia", "Data_Referencia", "Data_Entrega", "Categoria",
            "Tipo", "Especie", "Assunto", "Protocolo_Entrega", "Versao", "num_protocolo",
            "baixado_em_fontes", "Link_Download"]
    ipe_df.select(cols).write_csv(c.PASTA / "ipe_anuncios.csv")

    # ---- 3. downloads: fontes principais (RI) ----
    for tk, info in PRINCIPAIS.items():
        cs = CASOS[tk]
        if tk == "CPFE3":
            disp, base = "2025-04-29", ("data do documento (Campinas, 29/04/2025) = Data_Entrega do mesmo "
                                       "aviso no IPE/CVM (protocolo 018660IPE290420250143511397-27)")
        elif tk == "MEAL3":
            r = dfp_rec["BR_CVM_023574"]
            disp, base = r["filing_date"], (f"recebimento da DFP 31/12/2018 na CVM (documento {r['document_id']}, "
                                           f"versão {r['filing_version']}; documents_v10g); relatório dos auditores "
                                           f"de 28/03/2019")
        else:
            r = dfp_rec["BR_CVM_020257"]
            disp, base = r["filing_date"], (f"recebimento da DFP 31/12/2014 na CVM (documento {r['document_id']}, "
                                           f"versão {r['filing_version']}; documents_v10g); relatório dos auditores "
                                           f"de 10/03/2015; a cópia do RI tem Last-Modified 14/03/2019 (data de "
                                           f"upload no site, não de publicação)")
        c.baixar(aud[tk]["url"], info["arquivo"], info["descricao"], disp,
                 extras={"ticker": tk, "tipo": "fonte_principal_auditoria_0410",
                         "base_data_disponibilidade": base,
                         "origem_url": "data/audits/revisao_periodos_v9_20261004/mercado/fontes_primarias.json"})
    # ---- 4. downloads: anuncios contemporaneos (RAD/CVM) ----
    for doc in RAD_DOCS:
        linha = ipe_df.filter(pl.col("num_protocolo") == doc["num_protocolo"])
        if linha.height != 1:
            raise RuntimeError(f"protocolo {doc['num_protocolo']} não localizado de forma única no IPE")
        r = linha.row(0, named=True)
        c.baixar(r["Link_Download"], doc["arquivo"], doc["descricao"], r["Data_Entrega"],
                 extras={"ticker": doc["ticker"], "tipo": "fonte_contemporanea_rad_cvm",
                         "base_data_disponibilidade": f"Data_Entrega no IPE/CVM {doc['ano_ipe']} "
                                                     f"(Categoria '{r['Categoria']}', Protocolo_Entrega "
                                                     f"'{r['Protocolo_Entrega']}', Data_Referencia {r['Data_Referencia']})"})

    # ---- 5. conferencia de texto ----
    linhas_conf = []
    paginas_cache: dict[str, list[str]] = {}
    for tk, arq, rot, padrao in VERIF:
        pdf = c.FONTES / arq
        if pdf.read_bytes()[:4] != b"%PDF":
            raise RuntimeError(f"{arq} não é PDF")
        if arq not in paginas_cache:
            paginas_cache[arq] = c.texto_paginas(pdf)
        achou = False
        for i, pg in enumerate(paginas_cache[arq], 1):
            n = norm(pg)
            m = re.search(padrao, n)
            if not m:
                continue
            achou = True
            ini, fim = max(0, m.start() - 150), min(len(n), m.end() + 150)
            stem = Path(arq).stem
            txt = c.TRECHOS / f"{stem}_pdf{i:03d}.txt"
            if not txt.exists():
                txt.write_text(pg, encoding="utf-8")
            pdf1 = c.TRECHOS / f"{stem}_pdf{i:03d}.pdf"
            if not pdf1.exists():
                c.separar_pagina(pdf, i, pdf1)
            linhas_conf.append({
                "ticker": tk, "arquivo": f"fontes/{arq}", "verificacao": rot, "padrao": padrao,
                "encontrado": True, "pagina_pdf_1based": i, "indice_pdf_0based": i - 1,
                "pagina_impressa": pagina_impressa(pg), "trecho_texto": f"trechos/{txt.name}",
                "trecho_pdf": f"trechos/{pdf1.name}" if pdf1.exists() else "",
                "contexto": n[ini:fim],
            })
        if not achou:
            linhas_conf.append({"ticker": tk, "arquivo": f"fontes/{arq}", "verificacao": rot, "padrao": padrao,
                                "encontrado": False, "pagina_pdf_1based": None, "indice_pdf_0based": None,
                                "pagina_impressa": "", "trecho_texto": "", "trecho_pdf": "", "contexto": ""})
    conf = pl.DataFrame(linhas_conf, infer_schema_length=None)
    conf.write_csv(c.PASTA / "conferencia_valores.csv")

    # ---- 6. aritmetica ----
    D = Decimal
    arit = []
    cp_acoes = D("3219602566.81") / D("2.794176750")
    cp_cvm = acoes_cpfl_cvm()
    arit.append({"ticker": "CPFE3", "verificacao": "ações implícitas = total / valor por ação (inteiro mais próximo)",
                 "calculo": "3.219.602.566,81 / 2,794176750", "resultado": f"{cp_acoes:.6f}",
                 "referencia": f"{cp_cvm['acoes']} ações ON, tesouraria {cp_cvm['tesouraria']} "
                               f"(CVM ITR composição do capital {cp_cvm['dt_refer']}, arquivo local {cp_cvm['arquivo']})",
                 "confere": cp_acoes.to_integral_value() == D(cp_cvm["acoes"])})
    cp_pa = D("3219602566.81") / D(cp_cvm["acoes"])
    arit.append({"ticker": "CPFE3", "verificacao": "valor por ação = total / ações, arredondado a 9 casas",
                 "calculo": f"3.219.602.566,81 / {cp_cvm['acoes']}", "resultado": f"{cp_pa:.13f}",
                 "referencia": "2,794176750 (aviso) e 2,79417675 (cache B3)",
                 "confere": cp_pa.quantize(D("0.000000001")) == D("2.794176750")})
    tae_acoes = D(640714069 + 392782652)
    tae_pa = D(400000000) / tae_acoes
    arit.append({"ticker": "TAEE11", "verificacao": "ações totais 31/12/2014 (ON+PN) = 1.033.496.721",
                 "calculo": "640.714.069 + 392.782.652", "resultado": str(tae_acoes),
                 "referencia": "1033496721 (também 31/12/2013: 691.553.133 + 341.943.588)",
                 "confere": tae_acoes == D(691553133 + 341943588) == D(1033496721)})
    arit.append({"ticker": "TAEE11", "verificacao": "valor por ação = 400.000.000 / ações totais",
                 "calculo": "400.000.000 / 1.033.496.721", "resultado": f"{tae_pa:.14f}",
                 "referencia": "0,38703557725 (aviso 26/09/2014 e cache B3 ON/PN, 11 casas); "
                               "0,38703 (DF 2014 = truncamento a 5 casas)",
                 "confere": tae_pa.quantize(D("0.00000000001")) == D("0.38703557725")
                 and tae_pa.quantize(D("0.00001"), rounding=ROUND_DOWN) == D("0.38703")})
    arit.append({"ticker": "TAEE11", "verificacao": "valor por Unit = 3 x valor por ação (Unit = 1 ON + 2 PN)",
                 "calculo": "3 x 0,38703557725", "resultado": str(D("0.38703557725") * 3),
                 "referencia": "1,16110673175 (aviso 26/09/2014 e cache B3 UNT)",
                 "confere": D("0.38703557725") * 3 == D("1.16110673175")})
    arit.append({"ticker": "TAEE11", "verificacao": "Unit = 1 ON + 2 PN (25.419.532 Units de 25.419.532 ON + 50.839.064 PN)",
                 "calculo": "50.839.064 / 25.419.532", "resultado": str(D(50839064) / D(25419532)),
                 "referencia": "2 PN por Unit", "confere": D(50839064) / D(25419532) == 2})
    me_ac_fin = D("100000000") / D("0.6313917")
    me_ac_ini = D("100000000") / D("0.6328581")
    arit.append({"ticker": "MEAL3", "verificacao": "ações implícitas (100.000.000 / valor por ação), valor final",
                 "calculo": "100.000.000 / 0,6313917", "resultado": f"{me_ac_fin:.1f}",
                 "referencia": "entre ações em circulação de 31/12/2018 (157.974.000 = 166.531.600 - 8.557.600) e o capital total",
                 "confere": D(157974000) < me_ac_fin < D(166531600)})
    arit.append({"ticker": "MEAL3", "verificacao": "ações implícitas, valor inicial (22/01/2019)",
                 "calculo": "100.000.000 / 0,6328581", "resultado": f"{me_ac_ini:.1f}",
                 "referencia": "menor que no valor final (tesouraria diminuiu, comunicado 28/01/2019)",
                 "confere": me_ac_ini < me_ac_fin})
    pl.DataFrame(arit).write_csv(c.PASTA / "verificacoes_aritmeticas.csv")

    # ---- 7. cache B3 e COTAHIST ----
    b3 = pl.scan_parquet(B3_DINHEIRO)
    cache = pl.read_csv(EVENTOS_CACHE)
    inc = pl.read_csv(INCONCLUSIVOS, infer_schema_length=0)
    mk = []
    datas = []
    reconc = []
    for tk, cs in CASOS.items():
        ev = (b3.filter((pl.col("code") == cs["b3_code"]) & (pl.col("typeStock") == cs["b3_tipo"])
                        & (pl.col("dateApproval") == cs["b3_aprovacao"])).collect())
        ev_val = ev["valueCash"].to_list()
        ev_prior = ev["lastDatePriorEx"].to_list()
        ev_tipo = ev["corporateAction"].to_list()
        ca = cache.filter(pl.col("ticker") == tk).row(0, named=True)
        cot = (pl.scan_parquet(str(COTAHIST).format(ano=cs["ano_cotahist"]))
               .filter((pl.col("ticker") == tk) & (pl.col("date") >= cs["data_com"]) & (pl.col("date") <= cs["data_ex"]))
               .select("date", "isin", "share_spec", "close_raw", "dist_number", "source_file").sort("date").collect())
        r_com = cot.filter(pl.col("date") == cs["data_com"])
        r_ex = cot.filter(pl.col("date") == cs["data_ex"])
        spec_com = r_com["share_spec"][0] if r_com.height else ""
        spec_ex = r_ex["share_spec"][0] if r_ex.height else ""
        dist_com = int(r_com["dist_number"][0]) if r_com.height else None
        dist_ex = int(r_ex["dist_number"][0]) if r_ex.height else None
        valor_doc = D(cs["valor_doc"])
        mk.append({
            "ticker": tk, "valor_documento": str(valor_doc), "b3_eventos_tipo": ";".join(ev_tipo),
            "b3_eventos_valor": ";".join(ev_val), "b3_eventos_lastDatePriorEx": ";".join(ev_prior),
            "b3_confere_valor": len(ev_val) == 1 and D(ev_val[0].replace(",", ".")) == valor_doc,
            "b3_confere_data_com": len(ev_prior) == 1 and ev_prior[0] == "/".join(reversed(cs["data_com"].split("-"))),
            "cache_auditoria_cash_b3": ca["cash_b3"], "cache_auditoria_event_date": ca["event_date"],
            "cache_confere": D(str(ca["cash_b3"])) == valor_doc.normalize() and ca["event_date"] == cs["data_ex"],
            "cotahist_data_com": cs["data_com"], "cotahist_spec_data_com": spec_com, "cotahist_dist_data_com": dist_com,
            "cotahist_data_ex": cs["data_ex"], "cotahist_spec_data_ex": spec_ex, "cotahist_dist_data_ex": dist_ex,
            "cotahist_isin": cot["isin"][0] if cot.height else "",
            "cotahist_confere_marca_ex": (cs["marca_ex"] in spec_ex.split()) and (cs["marca_ex"] not in spec_com.split())
            and dist_ex == (dist_com or -9) + 1,
        })
        ji = inc.filter(pl.col("ticker") == tk).row(0, named=True)
        # reconciliacao mecanica: (1 + r_yahoo) / (1 - D / P_com) - 1 = r_b3 ?
        p_com = D(str(r_com["close_raw"][0])) if r_com.height else None
        if p_com is not None:
            fator = 1 - valor_doc / p_com
            r_y = D(ji["yahoo_return"])
            r_b3 = D(ji["b3_return"])
            r_rec = (1 + r_y) / fator - 1
            bv9 = (pl.scan_parquet(BASE_V9)
                   .filter((pl.col("company_id") == cs["company_id"]) & (pl.col("ticker") == tk))
                   .filter(pl.col("formation_date").dt.date().cast(pl.String) == cs["formacao"])
                   .select("return_raw", "return_source", "return_known_date").collect())
            reconc.append({
                "retorno_base_v9": f"{bv9['return_raw'][0]:.10f}" if bv9.height == 1 else "",
                "fonte_retorno_base_v9": bv9["return_source"][0] if bv9.height == 1 else "",
                "return_known_date_base_v9": str(bv9["return_known_date"][0].date()) if bv9.height == 1 else "",
                "ticker": tk, "data_formacao": cs["formacao"], "entrada": ji["entry"], "saida": ji["exit"],
                "retorno_yahoo_auditoria_0410": f"{r_y:.10f}", "retorno_serie_b3_auditoria_0410": f"{r_b3:.10f}",
                "provento_documento": str(valor_doc), "fechamento_data_com_cotahist": str(p_com),
                "fator_b3_1_menos_D_sobre_P": f"{fator:.10f}",
                "retorno_yahoo_mais_provento": f"{r_rec:.10f}",
                "diferenca_para_b3_pp": f"{(r_rec - r_b3) * 100:.8f}",
                "reconcilia_1e-6": abs(r_rec - r_b3) < D("0.000001"),
            })
        principal = next(x for x in c.carregar_registro() if x["arquivo"] == f"fontes/{PRINCIPAIS[tk]['arquivo']}")
        contemp = [x for x in c.carregar_registro() if x.get("ticker") == tk and x.get("tipo") == "fonte_contemporanea_rad_cvm"]
        disp_contemp = min(x["data_disponibilidade"] for x in contemp)
        datas.append({
            "ticker": tk, "company_id": cs["company_id"], "data_formacao": cs["formacao"],
            "entrada_janela": ji["entry"], "saida_janela_retorno_conhecido": ji["exit"],
            "data_aprovacao": cs["data_aprovacao"], "data_com": cs["data_com"], "data_ex": cs["data_ex"],
            "data_pagamento": cs["data_pagamento"],
            "disponibilidade_anuncio_contemporaneo": disp_contemp,
            "disponibilidade_fonte_auditoria": principal["data_disponibilidade"],
            "ex_dentro_da_janela": ji["entry"] <= cs["data_ex"] <= ji["exit"],
            "anuncio_antes_da_saida": disp_contemp <= ji["exit"],
            "fonte_auditoria_antes_da_saida": principal["data_disponibilidade"] <= ji["exit"],
            "anuncio_depois_da_formacao": disp_contemp > cs["formacao"],
        })
    pl.DataFrame(mk).write_csv(c.PASTA / "verificacoes_b3_cotahist.csv")
    pl.DataFrame(datas).write_csv(c.PASTA / "datas_evento.csv")
    pl.DataFrame(reconc).write_csv(c.PASTA / "reconciliacao_retorno.csv")
    print(pl.DataFrame(reconc).select("ticker", "retorno_yahoo_auditoria_0410", "retorno_serie_b3_auditoria_0410", "retorno_yahoo_mais_provento",
                                      "diferenca_para_b3_pp", "reconcilia_1e-6"))

    # ---- resumo no terminal ----
    print("conferencias de texto:", conf.height, "encontradas:", int(conf["encontrado"].sum()))
    print(conf.group_by("ticker", "arquivo").agg(pl.col("encontrado").all().alias("todas"),
                                                  pl.len().alias("n")).sort("ticker"))
    print(pl.DataFrame(arit).select("ticker", "verificacao", "resultado", "confere"))
    print(pl.DataFrame(mk).select("ticker", "b3_confere_valor", "b3_confere_data_com", "cache_confere", "cotahist_confere_marca_ex"))
    print(pl.DataFrame(datas))
    print("bytes em fontes/:", c.total_baixado())


if __name__ == "__main__":
    main()
