"""Conciliação do universo de referência (486 emissores) com os códigos de ações da COTAHIST, 2011 a 2025.

Revisão v11.1, documentação do alcance da base. Nada fora desta pasta é alterado; a base não é tocada.

Executar da raiz do projeto, sem rede (os downloads ficam em baixar.py):
    PYTHONUTF8=1 python data/audits/revisao_v11_1_20261004/universo_486_conciliacao/conciliar.py

Definição dos 608 códigos: raízes de 4 letras de papéis com sufixo 3, 4, 5, 6, 7, 8 ou 11 negociados no lote padrão
(BDI 02) do mercado à vista (TPMERC 010) entre 2011 e 2025, na COTAHIST local
(data/research/cotahist_vista_v11_20261004/anos). Uma raiz é o "código" de emissor na B3 (os caracteres 3 a 6 do ISIN;
nesta amostra coincidem com a raiz do ticker em 100% das linhas).

Fontes (sha256 conferido antes do uso):
  - COTAHIST à vista 2011-2025: contra manifest.json da extração.
  - Planilha de referência Base_Referencia_B3_CVM_2011_2025.xlsx (abas Empresas, Tickers, Eventos) e o resumo atual
    das 486 (auditoria_independente_v11_20261004/amostra/referencia_486_selecao_atual.csv): sha256 registrado.
  - Cadastro de companhias abertas e de estrangeiras da CVM (04/10/2026): contra o fontes.json do E11.
  - FCA da CVM: 2010 a 2015 baixados por baixar.py (fontes.json desta pasta); 2016 a 2026 do E12 (fontes.json do E12).
    O campo Codigo_Negociacao do FCA só vem preenchido a partir de 2018.

Vínculo código -> emissor, por papel (ticker) e por pregão:
  1. Cada pregão (ticker, data) é atribuído à companhia da planilha cujo intervalo [primeiro_pregao, ultimo_pregao] da
     aba Tickers o cobre. Pregões sem intervalo ficam "sem vínculo" e são tratados à parte.
  2. Conferência independente do vínculo da planilha: (a) FCA, ticker declarado (Codigo_Negociacao normalizado, sem
     zeros à esquerda no sufixo) -> ID_Documento -> Codigo_CVM do FCA geral; (b) nome: o nome curto da COTAHIST
     (NOMRES) contra os nomes da companhia (cadastro, FCA atual e anterior, planilha); (c) revisão manual, registrada
     em REVISAO_MANUAL, para o que (a) e (b) não confirmam.
  3. Emissor = código CVM (renomeações de ticker do mesmo emissor contam uma vez). Fora da planilha: estrangeiras pelo
     cadastro de estrangeiras; fundos e índices pela espécie do ISIN (CTF, IND).

Classificação dos emissores fora das 486, por precedência (uma classe principal; os critérios ficam também como colunas
booleanas): renomeação/outro código de emissor já nas 486 -> fundo/ETF (ISIN CTF) -> índice (ISIN IND, não é emissor)
-> estrangeiro/BDR -> sem registro na CVM -> financeiro -> histórico curto (menos de 5 anos-calendário com pregão no
lote padrão entre 2011 e 2025) -> residual = candidato "fora do alcance".

Saídas: codigos_608.csv, emissores_fora_486.csv, candidatos_fora_do_alcance.csv, vinculos_papel.csv,
vinculos_divergentes.csv, referencia_sem_codigo_608.csv, fora_do_lote_padrao.csv e resumo.json.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import unicodedata
import zipfile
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
    "Securitização de Recebíveis", "Factoring", "Bolsas de Valores/Mercadorias e Futuros",
    "Crédito Imobiliário", "Emp. Adm. Part. - Bancos", "Emp. Adm. Part. - Seguradoras e Corretoras",
    "Emp. Adm. Part. - Intermediação Financeira", "Emp. Adm. Part. - Arrendamento Mercantil",
    "Emp. Adm. Part. - Securitização de Recebíveis", "Emp. Adm. Part. - Crédito Imobiliário",
    "Emp. Adm. Part. - Factoring", "Emp. Adm. Part. - Bolsas de Valores/Mercadorias e Futuros",
}

# Emissores estrangeiros com BDR no lote padrão: raiz -> trecho do nome no cadastro de estrangeiras da CVM (ou None,
# quando o emissor não consta do cadastro de estrangeiras), atividade e se é financeiro. Conferido à mão contra o
# cadastro de 04/10/2026 (cad_cia_estrang) e contra o nome curto da COTAHIST.
ESTRANGEIROS = {
    "AGEN": ("AGRENCO", "agronegócio", False),
    "BPAT": ("PATAGONIA", "banco", True),
    "CZLT": ("COSAN LIMITED", "holding de energia e logística", False),
    "DAGB": ("DUFRY", "varejo em aeroportos", False),
    "GPIV": ("GP INVESTMENTS", "private equity (gestão de investimentos)", True),
    "LATM": ("LATAM", "transporte aéreo", False),
    "MILK": ("LAEP", "laticínios", False),
    "PREB": ("PACIFIC RUBIALES", "petróleo e gás", False),
    "TEFC": ("TELEFONICA", "telecomunicações", False),
    "TGLT": ("TGLT", "incorporação imobiliária", False),
    "WSON": ("WILSON SONS", "logística portuária", False),
}

# Revisão manual dos vínculos que nem o FCA nem o nome curto confirmam (preenchida após a primeira execução).
# ticker -> justificativa. Só entra aqui o que foi conferido contra o cadastro/FCA da companhia vinculada.
REVISAO_MANUAL: dict[str, str] = {}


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
    return {"arquivo": str(p.relative_to(ROOT)), "sha256": atual, "conferido_contra": origem if esperado else None}


def registro(pasta: Path) -> dict:
    itens = json.loads((pasta / "fontes.json").read_text(encoding="utf8"))
    return {Path(i["arquivo"]).name: i["sha256"] for i in itens if i.get("sha256")}


def normalizar(texto: str | None) -> str:
    s = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().upper()
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", s).split())


GENERICOS = {"SA", "S", "A", "CIA", "COMPANHIA", "DE", "DA", "DO", "DOS", "DAS", "E", "LTDA", "EM", "RECUPERACAO",
             "JUDICIAL", "EXTRAJUDICIAL", "ON", "PN", "NM", "N1", "N2", "MA", "ED", "EJ", "INT", "ATZ"}


def tokens(texto: str | None) -> list[str]:
    # junta letras soltas em sequência ("D H B" -> "DHB") antes de filtrar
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


def nome_confere(curto: str, nomes: list[str]) -> float:
    """Fração dos tokens do nome curto da COTAHIST achados (como prefixo ou trecho) em algum nome da companhia."""
    alvo = tokens(curto)
    if not alvo:
        return 0.0
    melhor = 0.0
    for nome in nomes:
        tk = tokens(nome)
        junto = "".join(tk)
        if not tk:
            continue
        ok = 0
        for t in alvo:
            if any(x.startswith(t) or (len(x) >= 3 and t.startswith(x)) for x in tk) or (len(t) >= 4 and t in junto):
                ok += 1
        melhor = max(melhor, ok / len(alvo))
    return melhor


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
            fontes["fca"].append(conferir(p, proprios.get(nome), "fontes.json desta pasta"))
        else:
            p = E12 / "fontes" / nome
            fontes["fca"].append(conferir(p, e12.get(nome), "E12_fictor_atom/fontes.json"))
        with zipfile.ZipFile(p) as z:
            v = pl.read_csv(io.BytesIO(z.read(f"fca_cia_aberta_valor_mobiliario_{ano}.csv")), separator=";",
                            encoding="latin1", infer_schema_length=0, quote_char=None)
            g = pl.read_csv(io.BytesIO(z.read(f"fca_cia_aberta_geral_{ano}.csv")), separator=";",
                            encoding="latin1", infer_schema_length=0, quote_char=None)
        if "Codigo_Negociacao" not in v.columns or "Codigo_CVM" not in g.columns:
            raise SystemExit(f"FCA {ano}: colunas esperadas ausentes")
        vm.append(v.select("CNPJ_Companhia", "ID_Documento", "Nome_Empresarial", "Valor_Mobiliario",
                           "Codigo_Negociacao").with_columns(pl.lit(ano).alias("ano_fca")))
        ger.append(g.select("CNPJ_Companhia", "ID_Documento", "Nome_Empresarial", "Nome_Empresarial_Anterior",
                            "Codigo_CVM", "Setor_Atividade", "Pais_Origem", "Pagina_Web")
                   .with_columns(pl.lit(ano).alias("ano_fca")))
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
    ab = ab.with_columns(pl.col("CD_CVM").str.zfill(6))
    es = es.with_columns(pl.col("CD_CVM").str.zfill(6))
    return ab, es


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
    # Papéis de ações (ISIN ACN/CDA/UNT) com o mesmo padrão de sufixo, negociados só fora do lote padrão,
    # ou com dígito na raiz (B3SA3): ficam fora dos 608 por definição.
    outros = (base.filter(pl.col("ticker").str.contains(r"^[A-Z0-9]{4}(3|4|5|6|7|8|11)$")
                          & pl.col("isin").str.slice(6, 3).is_in(["ACN", "CDA", "UNT"]))
              .group_by("ticker", "bdi_code")
              .agg(pl.col("date").min().alias("primeiro"), pl.col("date").max().alias("ultimo"),
                   pl.col("date").n_unique().alias("pregoes"), pl.col("short_name").unique().sort().str.join(" | "),
                   pl.col("isin").unique().sort().str.join(" | "))
              .collect())
    return lote, outros


