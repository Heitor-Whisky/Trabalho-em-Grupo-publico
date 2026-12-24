"""Lê dos pacotes do RAD as contas das versões substituídas, que os dados abertos da CVM não guardam.

Uso: python -I extrair_rad.py <pasta dos pacotes> <pasta do extrair_cvm.py> [<lista.csv com a coluna ID_DOC>]

Não importa o pacote marketdata, de propósito. Aceita o pacote inteiro do RAD (<número>.zip com o .itr ou .dfp dentro), o
arquivo interno solto e o pacote reduzido do projeto. O nome do arquivo é o número do documento, e só vale se companhia, data e versão de dentro dele
batem com o índice da CVM. Nada do pacote é executado, e XML com DOCTYPE é recusado.
Saída, na pasta do extrair_cvm.py: contas_rad.parquet e janelas_rad.parquet (como contas.parquet e janelas.parquet) e pacotes_rad.csv, com o sha256 do arquivo
lido, a situação e, quando a mesma versão está nos dados abertos, quantas contas foram comparadas e quantas diferem: é a prova do leitor.
"""
import csv
import hashlib
import io
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I não põe a pasta do script no caminho
from extrair_cvm import CONTAS  # noqa: E402

QUADROS = {"2": "BPA", "3": "BPP", "4": "DRE", "6": "DFC_MD", "7": "DFC_MI"}
SECOES = {"BalancoPatrimonialAtivo": "BPA", "BalancoPatrimonialPassivo": "BPP", "DemonstracaoResultado": "DRE", "DemonstracaoFluxoCaixa": "DFC_MD"}
ESCALA = {"1": 1.0, "2": 1e3, "3": 1e6}
LIMITE = 400 << 20  # bytes de um XML: acima disso não é demonstração
NOVO = re.compile(r"(ITR|DFP)\d{2}-\d{2}-\d{4}v(\d+)\.xml$", re.I)
PROIBIDOS = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]|&#(?:x0*(?:[0-8bBcCeEfF]|1[0-9a-fA-F])|0*(?:[0-8]|1[124-9]|2\d|3[01]));")


class Recusado(ValueError):
    pass


def xml(z, nome):
    if z.getinfo(nome).file_size > LIMITE:
        raise Recusado(f"{nome} grande demais")
    dados = z.read(nome)
    if b"<!DOCTYPE" in dados[:2000] or b"<!ENTITY" in dados:
        raise Recusado(f"{nome} com DOCTYPE")
    return ElementTree.fromstring(PROIBIDOS.sub(b"", dados))


def texto(no, caminho):
    return (no.findtext(caminho) or "").strip()


def dia(t):
    """'2012-03-31T00:00:00' ou '31/03/2012'."""
    t = t.strip()
    return f"{t[6:10]}-{t[3:5]}-{t[:2]}" if t[2:3] == "/" else t[:10]


def ano_antes(d):
    fim = pd.Timestamp(d) - pd.DateOffset(years=1)
    return str(fim.date())


def leiaute_antigo(z):
    documento = xml(z, "Documento.xml")
    formulario = next(n for n in z.namelist() if n.startswith("FormularioDemonstracaoFinanceira"))
    escala = ESCALA[texto(xml(z, formulario), "Documento/CodigoEscalaMoeda") or texto(documento, "CodigoEscalaMoeda")]
    identidade = (texto(documento, "CompanhiaAberta/CodigoCvm"), dia(texto(documento, "DataReferenciaDocumento")), int(texto(documento, "NumeroVersaoDocumento")))
    periodos = {texto(p, "NumeroIdentificacaoPeriodo"): (dia(texto(p, "DataInicioPeriodo")), dia(texto(p, "DataFimPeriodo"))) for p in xml(z, "PeriodoDemonstracaoFinanceira.xml")}
    linhas = []
    for item in xml(z, "InfoFinaDFin.xml"):
        plano = item.find("PlanoConta")
        quadro = QUADROS.get(texto(plano, "VersaoPlanoConta/CodigoTipoDemonstracaoFinanceira"))
        escopo = {"1": "ind", "2": "con"}.get(texto(plano, "VersaoPlanoConta/CodigoTipoInformacaoFinanceira"))
        if quadro and escopo:
            for k, (inicio, fim) in periodos.items():
                if valor := texto(item, f"ValorConta{k}"):
                    linhas.append((quadro, escopo, texto(plano, "NumeroConta"), texto(item, "DescricaoConta1"), k, inicio, fim, float(valor) * escala))
    return identidade, linhas


