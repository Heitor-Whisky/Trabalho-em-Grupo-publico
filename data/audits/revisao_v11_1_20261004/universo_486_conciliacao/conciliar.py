"""Conciliação do universo de referência (486 emissores) com os códigos de ações da COTAHIST, 2011 a 2025.

Revisão v11.1, documentação do alcance da base. Nada fora desta pasta é alterado; a base não é tocada.

Executar da raiz do projeto, sem rede (o download do FCA 2010-2015 fica em baixar.py):
    PYTHONUTF8=1 python data/audits/revisao_v11_1_20261004/universo_486_conciliacao/conciliar.py

Os 608 códigos: raízes de 4 letras de papéis com sufixo 3, 4, 5, 6, 7, 8 ou 11 negociados no lote padrão (BDI 02) do
mercado à vista (TPMERC 010) entre 2011 e 2025, na COTAHIST local (data/research/cotahist_vista_v11_20261004/anos).
A raiz é o código do emissor na B3 (caracteres 3 a 6 do ISIN; aqui coincidem com a raiz do ticker em 100% das linhas,
por isso o ISIN não junta nem separa raízes: as renomeações só se juntam pelo emissor na CVM).

Fontes (sha256 conferido antes do uso; ver resumo.json):
  - COTAHIST à vista 2011-2025: contra o manifest.json da extração.
  - Planilha Base_Referencia_B3_CVM_2011_2025.xlsx (abas Empresas, Tickers e Eventos) e o resumo atual das 486
    (auditoria_independente_v11_20261004/amostra/referencia_486_selecao_atual.csv): sha256 registrado.
  - Cadastros de companhias abertas e de estrangeiras da CVM de 04/10/2026: contra o fontes.json do E11.
  - FCA da CVM: 2010-2015 baixados por baixar.py (fontes.json desta pasta), 2016-2026 do E12 (fontes.json do E12).
    O campo Codigo_Negociacao do FCA só vem preenchido a partir de 2018.
  - Índices dos arquivos anuais de ITR e DFP da CVM (2011-2025) já baixados no projeto (round3/raw e raw/cvm):
    contra o .download.json de cada arquivo, quando existe.

Vínculo papel -> emissor:
  1. Cada pregão (ticker, data) vai para a companhia da planilha cujo intervalo [primeiro_pregao, ultimo_pregao] da aba
     Tickers o cobre (nenhum pregão cai em dois intervalos; os que não caem em nenhum são das 43 raízes fora da aba).
  2. Conferência independente de cada par (papel, companhia da planilha): (a) FCA: ticker declarado (Codigo_Negociacao,
     sem zeros à esquerda no sufixo) pelo mesmo CNPJ da companhia; (b) nome curto da COTAHIST contra os nomes da
     companhia (cadastro, FCA atual e anterior, planilha), fração de palavras >= 0,5; (c) período: pregões antes do
     registro na CVM do CNPJ vinculado; (d) detector de antecessora: outro CNPJ com nome tão ou mais aderente, já
     registrado, cujo registro foi cancelado até 180 dias antes ou depois do último pregão do par.
     Tudo o que (a) a (d) apontam fica resolvido à mão em CORRECOES (o papel era de outro emissor),
     REVISAO_MANUAL (o vínculo da planilha está certo) ou ACEITOS (alerta de nome sem relação), com a evidência.
  3. Emissor = CNPJ (renomeações de ticker e reabertura de registro com outro código CVM do mesmo CNPJ contam uma vez).
     Sucessões entre CNPJs diferentes (incorporação, troca de holding) são emissores diferentes, como na regra da base.
     Fora da planilha: estrangeiras pelo cadastro de estrangeiras; fundos e índices pela espécie do ISIN (CTF, IND).

Classificação dos emissores fora das 486, por precedência (uma classe principal; os critérios ficam também como colunas
booleanas): renomeação de emissor presente (mesmo CNPJ) -> fundo/ETF (ISIN CTF) -> índice (ISIN IND; não é emissor)
-> estrangeiro/BDR -> sem registro na CVM -> financeiro -> histórico curto (menos de 5 anos-calendário com pregão no
lote padrão entre 2011 e 2025, somando todos os códigos do emissor) -> residual = candidato "fora do alcance".
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import unicodedata
import zipfile
from datetime import date, timedelta
from pathlib import Path

import openpyxl
import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
COT = ROOT / "data/research/cotahist_vista_v11_20261004"
E11 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts"
E12 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom"
AMOSTRA = ROOT / "data/audits/auditoria_independente_v11_20261004/amostra"
PLANILHA = ROOT / "Base_Referencia_B3_CVM_2011_2025.xlsx"
REF486 = AMOSTRA / "referencia_486_selecao_atual.csv"
RESULTADO_AMOSTRA = AMOSTRA / "resultado_amostra.json"
BASE_V11 = ROOT / "data/exports/mestrado_didatico_v11_20261004/base_principal.parquet"
ANOS = list(range(2011, 2026))
PADRAO = r"^[A-Z]{4}(3|4|5|6|7|8|11)$"
MIN_ANOS = 5

MOTIVOS_FINANCEIROS = {
    "Setor financeiro ou atividade financeira regulada",
    "Infraestrutura de mercado financeiro (B3 S.A.)",
    "Atividade de adquirência e processamento de pagamentos (Redecard)",
}
SETORES_FINANCEIROS = {
    "Bancos", "Intermediação Financeira", "Seguradoras e Corretoras", "Arrendamento Mercantil",
    "Securitização de Recebíveis", "Factoring", "Bolsas de Valores/Mercadorias e Futuros", "Crédito Imobiliário",
    "Emp. Adm. Part. - Bancos", "Emp. Adm. Part. - Seguradoras e Corretoras",
    "Emp. Adm. Part. - Intermediação Financeira", "Emp. Adm. Part. - Arrendamento Mercantil",
    "Emp. Adm. Part. - Securitização de Recebíveis", "Emp. Adm. Part. - Crédito Imobiliário",
    "Emp. Adm. Part. - Factoring", "Emp. Adm. Part. - Bolsas de Valores/Mercadorias e Futuros",
}

# BDR de emissores estrangeiros no lote padrão: raiz -> (trecho do nome no cadastro de estrangeiras da CVM, atividade,
# financeiro). Conferido contra cad_cia_estrang de 04/10/2026 e contra o nome curto da COTAHIST.
ESTRANGEIROS = {
    "AGEN": ("AGRENCO", "agronegócio", False),
    "BPAT": ("PATAGONIA", "banco", True),
    "CZLT": ("COSAN LIMITED", "holding (energia e logística)", False),
    "DAGB": ("DUFRY AG", "varejo em aeroportos", False),
    "GPIV": ("GP INVESTMENTS", "gestão de private equity", True),
    "LATM": ("LATAM", "transporte aéreo", False),
    "MILK": ("LAEP", "laticínios", False),
    "PREB": ("PACIFIC RUBIALES", "petróleo e gás", False),
    "TEFC": ("TELEFÓNICA", "telecomunicações", False),
    "TGLT": ("TGLT", "incorporação imobiliária", False),
    "WSON": ("WILSON SONS LIMITED", "logística portuária", False),
}

# Papéis cujos pregões a planilha atribui a uma companhia, mas que eram de outro emissor (CNPJ) no período negociado.
# ticker -> (CNPJ do emissor, código CVM no período, relação com as 486, evidência). Vale para todos os pregões do papel.
CORRECOES = {
    "AMBV3": ("02808708000107", "018112",
              "antecessora da Ambev S.A. (023264, ABEV3), que a incorporou em 2013 (evento EVT019 da planilha)",
              "Cadastro CVM: Ambev S.A. registrada em 30/10/2013, depois de 2011-2013 de AMBV3; a Companhia de Bebidas "
              "das Américas (CNPJ 02.808.708) era a emissora; ABEV3 começa em 11/11/2013, primeiro pregão após o "
              "último AMBV3 (08/11/2013)."),
    "GETI3": ("02998609000127", "018350",
              "antecessora da AES Tietê Energia (018970, TIET3/TIET4/TIET11), que a incorporou em 31/12/2015",
              "Cadastro CVM: AES Tietê S.A. (CNPJ 02.998.609) cancelada em 31/12/2015 por elisão por incorporação; "
              "a 018970 se chamava Companhia Brasiliana de Energia até 31/12/2015 (FCA); nome curto 'AES TIETE' e "
              "último GETI3 em 30/12/2015; TIET11 começa em 04/01/2016."),
    "IMCH3": ("08936792000112", "022438",
              "antecessora da International Meal Company Alimentação (023574, MEAL3), na reorganização de 2015",
              "Cadastro CVM: International Meal Company Holdings (CNPJ 08.936.792, código 022438, registro de 2011 a "
              "2014); a 023574 só foi registrada em 19/03/2015; nome curto 'IMC HOLDINGS'; MEAL3 começa em "
              "31/03/2015, pregão seguinte ao último IMCH3 (30/03/2015)."),
    "SMLE3": ("15912764000120", "023140",
              "antecessora da Smiles Fidelidade (024252, SMLS3), que a incorporou em 2017",
              "Cadastro CVM: Smiles S.A. (CNPJ 15.912.764) registrada em 25/04/2013 e cancelada por elisão por "
              "incorporação; a 024252 (ex-Webjet Participações) só foi registrada em 10/10/2017; SMLE3 negociou de "
              "29/04/2013 a 20/10/2017."),
    "TMAR3": ("33000118000179", "011320",
              "incorporada pela Oi S.A. (011312) em 2012; a planilha a vinculou à Telemar Participações (018678)",
              "Nome curto 'TELEMAR N L' = Telemar Norte Leste S.A. (CNPJ 33.000.118, código 011320, cancelada em "
              "2012); a Telemar Participações (018678) é outra companhia (controladora); TMAR3/5/6 encerram em "
              "05/04/2012, junto com TNLP3/4 e BRTO3/4, na reorganização da Oi."),
    "IENG3": ("02225714000123", "016730",
              "sem relação com a Tupi Energias Renováveis (027944), à qual a planilha a vinculou por nome aproximado",
              "Nome curto 'IENERGIA' = Inepar Energia S.A. (CNPJ 02.225.714, código 016730, cancelada em "
              "21/11/2011); a 027944 só foi registrada em 29/10/2025 e IENG3/IENG5 encerram em 24/02/2012."),
    "BRST3": ("04601397000128", "027693",
              "sucessora da Brisanet Participações (026085, BRIT3), que ela incorporou em dezembro de 2024",
              "FCA 2025-2026: BRST3 declarado pela Brisanet Serviços de Telecomunicações (CNPJ 04.601.397, código "
              "027693, registrada em 05/11/2024), desde 05/12/2024; a 026085 foi cancelada em 04/12/2024 "
              "(sucessão documentada no E11)."),
}
for _a, _b in (("AMBV4", "AMBV3"), ("GETI4", "GETI3"), ("TMAR5", "TMAR3"), ("TMAR6", "TMAR3"), ("IENG5", "IENG3")):
    CORRECOES[_a] = CORRECOES[_b]

# Vínculos da planilha que os testes automáticos não confirmam, mas que estão certos (evidência registrada).
REVISAO_MANUAL = {
    "OGSA3": "Mesmo CNPJ da 027740 (08.926.302, OGX Petróleo e Gás S.A., código 023493 até 2023): o FCA registra a "
             "troca de nome para Dommo Energia em 19/09/2017; último OGSA3 em 20/09/2017 e primeiro DMMO3 em "
             "21/09/2017. O nome curto 'NOVA OLEO' não está nos nomes da CVM.",
    "LVTC3": "WDC Networks é o nome comercial da Livetech da Bahia (025895); troca LVTC3 -> WDCN3 conferida no E11 "
             "(fato relevante de 18/09/2025, livetech_fr_20250918_ticker_wdcn3.pdf).",
    "WDCN3": "Idem LVTC3 (Livetech da Bahia, 025895).",
    "RUMO3": "Mesmo emissor da ALL (017450, CNPJ 02.387.241): ALLL3 termina em 31/03/2015, RUMO3 vai de 01/04/2015 a "
             "10/03/2017 e RAIL3 começa em 13/03/2017 (eventos EVT023 e EVT042 da planilha). A Rumo Logística "
             "(023450, CNPJ 71.550.388) era a controlada incorporada em 2016, sem papel próprio no lote padrão.",
}

# Alertas do detector de antecessora (d) que são só coincidência de palavras no nome (sem relação societária).
# (ticker, CNPJ formatado da suposta antecessora) -> justificativa.
_SEC = "securitizadora/companhia sem relação; só a palavra BRASIL coincide (o 'BK' tem 2 letras)"
ACEITOS: dict[tuple[str, str], str] = {
    ("BKBR3", "12.320.349/0001-90"): _SEC,
    ("BKBR3", "02.105.040/0001-23"): _SEC,
    ("BKBR3", "10.345.009/0001-98"): _SEC,
    ("CCIM3", "08.572.741/0001-59"): "REP Real Estate Partners não tem relação com a Camargo Corrêa Desenvolvimento "
                                     "Imobiliário (CC DES IMOB); coincidem só 'DESENV IMOB'.",
    ("DROG3", "60.605.664/0001-06"): "DROG3 era da Drogasil S.A. (CNPJ 61.585.865, hoje Raia Drogasil, 005258); a "
                                     "Raia S.A. foi a incorporada em 2011-2012 e tinha papel próprio (RAIA3).",
    **{(t, "01.104.937/0001-70"): "Eletropar é controlada da Eletrobras/Axia; ELET3/5/6 confirmados pelo FCA para o "
                                  "CNPJ da Eletrobras." for t in ("ELET3", "ELET5", "ELET6")},
    ("LIQO3", "00.994.533/0001-36"): "coincidência de 'LIQ' com 'EM LIQUIDAÇÃO'; LIQO3 confirmado pelo FCA (Liq, 019100).",
    **{(t, c): "TLPP3/4 eram da Telesp, renomeada Telefônica Brasil (mesmo CNPJ 02.558.157, 017671); a Vivo "
               "Participações foi incorporada pela Telesp em 2011 e a Tele Norte Leste é outro grupo."
       for t in ("TLPP3", "TLPP4") for c in ("02.558.134/0001-58", "02.558.074/0001-73")},
    **{(t, "33.000.118/0001-79"): "TNLP3/4 eram da Tele Norte Leste Participações (017655, marca 'Telemar'); a "
                                  "Telemar Norte Leste (TMAR) é a controlada, com papéis próprios; as duas foram "
                                  "incorporadas pela Oi em 2012." for t in ("TNLP3", "TNLP4")},
    ("VALE5", "33.039.223/0001-11"): "Cimento Tupi (ex-Companhia de Cimento Vale do Paraíba) sem relação com a Vale; "
                                     "VALE5 confirmado pelo FCA.",
    ("VIIA3", "02.415.408/0001-50"): "Concessionária Via Oeste sem relação com a Via (Grupo Casas Bahia); VIIA3 "
                                     "confirmado pelo FCA.",
}


# ----------------------------------------------------------------------------------------------- utilidades
def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def conferir(p: Path, esperado: str | None, origem: str) -> dict:
    atual = sha256(p)
    if esperado is not None and atual != esperado:
        raise SystemExit(f"sha256 divergente: {p} ({origem})")
    return {"arquivo": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": atual,
            "conferido_contra": origem if esperado else None}


def registro(pasta: Path) -> dict:
    itens = json.loads((pasta / "fontes.json").read_text(encoding="utf8"))
    return {Path(i["arquivo"]).name: i["sha256"] for i in itens if i.get("sha256")}


def normalizar(texto: str | None) -> str:
    s = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().upper()
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", s).split())


GENERICOS = {"SA", "S", "A", "CIA", "COMPANHIA", "DE", "DA", "DO", "DOS", "DAS", "E", "LTDA", "EM", "RECUPERACAO",
             "JUDICIAL", "EXTRAJUDICIAL", "ON", "PN", "NM", "N1", "N2", "MA", "ED", "EJ", "INT", "ATZ"}


def tokens(texto: str | None) -> list[str]:
    """Palavras significativas; letras soltas em sequência viram uma palavra ("D H B" -> "DHB")."""
    partes, run = [], ""
    for t in normalizar(texto).split():
        if len(t) == 1 and t.isalpha():
            run += t
            continue
        if run:
            partes.append(run)
            run = ""
        partes.append(t)
    if run:
        partes.append(run)
    return [t for t in partes if t not in GENERICOS and len(t) >= 2]


def nome_confere(curto: str, nomes: list[str], minimo: int = 2) -> float:
    """Fração das palavras do nome curto da COTAHIST achadas (como prefixo ou trecho) em algum nome da companhia.
    Com minimo=3, só contam palavras de 3 letras ou mais do nome curto (versão estrita, usada no detector)."""
    alvo = [t for t in tokens(curto) if len(t) >= minimo]
    if not alvo:
        return 0.0
    melhor = 0.0
    for nome in nomes:
        tk = tokens(nome)
        if not tk:
            continue
        junto = "".join(tk)
        ok = sum(1 for t in alvo
                 if any(x.startswith(t) or (len(x) >= 3 and t.startswith(x)) for x in tk) or (len(t) >= 4 and t in junto))
        melhor = max(melhor, ok / len(alvo))
    return melhor


def fmt_cnpj(d: str | None) -> str | None:
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}" if d and len(d) == 14 else d


# ----------------------------------------------------------------------------------------------- leitura
def ler_planilha() -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    wb = openpyxl.load_workbook(PLANILHA, read_only=True, data_only=True)
    saida = []
    for aba in ("Empresas", "Tickers", "Eventos"):
        linhas = list(wb[aba].iter_rows(values_only=True))
        cab = [str(c) for c in linhas[0]]
        corpo = [[None if v is None else (v.date().isoformat() if hasattr(v, "date") else str(v)) for v in r]
                 for r in linhas[1:] if any(v is not None for v in r)]
        saida.append(pl.DataFrame(corpo, schema={c: pl.String for c in cab}, orient="row"))
    return tuple(saida)


def ler_fca(fontes: dict) -> tuple[pl.DataFrame, pl.DataFrame]:
    proprios, e12 = registro(O), registro(E12)
    vm, ger = [], []
    for ano in range(2010, 2027):
        nome = f"fca_cia_aberta_{ano}.zip"
        if ano < 2016:
            p = O / "fontes" / nome
            fontes["fca"].append(conferir(p, proprios[nome], "fontes.json desta pasta"))
        else:
            p = E12 / "fontes" / nome
            fontes["fca"].append(conferir(p, e12[nome], "E12_fictor_atom/fontes.json"))
        with zipfile.ZipFile(p) as z:
            v = pl.read_csv(io.BytesIO(z.read(f"fca_cia_aberta_valor_mobiliario_{ano}.csv")), separator=";",
                            encoding="latin1", infer_schema_length=0, quote_char=None)
            g = pl.read_csv(io.BytesIO(z.read(f"fca_cia_aberta_geral_{ano}.csv")), separator=";",
                            encoding="latin1", infer_schema_length=0, quote_char=None)
        if "Codigo_Negociacao" not in v.columns or "Codigo_CVM" not in g.columns:
            raise SystemExit(f"FCA {ano}: colunas esperadas ausentes")
        vm.append(v.select("CNPJ_Companhia", "Nome_Empresarial", "Codigo_Negociacao")
                  .with_columns(pl.lit(ano).alias("ano_fca")))
        ger.append(g.select("CNPJ_Companhia", "Nome_Empresarial", "Nome_Empresarial_Anterior", "Codigo_CVM",
                            "Setor_Atividade", "Pagina_Web").with_columns(pl.lit(ano).alias("ano_fca")))
    vm = pl.concat(vm).with_columns(
        pl.col("Codigo_Negociacao").str.strip_chars().str.to_uppercase()
        .str.replace(r"^([A-Z0-9]{4})0+(\d+)$", "$1$2").alias("ticker"))
    ger = pl.concat(ger).with_columns(pl.col("Codigo_CVM").str.zfill(6))
    return vm, ger


def ler_cadastros(fontes: dict) -> tuple[pl.DataFrame, pl.DataFrame]:
    e11 = registro(E11)
    pa = E11 / "fontes/cad_cia_aberta_20261004.csv"
    pe = E11 / "fontes/cad_cia_estrang_20261004.csv"
    fontes["cadastro"] = [conferir(pa, e11["cad_cia_aberta_20261004.csv"], "E11/fontes.json"),
                          conferir(pe, e11["cad_cia_estrang_20261004.csv"], "E11/fontes.json")]
    ab = pl.read_csv(pa, separator=";", encoding="latin1", infer_schema_length=0, quote_char=None)
    es = pl.read_csv(pe, separator=";", encoding="latin1", infer_schema_length=0, quote_char=None)
    return ab.with_columns(pl.col("CD_CVM").str.zfill(6)), es.with_columns(pl.col("CD_CVM").str.zfill(6))


def ler_cotahist(fontes: dict) -> tuple[pl.DataFrame, pl.DataFrame]:
    man = json.loads((COT / "manifest.json").read_text(encoding="utf8"))["outputs_sha256"]
    arquivos = []
    for ano in ANOS:
        p = COT / "anos" / f"COTAHIST_VISTA_{ano}.parquet"
        fontes["cotahist"].append(conferir(p, man[p.name], "cotahist_vista_v11_20261004/manifest.json"))
        arquivos.append(p)
    base = (pl.scan_parquet(arquivos)
            .select("date", "bdi_code", "ticker", "isin", "short_name", "share_spec")
            .with_columns(pl.col("ticker").str.strip_chars(), pl.col("short_name").str.strip_chars(),
                          pl.col("share_spec").str.strip_chars()))
    lote = (base.filter((pl.col("bdi_code") == "02") & pl.col("ticker").str.contains(PADRAO))
            .drop("bdi_code").collect())
    # Papéis de ações (ISIN ACN/CDA/UNT) com o mesmo padrão de sufixo, mas fora do lote padrão ou com dígito na raiz.
    outros = (base.filter(pl.col("ticker").str.contains(r"^[A-Z0-9]{4}(3|4|5|6|7|8|11)$")
                          & pl.col("isin").str.slice(6, 3).is_in(["ACN", "CDA", "UNT"]))
              .group_by("ticker")
              .agg(pl.col("bdi_code").unique().sort().str.join(",").alias("bdi"),
                   pl.col("date").min().alias("primeiro_pregao"), pl.col("date").max().alias("ultimo_pregao"),
                   pl.col("date").n_unique().alias("pregoes"),
                   pl.col("date").str.slice(0, 4).n_unique().alias("anos_negociacao"),
                   pl.col("date").str.slice(0, 4).unique().sort().str.join(",").alias("anos"),
                   pl.col("short_name").unique().sort().str.join(" | ").alias("nomes_curtos"),
                   pl.col("isin").unique().sort().str.join(" | ").alias("isins"))
              .collect())
    return lote, outros


def ler_documentos(fontes: dict) -> pl.DataFrame:
    """Anos (2011-2025) com ao menos um ITR e com ao menos uma DFP por CNPJ, pelos índices dos arquivos anuais."""
    linhas = []
    for tipo in ("itr", "dfp"):
        for ano in ANOS:
            p = next((q for q in (ROOT / f"data/research/round3/raw/{tipo}_cia_aberta_{ano}.zip",
                                  ROOT / f"data/raw/cvm/{tipo}/{tipo}_cia_aberta_{ano}.zip") if q.exists()), None)
            if p is None:
                fontes["documentos_ausentes"].append(f"{tipo}_{ano}")
                continue
            meta = p.with_name(p.name + ".download.json")
            esperado = json.loads(meta.read_text(encoding="utf8"))["sha256"] if meta.exists() else None
            fontes["documentos"].append(conferir(p, esperado, meta.name if esperado else ""))
            with zipfile.ZipFile(p) as z:
                d = pl.read_csv(io.BytesIO(z.read(f"{tipo}_cia_aberta_{ano}.csv")), separator=";", encoding="latin1",
                                infer_schema_length=0, quote_char=None, columns=["CNPJ_CIA"])
            linhas.append(d.with_columns(pl.lit(tipo).alias("tipo"), pl.lit(ano).alias("ano")))
    d = pl.concat(linhas).with_columns(pl.col("CNPJ_CIA").str.replace_all(r"\D", "").alias("cnpj"))
    return d.group_by("cnpj").agg(pl.col("ano").filter(pl.col("tipo") == "itr").n_unique().alias("anos_itr"),
                                  pl.col("ano").filter(pl.col("tipo") == "dfp").n_unique().alias("anos_dfp"))


# ----------------------------------------------------------------------------------------------- principal
def main() -> None:
    fontes: dict = {"cotahist": [], "fca": [], "documentos": [], "documentos_ausentes": []}
    lote, outros_bdi = ler_cotahist(fontes)
    empresas, tickers_ref, eventos = ler_planilha()
    fontes["planilha"] = conferir(PLANILHA, None, "")
    fontes["referencia_486"] = conferir(REF486, None, "")
    ref486 = pl.read_csv(REF486, infer_schema_length=0)
    if set(ref486["codigo_cvm"]) != set(empresas["codigo_cvm"]) or ref486.height != 486:
        raise SystemExit("486 da planilha diferente do resumo atual")
    vm, ger = ler_fca(fontes)
    cad, est = ler_cadastros(fontes)
    docs = {c: (i, d) for c, i, d in ler_documentos(fontes).iter_rows()}

    dig = lambda c: pl.col(c).str.replace_all(r"\D", "").alias("cnpj")  # noqa: E731
    cad, est = cad.with_columns(dig("CNPJ_CIA")), est.with_columns(dig("CNPJ"))
    ger, vm = ger.with_columns(dig("CNPJ_Companhia")), vm.with_columns(dig("CNPJ_Companhia"))
    empresas = empresas.with_columns(pl.col("cnpj_digits").alias("cnpj"))
    ref_cnpj = dict(empresas.select("codigo_cvm", "cnpj").iter_rows())
    cnpj_ref = {v: k for k, v in ref_cnpj.items()}
    assert len(cnpj_ref) == 486, "CNPJ repetido nas 486"
    info486 = {r["codigo_cvm"]: r for r in ref486.iter_rows(named=True)}

    lote = lote.with_columns(pl.col("ticker").str.slice(0, 4).alias("raiz"),
                             pl.col("date").str.slice(0, 4).cast(pl.Int32).alias("ano"))
    raizes = sorted(lote["raiz"].unique())
    assert len(raizes) == 608, len(raizes)
    assert lote.filter(pl.col("isin").str.slice(2, 4) != pl.col("raiz")).is_empty()

    # ---------- cadastro por CNPJ: janela de registro, nomes, setor, situação ----------
    cols = ["cnpj", "CD_CVM", "DENOM_SOCIAL", "DENOM_COMERC", "DT_REG", "DT_CANCEL", "MOTIVO_CANCEL", "SIT", "SETOR_ATIV"]
    cad_all = pl.concat([cad.select(*cols, pl.lit("aberta").alias("cadastro")),
                         est.select(*cols, pl.lit("estrangeira").alias("cadastro"))]).sort("DT_REG")
    janela, situacao, cadastro_tipo = {}, {}, {}
    for (cnpj,), g in cad_all.group_by("cnpj"):
        ativos = g.filter(pl.col("SIT") != "CANCELADA").height > 0
        janela[cnpj] = (g["DT_REG"].drop_nulls().min(), None if ativos else g["DT_CANCEL"].drop_nulls().max())
        ult = g.sort("DT_REG").row(-1, named=True)
        situacao[cnpj] = ult["SIT"] + (f" ({ult['DT_CANCEL']}, {ult['MOTIVO_CANCEL']})" if ult["DT_CANCEL"] else "")
        cadastro_tipo[cnpj] = ult["cadastro"]
    nomes: dict[str, set[str]] = {}

    def add(cnpj, *ns):
        for n in ns:
            if n:
                nomes.setdefault(cnpj, set()).add(n)

    for r in cad_all.select("cnpj", "DENOM_SOCIAL", "DENOM_COMERC").iter_rows():
        add(*r)
    for cnpj, n1, n2, web in ger.select("cnpj", "Nome_Empresarial", "Nome_Empresarial_Anterior", "Pagina_Web").iter_rows():
        dom = re.sub(r"^(https?://)?(www\.)?", "", (web or "").lower()).split(".")[0] if web else None
        add(cnpj, n1, n2, dom.upper() if dom else None)
    for r in vm.select("cnpj", "Nome_Empresarial").iter_rows():
        add(*r)
    for r in empresas.select("cnpj", "nome_empresarial", "nome_anterior_cvm").iter_rows():
        add(*r)
    cnpj_cvm: dict[str, set[str]] = {}
    for cnpj, cvm in pl.concat([cad_all.select("cnpj", pl.col("CD_CVM").alias("cvm")),
                                ger.select("cnpj", pl.col("Codigo_CVM").alias("cvm"))]).unique().iter_rows():
        cnpj_cvm.setdefault(cnpj, set()).add(cvm)
    setor = {}
    for c, s in cad_all.select("cnpj", "SETOR_ATIV").iter_rows():
        if s:
            setor[c] = s
    for c, s in ger.sort("ano_fca").select("cnpj", "Setor_Atividade").iter_rows():
        if s and c not in setor:
            setor[c] = s
    razao = {c: n for c, n in cad_all.select("cnpj", "DENOM_SOCIAL").iter_rows()}

    # ---------- FCA: ticker -> CNPJs que o declaram ----------
    fca_map = {t: sorted(set(c)) for t, c in vm.filter(pl.col("ticker").is_not_null() & (pl.col("ticker") != ""))
               .group_by("ticker").agg(pl.col("cnpj")).iter_rows()}

    # ---------- planilha: cada pregão -> companhia pelo intervalo da aba Tickers ----------
    iv = tickers_ref.select("ticker", "codigo_cvm", "primeiro_pregao", "ultimo_pregao", "metodo_mapeamento")
    atrib = (lote.join(iv.select("ticker", "codigo_cvm", "primeiro_pregao", "ultimo_pregao"), on="ticker", how="left")
             .with_columns(pl.when((pl.col("date") >= pl.col("primeiro_pregao").str.slice(0, 10))
                                   & (pl.col("date") <= pl.col("ultimo_pregao").str.slice(0, 10)))
                           .then(pl.col("codigo_cvm")).alias("cvm_ref"))
             .group_by("date", "ticker", "isin", "short_name", "share_spec", "raiz", "ano")
             .agg(pl.col("cvm_ref").drop_nulls().unique().alias("cvms")))
    if not atrib.filter(pl.col("cvms").list.len() > 1).is_empty():
        raise SystemExit("pregões com mais de uma companhia na planilha")
    atrib = atrib.with_columns(pl.col("cvms").list.first().alias("cvm_ref")).drop("cvms")
    assert atrib.height == lote.select("date", "ticker").unique().height

    # ---------- conferência por (papel, companhia da planilha) ----------
    jan_ref = pl.DataFrame([{"cvm_ref": c, "reg_ini": janela.get(ref_cnpj[c], (None, None))[0]} for c in ref_cnpj],
                           schema={"cvm_ref": pl.String, "reg_ini": pl.String})
    papel = (atrib.join(jan_ref, on="cvm_ref", how="left")
             .group_by("ticker", "cvm_ref")
             .agg(pl.col("raiz").first(), pl.col("date").n_unique().alias("pregoes"),
                  pl.col("date").min().alias("primeiro"), pl.col("date").max().alias("ultimo"),
                  pl.col("short_name").unique().sort().alias("nomes_curtos"),
                  pl.col("isin").unique().sort().str.join(" | ").alias("isins"),
                  (pl.col("date") < pl.col("reg_ini")).sum().alias("pregoes_antes_registro"))
             .join(iv.group_by("ticker", "codigo_cvm").agg(pl.col("metodo_mapeamento").unique().sort().str.join(","))
                   .rename({"codigo_cvm": "cvm_ref"}), on=["ticker", "cvm_ref"], how="left")
             .sort("ticker", "primeiro"))
    linhas, pendentes = [], []
    for r in papel.iter_rows(named=True):
        cvm = r["cvm_ref"]
        cnpj = ref_cnpj.get(cvm)
        fca = fca_map.get(r["ticker"], [])
        score = max((nome_confere(n, sorted(nomes.get(cnpj, []))) for n in r["nomes_curtos"]), default=0.0) if cnpj else 0.0
        alertas = []
        if cvm is None:
            conf = "sem_vinculo_na_planilha"
        elif fca and cnpj in fca:
            conf = "fca_confirma"
        elif fca:
            conf = "fca_diverge"
            alertas.append("FCA declara o papel por outro CNPJ")
        elif score >= 0.5:
            conf = "nome_confirma"
        else:
            conf = "nao_confirmado"
            alertas.append("nem FCA nem nome confirmam")
        if cvm and r["pregoes_antes_registro"]:
            alertas.append(f"{r['pregoes_antes_registro']} pregões antes do registro do CNPJ vinculado")
        # (d) detector de antecessora: papel que deixou de negociar antes de dez/2025 e outro CNPJ, registrado desde o
        # início do papel, com todas as palavras do nome curto (versão estrita) e registro cancelado perto do fim do papel
        if cvm and r["ultimo"] < "2025-12-01":
            a, b = date.fromisoformat(r["primeiro"]), date.fromisoformat(r["ultimo"])
            for c2, (ini, fim) in janela.items():
                if c2 == cnpj or not fim or not ini or date.fromisoformat(ini) > a + timedelta(days=30):
                    continue
                if not (b - timedelta(days=180) <= date.fromisoformat(fim) <= b + timedelta(days=180)):
                    continue
                s2 = max(nome_confere(n, sorted(nomes.get(c2, [])), minimo=3) for n in r["nomes_curtos"])
                if s2 >= 1.0 and (r["ticker"], fmt_cnpj(c2)) not in ACEITOS:
                    alertas.append(f"possível antecessora: {fmt_cnpj(c2)} {razao.get(c2)} (registro {ini} a {fim})")
        if r["ticker"] in CORRECOES:
            decisao = "corrigido: " + CORRECOES[r["ticker"]][2]
        elif r["ticker"] in REVISAO_MANUAL:
            decisao = "vínculo da planilha mantido (revisão manual)"
            conf = conf if conf == "fca_confirma" else "revisao_manual_confirma"
        elif alertas and cvm:
            decisao = None
            pendentes.append((r["ticker"], cvm, r["primeiro"], r["ultimo"], r["nomes_curtos"], alertas))
        else:
            decisao = "vínculo da planilha mantido" if cvm else None
        linhas.append({"ticker": r["ticker"], "codigo": r["raiz"], "cvm_planilha": cvm, "cnpj_planilha": fmt_cnpj(cnpj),
                       "metodo_planilha": r["metodo_mapeamento"], "primeiro_pregao": r["primeiro"],
                       "ultimo_pregao": r["ultimo"], "pregoes": r["pregoes"], "nomes_curtos": " | ".join(r["nomes_curtos"]),
                       "isins": r["isins"], "cnpj_fca": " | ".join(fmt_cnpj(x) for x in fca) or None,
                       "aderencia_nome": round(score, 2), "conferencia": conf,
                       "pregoes_antes_registro": r["pregoes_antes_registro"] if cvm else None,
                       "alertas": "; ".join(alertas) or None, "decisao": decisao,
                       "evidencia": (CORRECOES.get(r["ticker"], (None,) * 4)[3] or REVISAO_MANUAL.get(r["ticker"]))})
    if pendentes:
        for p in pendentes:
            print(p)
        raise SystemExit(f"{len(pendentes)} vínculos com alerta sem decisão (CORRECOES/REVISAO_MANUAL/ACEITOS)")
    papel = pl.DataFrame(linhas, infer_schema_length=None)

    # ---------- emissor de cada pregão ----------
    est_por_nome = {}
    for raiz, (trecho, _, _) in ESTRANGEIROS.items():
        achados = est.filter(pl.col("DENOM_SOCIAL").str.to_uppercase().str.contains(trecho, literal=True))["cnpj"].unique()
        assert len(achados) == 1, (raiz, list(achados))
        est_por_nome[raiz] = achados[0]
    fora_planilha = {}
    for raiz, tipo in (atrib.filter(pl.col("cvm_ref").is_null())
                       .select("raiz", pl.col("isin").str.slice(6, 3).alias("tipo")).unique().iter_rows()):
        tickers_r = atrib.filter(pl.col("raiz") == raiz)["ticker"].unique().to_list()
        fca = sorted({c for t in tickers_r for c in fca_map.get(t, [])})
        if tipo == "CTF":
            fora_planilha[raiz] = f"FUNDO:{raiz}"
        elif tipo == "IND":
            fora_planilha[raiz] = f"INDICE:{raiz}"
        elif raiz in ESTRANGEIROS:
            fora_planilha[raiz] = est_por_nome[raiz]
        elif len(fca) == 1:
            fora_planilha[raiz] = fca[0]
        else:
            fora_planilha[raiz] = f"SEM_REGISTRO:{raiz}"
    correcao_cnpj = {t: v[0] for t, v in CORRECOES.items()}
    atrib = atrib.with_columns(
        pl.when(pl.col("ticker").is_in(list(correcao_cnpj)))
        .then(pl.col("ticker").replace_strict(correcao_cnpj, default=None))
        .when(pl.col("cvm_ref").is_not_null())
        .then(pl.col("cvm_ref").replace_strict(ref_cnpj, default=None))
        .otherwise(pl.col("raiz").replace_strict(fora_planilha, default=None)).alias("emissor"))
    assert atrib["emissor"].null_count() == 0

    # ---------- emissores ----------
    emis = (atrib.group_by("emissor")
            .agg(pl.col("raiz").unique().sort().str.join(", ").alias("codigos"),
                 pl.col("ticker").unique().sort().str.join(", ").alias("tickers"),
                 pl.col("short_name").unique().sort().str.join(" | ").alias("nomes_curtos"),
                 pl.col("isin").str.slice(6, 3).unique().sort().str.join(",").alias("tipos_isin"),
                 pl.col("date").min().alias("primeiro_pregao"), pl.col("date").max().alias("ultimo_pregao"),
                 pl.col("ano").n_unique().alias("anos_negociacao"),
                 pl.col("ano").unique().sort().cast(pl.String).str.join(",").alias("anos"),
                 pl.col("date").n_unique().alias("pregoes")))
    relacao = {v[0]: v[2] for v in CORRECOES.values()}
    evid = {v[0]: v[3] for v in CORRECOES.values()}
    linhas = []
    for r in emis.iter_rows(named=True):
        e = r["emissor"]
        tipo = e.split(":")[0] if ":" in e else ("estrangeira" if cadastro_tipo.get(e) == "estrangeira" else "companhia")
        cnpj = e if ":" not in e else None
        cvm486 = cnpj_ref.get(cnpj)
        cvms = sorted(cnpj_cvm.get(cnpj, [])) if cnpj else []
        raiz0 = r["codigos"].split(", ")[0]
        if cvm486:
            fin = info486[cvm486]["motivo_exclusao"] in MOTIVOS_FINANCEIROS
            nome = info486[cvm486]["nome_empresarial"]
        elif tipo == "estrangeira":
            fin, nome = ESTRANGEIROS[raiz0][2], razao.get(cnpj)
        elif tipo == "companhia":
            fin, nome = setor.get(cnpj) in SETORES_FINANCEIROS, razao.get(cnpj)
        else:
            fin, nome = None, r["nomes_curtos"]
        itr, dfp = docs.get(cnpj, (0, 0)) if cnpj else (None, None)
        linhas.append({
            "emissor_id": e if ":" in e else f"CNPJ:{e}", "tipo": tipo, "nome": nome, "cnpj": fmt_cnpj(cnpj),
            "codigos_cvm": ", ".join(cvms) or None, "codigo_cvm_486": cvm486,
            "cadastro_cvm": cadastro_tipo.get(cnpj) if cnpj else None, "situacao_cvm": situacao.get(cnpj) if cnpj else None,
            "setor_cvm": setor.get(cnpj) if cnpj else ("fundo (cotas)" if tipo == "FUNDO" else "índice"),
            **{k: r[k] for k in ("codigos", "tickers", "nomes_curtos", "tipos_isin", "primeiro_pregao", "ultimo_pregao",
                                 "anos_negociacao", "anos", "pregoes")},
            "no_universo_486": cvm486 is not None, "financeiro": fin,
            "anos_itr_2011_2025": itr, "anos_dfp_2011_2025": dfp,
            "relacao_com_486": relacao.get(cnpj), "evidencia": evid.get(cnpj)})
    emissores = pl.DataFrame(linhas, infer_schema_length=None)

    # classificação dos emissores fora das 486
    def classificar(r):
        flags = {
            "renomeacao_emissor_presente": False,  # mesmo CNPJ de uma das 486: por construção já cai dentro
            "fundo_etf": r["tipo"] == "FUNDO",
            "indice": r["tipo"] == "INDICE",
            "estrangeiro_bdr": r["tipo"] == "estrangeira",
            "sem_registro_cvm": r["tipo"] == "SEM_REGISTRO",
            "financeiro": bool(r["financeiro"]),
            "historico_curto": r["anos_negociacao"] < MIN_ANOS,
        }
        principal = next((k for k, v in flags.items() if v), "candidato_fora_do_alcance")
        return flags, principal

    fora = []
    for r in emissores.filter(~pl.col("no_universo_486")).iter_rows(named=True):
        flags, principal = classificar(r)
        fora.append({**{k: v for k, v in r.items() if k != "financeiro"}, **flags, "classificacao_principal": principal,
                     "conta_como_emissor_fora": principal not in ("indice", "renomeacao_emissor_presente")})
    fora = pl.DataFrame(fora, infer_schema_length=None).sort("classificacao_principal", "nome")
    classe = dict(fora.select("emissor_id", "classificacao_principal").iter_rows())

    # ---------- candidatos ----------
    cand = []
    for r in fora.filter(pl.col("classificacao_principal") == "candidato_fora_do_alcance").iter_rows(named=True):
        regra = (r["anos_itr_2011_2025"] or 0) >= MIN_ANOS and (r["anos_dfp_2011_2025"] or 0) >= MIN_ANOS
        if r["relacao_com_486"]:
            motivo = ("está no universo com outro código e outro CNPJ: a planilha atribuiu os papéis à "
                      + r["relacao_com_486"].replace("antecessora da ", "") + "; a história contábil própria da "
                      "antecessora (seu CNPJ e código CVM) não entra na base.")
        else:
            motivo = "a planilha não registra o emissor (sem relação societária identificada com as 486)"
        cand.append({k: r[k] for k in ("emissor_id", "nome", "cnpj", "codigos_cvm", "situacao_cvm", "setor_cvm", "codigos",
                                       "tickers", "primeiro_pregao", "ultimo_pregao", "anos_negociacao", "anos", "pregoes",
                                       "anos_itr_2011_2025", "anos_dfp_2011_2025")}
                    | {"passaria_5_anos_itr_e_dfp": regra, "relacao_com_486": r["relacao_com_486"],
                       "motivo_provavel": motivo, "evidencia": r["evidencia"]})
    candidatos = pl.DataFrame(cand, infer_schema_length=None) if cand else pl.DataFrame(
        schema={"emissor_id": pl.String, "nome": pl.String, "motivo_provavel": pl.String})

    # ---------- códigos (raízes) ----------
    em_info = {r["emissor_id"]: r for r in emissores.iter_rows(named=True)}
    raizes_por_emissor = {r["emissor_id"]: r["codigos"] for r in emissores.iter_rows(named=True)}
    cod = (atrib.with_columns(pl.when(pl.col("emissor").str.contains(":")).then(pl.col("emissor"))
                              .otherwise(pl.lit("CNPJ:") + pl.col("emissor")).alias("emissor_id"))
           .group_by("raiz")
           .agg(pl.col("ticker").unique().sort().str.join(", ").alias("tickers"),
                pl.col("isin").unique().sort().str.join(", ").alias("isins"),
                pl.col("isin").str.slice(6, 3).unique().sort().str.join(",").alias("tipos_isin"),
                pl.col("short_name").unique().sort().str.join(" | ").alias("nomes_curtos"),
                pl.col("share_spec").unique().sort().str.join(" | ").alias("especificacoes"),
                pl.col("date").min().alias("primeiro_pregao"), pl.col("date").max().alias("ultimo_pregao"),
                pl.col("ano").n_unique().alias("anos_negociacao"), pl.col("date").n_unique().alias("pregoes"),
                pl.col("emissor_id").unique().sort().alias("emissores"),
                pl.col("cvm_ref").drop_nulls().unique().sort().str.join(", ").alias("cvm_planilha"))
           .sort("raiz"))
    conf_raiz = dict(papel.group_by("codigo").agg(pl.col("conferencia").unique().sort().str.join(", ")).iter_rows())
    linhas = []
    for r in cod.iter_rows(named=True):
        ems = r["emissores"]
        cl = ["no_universo_486" if em_info[e]["no_universo_486"] else classe[e] for e in ems]
        outros_cod = "; ".join(x for x in (", ".join(c for c in raizes_por_emissor[e].split(", ") if c != r["raiz"])
                                           for e in ems) if x)
        linhas.append({
            "codigo": r["raiz"], "tickers": r["tickers"], "isins": r["isins"], "tipos_isin": r["tipos_isin"],
            "nomes_curtos": r["nomes_curtos"], "especificacoes": r["especificacoes"],
            "primeiro_pregao": r["primeiro_pregao"], "ultimo_pregao": r["ultimo_pregao"],
            "anos_negociacao_codigo": r["anos_negociacao"], "pregoes": r["pregoes"],
            "emissor_id": "; ".join(ems), "emissor": "; ".join(em_info[e]["nome"] or "" for e in ems),
            "cnpj": "; ".join(em_info[e]["cnpj"] or "" for e in ems) or None,
            "codigo_cvm_486": "; ".join(em_info[e]["codigo_cvm_486"] or "" for e in ems) or None,
            "cvm_planilha": r["cvm_planilha"] or None, "conferencia_vinculo": conf_raiz.get(r["raiz"]),
            "papeis_com_vinculo_corrigido": ", ".join(t for t in r["tickers"].split(", ") if t in CORRECOES) or None,
            "outros_codigos_do_emissor": outros_cod or None,
            "classificacao": "; ".join(dict.fromkeys(cl)),
            "no_universo_486": all(em_info[e]["no_universo_486"] for e in ems),
        })
    codigos = pl.DataFrame(linhas, infer_schema_length=None)
    assert codigos.height == 608

    # ---------- vínculos divergentes (correções) e uso do papel na base v11 ----------
    fontes["base_v11_consultada"] = conferir(BASE_V11, None, "")
    base_v11 = (pl.scan_parquet(BASE_V11).select("company_id", "ticker").filter(pl.col("ticker").is_in(list(CORRECOES)))
                .group_by("company_id", "ticker").len().collect())
    uso = {(c, t): n for c, t, n in base_v11.iter_rows()}
    div = []
    for r in papel.filter(pl.col("ticker").is_in(list(CORRECOES))).iter_rows(named=True):
        cnpj_novo, cvm_novo, rel, ev = CORRECOES[r["ticker"]]
        i = info486.get(r["cvm_planilha"], {})
        div.append({"ticker": r["ticker"], "primeiro_pregao": r["primeiro_pregao"], "ultimo_pregao": r["ultimo_pregao"],
                    "pregoes": r["pregoes"], "nomes_curtos": r["nomes_curtos"],
                    "cvm_planilha": r["cvm_planilha"], "nome_planilha": i.get("nome_empresarial"),
                    "metodo_planilha": r["metodo_planilha"], "cnpj_emissor": fmt_cnpj(cnpj_novo), "cvm_emissor": cvm_novo,
                    "nome_emissor": razao.get(cnpj_novo), "emissor_nas_486": cnpj_novo in cnpj_ref,
                    "relacao": rel, "evidencia": ev,
                    "companhia_planilha_in_v11_final": i.get("in_v11_final"),
                    "linhas_base_v11_com_o_papel": uso.get((f"BR_CVM_{r['cvm_planilha']}", r["ticker"]), 0)})
    divergentes = pl.DataFrame(div, infer_schema_length=None)

    # ---------- 486 sem nenhum pregão nos 608 ----------
    com_pregao = set(emissores.filter(pl.col("no_universo_486"))["codigo_cvm_486"])
    tk_ref = iv.group_by("codigo_cvm").agg(pl.col("ticker").unique().sort().str.join(", ").alias("tickers_planilha"))
    sem = (ref486.filter(~pl.col("codigo_cvm").is_in(list(com_pregao)))
           .join(tk_ref, on="codigo_cvm", how="left")
           .select("codigo_cvm", "nome_empresarial", "motivo_exclusao", "in_v11_final", "tickers_planilha"))
    obs = []
    for r in sem.iter_rows(named=True):
        ts = [t for t in (r["tickers_planilha"] or "").split(", ") if t]
        corr = [t for t in ts if t in CORRECOES]
        fora_padrao = [t for t in ts if not re.match(PADRAO, t)]
        resto = [t for t in ts if t not in corr and t not in fora_padrao]
        partes = []
        if corr:
            partes.append("papéis atribuídos a outro emissor nesta conciliação: " + ", ".join(corr))
        if fora_padrao:
            partes.append("só papéis fora do padrão dos 608 (sufixo ou raiz): " + ", ".join(fora_padrao))
        if resto:
            partes.append("papéis sem pregão no lote padrão 2011-2025: " + ", ".join(resto))
        obs.append("; ".join(partes))
    sem = sem.with_columns(pl.Series("observacao", obs, dtype=pl.String))

    # ---------- papéis de ações fora do lote padrão (fora dos 608 por definição) ----------
    # Emissor: planilha (aba Tickers), senão FCA, senão o único CNPJ registrado no período com todas as palavras do
    # nome curto (versão estrita).
    tk_cvm = dict(iv.unique(subset="ticker").select("ticker", "codigo_cvm").iter_rows())
    linhas = []
    for r in (outros_bdi.with_columns(pl.col("ticker").str.slice(0, 4).alias("codigo"))
              .filter(~pl.col("codigo").is_in(raizes)).sort("ticker").iter_rows(named=True)):
        if r["ticker"] in tk_cvm:
            cnpj, via = ref_cnpj[tk_cvm[r["ticker"]]], "planilha (aba Tickers)"
        elif len(fca_map.get(r["ticker"], [])) == 1:
            cnpj, via = fca_map[r["ticker"]][0], "FCA (Codigo_Negociacao)"
        else:
            achados = [c for c, (ini, fim) in janela.items()
                       if (not ini or ini <= r["ultimo_pregao"]) and (not fim or fim >= r["primeiro_pregao"][:4] + "-01-01")
                       and max(nome_confere(n, sorted(nomes.get(c, [])), minimo=3)
                               for n in r["nomes_curtos"].split(" | ")) >= 1.0]
            cnpj, via = (achados[0], "nome curto x cadastro CVM (único no período)") if len(achados) == 1 else (None, None)
        linhas.append({**r, "cnpj_emissor": fmt_cnpj(cnpj), "codigos_cvm": ", ".join(sorted(cnpj_cvm.get(cnpj, []))) or None,
                       "nome_emissor": razao.get(cnpj), "situacao_cvm": situacao.get(cnpj), "vinculo_por": via,
                       "codigo_cvm_486": cnpj_ref.get(cnpj), "no_universo_486": cnpj in cnpj_ref,
                       "setor_cvm": setor.get(cnpj)})
    fora_lote = pl.DataFrame(linhas, infer_schema_length=None)

    # ---------- gravação ----------
    codigos.write_csv(O / "codigos_608.csv")
    fora.write_csv(O / "emissores_fora_486.csv")
    candidatos.write_csv(O / "candidatos_fora_do_alcance.csv")
    papel.write_csv(O / "vinculos_papel.csv")
    divergentes.write_csv(O / "vinculos_divergentes.csv")
    sem.write_csv(O / "referencia_sem_codigo_608.csv")
    fora_lote.write_csv(O / "fora_do_lote_padrao.csv")

    # ---------- resumo ----------
    br = emissores.filter(pl.col("tipo") == "companhia")
    dentro = emissores.filter(pl.col("no_universo_486"))
    ra = json.loads(RESULTADO_AMOSTRA.read_text(encoding="utf8"))["counts"]
    fin486_setor = ref486.filter(~pl.col("motivo_exclusao").fill_null("").is_in(list(MOTIVOS_FINANCEIROS))
                                 & pl.col("setor_atividade_cvm").is_in(list(SETORES_FINANCEIROS)))
    resumo = {
        "escopo": "Conciliação documental do universo de referência (486) com os códigos de ações negociados no lote "
                  "padrão da B3 entre 2011 e 2025. Nada da base foi alterado.",
        "definicao_codigos": "raízes de 4 letras de tickers com sufixo 3, 4, 5, 6, 7, 8 ou 11, BDI 02, mercado 010, "
                             "pregões de 2011-01-01 a 2025-12-31 na COTAHIST local",
        "definicao_anos_negociacao": "anos-calendário de 2011 a 2025 com ao menos um pregão no lote padrão, somando "
                                     "todos os códigos do emissor; histórico curto = menos de 5",
        "definicao_emissor": "CNPJ (renomeações de ticker e novo código CVM do mesmo CNPJ contam uma vez); fundos e "
                             "índices pela raiz",
        "codigos": {
            "total": codigos.height, "tickers": lote["ticker"].n_unique(), "pregoes_papel": atrib.height,
            "por_tipo_isin": dict(codigos.group_by("tipos_isin").len().sort("tipos_isin").iter_rows()),
            "na_aba_tickers_da_planilha": int(codigos["cvm_planilha"].is_not_null().sum()),
            "fora_da_aba_tickers": int(codigos["cvm_planilha"].is_null().sum()),
            "de_emissores_das_486": int(codigos["no_universo_486"].sum()),
            "de_emissores_fora_das_486": int((~codigos["no_universo_486"]).sum()),
            "de_emissor_com_mais_de_um_codigo": int(codigos["outros_codigos_do_emissor"].is_not_null().sum()),
        },
        "vinculos_planilha": {
            "pares_papel_companhia": papel.height,
            "por_conferencia": dict(papel.group_by("conferencia").len().sort("conferencia").iter_rows()),
            "papeis_corrigidos": sorted(CORRECOES),
            "emissores_reais_dos_papeis_corrigidos": divergentes.select("cvm_emissor").n_unique(),
            "papeis_mantidos_por_revisao_manual": sorted(REVISAO_MANUAL),
        },
        "emissores": {
            "negociados_2011_2025_exceto_indices": emissores.filter(pl.col("tipo") != "INDICE").height,
            "companhias": emissores.filter(pl.col("tipo").is_in(["companhia", "estrangeira"])).height,
            "companhias_estrangeiras_bdr": emissores.filter(pl.col("tipo") == "estrangeira").height,
            "fundos_etf": emissores.filter(pl.col("tipo") == "FUNDO").height,
            "indices_nao_emissores": emissores.filter(pl.col("tipo") == "INDICE").height,
            "dentro_das_486": dentro.height,
            "dentro_das_486_estrangeiras": dentro.filter(pl.col("tipo") == "estrangeira").height,
            "fora_das_486_emissores": fora.filter(pl.col("conta_como_emissor_fora")).height,
            "fora_das_486_por_classificacao": dict(fora.group_by("classificacao_principal").len()
                                                   .sort("classificacao_principal").iter_rows()),
            "candidatos_fora_do_alcance": candidatos["nome"].to_list(),
        },
        "companhias_brasileiras": {
            "total": br.height,
            "nas_486": br.filter(pl.col("no_universo_486")).height,
            "financeiras": br.filter(pl.col("financeiro")).height,
            "financeiras_nas_486": br.filter(pl.col("financeiro") & pl.col("no_universo_486")).height,
            "nao_financeiras": br.filter(~pl.col("financeiro")).height,
            "nao_financeiras_nas_486": br.filter(~pl.col("financeiro") & pl.col("no_universo_486")).height,
            "nao_financeiras_5_anos_ou_mais": br.filter(~pl.col("financeiro")
                                                        & (pl.col("anos_negociacao") >= MIN_ANOS)).height,
            "nao_financeiras_5_anos_ou_mais_nas_486": br.filter(~pl.col("financeiro") & pl.col("no_universo_486")
                                                                & (pl.col("anos_negociacao") >= MIN_ANOS)).height,
            "candidatas_que_passariam_5_anos_itr_e_dfp": (candidatos.filter(pl.col("passaria_5_anos_itr_e_dfp"))["nome"]
                                                          .to_list() if cand else []),
        },
        "uso_na_base_v11_dos_papeis_corrigidos": [
            f"{t}: {n} linhas da base_principal v11 na companhia {c}" for (c, t), n in sorted(uso.items()) if n],
        "referencia_486": {
            "sem_pregao_nos_608": sem.height,
            "sem_pregao_nos_608_lista": [f"{a} {b}" for a, b in sem.select("codigo_cvm", "nome_empresarial").iter_rows()],
            "financeiras_pelo_motivo_da_planilha": ref486.filter(
                pl.col("motivo_exclusao").is_in(list(MOTIVOS_FINANCEIROS))).height,
            "outras_com_setor_cvm_financeiro": [f"{a} {b} ({c})" for a, b, c in fin486_setor.select(
                "codigo_cvm", "nome_empresarial", "motivo_exclusao").iter_rows()],
            "funil_da_base_v11": {"referencia": ra["reference"], "universo": ra["universe_register"],
                                  "selecao": ra["selection"], "companhias_finais": ra["final_companies"],
                                  "linhas_finais": ra["final_rows"]},
        },
        "fora_do_lote_padrao": {
            "descricao": "papéis de ações (ISIN ACN/CDA/UNT, sufixo 3-8/11) negociados em 2011-2025 cuja raiz não está "
                         "nos 608 (só fora do lote padrão, BDI 05/07/08, ou raiz com dígito)",
            "papeis": fora_lote.height,
            "emissores": fora_lote["cnpj_emissor"].n_unique(),
            "emissores_nas_486": fora_lote.filter(pl.col("no_universo_486"))["cnpj_emissor"].n_unique(),
            "emissores_fora_das_486": [
                f"{n} ({', '.join(sorted(t))}; {len(set(','.join(a).split(',')))} anos)"
                for n, t, a in fora_lote.filter(~pl.col("no_universo_486")).group_by("nome_emissor")
                .agg(pl.col("ticker"), pl.col("anos")).sort("nome_emissor").iter_rows()],
        },
        "fontes": fontes,
        "codigo_sha256": sha256(Path(__file__)),
    }
    (O / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: resumo[k] for k in ("codigos", "vinculos_planilha", "emissores", "referencia_486",
                                             "fora_do_lote_padrao")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