def leiaute_novo(z, nome):
    raiz = xml(z, nome)
    cabeca = raiz.find("DadosDFP") if raiz.find("DadosDFP") is not None else raiz.find("DadosITR")
    escala, d = ESCALA[texto(cabeca, "EscalaMoeda")], {x.tag: dia(x.text) for x in cabeca if x.tag.startswith("Dt") and x.text and x.text.strip()}
    if "DtFimUltimoExercicioSocial" in d:
        ref = d["DtFimUltimoExercicioSocial"]
        fluxo = {"UltimoExercicio": (d["DtInicioUltimoExercicioSocial"], ref)}
        if "DtFimPenultimoExercicioSocial" in d:
            fluxo["PenultimoExercicio"] = (d["DtInicioPenultimoExercicioSocial"], d["DtFimPenultimoExercicioSocial"])
        saldo = {k: ("", fim) for k, (_, fim) in fluxo.items()}
    else:
        t0, ref, a0 = d["DtInicioTrimestreAtual"], d["DtFimTrimestreAtual"], d["DtInicioExercicioSocialCurso"]
        antes = {x: ano_antes(x) for x in (t0, ref, a0)}
        fluxo = {"TrimestreAtual": (t0, ref), "AcumuladoExercicioAtual": (a0, ref), "AcumuladoAtualExercicio": (a0, ref), "TrimestreAnterior": (antes[t0], antes[ref]),
                 "AcumuladoExercicioAnterior": (antes[a0], antes[ref])}
        saldo = {"TrimestreAtual": ("", ref), "ExercicioAnterior": ("", d.get("DtFimExercicioSocialAnterior", ""))}
    linhas = []
    for marca, escopo in (("DfIndividuais", "ind"), ("DfConsolidadas", "con")):
        for secao in cabeca.find(f"Formulario/{marca}") if cabeca.find(f"Formulario/{marca}") is not None else ():
            quadro = SECOES.get(secao.tag)
            colunas = saldo if quadro in ("BPA", "BPP") else fluxo
            for conta in secao.findall("Conta") if quadro else ():
                for coluna, (inicio, fim) in colunas.items():
                    if fim and (valor := texto(conta, coluna)):
                        linhas.append((quadro, escopo, texto(conta, "CodigoConta"), texto(conta, "DescricaoConta"), coluna, inicio, fim, float(valor.replace(".", "").replace(",", ".")) * escala))
    companhia = re.match(r"\d+", Path(nome).name)
    return (companhia.group().zfill(6) if companhia else "", ref, int(NOVO.search(nome).group(2))), linhas


def abre(caminho):
    """(sha256 do arquivo lido, identidade, linhas). O sha256 é o do arquivo da companhia: o RAD monta o zip de fora na hora, e ele muda a cada pedido."""
    dados = Path(caminho).read_bytes()
    z = zipfile.ZipFile(io.BytesIO(dados))
    dentro = [n for n in z.namelist() if n.lower().endswith((".itr", ".dfp"))]
    if len(dentro) == 1:
        dados = z.read(dentro[0])
        z = zipfile.ZipFile(io.BytesIO(dados))
    novo = [n for n in z.namelist() if NOVO.search(n)]
    if len(novo) == 1:
        if len(dentro) != 1:
            dados = z.read(novo[0])
        lido = leiaute_novo(z, novo[0])
    elif "InfoFinaDFin.xml" in z.namelist():
        lido = leiaute_antigo(z)
    else:
        raise Recusado("sem as demonstrações estruturadas")
    return hashlib.sha256(dados).hexdigest(), *lido


def janelas_do_pacote(linhas, ref):
    """Só as contas da auditoria, no período do documento e no comparativo. A coluna toda zerada num quadro é período que o quadro não usa."""
    t = pd.DataFrame(linhas, columns=["quadro", "escopo", "CD_CONTA", "DS_CONTA", "coluna", "inicio", "fim", "valor"])
    t = t[t.groupby(["quadro", "escopo", "coluna"])["valor"].transform(lambda v: v.ne(0).any())]
    antes = t["fim"].where(t["fim"] < ref).groupby([t["quadro"], t["escopo"]]).transform("max")
    t = t[(t["fim"] == ref) | ((t["fim"] == antes) & (t["fim"] >= str((pd.Timestamp(ref) - pd.Timedelta(days=400)).date())))]
    t = t[[c in CONTAS.get(q, ()) for q, c in zip(t["quadro"], t["CD_CONTA"])]]
    t = t.assign(ordem=t["fim"].eq(ref).map({True: "ÚLT", False: "PEN"}), quadro=t["quadro"].str[:3], inicio=t["inicio"].where(~t["quadro"].isin(["BPA", "BPP"]) & t["inicio"].ne(""), None))
    return t.drop(columns="coluna").drop_duplicates(["quadro", "escopo", "CD_CONTA", "inicio", "fim", "valor"])


def principal(pasta, cvm, lista=None):
    cvm = Path(cvm)
    indice = pd.read_parquet(cvm / "documentos.parquet").drop_duplicates("ID_DOC").set_index("ID_DOC")
    abertos = pd.read_parquet(cvm / "contas.parquet")
    abertos = abertos[(abertos["DT_FIM_EXERC"] == abertos["DT_REFER"]) & (abertos["quadro"] != "DMPL")]
    pedidos = set(pd.read_csv(lista, dtype=str)["ID_DOC"]) if lista else None
    partes, recibo = [], []
    for caminho in sorted(p for p in Path(pasta).iterdir() if p.suffix.lower() in (".zip", ".itr", ".dfp") and p.stem.isdigit() and not p.is_symlink()):
        if pedidos is not None and caminho.stem not in pedidos:
            continue
        linha = {"ID_DOC": caminho.stem, "documento": "", "sha256": "", "situacao": "lido", "comparadas": 0, "diferentes": 0}
        recibo.append(linha)
        if caminho.stem not in indice.index:
            linha["situacao"] = "número fora do índice da CVM"
            continue
        d = indice.loc[caminho.stem]
        linha["documento"] = f"{d['company_id']}|{d['tipo']}|{d['DT_REFER']}|{d['VERSAO']}|{caminho.stem}"
        try:
            linha["sha256"], identidade, linhas = abre(caminho)
            if identidade != (d["company_id"][-6:], d["DT_REFER"], int(d["VERSAO"])):
                raise Recusado(f"o pacote é de outro documento: {identidade}")
            t = janelas_do_pacote(linhas, d["DT_REFER"])
        except (Recusado, KeyError, ValueError, StopIteration, AttributeError, zipfile.BadZipFile, ElementTree.ParseError) as erro:
            linha["situacao"] = f"não lido: {type(erro).__name__} {erro}"[:200]
            continue
        t = t.assign(CD_CVM=d["CD_CVM"], company_id=d["company_id"], tipo=d["tipo"], DT_REFER=d["DT_REFER"], VERSAO=int(d["VERSAO"]))
        partes.append(t)
        mesmos = abertos[(abertos["company_id"] == d["company_id"]) & (abertos["tipo"] == d["tipo"]) & (abertos["DT_REFER"] == d["DT_REFER"]) & (abertos["VERSAO"] == d["VERSAO"])]
        if len(mesmos):
            chave = ["escopo", "quadro", "CD_CONTA", "inicio"]
            j = mesmos.assign(inicio=mesmos["inicio"].fillna(""))[[*chave, "valor"]].merge(t[t["ordem"] == "ÚLT"].assign(inicio=lambda x: x["inicio"].fillna(""))[[*chave, "valor"]], on=chave, how="left", suffixes=("", "_rad"))
            # conta que o pacote não traz só conta como diferença se os dados abertos têm número nela
            linha["comparadas"], linha["diferentes"] = len(j), int(((j["valor"] - j["valor_rad"].fillna(0.0)).abs() > 1).sum())
    with open(cvm / "pacotes_rad.csv", "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, ["ID_DOC", "documento", "sha256", "situacao", "comparadas", "diferentes"])
        w.writeheader()
        w.writerows(recibo)
    if partes:
        t = pd.concat(partes, ignore_index=True)
        t[["company_id", "tipo", "DT_REFER", "VERSAO", "escopo", "quadro", "CD_CONTA", "ordem", "inicio", "fim", "valor"]].to_parquet(cvm / "janelas_rad.parquet")
        t[t["ordem"] == "ÚLT"].rename(columns={"fim": "DT_FIM_EXERC"})[["CD_CVM", "DT_REFER", "VERSAO", "tipo", "escopo", "quadro", "CD_CONTA", "DS_CONTA", "inicio", "DT_FIM_EXERC", "valor", "company_id"]].to_parquet(cvm / "contas_rad.parquet")
    lidos = [x for x in recibo if x["situacao"] == "lido"]
    print(len(recibo), "pacotes,", len(lidos), "lidos; contas comparadas com os dados abertos:", sum(x["comparadas"] for x in lidos), "diferentes:", sum(x["diferentes"] for x in lidos))
    return int(len(lidos) < len(recibo) or any(x["diferentes"] for x in lidos))


if __name__ == "__main__":
    raise SystemExit(principal(*sys.argv[1:4]))
