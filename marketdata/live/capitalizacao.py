"""A capitalização única no pacote: as partes A, B e C, as travas e o log da marca, com as regras num arquivo (pendência 0o, etapas 1 a 3).

    python -m marketdata atualizar capitalizacao <rotulo> --base-capitalizacao <parquet> --regras versionado/live/capitalizacao \
        --esperado versionado/live/capitalizacao/esperado/<safra>.json --saida <pasta>

O módulo reproduz versionado/research/ff3_capitalizacao_unica_20261203/corrigir.py (que fica intocado, como registro histórico) e o log da marca na
regra b de versionado/audits/base_capunica_20261204/comum.py (mark_log). Nenhuma regra muda aqui: as constantes que valiam no script estão em
versionado/live/capitalizacao/regras.json (iguais para todas as companhias), os casos conferidos um a um em conferidos.json (cada um com documento e
motivo) e as contagens esperadas em esperado/<safra>.json. Contagem diferente da esperada para a execução, como o EXPECTED do script.

O mecanismo, em português simples (detalhe em versionado/audits/capitalizacao_unica_20261203/LEIA_ME.md): o valor de mercado é a soma, classe por classe,
de ações vezes preço no fim do mês. A formação lê só a linha mensal, e dela só me_documental, por isso só me_documental muda.
- A: erros provados (veredito erro_provado de revisao_36.csv, com documento, sha256 e motivo): me_documental passa do valor antes ao depois.
- B: linhas mensais sem valor nos meses de ESCOPO_B ganham o valor pelo quadro de capital do FRE entregue até a data a, com o filtro de aumento,
  os eventos da B3 e o preço próprio de cada classe; o que não passa fica NA com causa.
- C: valor de mercado mais de LIMITE_C vezes o capital social e o patrimônio líquido é preço em escala errada: fica NA, salvo fator provado.
A trava de cobertura (cobertura) para quando o mês não tem linha mensal nenhuma: a formação junta a capitalização à esquerda, e um mês ausente daria
valor de mercado vazio a todas as companhias sem erro.

O mês novo (etapa 4, decisões D1, D2, D3 e D5 do pesquisador em 07/12/2026), com --anterior (a tabela vigente):

    python -m marketdata atualizar capitalizacao <rotulo> --base-capitalizacao <linha-base nova do FF3> --anterior <tabela vigente> \
        --regras versionado/live/capitalizacao --saida <pasta> --mes-cobertura <AAAA-MM> [--ultimo-mes-congelado AAAA-MM]

- emendar (D1): os meses até o último mês completo ficam congelados, iguais à tabela vigente; só entram as linhas posteriores da linha-base nova; as
  diferenças da linha-base nova nos meses congelados vão para diferencas_passado.csv, sem aplicar.
- mês completo (D2): a data do preço d é o último pregão da B3 no mês. 2026-10 (d = 01/10/2026) não é completo e é substituído pela linha nova.
- correções de estrutura (D3, estruturais.json): valem nos meses novos enquanto o documento lido na linha mostra a mesma estrutura; se contradiz, a
  execução para e o caso vai à curadoria. As pendentes ficam NA com causa.
- erro provado (D5, erro_provado.csv): o registro único das correções com documento, copiado das camadas já aplicadas, mais as revisões novas
  com documento, cada uma com sua camada; vale no mês do registro. Linha de mês posterior ao último mês da linha-base nova ainda não se aplica
  (o manifest a lista em erro_provado_ainda_nao_aplicavel); linha de mês dentro da base sem a companhia e o mês na base para.
  O detector (apontar) só aponta casos, nunca muda valor.

As fontes de C para meses novos (etapa 5, decisões D7 e D8):

    python -m marketdata atualizar fre-capital <rotulo> --saida <pasta nova, fora do projeto>     (baixar_fre: o FRE de 2010 ao ano corrente)
    python -m marketdata atualizar capitalizacao ... --anterior <tabela vigente> --fre-capital <pasta> --patrimonio <release>

- capital_conhecido: o capital social do último FRE entregue até a (porta de medir_limite.py.txt); patrimonio_conhecido: o equity_total do release
  com data de conhecimento até a, pela camada de leitura. LIMITE_C nas duas razões; sem capital, sem PL ou com PL não positivo, fora do alcance.
- só as linhas novas (depois do mês congelado) usam essas fontes; os meses até 2026-09 ficam com o teste já feito (FREs até 2020, D8); o 2026-10
  da vigente, incompleto, é substituído pela linha nova (D2) e passa por C com as fontes novas.

A base inteira (decisão do pesquisador de 07/12/2026, refazer a base sem congelar nada; pendência 0o, etapa 7):

    python -m marketdata atualizar capitalizacao <rotulo> --base-inteira --base-capitalizacao <linha-base nova do FF3> --regras versionado/live/capitalizacao \
        --saida <pasta> --mes-cobertura <AAAA-MM> (--fre-capital <pasta> --patrimonio <release> | --sem-teste-c) \
        (--cotahist <parquet> [<parquet> ...] | --sem-liquidez-classe) [--comparar <tabela vigente>]

- o erro provado, a estrutura (desde a entrega do documento que a prova), a liquidez da classe (liquidez_classe.json, com as cotações diárias da
  B3 de --cotahist; marketdata/live/liquidez_classe.py), B (ESCOPO_B) e C (fontes do mês novo) em todos os meses, nessa ordem; ver a seção
  "base inteira" abaixo.
"""
import calendar
import csv
import hashlib
import io
import json
import math
import re
import shutil
import warnings
import zipfile
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.utils.code_identity import code_identity
from marketdata.utils.files import compute_file_sha256
from marketdata.utils.insumos import insumo
from marketdata.utils.paths import localizar

# os insumos de 03/12/2026 (corrigir.py), relativos à raiz do projeto: o padrão dos argumentos do subcomando
INSUMOS_PADRAO = insumo("capitalizacao")
FRE_LIDO, FRE_DOCUMENTOS = "fre_capital_lido.csv", "fre_capital_documentos.csv"
EVENTOS_ARQUIVO, EMISSORES_ARQUIVO = "eventos_acoes.parquet", "emissores.parquet"
SAIDA_TABELA = "capitalizacao_documental_contemporanea.parquet"
SAIDA_CORRECOES = "correcoes_capitalizacao_unica.csv"
SAIDA_LOG = "log_marca.csv"

REGRAS_CHAVES = {"id", "data", "decisao", "ESCOPO_B", "TIPOS_B", "K_AUMENTO", "AUMENTO_OUTRA_POSICAO", "TESOURARIA", "EVENTOS", "JANELA_EX_DIAS", "TOL_PROVA",
                 "FATOR_SALTO", "FATOR_SALTO_nota", "LIMITE_C", "LIMITE_BUSCA_C", "REGRA_MARCA", "TOLERANCIA_MARCA", "EMENDA", "MES_COMPLETO",
                 "DETECTOR_RAZAO_SERIE", "DETECTOR_RAZAO_SERIE_nota"}
REGRAS_OBRIGATORIAS = REGRAS_CHAVES - {"FATOR_SALTO_nota", "DETECTOR_RAZAO_SERIE_nota"}
COMPANHIA = re.compile(r"BR_CVM_|company_id|(?<![\d-])\d{6}(?![\d-])")  # o identificador ou o código CVM de seis dígitos
COMPANHIA_TEXTO = re.compile(r"BR_CVM_|company_id")
ESPERADO_CONTAGENS = ("A", "B", "C", "causas_B", "eventos_B", "teste_C")

# formato dos dados, não regra
CLASSES_FRE = {"1": "PNA", "2": "PNB", "3": "PNC", "4": "PND"}  # CodigoClasseAprf do FRE; outro código não tem coluna de preço
ISIN_CLASSE = {"ACNOR": "ON", "ACNPR": "PN", "ACNPA": "PNA", "ACNPB": "PNB", "ACNPC": "PNC", "ACNPD": "PND"}
PARTES = ("A", "B", "C")
RECORD = ["me_documental_antes_unica", "correcao_unica", "fre_doc_unica", "fre_versao_unica", "fre_entrega_unica", "fre_sha256_unica",
          "fre_aprovacao_unica", "fre_tipo_unica", "fre_quantidades_unica", "fre_eventos_unica", "tesouraria_unica", "razao_capital_unica",
          "razao_pl_unica"]
EXTRA = RECORD[2:]
EXTRA_SCHEMA = {"fre_doc_unica": pl.String, "fre_versao_unica": pl.Int64, "fre_entrega_unica": pl.Date, "fre_sha256_unica": pl.String,
                "fre_aprovacao_unica": pl.Date, "fre_tipo_unica": pl.String, "fre_quantidades_unica": pl.String, "fre_eventos_unica": pl.String,
                "tesouraria_unica": pl.String, "razao_capital_unica": pl.Float64, "razao_pl_unica": pl.Float64}
FIX_SCHEMA = {"company_id": pl.String, "ano_mes": pl.String, "finalidade": pl.String, "@antes": pl.Float64, "@depois": pl.Float64,
              "@correcao": pl.String, **{"@" + k: v for k, v in EXTRA_SCHEMA.items()}}
TOL = 1e-6
KEY = ["company_id", "ano_mes", "finalidade"]


# --- identidade dos dados de um parquet --------------------------------------------------------------------------------------------------------------

CREATED_BY_NORMALIZADO = b"normalizado"


def _varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b, n = n & 0x7F, n >> 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def sha256_parquet_dados(caminho) -> str:
    """O sha256 do parquet com o campo created_by do rodapé trocado por um texto fixo. Esse campo traz a versão e o build da biblioteca que gravou
    ("Polars (python) version 2.1.0 (build ...)"), e o mesmo polars 2.1.0 grava build <unknown> no PC e o hash do build no contêiner: os bytes de
    dados e o resto do rodapé são os mesmos. Este sha256 identifica os dados sem depender do build; o sha256 do arquivo continua no manifest.
    Para se o created_by não aparece uma vez só no rodapé (aí não há como normalizar sem ler o thrift inteiro)."""
    import hashlib
    import struct

    import pyarrow.parquet as pq

    b = Path(caminho).read_bytes()
    if b[:4] != b"PAR1" or b[-4:] != b"PAR1":
        raise SystemExit(f"{caminho}: não é parquet")
    n = struct.unpack("<I", b[-8:-4])[0]
    corpo, rodape = b[:-8 - n], b[-8 - n:-8]
    cb = (pq.read_metadata(caminho).created_by or "").encode("utf8")
    alvo = _varint(len(cb)) + cb
    if not cb or rodape.count(alvo) != 1:
        raise SystemExit(f"{caminho}: created_by {cb!r} não aparece uma vez só no rodapé")
    rodape = rodape.replace(alvo, _varint(len(CREATED_BY_NORMALIZADO)) + CREATED_BY_NORMALIZADO)
    return hashlib.sha256(corpo + rodape + struct.pack("<I", len(rodape)) + b"PAR1").hexdigest()


def _sha256_dados_insumo(caminho) -> dict:
    """O sha256 dos dados de um insumo parquet, para o manifest. É informativo (o sha256 do arquivo é a identidade do insumo): um parquet válido que
    não se normaliza (gravado por outra ferramenta, ou com o created_by repetido no rodapé) fica com null e a causa, sem parar a execução. A tabela de
    saída continua parando (sha256_parquet_dados)."""
    try:
        return {"sha256_dados": sha256_parquet_dados(caminho)}
    except SystemExit as e:
        return {"sha256_dados": None, "sha256_dados_causa": str(e)}


# --- regras ----------------------------------------------------------------------------------------------------------------------------------------

def _textos(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield str(k)
            yield from _textos(v)
    elif isinstance(value, list):
        for v in value:
            yield from _textos(v)
    elif isinstance(value, str):
        yield value


def validar_regras(regras: dict) -> dict:
    """regras.json: só as chaves conhecidas, todas presentes, e nenhuma companhia citada (caso por companhia vai em conferidos.json)."""
    faltam, sobram = REGRAS_OBRIGATORIAS - set(regras), set(regras) - REGRAS_CHAVES
    if faltam or sobram:
        raise SystemExit(f"regras.json: faltam {sorted(faltam)}, sobram {sorted(sobram)}")
    livres = ("decisao", "FATOR_SALTO_nota", "DETECTOR_RAZAO_SERIE_nota")  # texto livre: só o identificador da companhia conta (um número de seis dígitos pode ser outra coisa)
    citam = [t for k, v in regras.items() for t in _textos({k: v}) if (COMPANHIA if k not in livres else COMPANHIA_TEXTO).search(t)]
    if citam:
        raise SystemExit(f"regras.json cita companhia ({citam}): caso por companhia vai em conferidos.json, com documento e motivo")
    if regras["TESOURARIA"] not in ("T1", "T2") or regras["REGRA_MARCA"] != "b":
        raise SystemExit("regras.json: TESOURARIA tem de ser T1 ou T2, e REGRA_MARCA, b (a única implementada)")
    if any(t not in ("emitido", "integralizado", "subscrito") for t in regras["TIPOS_B"]):
        raise SystemExit("regras.json: TIPOS_B só aceita emitido, integralizado e subscrito (autorizado nunca)")
    return regras


def validar_conferidos(conferidos: dict) -> dict:
    """conferidos.json: salto_conferido e fator_provado, listas de {company_id, ano_mes, documentos, motivo}; documento e motivo obrigatórios.
    tesouraria_conferida (opcional): {company_id, documento, motivo}, o documento cuja tesouraria o controle da escala aponta e que foi lido e está
    certo (a tesouraria é mesmo essa)."""
    if (set(conferidos) - {"id", "data", "nota", "salto_conferido", "fator_provado", TESOURARIA_CONFERIDA}
            or not {"salto_conferido", "fator_provado"} <= set(conferidos)):
        raise SystemExit(f"conferidos.json: as listas são salto_conferido, fator_provado e {TESOURARIA_CONFERIDA} (opcional)")
    vistos = set()
    for e in conferidos.get(TESOURARIA_CONFERIDA, []):
        if not e.get("company_id") or not str(e.get("documento") or "").strip() or not str(e.get("motivo") or "").strip():
            raise SystemExit(f"conferidos.json, {TESOURARIA_CONFERIDA}: {e.get('company_id')} {e.get('documento')} sem documento ou motivo")
        k = (e["company_id"], str(e["documento"]))
        if k in vistos:
            raise SystemExit(f"conferidos.json, {TESOURARIA_CONFERIDA}: {k} repetido")
        vistos.add(k)
    for lista in ("salto_conferido", "fator_provado"):
        vistos = set()
        for e in conferidos[lista]:
            docs = e.get("documentos") or []
            if not e.get("company_id") or not e.get("ano_mes") or not docs or not all((d or {}).get("doc") for d in docs) or not str(e.get("motivo") or "").strip():
                raise SystemExit(f"conferidos.json, {lista}: {e.get('company_id')} {e.get('ano_mes')} sem documento ou motivo")
            k = (e["company_id"], e["ano_mes"])
            if k in vistos:
                raise SystemExit(f"conferidos.json, {lista}: {k} repetido")
            vistos.add(k)
    return conferidos


def ler_regras(pasta) -> tuple[dict, dict]:
    """(regras, conferidos) da pasta de regras, validados. Leitor próprio: o formato não é o de marketdata/live/rules.py."""
    pasta = Path(pasta)
    regras = validar_regras(json.loads((pasta / "regras.json").read_text("utf8")))
    conferidos = validar_conferidos(json.loads((pasta / "conferidos.json").read_text("utf8")))
    return regras, conferidos


def _chaves(conferidos: dict, lista: str) -> dict:
    return {(e["company_id"], e["ano_mes"]): e["motivo"] for e in conferidos[lista]}


# --- parte A -------------------------------------------------------------------------------------------------------------------------------------

def parte_a(tabela: pl.DataFrame, revisao: pl.DataFrame) -> pl.DataFrame:
    """Os vereditos erro_provado da revisão (lida como texto), sem limite de período: cada um com documento, sha256 e motivo, senão para."""
    r = revisao.filter(pl.col("veredito") == "erro_provado")
    for x in r.iter_rows(named=True):
        if not (x["documentos"] or "").strip() or not (x["sha256"] or "").strip() or not (x["motivo"] or "").strip():
            raise SystemExit(f"{x['company_id']} {x['formacao']}: erro provado sem documento, sha256 ou motivo")
    return r.select("company_id", pl.col("formacao").str.slice(0, 7).alias("ano_mes"), pl.lit("mensal").alias("finalidade"),
                    pl.col("valor_de_mercado_antes").cast(pl.Float64).alias("@antes"), pl.col("valor_de_mercado_depois").cast(pl.Float64).alias("@depois"),
                    pl.lit("A:erro_provado").alias("@correcao"))


# --- parte B -------------------------------------------------------------------------------------------------------------------------------------

def unir(conjuntos: list, nome: str) -> pl.DataFrame:
    """União dos conjuntos lidos de FRE (lidos como texto), na ordem dada. Um documento em dois só é aceito com conteúdo idêntico (e entra uma vez);
    com conteúdo diferente, para."""
    out = conjuntos[0]
    for b in conjuntos[1:]:
        if out.columns != b.columns:
            raise SystemExit(f"{nome}: colunas diferentes entre os conjuntos de FRE")
        for d in sorted(set(out["doc"]) & set(b["doc"])):
            x, y = (f.filter(pl.col("doc") == d).sort(out.columns) for f in (out, b))
            if not x.equals(y):
                raise SystemExit(f"{nome}: documento {d} com conteúdo diferente em dois conjuntos")
        out = pl.concat([out, b.filter(~pl.col("doc").is_in(out["doc"].implode()))])
    return out


def posicoes_fre(fre: pl.DataFrame) -> dict:
    """{company_id: [posição]} do quadro de capital lido (união de fre_capital_lido.csv), com a divisão das PN por classe em cl."""
    f = fre.with_columns(pl.col("entrega", "aprovacao").str.to_date("%Y-%m-%d"), pl.col("versao").cast(pl.Int64),
                         pl.col("on", "pn", "total", "valor_capital").cast(pl.Float64), pl.col("classes").fill_null(""))
    if f.filter((pl.col("total") - pl.col("on") - pl.col("pn")).abs() > 0.5).height:
        raise SystemExit("FRE com total diferente de ON + PN")
    pos = {}
    for p in f.iter_rows(named=True):
        cl = {}
        for x in filter(None, p["classes"].split(";")):
            k, q = x.split(":")
            cl[k] = cl.get(k, 0.0) + float(q)
        if cl and abs(sum(cl.values()) - p["pn"]) > 0.5:
            raise SystemExit(f"FRE {p['doc']}: divisão por classe não soma a PN")
        pos.setdefault(p["company_id"], []).append(p | {"cl": cl})
    return pos


def capital_conhecido_posicoes(ps: list, a) -> Optional[float]:
    """Capital social em reais conhecido até a, nas posições lidas dos pacotes do FRE (parte B), como medir_limite.py: por documento, a aprovação mais recente (empate, o maior valor), autorizado
    fora, aprovação até a entrega; vale o último documento entregue até a."""
    by_doc = {}
    for p in ps:
        if p["entrega"] <= a and p["tipo"] != "autorizado" and (p["valor_capital"] or 0) > 0 and p["aprovacao"] <= p["entrega"]:
            k = (p["entrega"], p["doc"])
            if k not in by_doc or (p["aprovacao"], p["valor_capital"]) > (by_doc[k]["aprovacao"], by_doc[k]["valor_capital"]):
                by_doc[k] = p
    return by_doc[max(by_doc)]["valor_capital"] if by_doc else None


def eventos_b3(eventos: pl.DataFrame, emissores: pl.DataFrame, regras: dict) -> dict:
    """{company_id: [evento]} dos eventos da B3 de EVENTOS, com a razão, a aprovação, o último dia com e a classe do ISIN."""
    ev = eventos.filter(pl.col("label").is_in(regras["EVENTOS"])).join(emissores.select("code", "company_id").unique(), on="code")
    num = pl.col("factor").str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)
    ev = ev.with_columns(pl.when(pl.col("label") == "GRUPAMENTO").then(num).otherwise(1 + num / 100).alias("razao"),
                         pl.col("approvedOn").str.to_date("%d/%m/%Y", strict=False).alias("aprov_ev"),
                         pl.col("lastDatePrior").str.to_date("%d/%m/%Y", strict=False).alias("ultimo_com"),
                         pl.col("isinCode").str.slice(6, 5).replace_strict(ISIN_CLASSE, default=None).alias("classe"))
    out = {}
    ev = ev.unique(["company_id", "label", "razao", "aprov_ev", "ultimo_com", "classe"]).sort(
        "company_id", "ultimo_com", "aprov_ev", "label", "classe", "razao", nulls_last=True)
    for e in ev.iter_rows(named=True):
        out.setdefault(e["company_id"], []).append(e)
    return out


def escolher(ps: list, a, regras: dict):
    """Posição do FRE para a data a (regra da parte B). Devolve (posição ou None, causa ou None)."""
    tipos, k_aumento = regras["TIPOS_B"], regras["K_AUMENTO"]
    known = [p for p in ps if p["entrega"] <= a and p["tipo"] in tipos and p["total"] > 0 and p["aprovacao"] <= p["entrega"]]
    if not known:
        return None, "sem_quantidade"
    m = max(p["aprovacao"] for p in known)

    def so_aumento(p):
        return p["valor_capital"] is not None and any(
            q["aprovacao"] <= p["aprovacao"] and q["valor_capital"] is not None and p["total"] < k_aumento * q["total"]
            and p["valor_capital"] < k_aumento * q["valor_capital"] for q in known)
    ok = sorted((p for p in known if p["aprovacao"] == m), key=lambda p: (tipos.index(p["tipo"]), -p["entrega"].toordinal(), -int(p["doc"])))
    if regras["AUMENTO_OUTRA_POSICAO"]:
        ok = [p for p in ok if not so_aumento(p)]
    if not ok or so_aumento(ok[0]):
        return None, "posicao_so_aumento"
    top = ok[0]
    same = {(p["on"], p["pn"], tuple(sorted(p["cl"].items()))) for p in ok if p["doc"] == top["doc"] and p["tipo"] == top["tipo"]}
    return (top, "posicao_ambigua") if len(same) > 1 else (top, None)


def _qtd_classe(p, classe):
    if classe in (None, "ON", "PN"):
        return {"ON": p["on"], "PN": p["pn"], None: p["total"]}[classe]
    return sum(v for k, v in p["cl"].items() if CLASSES_FRE.get(k) == classe)


def eventos_da_linha(evs: list, pos: dict, ps: list, d, a, regras: dict):
    """Eventos da B3 entre a aprovação da posição e d. Devolve (fatores por classe, descrição, causa). Prova da janela ambígua: outro FRE
    entregue até a e antes da data ex cuja quantidade da classe, vezes a razão do evento, dá a da posição (o FRE escolhido já traz o evento)."""
    fat, desc = {}, []
    for e in evs:
        if e["aprov_ev"] is not None and e["aprov_ev"] > a:
            continue
        ex_known = e["ultimo_com"] is not None
        if ex_known and not (pos["aprovacao"] <= e["ultimo_com"] < d):
            continue
        if not ex_known and not (e["aprov_ev"] is not None and pos["aprovacao"] <= e["aprov_ev"] <= d):
            continue
        tag = f"{e['label']} {e['razao']:g} {e['classe']} aprov {e['aprov_ev']} ultimo_com {e['ultimo_com']}"
        E = pos["entrega"]
        if ex_known and e["aprov_ev"] is not None and e["ultimo_com"] >= E and e["aprov_ev"] > E and e["classe"] is not None:
            fat[e["classe"]] = fat.get(e["classe"], 1.0) * e["razao"]
            desc.append("aplicado " + tag)
            continue
        if ex_known and e["ultimo_com"] < E - timedelta(days=regras["JANELA_EX_DIAS"]):
            desc.append("ja_no_fre " + tag)
            continue
        alvo = _qtd_classe(pos, e["classe"])
        prova = [p for p in ps if ex_known and p["doc"] != pos["doc"] and p["entrega"] <= min(a, e["ultimo_com"]) and p["tipo"] in regras["TIPOS_B"]
                 and alvo > 0 and abs(_qtd_classe(p, e["classe"]) * e["razao"] / alvo - 1) < regras["TOL_PROVA"]]
        if prova:
            desc.append(f"provado_no_fre {tag} (FRE {prova[0]['doc']} de {prova[0]['entrega']} antes da data ex)")
            continue
        return None, "sem_prova " + tag, "evento_sem_prova"
    return fat, "; ".join(desc) or None, None


def mes_anterior(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:7]) - 1
    return f"{y - (m == 0):04d}-{m or 12:02d}"


def salto_de_preco(prices: dict, evs: list, cid: str, p: dict, ym: str, classes, fator: float):
    """Trava de continuidade: maior salto de preço entre dois meses seguidos, de cada classe usada, do mês anterior à entrega do FRE até ym, sem
    evento da B3 (qualquer um de EVENTOS, aplicado ou não) com data ex entre os dois fins de mês. Devolve (fator, descrição) ou None."""
    months, m = [], ym
    while m >= mes_anterior(p["entrega"].strftime("%Y-%m")):
        months.append(m)
        m = mes_anterior(m)
    worst = None
    for k in classes:
        ser = [(m, prices[(cid, m)][1].get(k)) for m in reversed(months) if (cid, m) in prices]
        ser = [(m, prices[(cid, m)][0], v) for m, v in ser if v is not None and v > 0]
        for (m0, d0, v0), (m1, d1, v1) in zip(ser, ser[1:]):
            f = max(v1 / v0, v0 / v1)
            if f > fator and not any(e["ultimo_com"] is not None and d0 <= e["ultimo_com"] < d1 for e in evs):
                if worst is None or f > worst[0]:
                    worst = (f, f"{k} de {v0:g} ({m0}) a {v1:g} ({m1})")
    return worst


def parte_b(tabela: pl.DataFrame, posicoes: dict, documentos_fre: pl.DataFrame, eventos: dict, regras: dict, conferidos: dict,
            todos_os_saltos: bool = True):
    """O recuo com os FREs sobre a tabela depois de A. Devolve (fix_b, contagens): as decisões e as contagens por causa e por evento.

    posicoes: posicoes_fre da união de fre_capital_lido.csv; documentos_fre: a união de fre_capital_documentos.csv (texto); eventos: eventos_b3.
    todos_os_saltos: na reprodução, todo salto conferido tem de aparecer (a tabela é a de 03/12); na base inteira, a linha-base nova pode já ter
    o valor de uma linha conferida, e o salto conferido que não aparece só é listado (salto_conferido_sem_salto nas contagens)."""
    salto_conferido = _chaves(conferidos, "salto_conferido")
    docs = documentos_fre.with_columns(pl.col("entrega").str.to_date("%Y-%m-%d"))
    first_doc = dict(docs.group_by("company_id").agg(pl.col("entrega").min()).iter_rows())
    docs_by = {}
    for x in docs.iter_rows(named=True):
        docs_by.setdefault(x["company_id"], []).append((x["entrega"], int(x["doc"])))
    pcols = [c for c in tabela.columns if c.startswith("p_")]
    prices = {(r["company_id"], r["ano_mes"]): (r["d"], {c[2:]: r[c] for c in pcols})
              for r in tabela.filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "d", *pcols).iter_rows(named=True)}
    saltos = set()
    scope = tabela.filter((pl.col("finalidade") == "mensal") & pl.col("ano_mes").is_in(regras["ESCOPO_B"]) & pl.col("me_documental").is_null())
    rows, n_ev = [], {}
    for r in scope.iter_rows(named=True):
        x = dict.fromkeys(FIX_SCHEMA) | {k: r[k] for k in KEY} | {"@antes": None}
        ps = posicoes.get(r["company_id"], [])
        if not ps or first_doc.get(r["company_id"], date.max) > r["a"]:
            rows.append(x | {"@correcao": "B:NA:sem_fre_lido"})
            continue
        p, causa = escolher(ps, r["a"], regras)
        if p is not None:
            x |= {"@fre_doc_unica": p["doc"], "@fre_versao_unica": p["versao"], "@fre_entrega_unica": p["entrega"], "@fre_sha256_unica": p["sha256"],
                  "@fre_aprovacao_unica": p["aprovacao"], "@fre_tipo_unica": p["tipo"]}
        novo = [r[c] for c in ("pub_ON", "pub_PN") if r[c] is not None and r[c] <= r["a"]]
        if not causa and novo and max(novo) > p["entrega"]:
            causa = "documento_mais_novo_nao_lido"  # a própria linha cita documento de quantidade entregue depois do FRE e até a
        if causa:
            rows.append(x | {"@correcao": "B:NA:" + causa})
            continue
        fat, desc, causa = eventos_da_linha(eventos.get(r["company_id"], []), p, ps, r["d"], r["a"], regras)
        x["@fre_eventos_unica"] = desc
        for t in filter(None, (desc or "").split("; ")):
            n_ev[t.split(" ")[0]] = n_ev.get(t.split(" ")[0], 0) + 1
        if causa:
            rows.append(x | {"@correcao": "B:NA:" + causa})
            continue
        q = {"ON": p["on"]}
        if p["cl"]:
            q |= {CLASSES_FRE.get(k, "codigo_" + k): v for k, v in p["cl"].items()}
        else:
            q["PN"] = p["pn"]
        q = {k: v * fat.get(k, fat.get("PN", 1.0) if k.startswith("PN") else 1.0) for k, v in q.items() if v > 0}
        if set(fat) - set(q) - {"PN"}:
            rows.append(x | {"@correcao": "B:NA:evento_sem_prova"})
            continue
        x["@fre_quantidades_unica"] = ";".join(f"{k}={v:.0f}" for k, v in q.items())
        price = {k: r.get("p_" + k) for k in q}
        if any(v is None or v <= 0 or r.get("estimada_" + k) for k, v in price.items()):
            rows.append(x | {"@correcao": "B:NA:classe_sem_preco"})
            continue
        if regras["TESOURARIA"] == "T1":
            rows.append(x | {"@correcao": "B:NA:tesouraria_sem_documento"})
            continue
        ultimo = max(e for e in docs_by[r["company_id"]] if e[0] <= r["a"])
        if (p["entrega"], int(p["doc"])) != ultimo:
            raise SystemExit(f"parte B: {r['company_id']} {r['ano_mes']} usa o FRE {p['doc']}, mas o último FRE lido entregue até a é o {ultimo[1]}; "
                             "conferir (cobertura dos FREs lidos)")
        salto = salto_de_preco(prices, eventos.get(r["company_id"], []), r["company_id"], p, r["ano_mes"], q, regras["FATOR_SALTO"])
        if salto is not None:
            if (r["company_id"], r["ano_mes"]) not in salto_conferido:
                raise SystemExit(f"parte B: {r['company_id']} {r['ano_mes']}: preço salta {salto[0]:.1f} vezes ({salto[1]}) entre a entrega do FRE e d, "
                                 "sem evento da B3; conferir e registrar em salto_conferido (conferidos.json)")
            saltos.add((r["company_id"], r["ano_mes"]))
        rows.append(x | {"@correcao": "B:recuo_fre", "@depois": sum(q[k] * price[k] for k in q), "@tesouraria_unica": "sem_tes"})
    if saltos != set(salto_conferido) and (todos_os_saltos or not saltos <= set(salto_conferido)):
        raise SystemExit(f"parte B: salto_conferido {sorted(salto_conferido)} diferente dos saltos achados {sorted(saltos)}")
    out = pl.DataFrame(rows, schema=FIX_SCHEMA)
    contagens = {"causas_B": dict(out.group_by("@correcao").len().iter_rows()), "eventos_B": n_ev}
    if not todos_os_saltos:
        contagens["salto_conferido_sem_salto"] = sorted(set(salto_conferido) - saltos)
    return out, contagens


# --- parte C -------------------------------------------------------------------------------------------------------------------------------------

def parte_c(tabela_pos_b: pl.DataFrame, fix_b: pl.DataFrame, posicoes: dict, extremos: pl.DataFrame, origem: pl.DataFrame, regras: dict, conferidos: dict):
    """Linhas mensais com me > 0 depois de A e B: as duas razões acima de LIMITE_C, sem prova do fator, ficam NA.
    Devolve (fix_c, c_nao_testadas, teste_C). extremos: casos_extremos.csv (com schema inferido); origem: a tabela antes de A."""
    limite, busca = regras["LIMITE_C"], regras["LIMITE_BUSCA_C"]
    fator_provado = _chaves(conferidos, "fator_provado")
    ext = extremos.select(*KEY, pl.col("me_documental").alias("@me_ext"), "capital", pl.col("equity_total").cast(pl.Float64))
    src = origem.select(KEY + ["me_documental"])
    j = ext.join(src, on=KEY, how="left")
    if j["me_documental"].null_count() or ((j["me_documental"] - j["@me_ext"]).abs() > TOL * j["@me_ext"].abs()).any():
        raise SystemExit("casos_extremos.csv com me_documental diferente da origem")
    m = (tabela_pos_b.filter((pl.col("finalidade") == "mensal") & (pl.col("me_documental") > 0))
         .join(src.rename({"me_documental": "@me_src"}), on=KEY, how="left").join(ext.drop("@me_ext"), on=KEY, how="left")
         .join(fix_b.select(*KEY, pl.lit(True).alias("@b")), on=KEY, how="left"))
    rows, falta = [], []
    for r in m.iter_rows(named=True):
        me = r["me_documental"]
        if r["@b"]:
            cap, pl_ = capital_conhecido_posicoes(posicoes.get(r["company_id"], []), r["a"]), None
            teste = "b_sem_capital" if cap is None else "b_capital_ate_limite" if me / cap <= limite else "b_falta_patrimonio"
            if teste == "b_falta_patrimonio":
                raise SystemExit(f"parte C: {r['company_id']} {r['ano_mes']} de B com valor/capital > {limite}; o patrimônio não está aqui")
        elif r["capital"] is not None or r["equity_total"] is not None:
            cap, pl_ = r["capital"], r["equity_total"]
            teste = "extremos"
        elif r["@me_src"] is not None and me <= r["@me_src"] * limite / busca:
            cap, pl_, teste = None, None, "razoes_ate_100_na_origem"
        else:
            falta.append({k: r[k] for k in KEY} | {"me_documental": me, "me_documental_origem": r["@me_src"], "motivo":
                          "vazio_na_origem" if r["@me_src"] is None else f"valor de A mais de {limite // busca} vezes o da origem"})
            continue
        rc = me / cap if cap else None
        rp = me / pl_ if pl_ is not None and pl_ > 0 else None
        hit = rc is not None and rp is not None and rc > limite and rp > limite and (r["company_id"], r["ano_mes"]) not in fator_provado
        rows.append({k: r[k] for k in KEY} | {"teste": teste, "hit": hit, "@antes": me, "rc": rc, "rp": rp})
    t = pl.DataFrame(rows, schema={**{k: pl.String for k in KEY}, "teste": pl.String, "hit": pl.Boolean, "@antes": pl.Float64,
                                   "rc": pl.Float64, "rp": pl.Float64})
    teste_c = {f"{k}|{h}": n for k, h, n in t.group_by("teste", "hit").len().sort("teste", "hit").iter_rows()} | {"nao_testada_aqui": len(falta)}
    fix = t.filter("hit").select(*KEY, "@antes", pl.lit(None, pl.Float64).alias("@depois"), pl.lit("C:NA:escala_contradiz_capital").alias("@correcao"),
                                 pl.col("rc").alias("@razao_capital_unica"), pl.col("rp").alias("@razao_pl_unica"))
    nao_testadas = pl.DataFrame(falta, schema={**{k: pl.String for k in KEY}, "me_documental": pl.Float64, "me_documental_origem": pl.Float64,
                                               "motivo": pl.String})
    return fix, nao_testadas, teste_c


# --- aplicar ------------------------------------------------------------------------------------------------------------------------------------

def mudanca(before: pl.Expr, after: pl.Expr) -> pl.Expr:
    return (pl.when(before.is_null() & after.is_null()).then(pl.lit("vazio_continua_vazio")).when(before.is_null()).then(pl.lit("vazio_para_valor"))
            .when(after.is_null()).then(pl.lit("valor_para_vazio")).otherwise(pl.lit("valor_para_valor")))


def normalizar(f: pl.DataFrame) -> pl.DataFrame:
    """As decisões no esquema comum (FIX_SCHEMA), com as colunas que faltam vazias."""
    return f.select([pl.col(c) if c in f.columns else pl.lit(None, t).alias(c) for c, t in FIX_SCHEMA.items()])


def aplicar(origem: pl.DataFrame, correcoes: pl.DataFrame) -> pl.DataFrame:
    """Aplica as decisões sobre a origem: só me_documental muda; o antes tem de bater (TOL relativo; vazio só com vazio); nenhuma linha decidida duas
    vezes; colunas de registro (_unica) no fim, na ordem de RECORD."""
    if correcoes.select(KEY).is_duplicated().any():
        raise SystemExit("linha decidida em mais de uma parte")
    out = origem.with_row_index("_i").join(correcoes, on=KEY, how="left")
    decided = pl.col("@correcao").is_not_null()
    hit = out.filter(decided)
    if hit.height != correcoes.height or out.height != origem.height:
        raise SystemExit("linha mensal ausente ou repetida")
    both = hit.filter(pl.col("me_documental").is_not_null() | pl.col("@antes").is_not_null())
    if both["me_documental"].null_count() or both["@antes"].null_count() or ((both["me_documental"] - both["@antes"]).abs() > TOL * both["@antes"].abs()).any():
        raise SystemExit("me_documental da origem diferente do valor antes da decisão: a correção não casa")
    out = out.with_columns(pl.when(decided).then(pl.col("me_documental")).otherwise(None).alias("me_documental_antes_unica"),
                           pl.col("@correcao").alias("correcao_unica"), *[pl.col("@" + k).alias(k) for k in EXTRA],
                           pl.when(decided).then(pl.col("@depois")).otherwise(pl.col("me_documental")).alias("me_documental")).sort("_i")
    out = out.select(*origem.columns, *RECORD)
    same = out.select(origem.columns).drop("me_documental").equals(origem.drop("me_documental"))
    changed = out.filter(pl.col("me_documental").ne_missing(origem["me_documental"]))
    if not same or changed.height != correcoes.filter(pl.col("@antes").ne_missing(pl.col("@depois"))).height:
        raise SystemExit("alteração fora das linhas decididas")
    return out


def registro(depois: pl.DataFrame) -> pl.DataFrame:
    """correcoes_capitalizacao_unica.csv: as linhas decididas, com o antes, o depois, a mudança e as colunas de registro."""
    return (depois.filter(pl.col("correcao_unica").is_not_null())
            .select("company_id", "ano_mes", "finalidade", "d", "a", "me_documental_antes_unica", "me_documental", "correcao_unica",
                    mudanca(pl.col("me_documental_antes_unica"), pl.col("me_documental")).alias("mudanca"), *EXTRA))


def revisao_documento_seguinte(depois: pl.DataFrame) -> pl.DataFrame:
    """Linhas de B com posição do FRE: total usado contra as emitidas (ON + PN) da primeira linha mensal seguinte com me_documental. Só revisão:
    o documento seguinte é posterior a a e não muda valor."""
    b = depois.filter(pl.col("correcao_unica").str.starts_with("B:") & pl.col("fre_doc_unica").is_not_null())
    tot = pl.col("fre_quantidades_unica").str.extract_all(r"=(\d+)").list.eval(pl.element().str.slice(1).cast(pl.Float64)).list.sum()
    b = b.with_columns(tot.alias("total_fre"))
    nxt = (depois.filter((pl.col("finalidade") == "mensal") & pl.col("me_documental").is_not_null() & pl.col("emitidas_ON").is_not_null())
           .select("company_id", pl.col("ano_mes").alias("mes_seguinte"), (pl.col("emitidas_ON") + pl.col("emitidas_PN").fill_null(0)).alias("total_seguinte"),
                   "doc_ON", "tipo_doc_ON", "pub_ON"))
    j = (b.select("company_id", "ano_mes", "a", "correcao_unica", "fre_doc_unica", "fre_entrega_unica", "fre_aprovacao_unica", "fre_tipo_unica",
                  "fre_quantidades_unica", "total_fre").join(nxt, on="company_id", how="left").filter(pl.col("mes_seguinte") > pl.col("ano_mes"))
         .sort("mes_seguinte").group_by("company_id", "ano_mes", maintain_order=True).first())
    j = b.select("company_id", "ano_mes").join(j, on=["company_id", "ano_mes"], how="left").with_columns(
        (pl.col("total_seguinte") / pl.col("total_fre")).alias("razao_seguinte_sobre_fre"))
    return (j.filter((pl.col("razao_seguinte_sobre_fre") < 0.5) | (pl.col("razao_seguinte_sobre_fre") > 2) | pl.col("total_fre").is_null()
                     | pl.col("total_seguinte").is_null()).sort("company_id", "ano_mes"))


# --- recibo ------------------------------------------------------------------------------------------------------------------------------------

def recibo(correcoes: pl.DataFrame, contagens_b: dict, teste_c: dict, insumos_sha256: dict) -> dict:
    """As contagens por parte e mudança, por causa de B, por evento e pela fonte do teste de C, e o sha256 de cada insumo."""
    out = {}
    for p in PARTES:
        out[p] = dict(correcoes.filter(pl.col("@correcao").str.starts_with(p + ":")).group_by(mudanca(pl.col("@antes"), pl.col("@depois"))).len().iter_rows())
    out |= {"causas_B": contagens_b["causas_B"], "eventos_B": contagens_b["eventos_B"], "teste_C": teste_c, "insumos_sha256": dict(insumos_sha256)}
    return {k: dict(sorted(v.items())) for k, v in out.items()}  # group_by não tem ordem: o recibo gravado tem de ser o mesmo a cada execução


def conferir_esperado(rec: dict, esperado: dict) -> None:
    """Para (SystemExit) se uma contagem do recibo diferir da esperada, ou se o esperado registra o sha256 de um insumo e ele for outro."""
    erros = [f"{k}: {rec.get(k)} != {esperado.get(k)}" for k in ESPERADO_CONTAGENS if rec.get(k) != esperado.get(k)]
    for nome, s in (esperado.get("insumos_sha256") or {}).items():
        if rec["insumos_sha256"].get(nome) != s:
            erros.append(f"insumo {nome} com sha256 {rec['insumos_sha256'].get(nome)}, o esperado registra {s}")
    if erros:
        raise SystemExit("contagem ou insumo diferente do esperado: " + "; ".join(erros))


# --- log da marca (regra b) -----------------------------------------------------------------------------------------------------------------------

def _mudanca_marca(before: pl.Expr, after: pl.Expr) -> pl.Expr:
    na_a, na_b = before.is_null() | before.is_nan().fill_null(False), after.is_null() | after.is_nan().fill_null(False)
    return (pl.when(na_a & na_b).then(pl.lit("na_na")).when(na_a).then(pl.lit("na_valor")).when(na_b).then(pl.lit("valor_na"))
            .otherwise(pl.lit("valor_valor")))


def _igual(x, y, tolerancia: float) -> bool:
    nx = x is None or (isinstance(x, float) and math.isnan(x))
    ny = y is None or (isinstance(y, float) and math.isnan(y))
    if nx or ny:
        return nx and ny
    return math.isclose(float(x), float(y), rel_tol=tolerancia, abs_tol=0.0)


def log_marca(depois: pl.DataFrame, auditoria: pl.DataFrame, regras: dict) -> pl.DataFrame:
    """O log da marca capitalizacao_viva_corrigida na regra b (comum.mark_log da base_capunica), no formato que marketdata/live/base.row_flags lê em
    live_capitalization: company_id, ano_mes, origem e mudanca. São as linhas mensais com correcao_unica cujo me_documental mudou (a TOLERANCIA_MARCA
    relativa; um vazio que continua vazio não muda) e as linhas do log da auditoria (lido como texto), com origem auditoria_20261128."""
    c = depois.select("company_id", "ano_mes", "finalidade", "me_documental", "me_documental_antes_unica", "correcao_unica")
    c = c.filter((pl.col("finalidade") == "mensal") & pl.col("correcao_unica").is_not_null())
    if c.select("company_id", "ano_mes").is_duplicated().any():
        raise SystemExit("capitalização com linha mensal repetida")
    fixes = c.select("company_id", pl.col("ano_mes").cast(pl.String), "correcao_unica", pl.col("me_documental_antes_unica").alias("antes"),
                     pl.col("me_documental").alias("depois"), _mudanca_marca(pl.col("me_documental_antes_unica"), pl.col("me_documental")).alias("mudanca")
                     ).sort("company_id", "ano_mes")
    tol = regras["TOLERANCIA_MARCA"]
    same = fixes.select(pl.struct("antes", "depois").map_elements(lambda r: _igual(r["antes"], r["depois"], tol), return_dtype=pl.Boolean)).to_series()
    unica = fixes.filter(~same).select("company_id", "ano_mes", (pl.lit("unica:") + pl.col("correcao_unica")).alias("origem"), "mudanca")
    audit = auditoria.select("company_id", "ano_mes", pl.lit("auditoria_20261128").alias("origem"), pl.lit(None, pl.String).alias("mudanca"))
    return pl.concat([unica, audit]).sort("company_id", "ano_mes", "origem")


# --- trava de cobertura ---------------------------------------------------------------------------------------------------------------------------

def cobertura(tabela: pl.DataFrame, mes: str) -> dict:
    """Trava de cobertura do mês da formação (decisão D4, regra recomendada): para (SystemExit) quando o mês não tem nenhuma linha mensal, porque a
    formação junta a capitalização à esquerda e daria valor de mercado vazio a todas as companhias sem erro; lista, sem parar, a companhia que tinha
    linha mensal no mês anterior e não tem no mês pedido (de 25 a 32 por data é normal)."""
    mensal = tabela.filter(pl.col("finalidade") == "mensal").select("company_id", pl.col("ano_mes").cast(pl.String))
    agora = set(mensal.filter(pl.col("ano_mes") == mes)["company_id"])
    if not agora:
        raise SystemExit(f"cobertura: o mês {mes} não tem nenhuma linha mensal na capitalização; a formação daria valor de mercado vazio a todas as companhias")
    antes_mes = mes_anterior(mes)
    antes = set(mensal.filter(pl.col("ano_mes") == antes_mes)["company_id"])
    return {"mes": mes, "linhas": len(agora), "mes_anterior": antes_mes, "linhas_mes_anterior": len(antes), "somem": sorted(antes - agora)}


# --- mês novo: calendário e mês completo (D2) ----------------------------------------------------------------------------------------------------

def _pascoa(ano: int) -> date:
    """Domingo de Páscoa (algoritmo de Meeus, calendário gregoriano)."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m7 = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * m7) // 451
    return date(ano, (h + m7 - 7 * m + 114) // 31, (h + m7 - 7 * m + 114) % 31 + 1)


def dias_sem_pregao(ano: int) -> set:
    """Dias úteis sem pregão na B3: os feriados nacionais (Carnaval, Sexta-feira Santa e Corpus Christi pela Páscoa; Consciência Negra desde 2024),
    24 e 25/12 e o último dia útil do ano. Formato do calendário, não regra: o teste confere que ele dá a data d de todos os meses completos da
    capitalização de 03/12/2026 (2010-01 a 2026-09, mensal e dezembro)."""
    p = _pascoa(ano)
    dias = {p - timedelta(days=48), p - timedelta(days=47), p - timedelta(days=2), p + timedelta(days=60)}
    dias |= {date(ano, m, d) for m, d in ((1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (12, 24), (12, 25), (12, 31))}
    if ano >= 2024:
        dias.add(date(ano, 11, 20))
    fim = date(ano, 12, 31)
    while fim.weekday() >= 5:
        fim -= timedelta(days=1)
    return dias | {fim}


def ultimo_pregao(ano_mes: str) -> date:
    """O último pregão da B3 no mês AAAA-MM."""
    y, m = int(ano_mes[:4]), int(ano_mes[5:7])
    d = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
    fora = dias_sem_pregao(y)
    while d.weekday() >= 5 or d in fora:
        d -= timedelta(days=1)
    return d


def linha_completa(tabela: pl.DataFrame) -> pl.Series:
    """Regra MES_COMPLETO (D2), igual para todas as linhas: a linha é completa quando a data do preço d é o último pregão do mês da linha (ano_mes).
    Para (SystemExit) se d cai depois do último pregão ou fora do mês: o calendário ou a linha estão errados."""
    ult = {m: ultimo_pregao(m) for m in tabela["ano_mes"].unique().to_list()}
    lp = tabela["ano_mes"].replace_strict(ult, return_dtype=pl.Date)
    d = tabela["d"]
    fora = tabela.filter((d > lp) | (d.dt.strftime("%Y-%m") != tabela["ano_mes"]))
    if fora.height:
        raise SystemExit(f"data do preço d depois do último pregão ou fora do mês: {fora.select('company_id', 'ano_mes', 'finalidade', 'd').head(5).rows()}")
    return (d == lp).fill_null(False).alias("completa")


def meses_completos(tabela: pl.DataFrame) -> dict:
    """{ano_mes: completo}: o mês é completo quando todas as suas linhas são."""
    t = tabela.select("ano_mes", linha_completa(tabela))
    return dict(t.group_by("ano_mes").agg(pl.col("completa").all()).sort("ano_mes").iter_rows())


def ultimo_mes_completo(vigente: pl.DataFrame) -> str:
    """O último mês completo da tabela vigente: o ultimo_mes_congelado quando quem chama não o dá."""
    completos = [m for m, ok in meses_completos(vigente).items() if ok]
    if not completos:
        raise SystemExit("a tabela vigente não tem mês completo")
    return max(completos)


# --- mês novo: a emenda (D1) -----------------------------------------------------------------------------------------------------------------------

# as camadas de correção da tabela vigente, da mais antiga à mais nova: (coluna da correção, coluna do valor antes dela)
CAMADAS_TABELA = (("correcao_v17", "me_documental_antes_v17"), ("correcao_bloco8", "me_documental_antes_bloco8"),
                  ("correcao_auditoria", "me_documental_antes_auditoria"), ("correcao_unica", "me_documental_antes_unica"),
                  ("correcao_mes_novo", "me_documental_antes_mes_novo"))
ENTROU = "entrou_apos_congelado"  # o ultimo_mes_congelado da execução em que a linha entrou; fica com a linha quando ela é congelada
TIPOS_APLICADOS = ["substituida_posterior_ao_congelado", "substituida_mes_incompleto", "retirada_sem_linha_nova"]  # depois do congelado
DIF_SCHEMA = {"company_id": pl.String, "ano_mes": pl.String, "finalidade": pl.String, "tipo": pl.String, "d_vigente": pl.Date, "d_base_nova": pl.Date,
              "me_vigente": pl.Float64, "me_vigente_linha_base": pl.Float64, "me_base_nova": pl.Float64, "correcoes_vigentes": pl.String,
              "aplicado": pl.Boolean}


def _ym(ano_mes: str) -> str:
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(ano_mes or "")):
        raise SystemExit(f"mês {ano_mes!r} fora do formato AAAA-MM")
    return ano_mes


def linha_base_vigente(vigente: pl.DataFrame) -> pl.Expr:
    """O me_documental da linha-base de que a tabela vigente partiu: o valor antes da camada de correção mais antiga que decidiu a linha (vazio, se
    ela era vazia); sem correção, o próprio me_documental. É com ele que a linha-base nova se compara: uma linha corrigida cuja linha-base não mudou
    não é diferença."""
    out = pl.col("me_documental")
    for corr, antes in reversed([c for c in CAMADAS_TABELA if c[0] in vigente.columns]):
        out = pl.when(pl.col(corr).is_not_null()).then(pl.col(antes)).otherwise(out)
    return out


def _correcoes_vigentes(vigente: pl.DataFrame) -> pl.Expr:
    cols = [corr for corr, _ in CAMADAS_TABELA if corr in vigente.columns]
    if not cols:
        return pl.lit(None, pl.String)
    return pl.concat_str([pl.when(pl.col(c).is_not_null()).then(pl.lit(c + "=") + pl.col(c)) for c in cols], separator="; ", ignore_nulls=True).replace("", None)


def _diferente(a: pl.Expr, b: pl.Expr) -> pl.Expr:
    return (a.is_null() != b.is_null()) | (a.is_not_null() & b.is_not_null() & ((a - b).abs() > TOL * b.abs()))


def conferir_data_de_conhecimento(linhas: pl.DataFrame) -> None:
    """Trava de look-ahead das linhas novas, igual para todas: a data do preço d e a entrega de cada documento lido (as colunas pub_*) não podem ser
    posteriores à data de conhecimento a da linha. As regras do mês novo (a de estrutura lê doc_PN e pub_PN) confiam nisso; uma linha que lê o
    futuro para a execução (SystemExit), e o caso vai ao FF3 ou à curadoria."""
    a = pl.col("a").cast(pl.Date)
    datas = ["d"] + sorted(c for c in linhas.columns if c.startswith("pub_"))
    erros = []
    for c in datas:
        fut = linhas.filter(pl.col(c).cast(pl.Date) > a)
        if fut.height:
            erros.append(f"{c} depois de a em {fut.height} linhas, por exemplo {fut.select('company_id', 'ano_mes', 'finalidade', c, 'a').head(3).rows()}")
    if erros:
        raise SystemExit("look-ahead na linha-base nova: " + "; ".join(erros))


def emendar(vigente: pl.DataFrame, linha_base_nova: pl.DataFrame, ultimo_mes_congelado: str, regras: dict):
    """Decisão D1 (EMENDA congelar): os meses até ultimo_mes_congelado ficam iguais à tabela vigente; só entram as linhas da linha-base nova dos meses
    posteriores; as diferenças da linha-base nova nos meses congelados vão para a lista de diferenças, sem aplicar (a curadoria decide, com documento).
    As linhas vigentes dos meses posteriores (2026-10, cujo preço é de 01/10, pela D2) são substituídas e também listadas; a que a linha-base nova
    não traz sai da tabela e é listada como retirada_sem_linha_nova (lista, não para: a regra da companhia que some, D4).

    Devolve (tabela, diferencas). A tabela tem as colunas da vigente (mais ENTROU), as congeladas na ordem da vigente e depois as novas na ordem da
    linha-base. Para se: o mês congelado não é completo, um mês até ele não é completo, a linha-base nova traz coluna que a vigente não tem ou chave
    repetida, não traz nenhuma linha depois do congelado, ou uma linha nova lê o futuro (conferir_data_de_conhecimento)."""
    if regras.get("EMENDA") != "congelar" or regras.get("MES_COMPLETO") != "ultimo_pregao_b3":
        raise SystemExit("regras.json: EMENDA congelar e MES_COMPLETO ultimo_pregao_b3 são as únicas implementadas (D1 e D2)")
    u = _ym(ultimo_mes_congelado)
    for nome, t in (("vigente", vigente), ("linha-base nova", linha_base_nova)):
        if t.select(KEY).is_duplicated().any():
            raise SystemExit(f"tabela {nome} com linha repetida (company_id, ano_mes, finalidade)")
    completos = meses_completos(vigente)
    if not completos.get(u):
        raise SystemExit(f"o mês congelado {u} não é mês completo da tabela vigente (o preço não é do último pregão, ou o mês não existe): só mês completo congela")
    abertos = [m for m, ok in completos.items() if m <= u and not ok]
    if abertos:
        raise SystemExit(f"meses não completos até o congelado {u}: {abertos}; conferir antes de congelar")
    sobra = [c for c in linha_base_nova.columns if c not in vigente.columns]
    if sobra:
        raise SystemExit(f"a linha-base nova traz colunas que a tabela vigente não tem: {sobra}; conferir o FF3 antes de emendar")
    for c in KEY + ["me_documental", "d", "a"]:
        if c not in linha_base_nova.columns:
            raise SystemExit(f"a linha-base nova não tem a coluna {c}")
    cols = vigente.columns + ([ENTROU] if ENTROU not in vigente.columns else [])
    vig = vigente if ENTROU in vigente.columns else vigente.with_columns(pl.lit(None, pl.String).alias(ENTROU))
    schema = vig.schema
    congeladas = vig.filter(pl.col("ano_mes") <= u)
    novas = linha_base_nova.filter(pl.col("ano_mes") > u)
    if not novas.height:
        raise SystemExit(f"a linha-base nova não tem linha depois do mês congelado {u}")
    conferir_data_de_conhecimento(novas)
    novas = novas.select([pl.col(c).cast(schema[c], strict=True) if c in novas.columns else pl.lit(None, schema[c]).alias(c) for c in cols]
                         ).with_columns(pl.lit(u).alias(ENTROU))
    tabela = pl.concat([congeladas.select(cols), novas])

    # diferenças no passado: a linha-base nova contra a linha-base da vigente, linha a linha, nos meses congelados
    v = congeladas.select(*KEY, pl.col("d").alias("d_vigente"), pl.col("me_documental").alias("me_vigente"),
                          linha_base_vigente(vigente).alias("me_vigente_linha_base"), _correcoes_vigentes(vigente).alias("correcoes_vigentes"))
    b = linha_base_nova.filter(pl.col("ano_mes") <= u).select(*KEY, pl.col("d").cast(pl.Date).alias("d_base_nova"),
                                                               pl.col("me_documental").cast(pl.Float64).alias("me_base_nova"))
    j = v.join(b, on=KEY, how="full", coalesce=True)
    j = j.with_columns(pl.when(pl.col("d_vigente").is_null()).then(pl.lit("so_na_base_nova")).when(pl.col("d_base_nova").is_null())
                       .then(pl.lit("so_na_vigente")).when(_diferente(pl.col("me_base_nova"), pl.col("me_vigente_linha_base")))
                       .then(pl.lit("valor_diferente")).otherwise(None).alias("tipo")).filter(pl.col("tipo").is_not_null())
    # os meses depois do congelado: a linha vigente é substituída pela nova (o mês não completo pela D2)
    s = vig.filter(pl.col("ano_mes") > u)
    s = s.select(*KEY, pl.col("d").alias("d_vigente"), pl.col("me_documental").alias("me_vigente"), linha_base_vigente(vigente).alias("me_vigente_linha_base"),
                 _correcoes_vigentes(vigente).alias("correcoes_vigentes"), linha_completa(s).alias("@completa"))
    # a linha vigente que a linha-base nova não traz sai da tabela (como a companhia que some da trava de cobertura, D4: lista, não para)
    s = s.join(novas.select(*KEY, pl.col("d").alias("d_base_nova"), pl.col("me_documental").alias("me_base_nova")), on=KEY, how="left").with_columns(
        pl.when(pl.col("d_base_nova").is_null()).then(pl.lit("retirada_sem_linha_nova")).when(pl.col("@completa"))
        .then(pl.lit("substituida_posterior_ao_congelado")).otherwise(pl.lit("substituida_mes_incompleto")).alias("tipo"))
    dif = pl.concat([j.select(list(DIF_SCHEMA)[:-1]), s.select(list(DIF_SCHEMA)[:-1])]).with_columns(
        pl.col("tipo").is_in(TIPOS_APLICADOS).alias("aplicado"))
    return tabela, dif.select(list(DIF_SCHEMA)).cast(DIF_SCHEMA).sort("tipo", "company_id", "ano_mes", "finalidade")


# --- mês novo: registro do erro provado (D5) ------------------------------------------------------------------------------------------------------

ERRO_PROVADO = "erro_provado.csv"
ERRO_PROVADO_FONTES = "erro_provado_fontes.json"
ERRO_PROVADO_COLUNAS = ["company_id", "ano_mes", "antes", "depois", "documento", "sha256", "motivo", "camada"]
SHA = re.compile(r"[0-9a-f]{64}")


def _shas(texto: str) -> list:
    return [s.strip() for s in str(texto or "").split("|") if s.strip()]


def validar_erro_provado(reg: pl.DataFrame) -> pl.DataFrame:
    """erro_provado.csv, lido como texto: as colunas na ordem; companhia, mês, documento, sha256, motivo e camada sempre; antes e depois números ou
    vazios; sha256 um ou mais (separados por |) de 64 hexadecimais, também quando o depois é vazio (a linha vira NA com causa: o documento que prova
    a causa também precisa de sha256; decisão "Exigir sempre", 07/12/2026); uma linha por companhia, mês e camada."""
    if reg.columns != ERRO_PROVADO_COLUNAS:
        raise SystemExit(f"{ERRO_PROVADO}: colunas {reg.columns}, esperado {ERRO_PROVADO_COLUNAS}")
    erros = []
    for i, r in enumerate(reg.iter_rows(named=True), 2):
        if not re.fullmatch(r"BR_CVM_\d{6}", r["company_id"] or "") or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", r["ano_mes"] or ""):
            erros.append(f"linha {i}: companhia ou mês fora do formato")
        for k in ("documento", "motivo", "camada"):
            if not str(r[k] or "").strip():
                erros.append(f"linha {i}: sem {k}")
        for k in ("antes", "depois"):
            try:
                float(r[k]) if r[k] not in (None, "") else None
            except ValueError:
                erros.append(f"linha {i}: {k} {r[k]!r} não é número")
        shas = _shas(r["sha256"])
        if not shas or any(not SHA.fullmatch(s) for s in shas):
            erros.append(f"linha {i}: sha256 ausente ou fora do formato ({r['company_id']} {r['ano_mes']})")
    if reg.select("company_id", "ano_mes", "camada").is_duplicated().any():
        erros.append("linha repetida (companhia, mês e camada)")
    if erros:
        raise SystemExit(f"{ERRO_PROVADO}: " + "; ".join(erros[:10]))
    # antes ou depois escritos "" (vazio entre aspas) são o mesmo vazio: sem isso, o cast estrito para na aplicação (conferência P11, 11/12/2026)
    return reg.with_columns(pl.when(pl.col(k).str.strip_chars() == "").then(None).otherwise(pl.col(k)).alias(k) for k in ("antes", "depois"))


def ler_erro_provado(pasta) -> pl.DataFrame:
    return validar_erro_provado(pl.read_csv(Path(pasta) / ERRO_PROVADO, infer_schema_length=0))


ERRO_PROVADO_DEZEMBRO = "erro_provado_dezembro.csv"  # o registro das linhas dezembro_formacao (decisão do pesquisador de 11/12/2026)


def ler_erro_provado_dezembro(pasta) -> pl.DataFrame:
    """erro_provado_dezembro.csv (opcional): o erro provado das linhas dezembro_formacao, que entram no valor de mercado da formação de junho.
    As mesmas colunas e regras de erro_provado.csv, só com mês de dezembro; vazio quando o arquivo não existe (decisão do pesquisador de
    11/12/2026, cartão "Estender o registro a dezembro": o registro só alcançava as linhas mensais)."""
    caminho = Path(pasta) / ERRO_PROVADO_DEZEMBRO
    if not caminho.is_file():
        return pl.DataFrame(schema={c: pl.String for c in ERRO_PROVADO_COLUNAS})
    reg = validar_erro_provado(pl.read_csv(caminho, infer_schema_length=0))
    fora = reg.filter(~pl.col("ano_mes").str.ends_with("-12"))
    if fora.height:
        raise SystemExit(f"{ERRO_PROVADO_DEZEMBRO}: só linhas de dezembro (dezembro_formacao); fora: {fora.select('company_id', 'ano_mes').rows()[:5]}")
    return reg


ERRO_PROVADO_DATAS = "erro_provado_datas.csv"
ERRO_PROVADO_DATAS_COLUNAS = ["arquivo", "company_id", "ano_mes", "camada", "data_prova", "documentos_datados", "ids_sem_data", "sha_linha"]
COLUNAS_DATA_PROVA = ["erro_provado_data_prova", "erro_provado_prova_posterior"]
_DATA_ESCRITA = r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})"
# a data de entrega que o próprio registro escreve ao lado de um documento citado: "entregue (em) D", "(n, D)", "(n vK, entregue em D)", "vK (D)"
PADROES_ENTREGA_ESCRITA = (re.compile(r"entregue\s+(?:em\s+)?" + _DATA_ESCRITA),
                           re.compile(r"\(\d{3,7}(?:\s+v\d+)?,\s*(?:entregue\s+(?:em\s+)?)?" + _DATA_ESCRITA),
                           re.compile(r"\bv\d+\s*\(" + _DATA_ESCRITA))


def _iso(texto: str) -> str:
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", texto):
        d, m, a = texto.split("/")
        return f"{a}-{m}-{d}"
    return texto


def entregas_escritas(texto: str) -> list:
    """As datas de entrega que o texto de uma linha do registro escreve ao lado de um documento citado (PADROES_ENTREGA_ESCRITA), em ISO."""
    return sorted({_iso(m.group(1)) for p in PADROES_ENTREGA_ESCRITA for m in p.finditer(texto or "")})


def sha_linha_erro_provado(documento, sha256, motivo) -> str:
    """O resumo do conteúdo de uma linha do registro (documento, sha256 e motivo) que a data da prova leva: a linha que troca de documento ou de
    motivo sem trocar de chave para, até a data ser refeita."""
    return hashlib.sha256("\x1f".join([documento or "", sha256 or "", motivo or ""]).encode("utf8")).hexdigest()


def ler_erro_provado_datas(pasta, erro_provado: pl.DataFrame, erro_provado_dezembro: pl.DataFrame) -> pl.DataFrame:
    """erro_provado_datas.csv: a data da prova de cada linha dos dois registros (decisão do pesquisador de 13/12/2026, cartão "Corrige, com a data
    da prova", achado 9 da auditoria de 08/12/2026). A data é a entrega do último documento citado na linha (documento e motivo), achada nos
    índices de entrega (FRE, ITR e DFP dos dados abertos, documentos da rodada, registro do RAD, IPE), com as datas que o próprio texto escreve
    como piso: medição M3b da conferência E2 (versionado/audits/fase_e_20261213/m3b_erro_provado_datas.py, refeita depois da revisão independente
    do PR 90). A correção continua no mês da linha, porque a quantidade de ações é um fato do mês e o erro estava no registro; a data fica gravada
    para o estudo poder filtrar. Para se: o arquivo falta ou tem outras colunas; uma data vazia ou fora do formato; chave repetida; linha do
    registro sem data ou data sem linha; sha_linha diferente do conteúdo da linha (documento ou motivo mudou); uma data de entrega escrita no
    texto da linha posterior à data_prova (o extrator perdeu um documento citado); uma linha sem prova posterior com número citado sem data
    (ids_sem_data), porque o número sem data pode ser o documento entregue depois do mês."""
    caminho = Path(pasta) / ERRO_PROVADO_DATAS
    if not caminho.is_file():
        raise SystemExit(f"{ERRO_PROVADO_DATAS} ausente: toda linha do erro provado leva a data da prova (decisão de 13/12/2026)")
    datas = pl.read_csv(caminho, infer_schema_length=0)
    if datas.columns != ERRO_PROVADO_DATAS_COLUNAS:
        raise SystemExit(f"{ERRO_PROVADO_DATAS}: colunas {datas.columns}, esperado {ERRO_PROVADO_DATAS_COLUNAS}")
    ruins = datas.filter(pl.col("data_prova").str.to_date("%Y-%m-%d", strict=False).is_null())
    if ruins.height:
        raise SystemExit(f"{ERRO_PROVADO_DATAS}: data_prova vazia ou fora do formato em {ruins.select('company_id', 'ano_mes', 'camada').rows()[:5]}")
    chave = ["arquivo", "company_id", "ano_mes", "camada"]
    if datas.select(chave).is_duplicated().any():
        raise SystemExit(f"{ERRO_PROVADO_DATAS}: linha repetida (arquivo, companhia, mês e camada)")
    texto = ("documento", "sha256", "motivo")
    registros = pl.concat([r.select(pl.lit(n).alias("arquivo"), "company_id", "ano_mes", "camada",
                                    *[(pl.col(c) if c in r.columns else pl.lit(None, pl.String)).cast(pl.String).alias(c) for c in texto])
                           for n, r in ((ERRO_PROVADO, erro_provado), (ERRO_PROVADO_DEZEMBRO, erro_provado_dezembro))])
    sem_data = registros.join(datas, on=chave, how="anti")
    sobra = datas.join(registros, on=chave, how="anti")
    if sem_data.height or sobra.height:
        raise SystemExit(f"{ERRO_PROVADO_DATAS}: linhas do registro sem data {sem_data.select(chave).rows()[:5]}; "
                         f"datas sem linha no registro {sobra.select(chave).rows()[:5]}")
    trocadas, subdatadas = [], []
    for r in registros.join(datas.select(*chave, "data_prova", "sha_linha"), on=chave).iter_rows(named=True):
        if r["sha_linha"] != sha_linha_erro_provado(r["documento"], r["sha256"], r["motivo"]):
            trocadas.append((r["company_id"], r["ano_mes"], r["camada"]))
        escritas = entregas_escritas((r["documento"] or "") + " || " + (r["motivo"] or ""))
        if escritas and escritas[-1] > r["data_prova"]:
            subdatadas.append((r["company_id"], r["ano_mes"], r["camada"], r["data_prova"], escritas[-1]))
    fim_do_mes = (pl.col("ano_mes") + "-01").str.to_date("%Y-%m-%d").dt.month_end()
    incompletas = datas.filter(pl.col("ids_sem_data").fill_null("").str.strip_chars().str.len_chars().gt(0)
                               & (pl.col("data_prova").str.to_date("%Y-%m-%d") <= fim_do_mes))
    if incompletas.height:  # 2ª conferência da revisão do PR 90 (R1): o número sem data pode ser o documento posterior
        raise SystemExit(f"{ERRO_PROVADO_DATAS}: linha sem prova posterior com número citado sem data (date o número ou dê um piso): "
                         f"{incompletas.select('company_id', 'ano_mes', 'camada', 'ids_sem_data').rows()[:5]}")
    if trocadas:
        raise SystemExit(f"{ERRO_PROVADO_DATAS}: sha_linha não confere com o documento e o motivo da linha (a linha mudou; refaça a data): {trocadas[:5]}")
    if subdatadas:
        raise SystemExit(f"{ERRO_PROVADO_DATAS}: data_prova anterior a uma entrega escrita no texto da linha (o extrator perdeu um documento): {subdatadas[:5]}")
    return datas


def _camadas_aplicadas(correcao) -> Optional[tuple]:
    """(arquivo, camadas) de uma correção do erro provado gravada na tabela ("A:erro_provado:c1+c2", "A:dezembro_formacao:erro_provado:c",
    "A:dezembro_formacao:herdado_da_mensal:erro_provado:c"); None para outra correção."""
    if not correcao or not correcao.startswith("A:") or "erro_provado:" not in correcao:
        return None
    cabeca, camadas = correcao.split("erro_provado:", 1)
    arquivo = ERRO_PROVADO_DEZEMBRO if cabeca == "A:dezembro_formacao:" else ERRO_PROVADO
    return arquivo, tuple(camadas.split("+"))


def marcar_data_prova(tabela: pl.DataFrame, datas: pl.DataFrame, coluna_correcao: str = "correcao_base_inteira",
                      depois_de: Optional[str] = None) -> pl.DataFrame:
    """As colunas COLUNAS_DATA_PROVA nas linhas que o erro provado corrigiu de fato: lê a correção aplicada (coluna_correcao), com as camadas que
    a cadeia aplicou e o registro de onde vieram (a dezembro_formacao herdada da mensal leva a data do registro mensal); com mais de uma camada
    aplicada, vale a data mais tardia delas. A linha que o registro alcança mas não muda (já na base, ou a de dezembro que não herda) fica sem
    marca. A linha sem correção do erro provado nesta execução guarda a marca que já tinha, ou fica vazia; depois_de (o mês novo): só as linhas
    de mês posterior a ele são marcadas, e as congeladas ficam como estão. prova_posterior: a prova foi entregue depois do último dia do mês da
    linha."""
    por_chave = {(a, c, m, k): d for a, c, m, k, d in datas.select("arquivo", "company_id", "ano_mes", "camada", "data_prova").iter_rows()}

    def data(s) -> Optional[str]:
        if depois_de is not None and s["ano_mes"] <= depois_de:
            return None
        aplicadas = _camadas_aplicadas(s[coluna_correcao])
        if aplicadas is None:
            return None
        arquivo, camadas = aplicadas
        achadas = [por_chave.get((arquivo, s["company_id"], s["ano_mes"], k)) for k in camadas]
        if any(d is None for d in achadas):
            raise SystemExit(f"{ERRO_PROVADO_DATAS}: correção aplicada sem data da prova: {s['company_id']} {s['ano_mes']} {arquivo} {camadas}")
        return max(achadas)

    antigas = [c for c in COLUNAS_DATA_PROVA if c in tabela.columns]
    out = tabela if len(antigas) == 2 else tabela.drop(antigas).with_columns(pl.lit(None, pl.String).alias(COLUNAS_DATA_PROVA[0]),
                                                                            pl.lit(None, pl.Boolean).alias(COLUNAS_DATA_PROVA[1]))
    if coluna_correcao not in out.columns:
        return out
    fim_do_mes = (pl.col("ano_mes") + "-01").str.to_date("%Y-%m-%d").dt.month_end()
    out = out.with_columns(pl.struct("company_id", "ano_mes", coluna_correcao).map_elements(data, return_dtype=pl.String).alias("@data"))
    return out.with_columns(
        pl.when(pl.col("@data").is_not_null()).then(pl.col("@data")).otherwise(pl.col(COLUNAS_DATA_PROVA[0])).alias(COLUNAS_DATA_PROVA[0]),
        pl.when(pl.col("@data").is_not_null()).then(pl.col("@data").str.to_date("%Y-%m-%d") > fim_do_mes)
        .otherwise(pl.col(COLUNAS_DATA_PROVA[1])).alias(COLUNAS_DATA_PROVA[1])).drop("@data")


def _fonte(f: dict, raiz: Path) -> Path:
    """Um arquivo das fontes do registro, com o sha256 conferido contra o registrado e o registrado contra o manifesto que o gravou."""
    p = _caminho(f["caminho"], raiz)
    if not p.is_file():
        raise SystemExit(f"fonte do erro provado ausente: {f['caminho']}")
    if compute_file_sha256(p) != f["sha256"]:
        raise SystemExit(f"fonte do erro provado {f['caminho']} com sha256 diferente do registrado")
    if f.get("atestado_em") and f["sha256"] not in _caminho(f["atestado_em"], raiz).read_text("utf8"):
        raise SystemExit(f"o sha256 de {f['caminho']} não está em {f['atestado_em']}")
    return p


def _qtd(x) -> str:
    v = float(x)
    return f"{int(v):_}".replace("_", ".") if v == int(v) else str(x)


def _atestado_substituicao(s: dict, zsha: str, dq: dict, raiz: Path) -> str:
    """O atestado de uma substituição: o documento que dá a quantidade, no zip e com o sha256 que o registro vai citar, juntos numa linha.
    - atestado_em .csv (formato de documentos.csv, gravado pelo levantamento no PC): uma linha só da companhia com id_doc igual ao documento, o zip,
      o zip_sha256 igual ao do zip em documentos.csv, situação encontrado e a quantidade ON igual à que o FF3 leu do documento de quebra. Devolve "".
    - qualquer outro arquivo: só com o campo pendente (a causa) dito, e o documento citado no arquivo; a pendência entra no motivo do registro.
      É o estado de transição até o levantamento no PC gravar a linha; o teste exige o .csv quando o pendente sai."""
    arq = _caminho(s["atestado_em"], raiz)
    if arq.suffix != ".csv":
        if not str(s.get("pendente") or "").strip():
            raise SystemExit(f"correcao_v15_3: a substituição do {s['doc_quebra']} pelo {s['documento']} pede um atestado .csv com o documento, o zip e o "
                             f"sha256 numa linha; {s['atestado_em']} só vale com a causa em pendente")
        if s["documento"] not in arq.read_text("utf8"):
            raise SystemExit(f"correcao_v15_3: o documento {s['documento']} da substituição não está em {s['atestado_em']}")
        return s["pendente"].strip()
    if s.get("pendente"):
        raise SystemExit(f"correcao_v15_3: a substituição do {s['doc_quebra']} tem atestado .csv e pendente ao mesmo tempo")
    at = _ler_csv(arq, infer_schema_length=0).filter((pl.col("company_id") == s["company_id"]) & (pl.col("id_doc") == s["documento"]))
    if at.height != 1:
        raise SystemExit(f"correcao_v15_3: o documento {s['documento']} da substituição não está em {s['atestado_em']} numa linha só")
    a = at.row(0, named=True)
    erros = [f"{k} {a[k]!r}, esperado {v!r}" for k, v in (("zip", s["zip"]), ("zip_sha256", zsha), ("situacao", "encontrado")) if a[k] != v]
    if not erros and float(a["qt_on"] or "nan") != float(dq["q_on_ff3"]):
        erros.append(f"qt_on {a['qt_on']!r}, esperado a quantidade que o FF3 leu do {s['doc_quebra']} ({dq['q_on_ff3']})")
    if erros:
        raise SystemExit(f"correcao_v15_3: o atestado {s['atestado_em']} do documento {s['documento']} não confere: " + "; ".join(erros))
    return ""


def _camada_v15_3(c: dict, corr: pl.DataFrame, raiz: Path) -> pl.DataFrame:
    """A correção de escala da v15.3 (127 linhas mensais, classe ON): antes e depois são o me_documental mensal antes e depois (me_antes_mes e
    me_depois_mes, a mesma grandeza das outras camadas). O documento que prova o valor corrigido vem do levantamento de 07/12/2026 (linhas.csv e
    documentos.csv, com o zip e o sha256 de cada documento), pela mesma regra para todas as companhias:
    - papel quebra: o documento de quebra, o primeiro que traz a quantidade na escala certa;
    - papel volta (a quantidade sobe por 10^k e volta): o documento do mês e o da volta;
    - documento de quebra sem quantidade nos dados abertos: só com uma substituição em erro_provado_fontes.json, que nomeia o documento que dá a
      quantidade e o arquivo que o atesta (_atestado_substituicao: o documento, o zip e o sha256 numa linha); o sha256 do zip vem de documentos.csv e
      tem de ser o do atestado. Sem ela, para.
    O motivo traz a evidência da v15.3 e o documento do mês (o que o FF3 leu, com a quantidade igual a q_antes)."""
    texto = {"infer_schema_length": 0}
    lin = _ler_csv(_fonte(c["linhas"], raiz), **texto)
    docs = _ler_csv(_fonte(c["documentos"], raiz), **texto)
    por_doc = {(r["company_id"], r["id_doc"]): r for r in docs.iter_rows(named=True)}
    sha_zip = {}
    for r in docs.iter_rows(named=True):
        sha_zip.setdefault(r["zip"], set()).add(r["zip_sha256"])
    subs = {}
    for s in c.get("substituicoes", []):
        if len(sha_zip.get(s["zip"], ())) != 1:
            raise SystemExit(f"correcao_v15_3: o zip {s['zip']} da substituição não tem um sha256 só em documentos.csv")
        zsha = next(iter(sha_zip[s["zip"]]))
        dq = por_doc.get((s["company_id"], s["doc_quebra"]))
        if dq is None:
            raise SystemExit(f"correcao_v15_3: o documento de quebra {s['doc_quebra']} da substituição não está em documentos.csv")
        subs[(s["company_id"], s["doc_quebra"])] = s | {"zip_sha256": zsha, "pendencia": _atestado_substituicao(s, zsha, dq, raiz)}
    j = corr.join(lin, on=["company_id", "ano_mes", "classe"], how="left", suffix="_lin")
    linhas = []
    for r in j.iter_rows(named=True):
        onde = f"{r['company_id']} {r['ano_mes']}"
        if r["doc_mes"] is None or float(r["q_antes_lin"]) != float(r["q_antes"]) or float(r["q_depois_lin"]) != float(r["q_depois"]):
            raise SystemExit(f"correcao_v15_3: {onde} sem a linha do levantamento, ou com outra quantidade")
        dm, dq = por_doc[(r["company_id"], r["doc_mes"])], por_doc[(r["company_id"], r["doc_quebra"])]
        if r["situacao_doc_mes"] != "encontrado" or float(r["qt_on_doc_mes_pacote"]) != float(r["q_antes"]):
            raise SystemExit(f"correcao_v15_3: {onde}: o documento do mês {r['doc_mes']} não está no pacote com a quantidade q_antes")
        mes = (f"Documento do mês: {r['tipo_doc_mes']} {r['doc_mes']} v{dm['versao']}, entregue em {dm['dt_receb']}, com {_qtd(r['q_antes'])} "
               f"ações ON no pacote, igual a q_antes ({dm['zip']}, sha256 {dm['zip_sha256']}).")
        quebra = f"{r['tipo_doc_quebra']} {r['doc_quebra']} v{dq['versao']}, entregue em {dq['dt_receb']}"
        if r["situacao_doc_quebra"] == "encontrado":
            documento, sha = f"{r['tipo_doc_quebra']} {r['doc_quebra']} ({dq['zip']})", dq["zip_sha256"]
            extra = f"Documento de {r['papel_quebra']}: {quebra}, com {_qtd(r['qt_on_doc_quebra_pacote'])} ações ON no pacote."
        elif (r["company_id"], r["doc_quebra"]) in subs:
            s = subs[(r["company_id"], r["doc_quebra"])]
            documento, sha = f"{s['tipo']} {s['documento']} ({s['zip']})", s["zip_sha256"]
            extra = (f"Documento de {r['papel_quebra']}: {quebra} ({dq['zip']}, sha256 {dq['zip_sha256']}), sem quantidade nos dados abertos: "
                     f"{dq['causa']}. Prova da quantidade: {s['motivo']}" + (f" Conferência pendente: {s['pendencia']}" if s["pendencia"] else ""))
        else:
            raise SystemExit(f"correcao_v15_3: {onde}: o documento de {r['papel_quebra']} {r['doc_quebra']} está {r['situacao_doc_quebra']}, sem substituição")
        if r["papel_quebra"] == "volta":
            documento, sha = f"{r['tipo_doc_mes']} {r['doc_mes']} ({dm['zip']}) | {documento}", f"{dm['zip_sha256']} | {sha}"
        elif r["papel_quebra"] != "quebra":
            raise SystemExit(f"correcao_v15_3: {onde}: papel {r['papel_quebra']} fora de quebra e volta")
        linhas.append({"company_id": r["company_id"], "ano_mes": r["ano_mes"], "antes": r["me_antes_mes"], "depois": r["me_depois_mes"],
                       "documento": documento, "sha256": sha, "motivo": f"{r['tipo']}: {r['evidencia']}. {mes} {extra}"})
    return pl.DataFrame(linhas, schema={k: pl.String for k in ("company_id", "ano_mes", "antes", "depois", "documento", "sha256", "motivo")})


def _complementar(f: pl.DataFrame, nome: str, complementos: list, raiz: Path) -> pl.DataFrame:
    """Um documento conferido depois da camada (por exemplo, o zip e o sha256 achados no PC) completa uma linha dela sem mudar valor: só preenche o
    sha256 vazio, o documento novo começa pelo da fonte, e o sha256 tem de estar no arquivo que registrou a conferência (atestado_em)."""
    for k in complementos:
        chave = (pl.col("company_id") == k["company_id"]) & (pl.col("ano_mes") == k["ano_mes"])
        alvo = f.filter(chave)
        if alvo.height != 1 or alvo["sha256"][0] not in (None, ""):
            raise SystemExit(f"{nome}: complemento de {k['company_id']} {k['ano_mes']} sem uma linha só com sha256 vazio")
        if not k["documento"].startswith(alvo["documento"][0]):
            raise SystemExit(f"{nome}: complemento de {k['company_id']} {k['ano_mes']} muda o documento da fonte")
        if not SHA.fullmatch(k["sha256"]) or k["sha256"] not in _caminho(k["atestado_em"], raiz).read_text("utf8"):
            raise SystemExit(f"{nome}: o sha256 do complemento de {k['company_id']} {k['ano_mes']} não está em {k['atestado_em']}")
        f = f.with_columns(pl.when(chave).then(pl.lit(k["documento"])).otherwise(pl.col("documento")).alias("documento"),
                           pl.when(chave).then(pl.lit(k["sha256"])).otherwise(pl.col("sha256")).alias("sha256"),
                           pl.when(chave).then(pl.col("motivo") + pl.lit(" " + k["motivo"])).otherwise(pl.col("motivo")).alias("motivo"))
    return f


def montar_erro_provado(raiz: Optional[Path] = None, fontes: Optional[Path] = None) -> pl.DataFrame:
    """O registro único do erro provado (D5), copiado das camadas já aplicadas, sem mudar valor: correcao_v17, correcao_bloco8, correcao_auditoria, o
    erro_provado da revisão da capitalização única (parte A) e a correção de escala da v15.3. Os valores antes e depois são o texto da fonte.
    Documento, sha256 e motivo: na v17, o arquivo de evidência do manifesto cujo sha256 é o da correção; no Bloco 8 e na auditoria, a decisão da
    curadoria (documento, arquivo e zip_sha256); na única, as colunas documentos, sha256 e motivo da revisão; na v15.3, o levantamento dos
    documentos de 07/12/2026 (_camada_v15_3). Os complementos de uma camada (_complementar) só preenchem um sha256 que a fonte não trazia."""
    raiz = Path(raiz or _raiz())
    cfg = json.loads(Path(fontes or raiz / "versionado/live/capitalizacao" / ERRO_PROVADO_FONTES).read_text("utf8"))
    texto = {"infer_schema_length": 0}
    partes = []
    for c in cfg["camadas"]:
        nome, corr = c["camada"], _ler_csv(_fonte(c["correcoes"], raiz), **texto)
        if nome == "correcao_v17":
            ev = json.loads(_fonte(c["evidencias"], raiz).read_text("utf8"))["evidencias"]
            por_sha = {v["sha256"]: k for k, v in ev.items()}
            falta = corr.filter(~pl.col("sha256").is_in(list(por_sha)))
            if falta.height:
                raise SystemExit(f"correcao_v17: sha256 sem arquivo de evidência no manifesto: {falta.select('company_id', 'ano_mes').rows()}")
            f = corr.select("company_id", "ano_mes", pl.col("me_antes_mes").alias("antes"), pl.col("me_depois_mes").alias("depois"),
                            pl.col("sha256").replace_strict(por_sha).alias("documento"), "sha256",
                            pl.concat_str(pl.col("tipo"), pl.lit(": "), pl.col("evidencia")).alias("motivo"))
        elif nome in ("correcao_bloco8", "correcao_auditoria"):
            sufixo = nome.removeprefix("correcao_")
            dec = pl.concat([_ler_csv(_fonte(d, raiz), **texto).select("company_id", "ano_mes", "decisao", "regra", "evidencia", "documento", "zip", "zip_sha256")
                             for d in c["decisoes"]]).filter(pl.col("decisao").is_in(["corrigir", "anular"]))
            # a decisão que explica a correção é a da mesma companhia, mês e regra (uma decisão anterior de outra regra pode ter sido superada)
            j = corr.join(dec, left_on=["company_id", "ano_mes", "correcao_" + sufixo], right_on=["company_id", "ano_mes", "regra"], how="left",
                          coalesce=False)
            sem = j.filter(pl.col("decisao").is_null())
            if sem.height or j.height != corr.height:
                raise SystemExit(f"{nome}: correção sem a decisão que a explica: {sem.select('company_id', 'ano_mes').rows()}")
            doc = pl.concat_str(pl.col("documento"), pl.when(pl.col("zip").is_not_null()).then(pl.lit(" (") + pl.col("zip") + pl.lit(")")).otherwise(pl.lit("")))
            f = j.select("company_id", "ano_mes", pl.col("me_documental_antes_" + sufixo).alias("antes"), pl.col("me_documental").alias("depois"),
                         doc.alias("documento"), pl.col("zip_sha256").alias("sha256"),
                         pl.concat_str(pl.col("regra"), pl.lit(": "), pl.col("evidencia")).alias("motivo"))
        elif nome == "unica_A":
            f = corr.filter(pl.col("veredito") == "erro_provado").select(
                "company_id", pl.col("formacao").str.slice(0, 7).alias("ano_mes"), pl.col("valor_de_mercado_antes").alias("antes"),
                pl.col("valor_de_mercado_depois").alias("depois"), pl.col("documentos").alias("documento"), "sha256", "motivo")
        elif nome == "correcao_v15_3":
            f = _camada_v15_3(c, corr, raiz)
        else:
            raise SystemExit(f"{ERRO_PROVADO_FONTES}: camada {nome} desconhecida")
        f = _complementar(f, nome, c.get("complementos", []), raiz)
        partes.append(f.with_columns(pl.lit(nome).alias("camada")))
    reg = pl.concat(partes).select(ERRO_PROVADO_COLUNAS)
    return validar_erro_provado(reg)


# --- controle da tesouraria em escala trocada (decisão do pesquisador de 08/12/2026, "Registrar e criar controle") ----------------------------------
# Mecanismo: a composição do capital do ITR e da DFP vem em milhares ou em unidades. Algumas companhias informam o capital em milhares e a tesouraria
# em unidades no mesmo formulário (Grupo Casas Bahia, ITR 2T21: 1.597.354 mil ações e 300.000 em tesouraria, contra 300 nos ITR vizinhos); a
# leitura multiplica as duas por 1.000 e tira da quantidade em circulação ações que não existem. Regra igual para todas: por classe, na sequência
# dos documentos da tesouraria de cada companhia, o documento cuja tesouraria passa de TES_FRACAO_MIN das emitidas e fica entre TES_FAIXA vezes
# 1.000 vezes a tesouraria do documento vizinho mais próximo com tesouraria de outra grandeza (fora de TES_FAIXA vezes a dele) é suspeito; os
# vizinhos da mesma grandeza são pulados, e assim uma sequência de documentos errados é pega inteira. O documento sem nenhum vizinho de outra
# grandeza (a companhia nunca informou tesouraria noutra escala) é suspeito quando a tesouraria passa de TES_SEM_REFERENCIA das emitidas.
# Cada linha mensal que usa um documento suspeito tem de estar no registro do erro provado, numa linha cujo motivo trata da tesouraria (a
# correção com documento; uma linha do registro sobre outro erro do mesmo mês não resolve), ou o documento em conferidos.json,
# tesouraria_conferida (lido e certo); senão a execução grava a lista ao lado da saída e para.

TESOURARIA_CONFERIDA = "tesouraria_conferida"
TES_FRACAO_MIN = 0.02  # decisão do pesquisador de 08/12/2026 (cartão): era 0,05; erro de 2% a 5% no valor de mercado ainda move carteiras por tamanho
TES_SEM_REFERENCIA = 0.10  # sem vizinho de outra grandeza (a primeira tesouraria já na escala errada), suspeita acima desta fração das emitidas
TES_FAIXA = (0.2, 5.0)
TES_CLASSES = ("ON", "PN")
TESOURARIA_ESCALA_SCHEMA = {"company_id": pl.String, "ano_mes": pl.String, "classe": pl.String, "documento": pl.String, "emitidas": pl.Float64,
                            "tesouraria": pl.Float64, "documento_vizinho": pl.String, "tesouraria_vizinho": pl.Float64}


def tesouraria_escala_suspeita(tabela: pl.DataFrame) -> pl.DataFrame:
    """As linhas mensais que usam um documento de tesouraria suspeito de escala trocada (regra acima). O documento da tesouraria é tes_doc_<classe>
    e, sem ele, doc_<classe>. Uma classe sem as colunas tes_, emitidas_ e doc_ não entra."""
    mensal = tabela.filter(pl.col("finalidade") == "mensal").sort("company_id", "ano_mes")
    out = []
    for k in TES_CLASSES:
        if not {f"tes_{k}", f"emitidas_{k}", f"doc_{k}"} <= set(mensal.columns):
            continue
        doc = pl.coalesce(pl.col(f"tes_doc_{k}").cast(pl.String), pl.col(f"doc_{k}").cast(pl.String)) if f"tes_doc_{k}" in mensal.columns else pl.col(f"doc_{k}").cast(pl.String)
        x = mensal.select("company_id", "ano_mes", doc.alias("documento"), pl.col(f"emitidas_{k}").cast(pl.Float64).alias("emitidas"),
                          pl.col(f"tes_{k}").cast(pl.Float64).alias("tesouraria")).filter(pl.col("documento").is_not_null() & pl.col("emitidas").is_not_null())
        docs = x.unique(["company_id", "documento"], keep="first", maintain_order=True)
        suspeitos = {}
        for (cid,), g in docs.group_by("company_id", maintain_order=True):
            r = g.rows(named=True)
            for i, d in enumerate(r):
                t, e = d["tesouraria"] or 0.0, d["emitidas"] or 0.0
                if not (t > 0 and e > 0 and t / e > TES_FRACAO_MIN):
                    continue
                referencia = False
                for rng in (range(i - 1, -1, -1), range(i + 1, len(r))):
                    # o vizinho de comparação é o mais próximo com tesouraria de outra grandeza: os da mesma grandeza (a mesma escala, certa ou
                    # errada) são pulados, para que o meio de uma sequência de documentos errados não escape (auditoria de 08/12/2026, achado 4)
                    v = next((r[j] for j in rng if (r[j]["tesouraria"] or 0) > 0 and not TES_FAIXA[0] <= t / r[j]["tesouraria"] <= TES_FAIXA[1]), None)
                    if v is None:
                        continue
                    referencia = True
                    if TES_FAIXA[0] <= t / 1000 / v["tesouraria"] <= TES_FAIXA[1]:
                        suspeitos[(cid, d["documento"])] = (v["documento"], v["tesouraria"])
                        break
                if not referencia and t / e > TES_SEM_REFERENCIA:
                    suspeitos[(cid, d["documento"])] = (None, None)  # sem vizinho de outra grandeza para comparar e acima do limite
        for r in x.iter_rows(named=True):
            v = suspeitos.get((r["company_id"], r["documento"]))
            if v is not None:
                out.append(r | {"classe": k, "documento_vizinho": v[0], "tesouraria_vizinho": v[1]})
    return pl.DataFrame(out, schema=TESOURARIA_ESCALA_SCHEMA).select(list(TESOURARIA_ESCALA_SCHEMA)).sort("company_id", "ano_mes", "classe")


class TesourariaEscalaSuspeita(SystemExit):
    """Linhas que usam documento de tesouraria suspeito de escala trocada sem erro provado nem conferência: leva a lista para quem chama gravá-la."""

    def __init__(self, lista: pl.DataFrame):
        self.lista = lista
        docs = lista.select("company_id", "documento").unique(maintain_order=True)
        super().__init__(f"tesouraria em escala trocada: {lista.height} linhas mensais ({docs.height} documentos) usam tesouraria suspeita sem erro "
                         f"provado nem tesouraria_conferida, por exemplo {docs.head(5).rows()}; vão à curadoria")


def conferir_tesouraria_escala(tabela: pl.DataFrame, erro_provado: pl.DataFrame, conferidos: dict, desde: str = "1900-01") -> pl.DataFrame:
    """O controle: as linhas suspeitas (meses depois de desde) sem linha no registro do erro provado nem documento em tesouraria_conferida param
    a execução (TesourariaEscalaSuspeita). Devolve as suspeitas resolvidas, com a causa, para o manifest."""
    sus = tesouraria_escala_suspeita(tabela).filter(pl.col("ano_mes") > desde)
    reg = (erro_provado.filter(pl.col("motivo").str.to_lowercase().str.contains("tesouraria"))  # só a linha do registro que trata da tesouraria resolve
           .select("company_id", "ano_mes", pl.col("camada").alias("@camada")).group_by("company_id", "ano_mes").agg(pl.col("@camada").first()))
    conf = pl.DataFrame([{"company_id": e["company_id"], "documento": str(e["documento"])} for e in conferidos.get(TESOURARIA_CONFERIDA, [])],
                        schema={"company_id": pl.String, "documento": pl.String}).with_columns(pl.lit(True).alias("@conferida"))
    j = sus.join(reg, on=["company_id", "ano_mes"], how="left").join(conf, on=["company_id", "documento"], how="left")
    falta = j.filter(pl.col("@camada").is_null() & pl.col("@conferida").is_null())
    if falta.height:
        raise TesourariaEscalaSuspeita(falta.select(list(TESOURARIA_ESCALA_SCHEMA)))
    return j.select(*TESOURARIA_ESCALA_SCHEMA, pl.when(pl.col("@camada").is_not_null()).then(pl.lit("erro_provado:") + pl.col("@camada"))
                    .otherwise(pl.lit(TESOURARIA_CONFERIDA)).alias("resolvida_por"))


def _gravar_tesouraria_suspeita(saida: Path, lista: pl.DataFrame) -> Path:
    caminho = saida.with_name(saida.name + ".tesouraria_escala_suspeita.csv")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    lista.write_csv(caminho)
    return caminho


def _contagem_tesouraria(resolvida: pl.DataFrame) -> dict:
    return {"linhas": resolvida.height, "por_causa": {k: n for k, n in resolvida.group_by("resolvida_por").len().sort("resolvida_por").iter_rows()}}


# --- mês novo: correções de estrutura (D3) --------------------------------------------------------------------------------------------------------

ESTRUTURAIS = "estruturais.json"
TIPOS_ESTRUTURA = {"classe_a_somar": {"coluna_quantidade", "coluna_preco", "colunas_fora_da_soma"},
                   "escala_classe": {"classe", "fator", "quantidade_lida"},
                   # decisão do pesquisador de 08/12/2026 ("Regras no pacote, com documento"): as camadas v12.3 e v12.4 como regras
                   "direitos_economicos": {"classe", "classe_do_preco", "numerador", "denominador"},
                   "classes_pela_unit": {"unit", "acoes_por_unit"},
                   "classe_pela_unit": {"unit", "classe", "composicao"}}
TIPOS_COM_UNIT = ("classes_pela_unit", "classe_pela_unit")
# Na linha dezembro_formacao, a quantidade e o preço são de d (fim de dezembro) e o conhecimento é de a (30 de junho seguinte). Nestes tipos o próprio
# documento lido na linha mostra a estrutura (a classe fora da soma, a quantidade na escala errada): basta a prova estar entregue em a. Nos outros, a
# linha não mostra desde quando a estrutura vale: ela tem de estar em vigor em d (a GOL desdobrou a ON em 35 em 23/03/2015, e a linha de 12/2014,
# com a = 30/06/2015, ainda traz a ON de antes).
TIPOS_COM_ESTRUTURA_NA_LINHA = ("classe_a_somar", "escala_classe")
DEZEMBRO = "dezembro_formacao"
FIM_ENTRE_D_E_A = "estrutura_terminou_entre_dezembro_e_junho"  # o caso da linha dezembro_formacao que não mostra mais a estrutura
SEM_CLASSE_DO_PRECO = "estrutura_nao_mostrada_na_linha"  # direitos econômicos: a linha tem a classe, mas nenhuma ação da classe que dá o preço
CASOS_DA_LINHA = (FIM_ENTRE_D_E_A, SEM_CLASSE_DO_PRECO)
COTACOES_UNIT = insumo("cotahist_b3_cotacoes")  # COTAHIST sem ajuste, com o sha256 do arquivo da B3 por linha


def validar_estruturais(est: dict) -> dict:
    """estruturais.json: regras (correções de estrutura) e pendentes (companhias cujo mês novo fica NA com causa até a triagem); cada entrada com
    company_id, documento, sha256 (um ou mais, separados por |) e motivo; regra com tipo classe_a_somar ou escala_classe. Uma entrada por companhia.
    entrega (AAAA-MM-DD, opcional no mês novo e obrigatória na base inteira): a entrega do documento mais antigo que prova a estrutura; na base
    inteira, a entrada só vale nas linhas cuja data de conhecimento a é igual ou posterior a ela (sem informação do futuro). fim (opcional): a
    entrega do documento que encerra a estrutura (a conversão das PN da Azul, por exemplo); a entrada não vale nas linhas com a igual ou posterior
    (na dezembro_formacao, com d igual ou posterior). vigencia (opcional): desde quando a estrutura existe, pelo documento; vale nas linhas com d
    igual ou posterior a ela, além de a >= entrega.
    Os tipos direitos_economicos, classes_pela_unit e classe_pela_unit (decisão de 08/12/2026) vêm das camadas v12.3 e v12.4."""
    if set(est) - {"id", "data", "decisao", "nota", "regras", "pendentes"} or not {"regras", "pendentes"} <= set(est):
        raise SystemExit(f"{ESTRUTURAIS}: as listas são regras e pendentes")
    vistos = set()
    for lista in ("regras", "pendentes"):
        for e in est[lista]:
            cid = e.get("company_id")
            shas = _shas(e.get("sha256"))
            if (not re.fullmatch(r"BR_CVM_\d{6}", cid or "") or not str(e.get("documento") or "").strip() or not shas
                    or any(not SHA.fullmatch(s) for s in shas) or not str(e.get("motivo") or "").strip()):
                raise SystemExit(f"{ESTRUTURAIS}, {lista}: {cid} sem documento, sha256 ou motivo")
            if cid in vistos:
                raise SystemExit(f"{ESTRUTURAIS}: {cid} em mais de uma entrada")
            vistos.add(cid)
            if "entrega" in e and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(e["entrega"] or "")):
                raise SystemExit(f"{ESTRUTURAIS}, {lista}: {cid} com entrega fora do formato AAAA-MM-DD")
            for campo in ("entrega", "fim", "vigencia"):
                if campo in e and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(e[campo] or "")):
                    raise SystemExit(f"{ESTRUTURAIS}, {lista}: {cid} com {campo} fora do formato AAAA-MM-DD")
                if campo in e:
                    date.fromisoformat(e[campo])
            if "fim" in e and ("entrega" not in e or e["fim"] <= e["entrega"]):
                raise SystemExit(f"{ESTRUTURAIS}, {lista}: {cid} com fim sem entrega ou não posterior a ela")
            if "vigencia" in e and ("entrega" not in e or ("fim" in e and e["fim"] <= e["vigencia"])):
                raise SystemExit(f"{ESTRUTURAIS}, {lista}: {cid} com vigencia sem entrega ou não anterior ao fim")
            if lista == "pendentes" and not str(e.get("causa") or "").strip():
                raise SystemExit(f"{ESTRUTURAIS}, pendentes: {cid} sem causa")
            if lista == "regras":
                r = e.get("regra") or {}
                if r.get("tipo") not in TIPOS_ESTRUTURA or set(r) - {"tipo"} != TIPOS_ESTRUTURA[r["tipo"]]:
                    raise SystemExit(f"{ESTRUTURAIS}: regra de {cid} fora dos tipos {sorted(TIPOS_ESTRUTURA)} ou com campos errados")
    return est


def ler_estruturais(pasta) -> dict:
    return validar_estruturais(json.loads((Path(pasta) / ESTRUTURAIS).read_text("utf8")))


def _num(x) -> Optional[float]:
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def _me_classe(r: dict, classe: str, preco: float) -> float:
    """O valor da classe dentro de me_documental: a coluna me_<classe> do FF3, ou quantidade vezes o preço usado."""
    v = _num(r.get("me_" + classe))
    return v if v is not None else (_num(r.get("q_" + classe)) or 0.0) * preco


def _vigencia(r: dict, e: dict) -> Optional[date]:
    """A partir de que data a estrutura vale na linha, comparada com d (preço e quantidade): o campo vigencia da entrada, em qualquer linha; sem ele,
    a entrega, só na dezembro_formacao dos tipos cuja linha não mostra a estrutura. None: a linha não pede vigência."""
    if "vigencia" in e:
        return date.fromisoformat(e["vigencia"])
    regra = e.get("regra")
    if r.get("finalidade") == DEZEMBRO and regra is not None and regra["tipo"] not in TIPOS_COM_ESTRUTURA_NA_LINHA:
        return date.fromisoformat(e["entrega"])
    return None


def _estrutura_unit(r: dict, e: dict, precos: Optional[dict]):
    """Os tipos com unit (decisão de 08/12/2026, camadas v12.3 e v12.4). A regra só se aplica enquanto a classe não tem preço próprio na linha; com
    preço próprio, a linha fica como está (a classe passou a ser negociada, como a Taesa em 05/2017 e a Iguatemi em 09/2022). O preço da unit é o
    fechamento sem ajuste na data d da linha (COTACOES_UNIT); sem pregão da unit em d, NA (unit_sem_preco)."""
    regra, me = e["regra"], _num(r["me_documental"])

    def preco_unit():
        if precos is None:
            raise SystemExit(f"{ESTRUTURAIS}: a regra {regra['tipo']} de {e['company_id']} pede as cotações da unit ({COTACOES_UNIT})")
        return precos.get((regra["unit"], r["d"]))
    if regra["tipo"] == "classes_pela_unit":
        sem_preco = all(_num(r.get("p_" + c)) is None or r.get("estimada_" + c) for c in ("ON", "PN"))
        if me is not None or not sem_preco:
            return None, None
        q = sum(_num(r.get("q_" + c)) or 0.0 for c in ("ON", "PN"))
        if q <= 0:
            return None, None
        unit = preco_unit()
        if unit is None or unit <= 0:
            return None, "estrutural:NA:unit_sem_preco"
        return q * unit / float(regra["acoes_por_unit"]), "estrutural:classes_pela_unit"
    classe, comp = regra["classe"], regra["composicao"]
    q = _num(r.get("q_" + classe))
    if me is None or not q or q <= 0 or not r.get("estimada_" + classe):
        return None, None
    outras = {c: _num(r.get("p_" + c)) for c in comp if c != classe}
    if any(v is None or v <= 0 or r.get("estimada_" + c) for c, v in outras.items()):
        return None, "estrutural:NA:classe_sem_preco"
    unit = preco_unit()
    if unit is None or unit <= 0:
        return None, "estrutural:NA:unit_sem_preco"
    p = (unit - sum(float(comp[c]) * v for c, v in outras.items())) / float(comp[classe])
    if p <= 0:
        return None, "estrutural:NA:unit_sem_preco"
    usado = _num(r.get("preco_mais_liquida")) or 0.0
    return me - _me_classe(r, classe, usado) + q * p, "estrutural:classe_pela_unit"


def _estrutura(r: dict, e: dict, precos: Optional[dict] = None):
    """(depois, causa) de uma linha (mensal ou dezembro_formacao) pela regra de estrutura e, ou para (SystemExit) se o documento lido na linha contradiz a estrutura que
    o documento da regra provou. A linha sem documento de quantidade e sem valor fica como está (None, None). Fica NA com causa: a linha sem valor-base
    (linha_sem_valor) e a classe sem preço, com preço não positivo ou estimado (classe_sem_preco), nos dois tipos. A linha dezembro_formacao com o fim
    da estrutura entre d e a que não a mostra mais fica como está, com a causa FIM_ENTRE_D_E_A; a dos direitos econômicos sem ação da classe do preço,
    com SEM_CLASSE_DO_PRECO: quem chama manda as duas à curadoria (CASOS_DA_LINHA)."""
    regra, cid, me = e["regra"], e["company_id"], _num(r["me_documental"])
    if "fim" in e and r["a"] >= date.fromisoformat(e["fim"]):
        if r.get("finalidade") != DEZEMBRO or r["d"] >= date.fromisoformat(e["fim"]):
            return None, None  # a estrutura terminou com o documento de fim
        if regra["tipo"] in TIPOS_COM_ESTRUTURA_NA_LINHA:
            # o fim chegou entre d e a: a quantidade é de dezembro, mas o documento lido pode já ser o que a traz certa; vale o que a linha mostra
            try:
                return _estrutura(r, {k: v for k, v in e.items() if k != "fim"}, precos)
            except SystemExit:
                return None, None if me is None else FIM_ENTRE_D_E_A
        if regra["tipo"] == "direitos_economicos" and _num(r.get("q_" + regra["classe"])) and not _num(r.get("q_" + regra["classe_do_preco"])):
            return None, FIM_ENTRE_D_E_A  # a quantidade já é a de depois da conversão: a fração dividiria também as ações convertidas
    if regra["tipo"] in TIPOS_COM_UNIT:
        return _estrutura_unit(r, e, precos)
    if regra["tipo"] == "direitos_economicos":
        classe, base = regra["classe"], regra["classe_do_preco"]
        q = _num(r.get("q_" + classe))
        if q is None and me is None:
            return None, None
        if q is not None and q > 0 and not r.get("estimada_" + classe):
            raise SystemExit(f"estrutura contradita: {cid} {r['ano_mes']}: a {classe} tem preço próprio na linha; a regra de {ESTRUTURAIS} (direitos "
                             f"econômicos pela {base}) vale só com a {classe} sem negociação: o caso vai à curadoria")
        if not q or q <= 0:
            return None, None
        if me is None:
            return None, "estrutural:NA:linha_sem_valor"
        if not _num(r.get("q_" + base)):
            return None, SEM_CLASSE_DO_PRECO  # a quantidade lida é de antes de existir a classe do preço (ou de depois de ela acabar)
        p = _num(r.get("p_" + base))
        if p is None or p <= 0 or r.get("estimada_" + base):
            return None, "estrutural:NA:classe_sem_preco"
        v = _me_classe(r, classe, p)
        return me - v + v * float(regra["numerador"]) / float(regra["denominador"]), "estrutural:direitos_economicos"
    if regra["tipo"] == "classe_a_somar":
        q = _num(r.get(regra["coluna_quantidade"]))
        if q is None and me is None:
            return None, None
        dentro = [c for c in regra["colunas_fora_da_soma"] if (_num(r.get(c)) or 0) != 0]
        if not q or q <= 0 or dentro:
            raise SystemExit(f"estrutura contradita: {cid} {r['ano_mes']}: o documento lido ({r.get('tipo_doc_PN')} {r.get('doc_PN')} de {r.get('pub_PN')}) "
                             f"não traz a classe fora da soma ({regra['coluna_quantidade']}={q}, {dentro} com quantidade); a regra de {ESTRUTURAIS} vale só "
                             "com a mesma estrutura: o caso vai à curadoria")
        p = _num(r.get(regra["coluna_preco"]))
        if me is None:
            return None, "estrutural:NA:linha_sem_valor"
        if p is None or p <= 0 or r.get("estimada_" + regra["coluna_preco"].removeprefix("p_")):
            return None, "estrutural:NA:classe_sem_preco"
        return me + q * p, "estrutural:classe_a_somar"
    classe = regra["classe"]
    q = _num(r.get("q_" + classe))
    if q is None and me is None:
        return None, None
    if q is None or abs(q - float(regra["quantidade_lida"])) > 0.5:
        raise SystemExit(f"estrutura contradita: {cid} {r['ano_mes']}: a quantidade lida de {classe} é {q}, não {regra['quantidade_lida']} (a escala que "
                         f"o documento da regra provou); o caso vai à curadoria")
    p = _num(r.get("p_" + classe))
    if me is None:
        return None, "estrutural:NA:linha_sem_valor"
    if p is None or p <= 0 or r.get("estimada_" + classe):
        return None, "estrutural:NA:classe_sem_preco"
    return me + (float(regra["fator"]) - 1) * q * p, "estrutural:escala_classe"


# --- mês novo: aplicar e apontar ------------------------------------------------------------------------------------------------------------------

MES_NOVO_SCHEMA = {"company_id": pl.String, "ano_mes": pl.String, "finalidade": pl.String, "@antes": pl.Float64, "@depois": pl.Float64,
                   "@correcao": pl.String, "@documento": pl.String}
REGISTRO_MES_NOVO = ["me_documental_antes_mes_novo", "correcao_mes_novo", "documento_mes_novo"]


def _ultimo_mes_da_base(tabela: pl.DataFrame, u: str) -> Optional[str]:
    """O último mês mensal da linha-base nova depois do mês congelado u (vazio, se ela não traz mês novo)."""
    return tabela.filter((pl.col("finalidade") == "mensal") & (pl.col("ano_mes") > u))["ano_mes"].max()


def erro_provado_ainda_nao_aplicavel(tabela: pl.DataFrame, ultimo_mes_congelado: str, erro_provado: pl.DataFrame) -> pl.DataFrame:
    """As linhas do registro (D5) de mês posterior ao último mês da linha-base nova: ainda não se aplicam, e não são erro. O registro é permanente
    e é lido também por execuções cuja base termina antes (uma reprodução, por exemplo); a linha vale quando a base chegar ao mês dela. A regra é a
    mesma para todas as companhias, e o manifest conta e lista essas linhas. Sem mês novo na base, todas as linhas depois do congelado ficam aqui."""
    u = _ym(ultimo_mes_congelado)
    fim = _ultimo_mes_da_base(tabela, u)
    reg = erro_provado.filter(pl.col("ano_mes") > u)
    if fim is not None:
        reg = reg.filter(pl.col("ano_mes") > fim)
    return reg.select("company_id", "ano_mes", "camada").sort("company_id", "ano_mes", "camada")


def decisoes_mes_novo(tabela: pl.DataFrame, ultimo_mes_congelado: str, erro_provado: pl.DataFrame, estruturais: dict) -> pl.DataFrame:
    """As decisões sobre as linhas mensais novas (depois do mês congelado), nesta ordem, uma por linha:
    - erro provado do registro (D5) do mês novo: o antes tem de ser o da linha-base nova (aplicar confere); a linha do registro de mês posterior ao
      último mês da linha-base nova ainda não se aplica (erro_provado_ainda_nao_aplicavel, que o manifest lista); a de mês dentro da base cuja
      companhia e mês a base não traz para;
    - correção de estrutura (D3) das companhias de estruturais.json, nas linhas sem erro provado; o documento que a linha lê tem de mostrar a mesma
      estrutura, senão para;
    - pendente de estruturais.json: a linha fica NA com a causa, nas linhas sem erro provado.
    As linhas dos meses congelados não são decididas aqui: ficam como na tabela vigente (erro_provado_no_passado lista as que o registro contradiz)."""
    u = _ym(ultimo_mes_congelado)
    novas = tabela.filter((pl.col("finalidade") == "mensal") & (pl.col("ano_mes") > u))
    fim = _ultimo_mes_da_base(tabela, u)
    reg = erro_provado.filter((pl.col("ano_mes") > u) & (pl.col("ano_mes") <= (fim or u)))
    if reg.select("company_id", "ano_mes").is_duplicated().any():
        raise SystemExit(f"{ERRO_PROVADO}: mês novo com mais de uma linha da mesma companhia (camadas diferentes); deixe uma")
    fix_a = reg.select("company_id", "ano_mes", pl.lit("mensal").alias("finalidade"), pl.col("antes").cast(pl.Float64).alias("@antes"),
                       pl.col("depois").cast(pl.Float64).alias("@depois"), (pl.lit("A:erro_provado:") + pl.col("camada")).alias("@correcao"),
                       pl.concat_str(pl.col("documento"), pl.lit(" | sha256 "), pl.col("sha256").fill_null("")).alias("@documento"))
    falta = fix_a.join(novas.select(KEY), on=KEY, how="anti")
    if falta.height:
        raise SystemExit(f"{ERRO_PROVADO}: linha de mês novo que a linha-base nova não tem: {falta.select('company_id', 'ano_mes').rows()}")
    decididas = set(fix_a.select("company_id", "ano_mes").iter_rows())
    rows = []
    for e in estruturais["regras"]:
        for r in novas.filter(pl.col("company_id") == e["company_id"]).sort("ano_mes").iter_rows(named=True):
            if (r["company_id"], r["ano_mes"]) in decididas:
                continue
            depois, causa = _estrutura(r, e)
            if causa in CASOS_DA_LINHA:  # no mês novo não há lista de casos: como na estrutura contradita, a execução para
                raise SystemExit(f"{causa}: {r['company_id']} {r['ano_mes']}: a quantidade lida não mostra a estrutura da regra de {ESTRUTURAIS}; o caso vai à curadoria")
            if causa:
                rows.append({k: r[k] for k in KEY} | {"@antes": r["me_documental"], "@depois": depois, "@correcao": causa,
                                                      "@documento": f"{e['documento']} | sha256 {e['sha256']} | lido {r.get('tipo_doc_PN')} {r.get('doc_PN')}"})
    for e in estruturais["pendentes"]:
        for r in novas.filter(pl.col("company_id") == e["company_id"]).sort("ano_mes").iter_rows(named=True):
            if (r["company_id"], r["ano_mes"]) not in decididas:
                rows.append({k: r[k] for k in KEY} | {"@antes": r["me_documental"], "@depois": None, "@correcao": "estrutural:NA:" + e["causa"],
                                                      "@documento": f"{e['documento']} | sha256 {e['sha256']}"})
    return pl.concat([fix_a.cast(MES_NOVO_SCHEMA), pl.DataFrame(rows, schema=MES_NOVO_SCHEMA)])


def aplicar_mes_novo(tabela: pl.DataFrame, decisoes: pl.DataFrame) -> pl.DataFrame:
    """Aplica as decisões do mês novo: só me_documental muda; o antes tem de bater com a linha (TOL relativo; vazio só com vazio); nenhuma linha
    decidida duas vezes. As colunas de registro (REGISTRO_MES_NOVO) ficam no fim; numa linha congelada que já as tem, ficam como estão."""
    if decisoes.select(KEY).is_duplicated().any():
        raise SystemExit("linha do mês novo decidida duas vezes")
    base = tabela.with_columns([pl.lit(None, pl.Float64 if c.startswith("me_") else pl.String).alias(c) for c in REGISTRO_MES_NOVO if c not in tabela.columns])
    out = base.with_row_index("_i").join(decisoes, on=KEY, how="left")
    if out.height != tabela.height or out.filter(pl.col("@correcao").is_not_null()).height != decisoes.height:
        raise SystemExit("linha do mês novo ausente ou repetida")
    hit = out.filter(pl.col("@correcao").is_not_null())
    if hit.filter(_diferente(pl.col("me_documental"), pl.col("@antes"))).height:
        raise SystemExit("me_documental da linha-base nova diferente do antes da decisão do mês novo: a correção não casa")
    dec = pl.col("@correcao").is_not_null()
    out = out.with_columns(pl.when(dec).then(pl.col("me_documental")).otherwise(pl.col("me_documental_antes_mes_novo")).alias("me_documental_antes_mes_novo"),
                           pl.when(dec).then(pl.col("@correcao")).otherwise(pl.col("correcao_mes_novo")).alias("correcao_mes_novo"),
                           pl.when(dec).then(pl.col("@documento")).otherwise(pl.col("documento_mes_novo")).alias("documento_mes_novo"),
                           pl.when(dec).then(pl.col("@depois")).otherwise(pl.col("me_documental")).alias("me_documental")).sort("_i")
    return out.select([c for c in base.columns if c not in REGISTRO_MES_NOVO] + REGISTRO_MES_NOVO)


def apontar(tabela: pl.DataFrame, ultimo_mes_congelado: str, estruturais: dict, regras: dict) -> pl.DataFrame:
    """O detector da curadoria nos meses novos: só aponta, nunca muda valor. Casos: o valor difere da série de mercado (mktcap_serie_v2) mais de
    DETECTOR_RAZAO_SERIE vezes, para cima ou para baixo; e a classe PN fora do conjunto do FF3 (classe_pn_fora_do_conjunto) com quantidade, numa
    companhia sem regra de estrutura (o valor pode estar sem essa classe)."""
    u, lim = _ym(ultimo_mes_congelado), float(regras["DETECTOR_RAZAO_SERIE"])
    com_regra = [e["company_id"] for e in estruturais["regras"]]
    n = tabela.filter((pl.col("finalidade") == "mensal") & (pl.col("ano_mes") > u))
    serie = pl.col("mktcap_serie_v2") if "mktcap_serie_v2" in n.columns else pl.lit(None, pl.Float64)
    fora = pl.col("classe_pn_fora_do_conjunto") if "classe_pn_fora_do_conjunto" in n.columns else pl.lit(None, pl.Float64)
    me = pl.col("me_documental")
    casos = n.select("company_id", "ano_mes", "finalidade", "me_documental", serie.alias("mktcap_serie_v2"), fora.alias("classe_pn_fora_do_conjunto"),
                     pl.when((me > 0) & (serie > 0) & ((me / serie > lim) | (serie / me > lim))).then(pl.lit("serie_diverge")).alias("@s"),
                     pl.when((fora > 0) & ~pl.col("company_id").is_in(com_regra)).then(pl.lit("classe_pn_fora_do_conjunto_sem_regra")).alias("@f"))
    return (casos.with_columns(pl.concat_str("@s", "@f", separator="; ", ignore_nulls=True).replace("", None).alias("caso"))
            .filter(pl.col("caso").is_not_null()).drop("@s", "@f").sort("company_id", "ano_mes"))


CASOS_SCHEMA = {"company_id": pl.String, "ano_mes": pl.String, "finalidade": pl.String, "me_documental": pl.Float64, "mktcap_serie_v2": pl.Float64,
                "classe_pn_fora_do_conjunto": pl.Float64, "caso": pl.String, "erro_provado_depois": pl.Float64, "erro_provado_camada": pl.String}


def erro_provado_no_passado(tabela: pl.DataFrame, ultimo_mes_congelado: str, erro_provado: pl.DataFrame) -> pl.DataFrame:
    """As linhas do registro do erro provado (D5) nos meses congelados que a tabela não reflete. Pela D1 o passado não muda nesta execução: o registro
    vale na linha mensal congelada só pela sua última linha (na ordem do arquivo) de cada companhia e mês, cujo depois tem de ser o me_documental da
    tabela (vazio com vazio). Uma decisão nova da curadoria sobre um mês congelado, ou uma linha que a tabela não tem, não é aplicada nem ignorada em
    silêncio: vai para casos_para_curadoria.csv (erro_provado_congelado_nao_aplicado), e o manifest a conta."""
    u = _ym(ultimo_mes_congelado)
    reg = (erro_provado.with_row_index("@o").filter(pl.col("ano_mes") <= u).sort("@o").group_by("company_id", "ano_mes", maintain_order=True).last()
           .select("company_id", "ano_mes", pl.col("depois").cast(pl.Float64).alias("erro_provado_depois"), pl.col("camada").alias("erro_provado_camada")))
    mensal = tabela.filter((pl.col("finalidade") == "mensal") & (pl.col("ano_mes") <= u)).select("company_id", "ano_mes", "finalidade", "me_documental",
                                                                                                  pl.lit(True).alias("@tem"))
    j = reg.join(mensal, on=["company_id", "ano_mes"], how="left")
    falha = j.filter(pl.col("@tem").is_null() | _diferente(pl.col("erro_provado_depois"), pl.col("me_documental")))
    return falha.select(pl.col("company_id"), "ano_mes", pl.col("finalidade").fill_null("mensal"), "me_documental", pl.lit(None, pl.Float64).alias("mktcap_serie_v2"),
                        pl.lit(None, pl.Float64).alias("classe_pn_fora_do_conjunto"),
                        pl.when(pl.col("@tem").is_null()).then(pl.lit("erro_provado_congelado_sem_linha")).otherwise(pl.lit("erro_provado_congelado_nao_aplicado"))
                        .alias("caso"), "erro_provado_depois", "erro_provado_camada").cast(CASOS_SCHEMA).sort("company_id", "ano_mes")


def log_marca_mes_novo(tabela: pl.DataFrame, ultimo_mes_congelado: str, regras: dict) -> pl.DataFrame:
    """O log da marca das linhas do mês novo cujo me_documental mudou (regra b, TOLERANCIA_MARCA), no formato de log_marca: company_id, ano_mes,
    origem (mes_novo: e a correção) e mudanca. Só linhas decididas nesta execução: as congeladas já estão nos logs anteriores."""
    c = tabela.filter((pl.col("finalidade") == "mensal") & pl.col("correcao_mes_novo").is_not_null()
                       & (pl.col(ENTROU) == ultimo_mes_congelado))
    tol = regras["TOLERANCIA_MARCA"]
    mud = [not _igual(a, b, tol) for a, b in c.select("me_documental_antes_mes_novo", "me_documental").iter_rows()]
    c = c.filter(pl.Series(mud, dtype=pl.Boolean))
    return c.select("company_id", pl.col("ano_mes").cast(pl.String), (pl.lit("mes_novo:") + pl.col("correcao_mes_novo")).alias("origem"),
                    _mudanca_marca(pl.col("me_documental_antes_mes_novo"), pl.col("me_documental")).alias("mudanca")).sort("company_id", "ano_mes", "origem")


# --- fontes de C para meses novos (etapa 5, decisões D7 e D8) -----------------------------------------------------------------------------------
# O capital vem do FRE dos dados abertos da CVM, todos os anos de FRE_ANO_INICIAL ao corrente (em janeiro o FRE do ano novo ainda não existe, e a
# regra é o último documento entregue até a data); o patrimônio, do release pela camada de leitura, com a data de conhecimento até a. Os meses
# congelados não passam por aqui (D8): de 2021 ao último mês completo da vigente (2026-09 na de 03/12/2026) fica o teste já feito com os FREs até
# 2020, registrado como errata em PENDENCIAS (0o); o 2026-10 dela, incompleto, é substituído pela linha nova (D2) e passa por C com estas fontes.
# Os pacotes baixados são dados não confiáveis: só zipfile e csv os leem, sem extrair para o disco, e nada deles é executado.

FRE_URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/fre_cia_aberta_{ano}.zip"  # constante daqui: fora de config.py e de download.KINDS
FRE_ANO_INICIAL = 2010
FRE_REGISTRO = "fre_baixados.json"
FRE_ZIP = re.compile(r"fre_cia_aberta_(\d{4})\.zip")
FRE_INDICE_COLUNAS = ("ID_DOC", "CD_CVM", "DT_RECEB")
FRE_CAPITAL_COLUNAS = ("ID_Documento", "Tipo_Capital", "Valor_Capital", "Data_Autorizacao_Aprovacao")
CAPITAL_SCHEMA = {"company_id": pl.String, "entrega": pl.Date, "doc_capital": pl.String, "aprovacao": pl.Date, "capital": pl.Float64,
                  "arquivo_fre": pl.String, "sha256_fre": pl.String}
PATRIMONIO_SCHEMA = {"company_id": pl.String, "knowledge_date": pl.Date, "reference_date": pl.Date, "equity_total": pl.Float64, "conhecido_em": pl.Date}
TESTE_C_SCHEMA = {"company_id": pl.String, "ano_mes": pl.String, "finalidade": pl.String, "a": pl.Date, "me_documental": pl.Float64,
                  "entrega": pl.Date, "doc_capital": pl.String, "capital": pl.Float64, "arquivo_fre": pl.String, "sha256_fre": pl.String,
                  "reference_date": pl.Date, "conhecido_em": pl.Date, "equity_total": pl.Float64, "razao_capital": pl.Float64, "razao_pl": pl.Float64,
                  "teste": pl.String, "hit": pl.Boolean, "fator_provado": pl.Boolean}
SAIDA_TESTE_C = "teste_c_mes_novo.csv"


def _membros_fre(ano: int) -> tuple:
    return f"fre_cia_aberta_{ano}.csv", f"fre_cia_aberta_capital_social_{ano}.csv"


def _cabecalho(z: zipfile.ZipFile, nome: str) -> list:
    with z.open(nome) as h:
        linha = h.readline(65536).decode("latin1")
    return [c.strip().lstrip("﻿") for c in linha.rstrip("\r\n").split(";")]


def conferir_pacote_fre(caminho, ano: int) -> list:
    """Os problemas do pacote do FRE de ano (lista vazia: serve): ZIP legível com o índice e o quadro de capital social do ano e as colunas que
    capital_conhecido lê. Só abre o ZIP e lê a primeira linha de cada membro."""
    try:
        with zipfile.ZipFile(caminho) as z:
            nomes = set(z.namelist())
            problemas = [f"sem {m}" for m in _membros_fre(ano) if m not in nomes]
            if problemas:
                return problemas
            indice, capital = (_cabecalho(z, m) for m in _membros_fre(ano))
    except (zipfile.BadZipFile, OSError) as e:
        return [f"ZIP ilegível: {e}"]
    return ([f"índice sem a coluna {c}" for c in FRE_INDICE_COLUNAS if c not in indice]
            + [f"capital social sem a coluna {c}" for c in FRE_CAPITAL_COLUNAS if c not in capital])


def _validador_fre(ano: int):
    def validar(caminho) -> dict:
        problemas = conferir_pacote_fre(caminho, ano)
        return {"usable": not problemas, "status": "valid" if not problemas else "invalid", "issues": problemas}
    return validar


def baixar_fre(anos, pasta, downloader=None, hoje: Optional[date] = None, raiz: Optional[Path] = None) -> dict:
    """Baixa o FRE dos dados abertos da CVM (FRE_URL) de cada ano de anos para uma pasta nova, própria, e grava o registro (FRE_REGISTRO) com o
    sha256 de cada pacote. A pasta é uma safra: existente, é recusada, porque o pacote do ano corrente muda a cada dia e o registro tem de dizer
    qual versão foi lida. O ano corrente sem pacote (404, como em janeiro) fica registrado como ausente; outro ano sem pacote para a execução.
    Os pacotes são dados não confiáveis: este código só os grava e confere como ZIP; nada é extraído nem executado. downloader: o de
    marketdata.sources.base (o padrão, com a rede de config.yaml), ou um com o mesmo download_file nos testes. Uma pasta dentro do projeto (raiz)
    é recusada: dado não confiável fica fora dele."""
    hoje = hoje or date.today()
    anos = sorted({int(a) for a in anos})
    if not anos or anos[0] < FRE_ANO_INICIAL or anos[-1] > hoje.year:
        raise SystemExit(f"baixar_fre: anos de {FRE_ANO_INICIAL} a {hoje.year}, não {anos}")
    pasta = Path(pasta)
    raiz = Path(raiz or _raiz()).resolve()
    if pasta.resolve().is_relative_to(raiz):
        raise SystemExit(f"{pasta} fica dentro do projeto ({raiz}): o FRE baixado é dado não confiável e vai para uma pasta fora dele")
    if pasta.exists():
        raise SystemExit(f"{pasta} existe: cada download vai para uma pasta nova (o FRE do ano corrente muda e o registro diz qual versão foi lida)")
    if downloader is None:
        from marketdata.config import load_config
        from marketdata.sources.base import BaseDownloader

        rede = load_config().network
        downloader = BaseDownloader(timeout=rede.timeout, retries=rede.retries, backoff_factor=rede.backoff_factor, user_agent=rede.user_agent)
    parcial = _abrir_parcial(pasta)
    registro = {}
    for ano in anos:
        nome, url = f"fre_cia_aberta_{ano}.zip", FRE_URL.format(ano=ano)
        r = downloader.download_file(url, parcial / nome, force=True, is_zip=True, content_validator=_validador_fre(ano))
        if not r.success:
            if r.status_code == 404 and ano == hoje.year:
                registro[str(ano)] = {"url": url, "status": "ausente_404"}
                continue
            raise SystemExit(f"FRE {ano}: {r.error_message} ({url}); a pasta parcial {parcial} fica para conferência: apague-a só com autorização")
        problemas = conferir_pacote_fre(parcial / nome, ano)
        if problemas:
            raise SystemExit(f"FRE {ano}: {problemas}; a pasta parcial {parcial} fica para conferência")
        registro[str(ano)] = {"url": url, "status": "ok", "arquivo": nome, "bytes": (parcial / nome).stat().st_size,
                              "sha256": compute_file_sha256(parcial / nome)}
    out = {"fonte": FRE_URL, "baixado_em": hoje.isoformat(), "anos": registro,
           "nota": "dados não confiáveis: só leitura com zipfile e csv (marketdata/live/capitalizacao.py), nunca executar; um script avulso que os leia "
                   "roda com python -I, fora desta pasta"}
    _json(parcial / FRE_REGISTRO, out)
    parcial.rename(pasta)
    return out


def _arquivos_fre(fonte) -> list:
    """Os pacotes do FRE de fonte: uma pasta de baixar_fre (com o registro: cada sha256 é conferido, e só entram os anos ok), uma pasta sem
    registro (os fre_cia_aberta_<ano>.zip dela) ou uma lista de caminhos."""
    if isinstance(fonte, (list, tuple)):
        return [Path(p) for p in fonte]
    pasta = Path(fonte)
    reg = pasta / FRE_REGISTRO
    if not reg.is_file():
        return sorted(p for p in pasta.iterdir() if FRE_ZIP.fullmatch(p.name))
    anos = json.loads(reg.read_text("utf8"))["anos"]
    out = []
    for ano, e in sorted(anos.items()):
        if e["status"] != "ok":
            continue
        p = pasta / e["arquivo"]
        if not p.is_file() or compute_file_sha256(p) != e["sha256"]:
            raise SystemExit(f"FRE {ano}: {p} ausente ou com sha256 diferente do registro {FRE_REGISTRO}")
        out.append(p)
    return out


def _dia(texto: str) -> Optional[date]:
    try:
        return date.fromisoformat((texto or "").strip()[:10])
    except ValueError:
        return None


def ler_capital_fre(fonte) -> pl.DataFrame:
    """As posições de capital social dos pacotes do FRE (fonte: ver _arquivos_fre), como medir_limite.py.txt: o índice do pacote dá a companhia e a
    entrega (DT_RECEB) de cada documento; do quadro de capital social, o capital autorizado fica fora, e só entra valor maior que zero. Lido com
    csv em latin1 e separador ;, sem extrair o ZIP."""
    linhas = []
    for p in _arquivos_fre(fonte):
        m = FRE_ZIP.fullmatch(p.name)
        if not m:
            raise SystemExit(f"{p.name}: o nome do pacote tem de ser fre_cia_aberta_<ano>.zip")
        ano = int(m.group(1))
        problemas = conferir_pacote_fre(p, ano)
        if problemas:
            raise SystemExit(f"{p}: {problemas}")
        sha = compute_file_sha256(p)
        indice_nome, capital_nome = _membros_fre(ano)
        with zipfile.ZipFile(p) as z:
            with z.open(indice_nome) as h:
                idx = {r["ID_DOC"]: ("BR_CVM_" + r["CD_CVM"].strip().zfill(6), _dia(r["DT_RECEB"]))
                       for r in csv.DictReader(io.TextIOWrapper(h, "latin1"), delimiter=";")}
            with z.open(capital_nome) as h:
                for r in csv.DictReader(io.TextIOWrapper(h, "latin1"), delimiter=";"):
                    if r["ID_Documento"] not in idx or r["Tipo_Capital"] == "Capital Autorizado":
                        continue
                    try:
                        valor = float(r["Valor_Capital"] or 0)
                    except ValueError:
                        raise SystemExit(f"{p.name}: Valor_Capital {r['Valor_Capital']!r} do documento {r['ID_Documento']} não é número") from None
                    if valor > 0:
                        cid, entrega = idx[r["ID_Documento"]]
                        linhas.append((cid, entrega, r["ID_Documento"], _dia(r["Data_Autorizacao_Aprovacao"]), valor, p.name, sha))
    return pl.DataFrame(linhas, schema=CAPITAL_SCHEMA, orient="row")


def posicao_por_documento(capital: pl.DataFrame) -> pl.DataFrame:
    """Uma posição por documento, como medir_limite.py.txt: aprovação depois da entrega fica fora (aprovação vazia fica); vale a aprovação mais
    recente (a vazia vem antes de qualquer data) e, no empate, o maior valor. Dois documentos da mesma companhia entregues no mesmo dia: vale o de
    maior número (ID_DOC), que é o enviado por último; o script deixava esse empate à ordem da ordenação (escolha registrada na NOTA da etapa 5)."""
    k = capital.filter(pl.col("entrega").is_not_null() & (pl.col("aprovacao").is_null() | (pl.col("aprovacao") <= pl.col("entrega"))))
    k = (k.sort(["company_id", "doc_capital", "aprovacao", "capital"], nulls_last=False, maintain_order=True)
         .group_by(["company_id", "doc_capital"], maintain_order=True).last())
    return (k.with_columns(pl.col("doc_capital").cast(pl.Int64, strict=False).alias("@n")).sort(["company_id", "entrega", "@n", "doc_capital"])
            .group_by(["company_id", "entrega"], maintain_order=True).last().drop("@n").sort("company_id", "entrega"))


def _ate(ate, chaves: pl.DataFrame) -> pl.DataFrame:
    """ate como tabela (company_id, a): a própria tabela, ou uma data só, para todas as companhias de chaves."""
    if isinstance(ate, pl.DataFrame):
        if not {"company_id", "a"} <= set(ate.columns):
            raise SystemExit("ate: a tabela pede company_id e a")
        return ate.with_columns(pl.col("a").cast(pl.Date))
    dia = ate if isinstance(ate, date) else date.fromisoformat(str(ate))
    return chaves.select(pl.col("company_id").unique().sort()).with_columns(pl.lit(dia, pl.Date).alias("a"))


def _asof(esquerda: pl.DataFrame, direita: pl.DataFrame, chave: str) -> pl.DataFrame:
    """A última linha de direita, da mesma companhia, com chave até a (inclusive). As duas tabelas vão ordenadas pela data inteira, então o aviso
    do polars de que não confere a ordem dentro de cada companhia não se aplica."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Sortedness of columns cannot be checked")
        return esquerda.sort("a").join_asof(direita.sort(chave), left_on="a", right_on=chave, by="company_id", strategy="backward")


def capital_conhecido(fre_zips, ate) -> pl.DataFrame:
    """O capital social conhecido até a data a de cada linha de ate (tabela com company_id e a, ou uma data para todas as companhias), pela regra de
    medir_limite.py.txt: por documento, a aprovação mais recente, autorizado fora, aprovação até a entrega; vale o último documento entregue até a
    (nunca um entregue depois: sem informação do futuro). fre_zips: a fonte de ler_capital_fre, ou a tabela que ela devolve. Devolve ate com
    entrega, doc_capital, aprovacao, capital, arquivo_fre e sha256_fre (vazios quando nenhum documento tinha sido entregue)."""
    cap = fre_zips if isinstance(fre_zips, pl.DataFrame) else ler_capital_fre(fre_zips)
    docs = posicao_por_documento(cap.cast(CAPITAL_SCHEMA))
    t = _ate(ate, docs)
    out = _asof(t.with_row_index("@i"), docs.sort("entrega"), "entrega").sort("@i").drop("@i")
    if out.filter(pl.col("entrega") > pl.col("a")).height:
        raise SystemExit("capital_conhecido: documento entregue depois da data")  # trava contra informação do futuro
    return out


def _painel_do_release(release) -> tuple:
    """(nome, painel, conhecimento) do release: o nome de um release ou a pasta com release.json, pela camada de leitura
    (marketdata.fundamentals.release), ou um painel_fundamentos.parquet avulso (sem a tabela das células conhecidas depois da linha: só o teste de
    reprodução, que lê data/live/bloco8_3 como medir_limite.py)."""
    if str(release).endswith(".parquet"):
        return Path(release).as_posix(), Path(release), None
    from marketdata.fundamentals.release import Release, open_release

    r = release if isinstance(release, Release) else open_release(str(Path(release).resolve()) if Path(str(release)).is_dir() else str(release))
    conhecimento = r.path("knowledge") if "knowledge" in r.files else None
    return r.name, r.path("panel"), conhecimento


def _fonte_patrimonio(patrimonio, raiz: Path):
    """--patrimonio como _painel_do_release o lê: um parquet ou uma pasta (relativos à raiz do projeto), ou o nome de um release."""
    p = _caminho(patrimonio, raiz)
    return p if str(patrimonio).endswith(".parquet") or p.is_dir() else str(patrimonio)


def ler_patrimonio(release) -> pl.DataFrame:
    """O patrimônio líquido (equity_total) com data de conhecimento do painel do release (ver _painel_do_release). conhecido_em é a data da linha
    (knowledge_date) ou, quando a camada de leitura registra a célula como conhecida depois da linha (conhecimento_celulas), essa data."""
    nome, painel, conhecimento = _painel_do_release(release)
    p = (pl.read_parquet(painel, columns=["company_id", "knowledge_date", "reference_date", "equity_total"])
         .with_columns(pl.col(c).cast(pl.String).str.slice(0, 10).str.to_date(strict=False) for c in ("knowledge_date", "reference_date"))
         .filter(pl.col("equity_total").is_not_null() & pl.col("knowledge_date").is_not_null()))
    if conhecimento is not None:
        tarde = (pl.read_parquet(conhecimento).filter(pl.col("variable") == "equity_total")
                 .select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10).str.to_date(),
                         pl.col("known_from").cast(pl.String).str.slice(0, 10).str.to_date().alias("@tarde")))
        p = p.join(tarde, on=["company_id", "reference_date"], how="left")
    else:
        p = p.with_columns(pl.lit(None, pl.Date).alias("@tarde"))
    p = p.with_columns(pl.max_horizontal("knowledge_date", "@tarde").alias("conhecido_em")).drop("@tarde")
    return p.select(list(PATRIMONIO_SCHEMA)).cast(PATRIMONIO_SCHEMA)


def patrimonio_conhecido(release, ate) -> pl.DataFrame:
    """O patrimônio líquido conhecido até a data a de cada linha de ate (tabela com company_id e a, ou uma data), como medir_limite.py.txt: a linha do
    painel com a data de conhecimento mais recente até a (empate, a referência mais recente). Uma célula que a camada de leitura só conhece depois
    da linha (conhecido_em > a) não vale: fica a linha anterior. release: ver _painel_do_release, ou a tabela de ler_patrimonio. Devolve ate com
    knowledge_date, reference_date, equity_total e conhecido_em (vazios sem linha conhecida). O sinal não é julgado aqui: PL negativo volta como
    é, e parte_c_mes_novo o deixa fora do alcance."""
    p = release if isinstance(release, pl.DataFrame) else ler_patrimonio(release)
    p = p.cast(PATRIMONIO_SCHEMA).with_row_index("@o").sort(["company_id", "knowledge_date", "reference_date", "@o"])
    unico = p.group_by(["company_id", "knowledge_date"], maintain_order=True).last()
    t = _ate(ate, p)
    out = _asof(t.with_row_index("@i"), unico.drop("@o").sort("knowledge_date"), "knowledge_date").sort("@i")
    tarde = out.filter(pl.col("conhecido_em") > pl.col("a"))
    if tarde.height:  # raro (2 células na v17): refaz a escolha dessas linhas só com as células já conhecidas em a
        sub = []
        for r in tarde.select("@i", "company_id", "a").iter_rows(named=True):
            c = (p.filter((pl.col("company_id") == r["company_id"]) & (pl.col("knowledge_date") <= r["a"]) & (pl.col("conhecido_em") <= r["a"]))
                 .tail(1))
            sub.append({"@i": r["@i"]} | (c.drop("@o", "company_id").row(0, named=True) if c.height else
                                          {k: None for k in ("knowledge_date", "reference_date", "equity_total", "conhecido_em")}))
        troca = pl.DataFrame(sub, schema={"@i": pl.UInt32, **{k: v for k, v in PATRIMONIO_SCHEMA.items() if k != "company_id"}})
        out = out.update(troca, on="@i", include_nulls=True)
    out = out.drop("@i")
    if out.filter(pl.col("conhecido_em") > pl.col("a")).height:
        raise SystemExit("patrimonio_conhecido: patrimônio conhecido depois da data")  # trava contra informação do futuro
    return out


def parte_c_mes_novo(tabela: pl.DataFrame, ultimo_mes_congelado: str, capital, patrimonio, regras: dict, conferidos: dict):
    """A parte C nas linhas mensais novas (depois do mês congelado), com as fontes da D7: o valor de mercado mais de LIMITE_C vezes o capital social
    conhecido até a e mais de LIMITE_C vezes o patrimônio líquido conhecido até a, sem fator provado (conferidos.json), é preço em escala errada:
    fica NA (C:NA:escala_contradiz_capital). Sem capital, sem patrimônio ou com patrimônio não positivo, a linha fica fora do alcance do teste (o
    valor não muda; a causa vai em teste). capital: a tabela de ler_capital_fre; patrimonio: a de ler_patrimonio.
    Devolve (fix, teste): as decisões, no formato de decisoes_mes_novo, e uma linha por linha mensal nova com as fontes e a causa."""
    u, limite = _ym(ultimo_mes_congelado), regras["LIMITE_C"]
    fator = _chaves(conferidos, "fator_provado")
    novas = tabela.filter((pl.col("finalidade") == "mensal") & (pl.col("ano_mes") > u)).select(*KEY, "a", "me_documental")
    chaves = novas.select("company_id", "a").unique()
    cap = capital_conhecido(capital, chaves).select("company_id", "a", "entrega", "doc_capital", "capital", "arquivo_fre", "sha256_fre")
    pat = patrimonio_conhecido(patrimonio, chaves).select("company_id", "a", "reference_date", "conhecido_em", "equity_total")
    t = novas.join(cap, on=["company_id", "a"], how="left").join(pat, on=["company_id", "a"], how="left")
    me, c, e = pl.col("me_documental"), pl.col("capital"), pl.col("equity_total")
    teste = (pl.when(me.is_null() | (me <= 0)).then(pl.lit("sem_valor")).when(c.is_null()).then(pl.lit("fora_do_alcance:sem_capital"))
             .when(e.is_null()).then(pl.lit("fora_do_alcance:sem_patrimonio")).when(e <= 0).then(pl.lit("fora_do_alcance:patrimonio_nao_positivo"))
             .otherwise(pl.lit("testada")))
    provado = pl.Series([(a, b) in fator for a, b in t.select("company_id", "ano_mes").iter_rows()], dtype=pl.Boolean)
    t = t.with_columns(teste.alias("teste"), pl.when(me > 0).then(me / c).alias("razao_capital"), pl.when((me > 0) & (e > 0)).then(me / e).alias("razao_pl"),
                       provado.alias("fator_provado"))
    t = t.with_columns(((pl.col("teste") == "testada") & (pl.col("razao_capital") > limite) & (pl.col("razao_pl") > limite) & ~pl.col("fator_provado"))
                       .alias("hit")).select(list(TESTE_C_SCHEMA)).cast(TESTE_C_SCHEMA).sort(KEY)
    doc = pl.format("FRE {} entregue {} ({} | sha256 {}) | PL de referência {} conhecido {} | razões {} e {}", "doc_capital", "entrega", "arquivo_fre",
                    "sha256_fre", "reference_date", "conhecido_em", pl.col("razao_capital").round(3), pl.col("razao_pl").round(3))
    fix = t.filter("hit").select(*KEY, pl.col("me_documental").alias("@antes"), pl.lit(None, pl.Float64).alias("@depois"),
                                 pl.lit("C:NA:escala_contradiz_capital").alias("@correcao"), doc.alias("@documento"))
    return fix.cast(MES_NOVO_SCHEMA), t


def teste_c_contagens(teste: pl.DataFrame) -> dict:
    return {f"{k}|{h}": n for k, h, n in teste.group_by("teste", "hit").len().sort("teste", "hit").iter_rows()}


def conferir_fre_cobre(fre_capital, ate_max: date) -> dict:
    """A trava das fontes de C no mês novo: a pasta de baixar_fre tem o registro, todos os anos de FRE_ANO_INICIAL ao ano anterior ao da última
    data a (ok), o ano dessa data ok ou ausente (404: em janeiro o FRE do ano novo ainda não existe, e vale o último documento entregue até a, D7),
    e foi baixada depois dessa data (um pacote baixado antes não traz os documentos entregues entre o download e a). Devolve o registro."""
    reg_path = Path(fre_capital) / FRE_REGISTRO
    if not reg_path.is_file():
        raise SystemExit(f"--fre-capital: {fre_capital} sem {FRE_REGISTRO}; baixe com atualizar fre-capital")
    reg = json.loads(reg_path.read_text("utf8"))
    def aceito(a: int) -> bool:
        status = reg["anos"].get(str(a), {}).get("status")
        return status == "ok" or (a == ate_max.year and status == "ausente_404")

    faltam = [a for a in range(FRE_ANO_INICIAL, ate_max.year + 1) if not aceito(a)]
    if faltam:
        raise SystemExit(f"--fre-capital: sem o FRE dos anos {faltam} (de {FRE_ANO_INICIAL} ao ano da última data a, {ate_max})")
    if date.fromisoformat(reg["baixado_em"]) <= ate_max:
        raise SystemExit(f"--fre-capital: baixado em {reg['baixado_em']}, até a última data a ({ate_max}); baixe de novo depois dela")
    return reg


# --- leitura dos insumos e execução --------------------------------------------------------------------------------------------------------------

def _raiz() -> Path:
    from marketdata.fundamentals.release import project_root

    return project_root()


def _caminho(p, raiz: Path) -> Path:
    p = Path(p)
    # relativo: data/x ou versionado/x onde estiver (o rastreado mudou de data/ para versionado/ em 13/12/2026)
    return p if p.is_absolute() else localizar(p, raiz)


def _rel(p: Path, raiz: Path) -> str:
    p = Path(p).resolve()
    return p.relative_to(raiz.resolve()).as_posix() if p.is_relative_to(raiz.resolve()) else p.as_posix()


def _ler_csv(p: Path, **kw) -> pl.DataFrame:
    return pl.read_csv(p, **kw)


def calcular(base: pl.DataFrame, revisao: pl.DataFrame, fre_lido: list, fre_documentos: list, eventos: pl.DataFrame, emissores: pl.DataFrame,
             extremos: pl.DataFrame, auditoria: pl.DataFrame, regras: dict, conferidos: dict, insumos_sha256: Optional[dict] = None,
             esperado: Optional[dict] = None) -> dict:
    """A, depois B, depois C sobre a base (cada parte vê o resultado das anteriores), com a conferência do esperado. Devolve as saídas em memória:
    tabela, correcoes, c_nao_testadas, revisao_b_documento_seguinte, log_marca e recibo."""
    fix = normalizar(parte_a(base, revisao))
    cur = aplicar(base, fix)
    posicoes = posicoes_fre(unir(fre_lido, FRE_LIDO))
    fix_b, contagens_b = parte_b(cur, posicoes, unir(fre_documentos, FRE_DOCUMENTOS), eventos_b3(eventos, emissores, regras), regras, conferidos)
    fix = pl.concat([fix, fix_b])
    cur = aplicar(base, fix)
    fix_c, nao_testadas, teste_c = parte_c(cur, fix_b, posicoes, extremos, base, regras, conferidos)
    fix = pl.concat([fix, normalizar(fix_c)])  # C só toca linha que A e B não decidiram (trava de duplicidade em aplicar): o antes é o da origem
    cur = aplicar(base, fix)
    rec = recibo(fix, contagens_b, teste_c, insumos_sha256 or {})
    if esperado is not None:
        conferir_esperado(rec, esperado)
    return {"tabela": cur, "correcoes": registro(cur), "c_nao_testadas": nao_testadas, "revisao_b_documento_seguinte": revisao_documento_seguinte(cur),
            "log_marca": log_marca(cur, auditoria, regras), "recibo": rec}


def executar(rotulo: str, base, regras_pasta, esperado, saida, revisao=None, fre=None, eventos=None, extremos=None, log_auditoria=None,
             logs_anteriores=None, anterior=None, meses_cobertura=None, raiz: Optional[Path] = None, ultimo_mes_congelado=None, fre_capital=None,
             patrimonio=None, sem_teste_c=False) -> dict:
    """O subcomando atualizar capitalizacao: lê e confere os insumos, calcula, confere o esperado e a cobertura e grava a pasta de saída. Idempotente:
    uma pasta existente com as mesmas saídas é aceita; com outras, para. Devolve o manifest.

    Sem anterior, é a reprodução da capitalização única de 03/12/2026 (A, B e C sobre a base, conferidos pelo esperado). Com anterior (a tabela
    vigente), é o mês novo (executar_mes_novo): base é a linha-base nova do FF3, e esperado e os insumos de A, B e C não se aplicam; as fontes de C
    do mês novo são fre_capital e patrimonio (ou sem_teste_c, dito)."""
    raiz = Path(raiz or _raiz())
    if anterior is not None:
        sobra = [k for k, v in (("esperado", esperado), ("revisao", revisao), ("fre", fre), ("eventos", eventos), ("extremos", extremos),
                                ("log_auditoria", log_auditoria)) if v is not None]
        if sobra:
            raise SystemExit(f"com a tabela vigente (mês novo), {', '.join(sobra)} não se aplica: são insumos da reprodução de 03/12/2026")
        return executar_mes_novo(rotulo, base, anterior, regras_pasta, saida, ultimo_mes_congelado=ultimo_mes_congelado, meses_cobertura=meses_cobertura,
                                 logs_anteriores=logs_anteriores, raiz=raiz, fre_capital=fre_capital, patrimonio=patrimonio, sem_teste_c=sem_teste_c)
    if ultimo_mes_congelado is not None:
        raise SystemExit("o mês congelado só vale com a tabela vigente (--anterior)")
    if fre_capital is not None or patrimonio is not None or sem_teste_c:
        raise SystemExit("as fontes de C do mês novo (fre_capital, patrimonio, sem_teste_c) só valem com a tabela vigente (--anterior); a reprodução "
                         "usa casos_extremos.csv (D8)")
    if esperado is None:
        raise SystemExit("a reprodução pede o esperado (--esperado)")
    pad = INSUMOS_PADRAO
    regras_pasta = _caminho(regras_pasta, raiz)
    regras, conferidos = ler_regras(regras_pasta)
    esperado_path = _caminho(esperado, raiz)
    esp = json.loads(esperado_path.read_text("utf8"))
    fre_pastas = [_caminho(p, raiz) for p in (fre or pad["fre"])]
    ev_pasta = _caminho(eventos or pad["eventos"], raiz)
    arquivos = {"base": _caminho(base, raiz), "revisao": _caminho(revisao or pad["revisao"], raiz)}
    for i, p in enumerate(fre_pastas, 1):
        arquivos[f"fre_{i}_lido"], arquivos[f"fre_{i}_documentos"] = p / FRE_LIDO, p / FRE_DOCUMENTOS
    arquivos |= {"eventos": ev_pasta / EVENTOS_ARQUIVO, "emissores": ev_pasta / EMISSORES_ARQUIVO, "extremos": _caminho(extremos or pad["extremos"], raiz),
                 "log_auditoria": _caminho(log_auditoria or pad["log_auditoria"], raiz)}
    anteriores = [_caminho(p, raiz) for p in (pad["logs_anteriores"] if logs_anteriores is None else logs_anteriores)]
    faltam = [f"{k}: {p}" for k, p in arquivos.items() if not p.is_file()] + [f"log anterior: {p}" for p in anteriores if not p.is_file()]
    if faltam:
        raise SystemExit("insumo ausente: " + "; ".join(faltam))
    sha = {k: compute_file_sha256(p) for k, p in arquivos.items()}
    texto = {"infer_schema_length": 0}
    out = calcular(pl.read_parquet(arquivos["base"]), _ler_csv(arquivos["revisao"], **texto),
                   [_ler_csv(arquivos[f"fre_{i}_lido"], **texto) for i in range(1, len(fre_pastas) + 1)],
                   [_ler_csv(arquivos[f"fre_{i}_documentos"], **texto) for i in range(1, len(fre_pastas) + 1)],
                   pl.read_parquet(arquivos["eventos"]), pl.read_parquet(arquivos["emissores"]), _ler_csv(arquivos["extremos"], infer_schema_length=None),
                   _ler_csv(arquivos["log_auditoria"], **texto), regras, conferidos, sha, esp)
    tabela = out["tabela"]
    if not meses_cobertura:  # o último mês da própria tabela sempre tem linha: a trava só vale com o mês da formação dado por quem chama
        raise SystemExit("capitalizacao pede o mês da formação da trava de cobertura (--mes-cobertura AAAA-MM)")
    meses = list(meses_cobertura)
    cob = [cobertura(tabela, m) for m in meses]

    saida = _caminho(saida, raiz)
    parcial = _abrir_parcial(saida)
    tabela.write_parquet(parcial / SAIDA_TABELA, compression="zstd")
    out["correcoes"].write_csv(parcial / SAIDA_CORRECOES)
    out["c_nao_testadas"].write_csv(parcial / "c_nao_testadas.csv")
    out["revisao_b_documento_seguinte"].write_csv(parcial / "revisao_b_documento_seguinte.csv")
    (parcial / SAIDA_LOG).write_text(out["log_marca"].write_csv(), encoding="utf8", newline="")
    _json(parcial / "recibo.json", out["recibo"])
    _json(parcial / "cobertura.json", cob)
    log_novo = saida / SAIDA_LOG
    logs = [*anteriores, log_novo]
    _json(parcial / "logs_marca.json", {"nota": "os logs que FlagSources.live_capitalization lê, na ordem: os anteriores e o desta execução",
                                        "logs": [_rel(p, raiz) for p in logs],
                                        "sha256": {_rel(p, raiz): compute_file_sha256(p) for p in anteriores} | {_rel(log_novo, raiz): compute_file_sha256(parcial / SAIDA_LOG)}})
    saidas = sorted(p.name for p in parcial.iterdir())
    manifest = {"rotulo": rotulo, "partes": list(PARTES), "linhas": tabela.height, "decididas": out["correcoes"].height,
                "insumos": {k: {"caminho": _rel(p, raiz), "sha256": sha[k]} for k, p in arquivos.items()},
                "regras": {n: {"caminho": _rel(regras_pasta / n, raiz), "sha256": compute_file_sha256(regras_pasta / n)} for n in ("regras.json", "conferidos.json")},
                "esperado": {"caminho": _rel(esperado_path, raiz), "sha256": compute_file_sha256(esperado_path)},
                "por_parte_e_mudanca": {f"{c}|{k}": n for c, k, n in out["correcoes"].group_by("correcao_unica", "mudanca").len()
                                        .sort("correcao_unica", "mudanca").iter_rows()},
                "recibo_sha256": compute_file_sha256(parcial / "recibo.json"),
                "cobertura": [{k: v for k, v in c.items() if k != "somem"} | {"somem": len(c["somem"])} for c in cob],
                "saidas_sha256": {n: compute_file_sha256(parcial / n) for n in saidas},
                "saidas_sha256_dados": {SAIDA_TABELA: sha256_parquet_dados(parcial / SAIDA_TABELA)},
                "modo": "reproducao",
                "fora_desta_execucao": "reprodução de 03/12/2026: sem --anterior não há emenda do mês novo; fontes de C para meses novos (etapa 5 da pendência 0o)"}
    return _fechar(saida, parcial, manifest)


def _abrir_parcial(saida: Path) -> Path:
    parcial = saida.with_name(saida.name + ".parcial")
    if parcial.exists():
        raise SystemExit(f"{parcial} existe (execução interrompida): apague-a só com autorização do pesquisador e rode de novo")
    parcial.mkdir(parents=True)
    return parcial


def _fechar(saida: Path, parcial: Path, manifest: dict) -> dict:
    """Grava o manifest e troca a pasta parcial pela de saída; uma saída existente só é aceita com os mesmos arquivos."""
    _json(parcial / "manifest.json", manifest)
    if saida.exists():
        antes = {p.name: compute_file_sha256(p) for p in saida.iterdir() if p.is_file()}
        agora = {p.name: compute_file_sha256(p) for p in parcial.iterdir()}
        if antes != agora:
            raise SystemExit(f"{saida} existe com outras saídas; a execução nova ficou em {parcial} (compare e apague uma das duas com autorização)")
        shutil.rmtree(parcial)  # a pasta que esta execução acabou de criar, igual à existente
        return manifest | {"ja_gravado": True}
    parcial.rename(saida)
    return manifest


SAIDA_DIFERENCAS = "diferencas_passado.csv"
SAIDA_CORRECOES_MES_NOVO = "correcoes_mes_novo.csv"
SAIDA_CASOS = "casos_para_curadoria.csv"


def executar_mes_novo(rotulo: str, base, anterior, regras_pasta, saida, ultimo_mes_congelado=None, meses_cobertura=None, logs_anteriores=None,
                      raiz: Optional[Path] = None, fre_capital=None, patrimonio=None, sem_teste_c=False) -> dict:
    """O mês novo (etapa 4 da pendência 0o, decisões D1, D2, D3 e D5): emenda a linha-base nova (base) à tabela vigente (anterior) depois do mês
    congelado (dado, ou o último mês completo da vigente), aplica às linhas novas o erro provado do registro e as correções de estrutura, aponta os
    casos para a curadoria e confere a cobertura. A parte B tem escopo fixo no passado (D6) e não alcança mês novo. A parte C (etapa 5, D7) testa
    as linhas novas depois de A e da estrutura, com o capital dos FREs de fre_capital (a pasta de baixar_fre, conferida por conferir_fre_cobre) e
    o patrimônio do release patrimonio; uma linha que A ou a estrutura já decidiram e que C reprovaria para a execução (vai à curadoria). Sem as
    fontes, só com sem_teste_c dito, e o manifest registra que as linhas novas não passaram por C.

    Para também quando um mês de meses_cobertura (o mês da formação) não é completo na tabela de saída (D2).

    Saídas: a tabela, diferencas_passado.csv (nada aplicado no passado; as substituídas e as retiradas depois do congelado com aplicado verdadeiro),
    correcoes_mes_novo.csv, casos_para_curadoria.csv (só aponta: o detector nos meses novos e o erro provado de mês congelado que a tabela não
    reflete), teste_c_mes_novo.csv (com as fontes de C: as fontes e a causa de cada linha mensal nova), log_marca.csv (as linhas do mês novo cujo
    valor mudou), logs_marca.json, cobertura.json e manifest.json."""
    raiz = Path(raiz or _raiz())
    regras_pasta = _caminho(regras_pasta, raiz)
    regras, conferidos_tes = ler_regras(regras_pasta)
    estruturais = ler_estruturais(regras_pasta)
    erro_provado = ler_erro_provado(regras_pasta)
    datas_prova = ler_erro_provado_datas(regras_pasta, erro_provado, ler_erro_provado_dezembro(regras_pasta))
    arquivos = {"base": _caminho(base, raiz), "anterior": _caminho(anterior, raiz)}
    if logs_anteriores is None:  # os logs que a vigente já trazia: os da execução que a gravou, ou os da capitalização única
        vizinho = arquivos["anterior"].parent / "logs_marca.json"
        logs_anteriores = json.loads(vizinho.read_text("utf8"))["logs"] if vizinho.is_file() else INSUMOS_PADRAO["logs_anteriores"]
    anteriores = [_caminho(p, raiz) for p in logs_anteriores]
    faltam = [f"{k}: {p}" for k, p in arquivos.items() if not p.is_file()] + [f"log anterior: {p}" for p in anteriores if not p.is_file()]
    if faltam:
        raise SystemExit("insumo ausente: " + "; ".join(faltam))
    if not meses_cobertura:
        raise SystemExit("capitalizacao pede o mês da formação da trava de cobertura (--mes-cobertura AAAA-MM)")
    com_c = fre_capital is not None or patrimonio is not None
    if com_c == bool(sem_teste_c) or (com_c and (fre_capital is None or patrimonio is None)):
        raise SystemExit("mês novo: a parte C pede as duas fontes (--fre-capital e --patrimonio); sem elas, diga --sem-teste-c (o manifest registra)")
    sha = {k: compute_file_sha256(p) for k, p in arquivos.items()}
    sha_dados = {k: _sha256_dados_insumo(p) for k, p in arquivos.items()}
    vigente, nova = pl.read_parquet(arquivos["anterior"]), pl.read_parquet(arquivos["base"])
    derivado = ultimo_mes_congelado is None
    u = ultimo_mes_completo(vigente) if derivado else _ym(ultimo_mes_congelado)
    if not derivado and u > ultimo_mes_completo(vigente):
        raise SystemExit(f"o mês congelado {u} é posterior ao último mês completo da tabela vigente ({ultimo_mes_completo(vigente)})")
    if not derivado and u < ultimo_mes_completo(vigente):  # as linhas completas depois de u seriam trocadas pela linha-base nova
        marcas = [c for c in ("correcao_unica", "correcao_mes_novo") if c in vigente.columns]
        perdidas = vigente.filter((pl.col("ano_mes") > u) & (pl.col("ano_mes") <= ultimo_mes_completo(vigente))
                                  & pl.any_horizontal([pl.col(c).is_not_null() for c in marcas] or [pl.lit(False)]))
        if perdidas.height:  # as decisões de B e de C dessas linhas não estão no registro do erro provado e se perderiam
            raise SystemExit(f"o mês congelado {u} é anterior ao último mês completo da vigente ({ultimo_mes_completo(vigente)}), e {perdidas.height} "
                             f"linhas vigentes depois dele têm correção ({perdidas.select('company_id', 'ano_mes').head(5).rows()}...); "
                             "a troca perderia as decisões que não estão no registro: congele até o último mês completo")
    emendada, dif = emendar(vigente, nova, u, regras)
    try:  # a sequência de documentos vem da tabela emendada; só as linhas novas são conferidas
        tes_resolvida = conferir_tesouraria_escala(emendada, erro_provado, conferidos_tes, u)
    except TesourariaEscalaSuspeita as e:
        raise SystemExit(f"{e.code} (lista completa em {_gravar_tesouraria_suspeita(_caminho(saida, raiz), e.lista)})") from None
    decisoes = decisoes_mes_novo(emendada, u, erro_provado, estruturais)
    tabela = aplicar_mes_novo(emendada, decisoes)
    fontes_c, teste_c = {}, None
    if com_c:
        _, conferidos = ler_regras(regras_pasta)
        fre_pasta = _caminho(fre_capital, raiz)
        a_max = tabela.filter((pl.col("finalidade") == "mensal") & (pl.col("ano_mes") > u))["a"].max()
        reg_fre = conferir_fre_cobre(fre_pasta, a_max)
        fonte_pl = _fonte_patrimonio(patrimonio, raiz)
        nome_pl, painel, conhecimento = _painel_do_release(fonte_pl)
        fix_c, teste_c = parte_c_mes_novo(tabela, u, ler_capital_fre(fre_pasta), ler_patrimonio(fonte_pl), regras, conferidos)
        ja = fix_c.join(decisoes.select(KEY), on=KEY, how="semi")
        if ja.height:
            raise SystemExit(f"parte C reprova linhas que o erro provado ou a estrutura já decidiram: {ja.select('company_id', 'ano_mes').rows()}; vão à curadoria")
        decisoes = pl.concat([decisoes, fix_c])
        tabela = aplicar_mes_novo(emendada, decisoes)
        fontes_c = {"fre_capital": {"caminho": _rel(fre_pasta / FRE_REGISTRO, raiz), "sha256": compute_file_sha256(fre_pasta / FRE_REGISTRO),
                                    "baixado_em": reg_fre["baixado_em"], "anos": {a: e.get("sha256", e["status"]) for a, e in reg_fre["anos"].items()},
                                    "anos_ausentes_aceitos": sorted(a for a, e in reg_fre["anos"].items() if e["status"] == "ausente_404")},
                    "patrimonio": {"release": nome_pl, "painel": _rel(painel, raiz), "sha256": compute_file_sha256(painel),
                                   "conhecimento": None if conhecimento is None else _rel(conhecimento, raiz)}}
    tabela = marcar_data_prova(tabela, datas_prova, "correcao_mes_novo", depois_de=u)  # decisão de 13/12/2026: a linha nova corrigida leva a data
    congeladas = vigente.filter(pl.col("ano_mes") <= u)
    if not tabela.filter(pl.col("ano_mes") <= u).select(vigente.columns).equals(congeladas, null_equal=True):
        raise SystemExit("linha de mês congelado diferente da tabela vigente")  # trava da D1: o passado não muda
    passado_reg = erro_provado_no_passado(tabela, u, erro_provado)
    futuro_reg = erro_provado_ainda_nao_aplicavel(tabela, u, erro_provado)
    casos = pl.concat([passado_reg, apontar(tabela, u, estruturais, regras)], how="diagonal").select(list(CASOS_SCHEMA)).cast(CASOS_SCHEMA)  # só listas
    cob = [cobertura(tabela, m) for m in meses_cobertura]
    correcoes = (tabela.filter(pl.col("correcao_mes_novo").is_not_null() & (pl.col(ENTROU) == u))
                 .select(*KEY, "d", "a", pl.col("me_documental_antes_mes_novo").alias("antes"), pl.col("me_documental").alias("depois"),
                         pl.col("correcao_mes_novo").alias("correcao"), mudanca(pl.col("me_documental_antes_mes_novo"), pl.col("me_documental")).alias("mudanca"),
                         pl.col("documento_mes_novo").alias("documento")).sort("company_id", "ano_mes"))
    completos = meses_completos(tabela)
    incompletos = [m for m in meses_cobertura if not completos.get(m)]
    if incompletos:  # D2: mês incompleto não conta; a formação leria um preço que não é o do fim do mês
        raise SystemExit(f"cobertura: o mês da formação {incompletos} não é mês completo na tabela de saída (o preço d não é do último pregão da B3); "
                         "rode o FF3 depois do fim do mês")

    saida = _caminho(saida, raiz)
    parcial = _abrir_parcial(saida)
    tabela.write_parquet(parcial / SAIDA_TABELA, compression="zstd")
    dif.write_csv(parcial / SAIDA_DIFERENCAS)
    correcoes.write_csv(parcial / SAIDA_CORRECOES_MES_NOVO)
    casos.write_csv(parcial / SAIDA_CASOS)
    if teste_c is not None:
        teste_c.write_csv(parcial / SAIDA_TESTE_C)
    (parcial / SAIDA_LOG).write_text(log_marca_mes_novo(tabela, u, regras).write_csv(), encoding="utf8", newline="")
    _json(parcial / "cobertura.json", cob)
    log_novo = saida / SAIDA_LOG
    _json(parcial / "logs_marca.json", {"nota": "os logs que FlagSources.live_capitalization lê, na ordem: os anteriores e o desta execução",
                                        "logs": [_rel(p, raiz) for p in [*anteriores, log_novo]],
                                        "sha256": {_rel(p, raiz): compute_file_sha256(p) for p in anteriores} | {_rel(log_novo, raiz): compute_file_sha256(parcial / SAIDA_LOG)}})
    saidas = sorted(p.name for p in parcial.iterdir())
    regras_arquivos = ("regras.json", "conferidos.json", ESTRUTURAIS, ERRO_PROVADO, ERRO_PROVADO_DATAS)
    manifest = {"rotulo": rotulo, "modo": "mes_novo", "ultimo_mes_congelado": u, "ultimo_mes_congelado_derivado": derivado,
                "linhas": tabela.height, "congeladas": congeladas.height, "novas": tabela.height - congeladas.height,
                "insumos": {k: {"caminho": _rel(p, raiz), "sha256": sha[k]} | sha_dados[k] for k, p in arquivos.items()},
                "regras": {n: {"caminho": _rel(regras_pasta / n, raiz), "sha256": compute_file_sha256(regras_pasta / n)} for n in regras_arquivos},
                "diferencas_por_tipo": {k: n for k, n in dif.group_by("tipo").len().sort("tipo").iter_rows()},
                "correcoes_por_tipo_e_mudanca": {f"{c}|{k}": n for c, k, n in correcoes.group_by("correcao", "mudanca").len().sort("correcao", "mudanca").iter_rows()},
                "retiradas_sem_linha_nova": dif.filter(pl.col("tipo") == "retirada_sem_linha_nova").height,
                "casos_para_curadoria": casos.height,
                "erro_provado_congelado_nao_aplicado": passado_reg.height,
                "tesouraria_escala_resolvida": _contagem_tesouraria(tes_resolvida),
                "erro_provado_ainda_nao_aplicavel": {"ultimo_mes_da_base": _ultimo_mes_da_base(tabela, u), "linhas": futuro_reg.height,
                                                     "lista": [list(r) for r in futuro_reg.iter_rows()],
                                                     "regra": "linha do registro de mês posterior ao último mês da linha-base nova: vale quando a base "
                                                              "chegar ao mês dela; não é erro"},
                "meses_incompletos_na_saida": [m for m, ok in completos.items() if not ok],
                "cobertura": [{k: v for k, v in c.items() if k != "somem"} | {"somem": len(c["somem"])} for c in cob],
                "teste_c": ({"limite": regras["LIMITE_C"], "fontes": fontes_c, "por_teste_e_hit": teste_c_contagens(teste_c)} if teste_c is not None else
                            {"nao_rodou": "sem_teste_c dito por quem chamou: as linhas novas não passaram pela parte C"}),
                "saidas_sha256": {n: compute_file_sha256(parcial / n) for n in saidas},
                "saidas_sha256_dados": {SAIDA_TABELA: sha256_parquet_dados(parcial / SAIDA_TABELA)},
                "fora_desta_execucao": "a parte B tem escopo fixo no passado (D6); os meses congelados ficam com o teste C já feito (FREs até 2020, D8)"}
    return _fechar(saida, parcial, manifest)


# --- base inteira (decisão do pesquisador de 07/12/2026: refazer a base inteira, nada congelado) -------------------------------------------------
# A linha-base nova do FF3 cobre todos os meses, e as regras valem em todos eles, de uma vez, iguais para todas as companhias. Ordem (cada passo vê
# o resultado dos anteriores, e uma linha é decidida uma vez só):
#   1. erro provado (D5, erro_provado.csv), toda linha cujo mês a base traz: o valor da base igual ao antes aplica o depois; igual ao depois, a base
#      já traz a correção e a linha só é listada (erro_provado_ja_na_base); num terceiro valor, vale o desfecho lido em
#      erro_provado_contra_base.csv ("O documento mais novo na data"); sem ele, ou com a companhia e o mês fora da base, é divergência:
#      a execução grava a lista ao lado da saída e para (ERRO_PROVADO_DIVERGENTE). A linha de mês depois do fim da base ainda não se aplica;
#   2. estrutura (D3, estruturais.json), nas linhas mensais e dezembro_formacao sem erro provado e com a >= entrega do documento que prova a
#      estrutura (o campo entrega, obrigatório aqui; na dezembro_formacao, ver _vigencia); antes dela, a linha que já mostra a estrutura vai para a curadoria (estrutura_antes_da_prova), sem mudar valor;
#   3. B (D6, ESCOPO_B fixo), o recuo pelo FRE nas linhas mensais ainda vazias dos meses de ESCOPO_B, com os FREs lidos de 03/12/2026;
#   4. C (D7, com as fontes da etapa 5 em todos os meses: resolve a errata da D8), nas linhas com valor: as duas razões acima de LIMITE_C ficam NA;
#      uma linha já decidida em 1 a 3 que C reprovaria para a execução (vai à curadoria).
# Nada disso muda valor publicado: é a regra da próxima rodada inteira.

ERRO_PROVADO_DIVERGENTE = "parar"  # decisão do pesquisador de 08/12/2026 ("Parar e listar para curadoria"); a única implementada
INICIO = "1900-01"  # o "mês congelado" da base inteira: nenhum
REGISTRO_BASE_INTEIRA = ["me_documental_linha_base", "correcao_base_inteira", "documento_base_inteira"]
BI_SCHEMA = MES_NOVO_SCHEMA
COLUNAS_DE_CORRECAO = [c for par in CAMADAS_TABELA for c in par] + RECORD + REGISTRO_MES_NOVO + REGISTRO_BASE_INTEIRA + [ENTROU] + COLUNAS_DATA_PROVA
SAIDA_CORRECOES_BASE_INTEIRA = "correcoes_base_inteira.csv"
SAIDA_TESTE_C_BASE_INTEIRA = "teste_c_base_inteira.csv"
SAIDA_DIFERENCAS_VIGENTE = "diferencas_vigente.csv"
SAIDA_LIQUIDEZ = "liquidez_classe.csv"
SAIDA_LIQUIDEZ_GIRO = "liquidez_giro.csv"  # o giro de 12 meses de cada linha, julgada ou não, com o motivo
SAIDA_LIQUIDEZ_SERIES = "liquidez_classe_series.csv"
SAIDA_ERRO_PROVADO_JA = "erro_provado_ja_na_base.csv"
DIVERGENCIA_SCHEMA = {"company_id": pl.String, "ano_mes": pl.String, "camada": pl.String, "antes": pl.Float64, "depois": pl.Float64,
                      "me_linha_base": pl.Float64, "caso": pl.String}


# o registro contra a FF3 nova (pesquisador, 24/12/2026, cartão "O documento mais novo na data"): na linha em que a base dá um terceiro valor, vale a
# quantidade do documento mais recente entregue até a data da linha, seja da base ou da prova antiga. Cada linha fica escrita aqui, com o valor da base que foi
# lido, o documento e o motivo; a linha que não está na lista, ou cuja base mudou desde a leitura, continua parando a execução (ERRO_PROVADO_DIVERGENTE).
ERRO_PROVADO_CONTRA_BASE = "erro_provado_contra_base.csv"
CONTRA_BASE_COLUNAS = ["company_id", "ano_mes", "finalidade", "me_linha_base", "vale", "causa", "documento", "data_documento", "motivo"]
VALE_BASE, VALE_REGISTRO, VALE_ESTRUTURA = "linha_base", "registro", "estrutura"
CAUSAS_CONTRA_BASE = {
    VALE_BASE: ("arredondamento",  # a mesma quantidade, até ARREDONDAMENTO
                "documento_mais_novo",  # o documento da base não é mais antigo que o da prova
                "prova_depois_da_data",  # o documento da prova chegou depois da data da linha, e a base já lê certo o que havia
                "prova_incompleta"),  # a prova corrigiu só uma parte da linha, ou a conta dela erra; a base corrige o resto (o motivo diz qual)
    VALE_REGISTRO: ("documento_mais_novo",  # o documento da prova é mais recente que o da base
                    "leitura_da_base",  # a base lê errado o documento que usa (escala, classe, preço pela unit)
                    "base_vazia"),
    VALE_ESTRUTURA: ("estrutura",)}  # a base já tem a quantidade certa, e falta a regra de estruturais.json, que o passo 2 aplica
ARREDONDAMENTO = 1e-4


def data_da_linha(ano_mes: str, finalidade: str) -> str:
    """O último dia em que um documento ainda conta para a linha: o fim do mês, ou 30 de junho do ano seguinte na dezembro_formacao, que entra na formação de junho."""
    ano, mes = map(int, ano_mes.split("-"))
    return f"{ano + 1}-06-30" if finalidade == "dezembro_formacao" else f"{ano}-{mes:02d}-{calendar.monthrange(ano, mes)[1]}"


def ler_contra_base(pasta, erro_provado: pl.DataFrame, erro_provado_dezembro: pl.DataFrame, datas: pl.DataFrame) -> pl.DataFrame:
    """erro_provado_contra_base.csv (opcional): o desfecho, lido um a um, das linhas em que o registro e a FF3 nova diferem. Confere o que dá para conferir sem a
    base: a linha está no registro, a causa é uma das listadas, o arredondamento cabe em ARREDONDAMENTO e as datas dão razão a quem vale."""
    vazio = pl.DataFrame(schema={c: pl.String for c in CONTRA_BASE_COLUNAS} | {"me_linha_base": pl.Float64})
    caminho = Path(pasta) / ERRO_PROVADO_CONTRA_BASE
    if not caminho.is_file():
        return vazio
    lista = pl.read_csv(caminho, infer_schema_length=0)
    if lista.columns != CONTRA_BASE_COLUNAS:
        raise SystemExit(f"{ERRO_PROVADO_CONTRA_BASE}: colunas {lista.columns}, esperado {CONTRA_BASE_COLUNAS}")
    lista = lista.with_columns(pl.col("me_linha_base").cast(pl.Float64))
    if lista.select(KEY).is_duplicated().any():
        raise SystemExit(f"{ERRO_PROVADO_CONTRA_BASE}: linha repetida (companhia, mês e finalidade)")
    ultimo, prova = {}, {}
    for arquivo, finalidade, reg in ((ERRO_PROVADO, "mensal", erro_provado), (ERRO_PROVADO_DEZEMBRO, "dezembro_formacao", erro_provado_dezembro)):
        quando = {(c, m, camada): d for c, m, camada, d in datas.filter(pl.col("arquivo") == arquivo).select("company_id", "ano_mes", "camada", "data_prova").iter_rows()}
        for linhas in _cadeias(reg.with_row_index("@o").with_columns(pl.col("antes", "depois").cast(pl.Float64))):
            x = linhas[-1]
            ultimo[(x["company_id"], x["ano_mes"], finalidade)] = x["depois"]
            prova[(x["company_id"], x["ano_mes"], finalidade)] = quando[(x["company_id"], x["ano_mes"], x["camada"])]
    erros = []
    for x in lista.iter_rows(named=True):
        chave, vale, causa = (x["company_id"], x["ano_mes"], x["finalidade"]), x["vale"], x["causa"]
        fim, data = data_da_linha(x["ano_mes"], x["finalidade"]), x["data_documento"] or ""
        if chave not in ultimo:
            erros.append(f"{chave}: fora do registro")
        elif causa not in CAUSAS_CONTRA_BASE.get(vale, ()):
            erros.append(f"{chave}: {vale} por {causa} não é um desfecho")
        elif not (x["motivo"] or "").strip() or not (x["documento"] or "").strip():
            erros.append(f"{chave}: sem documento ou motivo")
        elif causa != "base_vazia" and x["me_linha_base"] is None or causa == "base_vazia" and x["me_linha_base"] is not None:
            erros.append(f"{chave}: {causa} com a base em {x['me_linha_base']}")
        elif causa == "arredondamento" and (ultimo[chave] is None or not math.isclose(x["me_linha_base"], ultimo[chave], rel_tol=ARREDONDAMENTO)):
            erros.append(f"{chave}: a diferença passa do arredondamento")
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", data):
            erros.append(f"{chave}: data_documento {data!r}")
        elif vale == VALE_BASE and causa != "arredondamento" and data > fim:
            erros.append(f"{chave}: o documento da base ({data}) chegou depois da data da linha")
        elif causa == "documento_mais_novo" and not (data >= prova[chave] if vale == VALE_BASE else data <= prova[chave] <= fim):
            erros.append(f"{chave}: {vale} pelo documento mais novo, com o da base de {data} e a prova de {prova[chave]}")
        elif causa == "prova_depois_da_data" and prova[chave] <= fim:
            erros.append(f"{chave}: a prova é de {prova[chave]}, e não depois da data da linha")
    if erros:
        raise SystemExit(f"{ERRO_PROVADO_CONTRA_BASE}: {len(erros)} linhas: " + "; ".join(erros[:10]))
    return lista


def contagem_contra_base(lista: pl.DataFrame, base: pl.DataFrame) -> dict:
    """Para o manifest: as linhas por desfecho e causa, e as que a base já não tem no valor lido (o desfecho não se aplica: a base mudou desde a leitura)."""
    j = lista.join(base.select(*KEY, pl.col("me_documental").cast(pl.Float64)), on=KEY, how="left")
    mudou = [f"{x['company_id']} {x['ano_mes']} {x['finalidade']}" for x in j.iter_rows(named=True) if not _igual(x["me_linha_base"], x["me_documental"], TOL)]
    return {"linhas": lista.height, "por_desfecho": {f"{v}|{c}": n for v, c, n in lista.group_by("vale", "causa").len().sort("vale", "causa").iter_rows()},
            "base_mudou_desde_a_leitura": mudou}


CAMADAS_ORDEM = ("correcao_v12_3", "correcao_v15", "correcao_v15_3", "correcao_v17", "correcao_bloco8", "correcao_auditoria", "unica_A")


def _cadeias(reg: pl.DataFrame) -> list:
    """As linhas do registro por companhia e mês, como cadeias: a ordem é a das camadas (CAMADAS_ORDEM, as históricas; depois, as novas na ordem do
    arquivo), e cada antes tem de ser o depois da anterior (a camada seguinte corrigiu a tabela já corrigida). Cadeia quebrada para."""
    ordem = {c: i for i, c in enumerate(CAMADAS_ORDEM)}
    out = []
    for (cid, mes), g in reg.group_by("company_id", "ano_mes", maintain_order=True):
        linhas = sorted(g.iter_rows(named=True), key=lambda x: (ordem.get(x["camada"], len(ordem)), x["@o"]))
        for x, y in zip(linhas, linhas[1:]):
            if _igual(x["depois"], y["antes"], TOL) is False:
                raise SystemExit(f"{ERRO_PROVADO}: {cid} {mes}: o antes da camada {y['camada']} não é o depois da {x['camada']} (cadeia quebrada)")
        out.append(linhas)
    return out


def erro_provado_base_inteira(tabela: pl.DataFrame, erro_provado: pl.DataFrame, finalidade: str = "mensal", contra_base: Optional[pl.DataFrame] = None):
    """O registro do erro provado contra a linha-base nova inteira (passo 1). As linhas da mesma companhia e mês formam uma cadeia (_cadeias): a base
    igual a um antes da cadeia: vale o último depois a partir dali; senão, igual ao último depois, já traz a correção (só lista); outro valor, ou sem a
    linha na base, é divergência (decisão de 08/12/2026: para, com a lista). Devolve (fix, ja_na_base, divergentes, ainda_nao_aplicavel).
    finalidade: as linhas da base que o registro corrige; "dezembro_formacao" com erro_provado_dezembro.csv (o caso diz a finalidade).
    contra_base (ler_contra_base): o desfecho lido da linha que daria divergência, só enquanto a base tiver o valor lido; onde vale a base ou a estrutura, a linha
    fica com o valor da base e segue para os passos seguintes, e o caso diz (vale_a_linha_base, vale_a_estrutura)."""
    mensal = tabela.filter(pl.col("finalidade") == "mensal")
    fim = mensal["ano_mes"].max()
    reg = erro_provado.with_row_index("@o").with_columns(pl.col("antes", "depois").cast(pl.Float64))
    futuro = reg.filter(pl.col("ano_mes") > fim).select("company_id", "ano_mes", "camada").sort("company_id", "ano_mes", "camada")
    linhas_base = tabela.filter(pl.col("finalidade") == finalidade)
    base = {(c, m): v for c, m, v in linhas_base.select("company_id", "ano_mes", pl.col("me_documental").cast(pl.Float64)).iter_rows()}
    rotulo = "" if finalidade == "mensal" else finalidade + ":"
    lido = {} if contra_base is None else {(x["company_id"], x["ano_mes"]): x for x in contra_base.filter(pl.col("finalidade") == finalidade).iter_rows(named=True)}
    fix, ja, div = [], [], []
    for linhas in _cadeias(reg.filter(pl.col("ano_mes") <= fim)):
        cid, mes, ultimo = linhas[0]["company_id"], linhas[0]["ano_mes"], linhas[-1]
        camadas = "+".join(x["camada"] for x in linhas)
        reg_linha = {"company_id": cid, "ano_mes": mes, "camada": camadas, "antes": linhas[0]["antes"], "depois": ultimo["depois"]}
        if (cid, mes) not in base:
            div.append(reg_linha | {"me_linha_base": None, "caso": rotulo + "sem_linha_na_base"})
            continue
        v = base[(cid, mes)]
        k = next((i for i, x in enumerate(linhas) if _igual(v, x["antes"], TOL)), None)  # o antes vence: a linha nula que continua nula é decidida
        if k is None and _igual(v, ultimo["depois"], TOL):
            ja.append(reg_linha | {"me_linha_base": v, "caso": rotulo + "ja_na_base"})
            continue
        desfecho = lido.get((cid, mes)) if k is None else None
        if desfecho is not None and _igual(v, desfecho["me_linha_base"], TOL):
            if desfecho["vale"] != VALE_REGISTRO:
                ja.append(reg_linha | {"me_linha_base": v, "caso": f"{rotulo}vale_a_{desfecho['vale']}"})
                continue
            k = 0
        if k is None:
            div.append(reg_linha | {"me_linha_base": v, "caso": rotulo + "valor_da_base_nao_e_antes_nem_depois"})
            continue
        resto = linhas[k:]
        fix.append({"company_id": cid, "ano_mes": mes, "finalidade": finalidade, "@antes": v, "@depois": ultimo["depois"],
                    "@correcao": "A:" + rotulo + "erro_provado:" + "+".join(x["camada"] for x in resto),
                    "@documento": " || ".join(f"{x['documento']} | sha256 {x['sha256'] or ''}" for x in resto)})
    return (pl.DataFrame(fix, schema=BI_SCHEMA), pl.DataFrame(ja, schema=DIVERGENCIA_SCHEMA), pl.DataFrame(div, schema=DIVERGENCIA_SCHEMA), futuro)


DEZEMBRO_HERDA_MENSAL = True  # decisão do pesquisador de 11/12/2026, cartão "Herdar quando o valor é igual": a prova mensal vale para a dezembro igual ao antes


def dezembro_herda_mensal(tabela: pl.DataFrame, erro_provado: pl.DataFrame, ja_decididas: set = frozenset()) -> pl.DataFrame:
    """A prova do registro mensal (erro_provado.csv) aplicada à linha dezembro_formacao do mesmo mês, só quando ela tem exatamente um antes da
    cadeia (a mesma quantidade e o mesmo preço errados, portanto o mesmo documento prova). A linha diferente do antes e do depois não herda: vai
    ao registro de dezembro com prova própria. ja_decididas: as linhas de dezembro que erro_provado_dezembro.csv já decide, que vencem."""
    fix, _, _, _ = erro_provado_base_inteira(tabela, erro_provado, "dezembro_formacao")
    fix = fix.filter(~pl.struct("company_id", "ano_mes").map_elements(lambda s: (s["company_id"], s["ano_mes"]) in ja_decididas, return_dtype=pl.Boolean))
    return fix.with_columns(pl.col("@correcao").str.replace("A:dezembro_formacao:", "A:dezembro_formacao:herdado_da_mensal:", literal=True))


def estruturais_base_inteira(tabela: pl.DataFrame, estruturais: dict, decididas: set, precos: Optional[dict] = None):
    """As correções de estrutura e as pendentes (passo 2) em todos os meses, nas linhas mensais e nas dezembro_formacao: cada entrada só vale nas
    linhas com a >= entrega (o documento que a prova já estava entregue); a estrutura tem ainda de estar em vigor em d, quando a linha não a
    mostra ou a entrada diz a vigencia (_vigencia). decididas: as chaves KEY (com a finalidade) que o erro provado já decidiu. Devolve (fix, antes_da_prova): as decisões e as linhas de companhia com regra anteriores à entrega cuja linha
    já mostra a estrutura (a classe fora do conjunto com quantidade, na classe_a_somar; a quantidade lida, na escala_classe), que vão à curadoria, com as de dezembro que não mostram mais a estrutura terminada até a
    (FIM_ENTRE_D_E_A) e as dos direitos econômicos sem a classe do preço (SEM_CLASSE_DO_PRECO)."""
    rows, antes = [], []
    linhas = tabela.filter(pl.col("finalidade").is_in(["mensal", DEZEMBRO]))
    for lista in ("regras", "pendentes"):
        for e in estruturais[lista]:
            if "entrega" not in e:
                raise SystemExit(f"{ESTRUTURAIS}: {e['company_id']} sem entrega (a data de entrega do documento que prova a estrutura); a base inteira "
                                 "só aplica a regra depois dela")
            entrega = date.fromisoformat(e["entrega"])
            for r in linhas.filter(pl.col("company_id") == e["company_id"]).sort("finalidade", "ano_mes", descending=[True, False]).iter_rows(named=True):
                if tuple(r[k] for k in KEY) in decididas:
                    continue
                vigencia = _vigencia(r, e)
                if vigencia is not None and r["d"] < vigencia and "vigencia" in e:
                    continue  # o documento diz que a estrutura ainda não existia em d
                sem_vigencia = r["a"] >= entrega and vigencia is not None and r["d"] < vigencia
                if r["a"] < entrega or sem_vigencia:  # sem prova: a linha que a regra mudaria só vai à curadoria, também a sem valor
                    if e.get("regra") is not None:
                        try:
                            depois, causa = _estrutura(r, e, precos)
                        except SystemExit:  # a linha não mostra a estrutura
                            depois, causa = None, None
                        if causa and depois is not None:
                            antes.append({k: r[k] for k in KEY} | {"me_documental": r["me_documental"], "caso": "estrutura_sem_vigencia_provada" if sem_vigencia else "estrutura_antes_da_prova",
                                                                  "entrega_da_prova": entrega})
                    continue
                if lista == "regras":
                    depois, causa = _estrutura(r, e, precos)
                    if causa in CASOS_DA_LINHA:
                        antes.append({k: r[k] for k in KEY} | {"me_documental": r["me_documental"], "caso": causa, "entrega_da_prova": entrega})
                        continue
                    doc = f"{e['documento']} | sha256 {e['sha256']} | lido {r.get('tipo_doc_PN')} {r.get('doc_PN')}"
                else:
                    depois, causa = None, "estrutural:NA:" + e["causa"]
                    doc = f"{e['documento']} | sha256 {e['sha256']}"
                if causa:
                    rows.append({k: r[k] for k in KEY} | {"@antes": r["me_documental"], "@depois": depois, "@correcao": causa, "@documento": doc})
    antes_schema = {**{k: pl.String for k in KEY}, "me_documental": pl.Float64, "caso": pl.String, "entrega_da_prova": pl.Date}
    return pl.DataFrame(rows, schema=BI_SCHEMA), pl.DataFrame(antes, schema=antes_schema)


def ler_cotacoes_unit(caminho, estruturais: dict) -> dict:
    """{(ticker, data): fechamento sem ajuste} das units citadas pelas regras de estrutura, do parquet de COTACOES_UNIT (uma linha por ticker e
    pregão, close_per_unit já dividido pelo fator de cotação). Um pregão repetido para (a fonte tem de ter uma linha por ticker e data)."""
    units = sorted({e["regra"]["unit"] for e in estruturais["regras"] if e["regra"]["tipo"] in TIPOS_COM_UNIT})
    if not units:
        return {}
    c = pl.read_parquet(caminho, columns=["ticker", "date", "close_per_unit"]).filter(pl.col("ticker").is_in(units))
    c = c.with_columns(pl.col("date").cast(pl.String).str.to_date("%Y-%m-%d"))
    if c.select("ticker", "date").is_duplicated().any():
        raise SystemExit(f"{caminho}: pregão repetido de uma unit")
    faltam = [u for u in units if u not in set(c["ticker"])]
    if faltam:
        raise SystemExit(f"{caminho}: sem cotação das units {faltam}")
    return {(t, d): v for t, d, v in c.iter_rows()}


CLASSE_SOMADA = "estrutural:classe_a_somar"
CLASSE_SOMADA_E_LIQUIDEZ = CLASSE_SOMADA + "+liquidez_classe"


def _com_a_classe_somada(tabela: pl.DataFrame, fix_e: pl.DataFrame, estruturais: dict) -> tuple:
    """(tabela, chaves): a tabela como a regra da liquidez a tem de ver nas linhas mensais em que a estrutura somou uma classe (classe_a_somar), e as chaves
    (company_id, ano_mes) dessas linhas. Pesquisador, 24/12/2026, cartão "Aplicar, pelo preço da líquida" (auditoria do programa, achado D2): a classe com
    negócio em menos de MESES_MINIMOS dos meses anteriores vale pelo preço da mais líquida também quando a mais líquida entrou pela estrutura. Sem isto a
    linha tem uma classe só, a liquidez não a mede, e a classe que quase não negocia vale pelo último negócio isolado (014664 em 2021-06: a ON a 112,01 e
    a PN a 10,18). Na linha, a quantidade da classe somada passa a ser a da coluna da regra e me_documental, o valor depois da estrutura: é o que a soma
    de ações vezes preço tem de fechar. Só a medida da liquidez lê esta tabela."""
    classe = {e["company_id"]: (e["regra"]["coluna_preco"].removeprefix("p_"), e["regra"]["coluna_quantidade"])
              for e in estruturais["regras"] if e.get("regra", {}).get("tipo") == "classe_a_somar"}
    linhas = fix_e.filter((pl.col("finalidade") == "mensal") & (pl.col("@correcao") == CLASSE_SOMADA) & pl.col("@depois").is_not_null())
    if not linhas.height:
        return tabela, set()
    out = tabela.join(linhas.select(*KEY, "@depois"), on=KEY, how="left")
    hit = pl.col("@depois").is_not_null()
    for k in sorted({k for k, _q in classe.values()}):
        de = [cid for cid, (kk, _q) in classe.items() if kk == k]
        desta = hit & pl.col("company_id").is_in(de)
        quantidade = pl.coalesce([pl.when(pl.col("company_id") == cid).then(pl.col(classe[cid][1]).cast(pl.Float64)) for cid in de])
        out = out.with_columns(pl.when(desta).then(quantidade).otherwise(pl.col("q_" + k)).cast(tabela.schema["q_" + k]).alias("q_" + k))
        if "me_" + k in out.columns:
            out = out.with_columns(pl.when(desta).then(quantidade * pl.col("p_" + k)).otherwise(pl.col("me_" + k)).alias("me_" + k))
    out = out.with_columns(pl.when(hit).then(pl.col("@depois")).otherwise(pl.col("me_documental")).alias("me_documental")).drop("@depois")
    return out.select(tabela.columns), set(linhas.select("company_id", "ano_mes").iter_rows())


def _estrutura_e_liquidez(decisoes: pl.DataFrame, fix_l: pl.DataFrame, somadas: set) -> tuple:
    """(decisoes, fix_l): na linha em que a estrutura somou a classe e a liquidez trocou o preço de outra, as duas viram uma decisão só (a linha não pode
    ser decidida duas vezes): o antes é o da linha-base, o depois é o da liquidez, a correção é CLASSE_SOMADA_E_LIQUIDEZ e o documento junta os dois."""
    duas = fix_l.filter(pl.struct("company_id", "ano_mes").map_elements(lambda x: (x["company_id"], x["ano_mes"]) in somadas, return_dtype=pl.Boolean))
    if not duas.height:
        return decisoes, fix_l
    j = decisoes.join(duas.select(*KEY, pl.col("@antes").alias("@antes_l"), pl.col("@depois").alias("@depois_l"), pl.col("@documento").alias("@documento_l")),
                      on=KEY, how="left")
    hit = pl.col("@documento_l").is_not_null()
    if j.filter(hit & (_diferente(pl.col("@depois"), pl.col("@antes_l")) | (pl.col("@correcao") != CLASSE_SOMADA))).height or j.filter(hit).height != duas.height:
        raise SystemExit("liquidez sobre a classe somada pela estrutura: o antes da liquidez não é o depois da estrutura")
    j = j.with_columns(pl.when(hit).then(pl.col("@depois_l")).otherwise(pl.col("@depois")).alias("@depois"),
                       pl.when(hit).then(pl.lit(CLASSE_SOMADA_E_LIQUIDEZ)).otherwise(pl.col("@correcao")).alias("@correcao"),
                       pl.when(hit).then(pl.col("@documento") + pl.lit(" || ") + pl.col("@documento_l")).otherwise(pl.col("@documento")).alias("@documento"))
    return j.select(decisoes.columns), fix_l.join(duas.select(KEY), on=KEY, how="anti")


def parte_b_base_inteira(tabela: pl.DataFrame, decididas: set, fre_lido: list, fre_documentos: list, eventos: pl.DataFrame,
                         emissores: pl.DataFrame, regras: dict, conferidos: dict):
    """A parte B (passo 3) sobre a tabela depois dos passos 1 e 2, com os FREs lidos de 03/12/2026. Uma linha já decidida que B também decidiria
    para a execução (vai à curadoria). Devolve (fix, contagens), as decisões no formato da base inteira, com o FRE no documento."""
    posicoes = posicoes_fre(unir(fre_lido, FRE_LIDO))
    fix_b, contagens = parte_b(tabela, posicoes, unir(fre_documentos, FRE_DOCUMENTOS), eventos_b3(eventos, emissores, regras), regras, conferidos,
                               todos_os_saltos=False)
    dup = [k for k in fix_b.select("company_id", "ano_mes").iter_rows() if k in decididas]
    if dup:
        raise SystemExit(f"parte B decidiria linhas que o erro provado ou a estrutura já decidiram: {dup}; vão à curadoria")
    doc = pl.when(pl.col("@fre_doc_unica").is_not_null()).then(pl.format(
        "FRE {} v{} entregue {} | sha256 {} | aprovação {} | {} | {} | eventos {} | tesouraria {}", "@fre_doc_unica", "@fre_versao_unica",
        "@fre_entrega_unica", "@fre_sha256_unica", "@fre_aprovacao_unica", "@fre_tipo_unica", pl.col("@fre_quantidades_unica").fill_null("-"),
        pl.col("@fre_eventos_unica").fill_null("-"), pl.col("@tesouraria_unica").fill_null("-")))
    fix = fix_b.with_columns(pl.col("@antes").fill_null(pl.lit(None, pl.Float64)), doc.alias("@documento")).select(list(BI_SCHEMA)).cast(BI_SCHEMA)
    return fix, contagens


def aplicar_base_inteira(tabela: pl.DataFrame, decisoes: pl.DataFrame) -> pl.DataFrame:
    """Aplica as decisões da base inteira: só me_documental muda; o antes tem de bater com a linha-base (TOL relativo; vazio só com vazio); nenhuma
    linha decidida duas vezes. As colunas de registro (REGISTRO_BASE_INTEIRA) ficam no fim."""
    if decisoes.select(KEY).is_duplicated().any():
        raise SystemExit("linha da base inteira decidida duas vezes")
    out = tabela.with_row_index("_i").join(decisoes, on=KEY, how="left")
    dec = pl.col("@correcao").is_not_null()
    if out.height != tabela.height or out.filter(dec).height != decisoes.height:
        raise SystemExit("linha da base inteira ausente ou repetida")
    if out.filter(dec & _diferente(pl.col("me_documental"), pl.col("@antes"))).height:
        raise SystemExit("me_documental da linha-base diferente do antes da decisão da base inteira: a correção não casa")
    out = out.with_columns(pl.when(dec).then(pl.col("me_documental")).alias("me_documental_linha_base"), pl.col("@correcao").alias("correcao_base_inteira"),
                           pl.col("@documento").alias("documento_base_inteira"),
                           pl.when(dec).then(pl.col("@depois")).otherwise(pl.col("me_documental")).alias("me_documental")).sort("_i")
    return out.select(*tabela.columns, *REGISTRO_BASE_INTEIRA)


def log_marca_base_inteira(tabela: pl.DataFrame, regras: dict) -> pl.DataFrame:
    """O log da marca (regra b) da base inteira: toda linha mensal decidida cujo me_documental mudou, com a origem base_inteira: e a correção."""
    c = tabela.filter((pl.col("finalidade") == "mensal") & pl.col("correcao_base_inteira").is_not_null())
    tol = regras["TOLERANCIA_MARCA"]
    mud = [not _igual(a, b, tol) for a, b in c.select("me_documental_linha_base", "me_documental").iter_rows()]
    c = c.filter(pl.Series(mud, dtype=pl.Boolean))
    return c.select("company_id", pl.col("ano_mes").cast(pl.String), (pl.lit("base_inteira:") + pl.col("correcao_base_inteira")).alias("origem"),
                    _mudanca_marca(pl.col("me_documental_linha_base"), pl.col("me_documental")).alias("mudanca")).sort("company_id", "ano_mes", "origem")


def diferencas_vigente(tabela: pl.DataFrame, vigente: pl.DataFrame) -> pl.DataFrame:
    """A base inteira contra a tabela vigente, linha a linha: o que a rodada nova muda (só lista; quem decide é o pesquisador ao registrar)."""
    v = vigente.select(*KEY, pl.col("me_documental").cast(pl.Float64).alias("me_vigente"), _correcoes_vigentes(vigente).alias("correcoes_vigentes"))
    n = tabela.select(*KEY, pl.col("me_documental").alias("me_base_inteira"), "correcao_base_inteira", pl.lit(True).alias("@n"))
    j = v.with_columns(pl.lit(True).alias("@v")).join(n, on=KEY, how="full", coalesce=True)
    tipo = (pl.when(pl.col("@v").is_null()).then(pl.lit("so_na_base_inteira")).when(pl.col("@n").is_null()).then(pl.lit("so_na_vigente"))
            .when(_diferente(pl.col("me_base_inteira"), pl.col("me_vigente"))).then(pl.lit("valor_diferente")))
    return (j.with_columns(tipo.alias("tipo")).filter(pl.col("tipo").is_not_null())
            .select(*KEY, "tipo", "me_vigente", "me_base_inteira", "correcoes_vigentes", "correcao_base_inteira").sort("tipo", *KEY))


def calcular_base_inteira(base: pl.DataFrame, erro_provado: pl.DataFrame, estruturais: dict, regras: dict, conferidos: dict, fre_lido: list,
                          fre_documentos: list, eventos: pl.DataFrame, emissores: pl.DataFrame, capital=None, patrimonio=None,
                          precos_unit: Optional[dict] = None, liquidez=None, erro_provado_dezembro: Optional[pl.DataFrame] = None,
                          contra_base: Optional[pl.DataFrame] = None) -> dict:
    """Os passos 1 a 4 sobre a linha-base nova inteira, em memória. liquidez: (regra, cotações diárias, linhas liberadas da trava[, composição das units]) da liquidez da classe
    (marketdata/live/liquidez_classe.py), aplicada depois da estrutura e antes de B, só nas linhas ainda não decididas. Sem capital e patrimonio, C não roda (quem chama diz por quê). Para (SystemExit)
    na divergência do erro provado, com a lista em 'divergentes' da exceção (ErroProvadoDivergente)."""
    sobra = [c for c in base.columns if c in COLUNAS_DE_CORRECAO]
    if sobra:
        raise SystemExit(f"a linha-base da base inteira traz colunas de correção ({sobra[:5]}...): ela tem de ser a saída crua do FF3")
    for c in KEY + ["me_documental", "d", "a"]:
        if c not in base.columns:
            raise SystemExit(f"a linha-base nova não tem a coluna {c}")
    if base.select(KEY).is_duplicated().any():
        raise SystemExit("linha-base nova com linha repetida (company_id, ano_mes, finalidade)")
    conferir_data_de_conhecimento(base)
    # onde vale a base, a linha do registro não a corrige: não resolve a suspeita da tesouraria dela nem passa à dezembro_formacao
    vale_a_base = None if contra_base is None else contra_base.filter((pl.col("finalidade") == "mensal") & (pl.col("vale") != VALE_REGISTRO))
    corrige = erro_provado if vale_a_base is None else erro_provado.join(vale_a_base, on=["company_id", "ano_mes"], how="anti")
    tes_resolvida = conferir_tesouraria_escala(base, corrige, conferidos)
    fix_a, ja, div, futuro = erro_provado_base_inteira(base, erro_provado, contra_base=contra_base)
    if erro_provado_dezembro is not None and erro_provado_dezembro.height:
        # as linhas dezembro_formacao têm registro próprio, que vence a estrutura; a liquidez e B só tratam a mensal, então não entram em decididas
        fix_d, ja_d, div_d, futuro_d = erro_provado_base_inteira(base, erro_provado_dezembro, "dezembro_formacao", contra_base)
        ja, div = pl.concat([ja, ja_d]), pl.concat([div, div_d])
        futuro = pl.concat([futuro, futuro_d.with_columns((pl.lit("dezembro_formacao:") + pl.col("camada")).alias("camada"))])
    else:
        fix_d = pl.DataFrame(schema=BI_SCHEMA)
    if DEZEMBRO_HERDA_MENSAL:
        fix_d = pl.concat([fix_d, dezembro_herda_mensal(base, corrige, set(fix_d.select("company_id", "ano_mes").iter_rows()))])
    if div.height and ERRO_PROVADO_DIVERGENTE == "parar":
        raise ErroProvadoDivergente(div)
    decididas = set(fix_a.select("company_id", "ano_mes").iter_rows())
    fix_e, antes_da_prova = estruturais_base_inteira(base, estruturais, set(pl.concat([fix_a, fix_d]).select(KEY).iter_rows()), precos_unit)
    espera = ja.filter(pl.col("caso").str.ends_with(f"vale_a_{VALE_ESTRUTURA}")).select(
        "company_id", "ano_mes", pl.when(pl.col("caso").str.starts_with("dezembro")).then(pl.lit("dezembro_formacao")).otherwise(pl.lit("mensal")).alias("finalidade"))
    sem_regra = espera.join(fix_e.select(KEY), on=KEY, how="anti")
    if sem_regra.height:
        raise SystemExit(f"{ERRO_PROVADO_CONTRA_BASE}: linhas que esperam a regra de {ESTRUTURAIS}, e ela não as alcança: {sem_regra.rows()[:5]}")
    decididas |= set(fix_e.filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes").iter_rows())  # a liquidez e B só tratam a mensal
    decisoes = pl.concat([fix_a, fix_d, fix_e])
    liquidez_saida = None
    if liquidez is not None:
        from marketdata.live import liquidez_classe
        regra_l, cotacoes, conferidas_l, *resto = liquidez
        units_l = resto[0] if resto else None
        cobertura_l = liquidez_classe.conferir_cobertura(base, cotacoes, regra_l, completa=True)
        # a classe somada pela estrutura entra na medida da liquidez (pesquisador, 24/12/2026, cartão "Aplicar, pelo preço da líquida")
        base_l, somadas = _com_a_classe_somada(base, fix_e, estruturais)
        classes_l, mapa_l = liquidez_classe.medir(base_l, cotacoes, regra_l, units_l)
        fix_l, casos_l = liquidez_classe.decisoes(classes_l, regra_l, decididas - somadas, conferidas_l)
        fix_l_todas = fix_l  # com as linhas que viram uma decisão só com a estrutura: as contagens da regra contam as duas
        decisoes, fix_l = _estrutura_e_liquidez(decisoes, fix_l.cast(BI_SCHEMA), somadas)
        decididas |= set(fix_l.select("company_id", "ano_mes").iter_rows())
        decisoes = pl.concat([decisoes, fix_l])
        liquidez_saida = {"classes": classes_l, "mapa": mapa_l, "casos": casos_l, "cobertura": cobertura_l,
                          "units": liquidez_classe.conferir_units(units_l, mapa_l, cotacoes),
                          "contagens": liquidez_classe.contagens(classes_l, fix_l_todas, casos_l, mapa_l)}
    cur = aplicar_base_inteira(base, decisoes)
    fix_b, contagens_b = parte_b_base_inteira(cur.drop(REGISTRO_BASE_INTEIRA), decididas, fre_lido, fre_documentos, eventos, emissores, regras, conferidos)
    decisoes = pl.concat([decisoes, fix_b])
    cur = aplicar_base_inteira(base, decisoes)
    teste_c = None
    if capital is not None:
        fix_c, teste_c = parte_c_mes_novo(cur, INICIO, capital, patrimonio, regras, conferidos)
        ja_c = fix_c.join(decisoes.select(KEY), on=KEY, how="semi")
        if ja_c.height:
            raise SystemExit(f"parte C reprova linhas que o erro provado, a estrutura ou B já decidiram: {ja_c.select('company_id', 'ano_mes').rows()}; "
                             "vão à curadoria")
        decisoes = pl.concat([decisoes, fix_c])
        cur = aplicar_base_inteira(base, decisoes)
    if liquidez is not None:
        # o giro mínimo (decisão de 11/12/2026), por último: NA com causa na linha cujo volume de 12 meses é menor que GIRO_MINIMO do valor, só nas
        # linhas que nenhum passo decidiu (a decidida vai aos casos); antes de B e C, a linha que B corrigiria ou C reprovaria pararia a rodada
        fix_g, casos_g, giro_l = liquidez_classe.giro(base, cotacoes, mapa_l, regra_l, set(decisoes.select(KEY).iter_rows()))
        decisoes = pl.concat([decisoes, fix_g.cast(BI_SCHEMA)])
        cur = aplicar_base_inteira(base, decisoes)
        liquidez_saida |= {"casos": pl.concat([casos_l, casos_g]), "giro": giro_l,
                           "contagens": liquidez_saida["contagens"] | liquidez_classe.contagens_giro(giro_l, fix_g, casos_g)}
    return {"tabela": cur, "decisoes": decisoes, "erro_provado_ja_na_base": ja, "erro_provado_ainda_nao_aplicavel": futuro,
            "estrutura_antes_da_prova": antes_da_prova, "contagens_b": contagens_b, "teste_c": teste_c, "tesouraria_escala_resolvida": tes_resolvida, "liquidez_classe": liquidez_saida}


class ErroProvadoDivergente(SystemExit):
    """A divergência do registro do erro provado com a linha-base nova (ERRO_PROVADO_DIVERGENTE parar): leva a lista para quem chama gravá-la."""

    def __init__(self, divergentes: pl.DataFrame):
        self.divergentes = divergentes
        super().__init__(f"{ERRO_PROVADO}: {divergentes.height} linhas do registro não batem com a linha-base nova (nem o antes nem o depois, ou "
                         f"sem a linha na base), por exemplo {divergentes.select('company_id', 'ano_mes', 'caso').head(5).rows()}; vão à curadoria")


CODIGO_FF3 = "codigo_da_rodada.json"  # marketdata/ff3/executar.py grava na pasta de saída da rodada


def codigo_da_ff3(linha_base: Path) -> Optional[dict]:
    """O código e as regras com que cada etapa da FF3 fez a linha-base, do registro na pasta da rodada (a tabela está nela ou até duas pastas abaixo). None sem o
    registro, ou com etapa sem ele: a versão da base não sabe o método (marketdata/live/versao.step_method)."""
    achado = next((p / CODIGO_FF3 for p in list(Path(linha_base).parents)[:3] if (p / CODIGO_FF3).is_file()), None)
    registro = json.loads(achado.read_text("utf8")) if achado else {}
    return registro["etapas"] if registro.get("completa") else None


def executar_base_inteira(rotulo: str, base, regras_pasta, saida, meses_cobertura=None, fre=None, eventos=None, fre_capital=None, patrimonio=None,
                          sem_teste_c=False, comparar=None, raiz: Optional[Path] = None, cotahist=None, sem_liquidez_classe=False) -> dict:
    """A base inteira (decisão de 07/12/2026): os passos 1 a 4 sobre a linha-base nova do FF3, todos os meses de uma vez. Insumos de B: os FREs
    lidos de 03/12/2026 (fre, padrão INSUMOS_PADRAO) e os eventos da B3 (eventos). Fontes de C: fre_capital (a pasta de baixar_fre, conferida até
    a última data a) e patrimonio (o release); sem elas, só com sem_teste_c dito. comparar: a tabela vigente, para diferencas_vigente.csv.

    Saídas: a tabela, correcoes_base_inteira.csv, erro_provado_ja_na_base.csv, casos_para_curadoria.csv (o detector em todos os meses e a
    estrutura antes da prova; só aponta), teste_c_base_inteira.csv (com as fontes de C), diferencas_vigente.csv (com comparar), log_marca.csv,
    cobertura.json e manifest.json. Na divergência do erro provado, grava <saida>.erro_provado_divergente.csv e para, sem a pasta de saída."""
    from marketdata.live import liquidez_classe
    raiz = Path(raiz or _raiz())
    regras_pasta = _caminho(regras_pasta, raiz)
    regras, conferidos = ler_regras(regras_pasta)
    estruturais = ler_estruturais(regras_pasta)
    erro_provado = ler_erro_provado(regras_pasta)
    erro_provado_dezembro = ler_erro_provado_dezembro(regras_pasta)
    datas_prova = ler_erro_provado_datas(regras_pasta, erro_provado, erro_provado_dezembro)
    contra_base = ler_contra_base(regras_pasta, erro_provado, erro_provado_dezembro, datas_prova)
    regra_liquidez = liquidez_classe.ler_regra(regras_pasta)
    if not meses_cobertura:
        raise SystemExit("capitalizacao pede o mês da formação da trava de cobertura (--mes-cobertura AAAA-MM)")
    if regra_liquidez is None and cotahist is not None:
        raise SystemExit(f"--cotahist sem a regra {liquidez_classe.REGRA} na pasta das regras")
    if regra_liquidez is not None and (cotahist is not None) == bool(sem_liquidez_classe):
        raise SystemExit("base inteira: a liquidez da classe pede as cotações diárias da B3 (--cotahist); sem elas, diga --sem-liquidez-classe "
                         "(o manifest registra)")
    com_c = fre_capital is not None or patrimonio is not None
    if com_c == bool(sem_teste_c) or (com_c and (fre_capital is None or patrimonio is None)):
        raise SystemExit("base inteira: a parte C pede as duas fontes (--fre-capital e --patrimonio); sem elas, diga --sem-teste-c (o manifest registra)")
    pad = INSUMOS_PADRAO
    fre_pastas = [_caminho(p, raiz) for p in (fre or pad["fre"])]
    ev_pasta = _caminho(eventos or pad["eventos"], raiz)
    arquivos = {"base": _caminho(base, raiz)}
    for i, p in enumerate(fre_pastas, 1):
        arquivos[f"fre_{i}_lido"], arquivos[f"fre_{i}_documentos"] = p / FRE_LIDO, p / FRE_DOCUMENTOS
    arquivos |= {"eventos": ev_pasta / EVENTOS_ARQUIVO, "emissores": ev_pasta / EMISSORES_ARQUIVO}
    if any(e["regra"]["tipo"] in TIPOS_COM_UNIT for e in estruturais["regras"]):
        arquivos["cotacoes_unit"] = _caminho(COTACOES_UNIT, raiz)
    if comparar is not None:
        arquivos["comparar"] = _caminho(comparar, raiz)
    # um parquet ou vários (o extrato de 2010 em diante e o de 2009, decisão de 10/12/2026): um insumo por arquivo, cada um com seu sha256
    cotahist = None if cotahist is None else [cotahist] if isinstance(cotahist, (str, Path)) else list(cotahist)
    for i, p in enumerate(cotahist or []):
        arquivos["cotahist" if i == 0 else f"cotahist_{i + 1}"] = _caminho(p, raiz)
    faltam = [f"{k}: {p}" for k, p in arquivos.items() if not p.is_file()]
    if faltam:
        raise SystemExit("insumo ausente: " + "; ".join(faltam))
    sha = {k: compute_file_sha256(p) for k, p in arquivos.items()}
    sha_dados = {k: _sha256_dados_insumo(p) for k, p in arquivos.items() if p.suffix == ".parquet"}
    nova = pl.read_parquet(arquivos["base"])
    texto = {"infer_schema_length": 0}
    capital = pat = None
    fontes_c = {}
    if com_c:
        fre_pasta = _caminho(fre_capital, raiz)
        reg_fre = conferir_fre_cobre(fre_pasta, nova.filter(pl.col("finalidade") == "mensal")["a"].max())
        fonte_pl = _fonte_patrimonio(patrimonio, raiz)
        nome_pl, painel, conhecimento = _painel_do_release(fonte_pl)
        capital, pat = ler_capital_fre(fre_pasta), ler_patrimonio(fonte_pl)
        fontes_c = {"fre_capital": {"caminho": _rel(fre_pasta / FRE_REGISTRO, raiz), "sha256": compute_file_sha256(fre_pasta / FRE_REGISTRO),
                                    "baixado_em": reg_fre["baixado_em"], "anos": {a: e.get("sha256", e["status"]) for a, e in reg_fre["anos"].items()},
                                    "anos_ausentes_aceitos": sorted(a for a, e in reg_fre["anos"].items() if e["status"] == "ausente_404")},
                    "patrimonio": {"release": nome_pl, "painel": _rel(painel, raiz), "sha256": compute_file_sha256(painel),
                                   "conhecimento": None if conhecimento is None else _rel(conhecimento, raiz)}}
    saida = _caminho(saida, raiz)
    try:
        out = calcular_base_inteira(nova, erro_provado, estruturais, regras, conferidos,
                                    [_ler_csv(arquivos[f"fre_{i}_lido"], **texto) for i in range(1, len(fre_pastas) + 1)],
                                    [_ler_csv(arquivos[f"fre_{i}_documentos"], **texto) for i in range(1, len(fre_pastas) + 1)],
                                    pl.read_parquet(arquivos["eventos"]), pl.read_parquet(arquivos["emissores"]), capital, pat,
                                    ler_cotacoes_unit(arquivos["cotacoes_unit"], estruturais) if "cotacoes_unit" in arquivos else None,
                                    (regra_liquidez, liquidez_classe.ler_cotacoes([arquivos["cotahist" if i == 0 else f"cotahist_{i + 1}"] for i in range(len(cotahist))]), liquidez_classe.ler_conferidas(regras_pasta),
                                     liquidez_classe.ler_units(regras_pasta))
                                    if cotahist is not None else None, erro_provado_dezembro, contra_base)
    except ErroProvadoDivergente as e:
        lista = saida.with_name(saida.name + ".erro_provado_divergente.csv")
        lista.parent.mkdir(parents=True, exist_ok=True)
        e.divergentes.write_csv(lista)
        raise SystemExit(f"{e.code} (lista completa em {lista})") from None
    except TesourariaEscalaSuspeita as e:
        raise SystemExit(f"{e.code} (lista completa em {_gravar_tesouraria_suspeita(saida, e.lista)})") from None
    tabela = marcar_data_prova(out["tabela"], datas_prova)
    cob = [cobertura(tabela, m) for m in meses_cobertura]
    completos = meses_completos(tabela)
    incompletos = [m for m in meses_cobertura if not completos.get(m)]
    if incompletos:
        raise SystemExit(f"cobertura: o mês da formação {incompletos} não é mês completo na base inteira (o preço d não é do último pregão da B3)")
    antes_da_prova = out["estrutura_antes_da_prova"].select(*KEY, "me_documental", pl.lit(None, pl.Float64).alias("mktcap_serie_v2"),
                                                            pl.lit(None, pl.Float64).alias("classe_pn_fora_do_conjunto"), "caso")
    liq = out["liquidez_classe"]
    casos = pl.concat([antes_da_prova, apontar(tabela, INICIO, estruturais, regras)] + ([liq["casos"]] if liq is not None else []), how="diagonal")
    casos = casos.select([pl.col(c) if c in casos.columns else pl.lit(None, t).alias(c) for c, t in CASOS_SCHEMA.items()]).cast(CASOS_SCHEMA).sort(
        "company_id", "ano_mes", "caso")
    correcoes = (tabela.filter(pl.col("correcao_base_inteira").is_not_null())
                 .select(*KEY, "d", "a", pl.col("me_documental_linha_base").alias("antes"), pl.col("me_documental").alias("depois"),
                         pl.col("correcao_base_inteira").alias("correcao"), mudanca(pl.col("me_documental_linha_base"), pl.col("me_documental")).alias("mudanca"),
                         pl.col("documento_base_inteira").alias("documento")).sort("company_id", "ano_mes", "finalidade"))
    dif = diferencas_vigente(tabela, pl.read_parquet(arquivos["comparar"])) if comparar is not None else None

    parcial = _abrir_parcial(saida)
    tabela.write_parquet(parcial / SAIDA_TABELA, compression="zstd")
    correcoes.write_csv(parcial / SAIDA_CORRECOES_BASE_INTEIRA)
    out["erro_provado_ja_na_base"].write_csv(parcial / SAIDA_ERRO_PROVADO_JA)
    casos.write_csv(parcial / SAIDA_CASOS)
    if out["teste_c"] is not None:
        out["teste_c"].write_csv(parcial / SAIDA_TESTE_C_BASE_INTEIRA)
    if dif is not None:
        dif.write_csv(parcial / SAIDA_DIFERENCAS_VIGENTE)
    if liq is not None:
        liq["classes"].filter(pl.col("origem").is_in(liquidez_classe.MUDA)).sort("company_id", "ano_mes", "classe").write_csv(parcial / SAIDA_LIQUIDEZ)
        liq["mapa"].write_csv(parcial / SAIDA_LIQUIDEZ_SERIES)
        if liq["giro"].height:
            liq["giro"].write_csv(parcial / SAIDA_LIQUIDEZ_GIRO)
    (parcial / SAIDA_LOG).write_text(log_marca_base_inteira(tabela, regras).write_csv(), encoding="utf8", newline="")
    _json(parcial / "cobertura.json", cob)
    saidas = sorted(p.name for p in parcial.iterdir())
    futuro = out["erro_provado_ainda_nao_aplicavel"]
    regras_arquivos = ("regras.json", "conferidos.json", ESTRUTURAIS, ERRO_PROVADO) + ((liquidez_classe.REGRA,) if regra_liquidez is not None else ())
    regras_arquivos += (liquidez_classe.CONFERIDAS,) if (regras_pasta / liquidez_classe.CONFERIDAS).is_file() else ()
    regras_arquivos += (ERRO_PROVADO_DEZEMBRO,) if (regras_pasta / ERRO_PROVADO_DEZEMBRO).is_file() else ()
    regras_arquivos += (ERRO_PROVADO_DATAS,)
    regras_arquivos += (ERRO_PROVADO_CONTRA_BASE,) if (regras_pasta / ERRO_PROVADO_CONTRA_BASE).is_file() else ()
    regras_arquivos += (liquidez_classe.UNITS,) if regra_liquidez is not None and (regras_pasta / liquidez_classe.UNITS).is_file() else ()
    manifest = {"rotulo": rotulo, "modo": "base_inteira", "linhas": tabela.height,
                "codigo": code_identity("marketdata.live.capitalizacao"), "codigo_ff3": codigo_da_ff3(arquivos["base"]),
                "liquidez_classe": ({"regra": regra_liquidez["version"], "cobertura": liq["cobertura"], "units": liq["units"].to_dicts()} | liq["contagens"]
                                    if liq is not None else
                                    {"nao_rodou": "sem_liquidez_classe dito por quem chamou" if regra_liquidez is not None else
                                     f"a pasta das regras não tem {liquidez_classe.REGRA}"}),
                "insumos": {k: {"caminho": _rel(p, raiz), "sha256": sha[k]} | sha_dados.get(k, {}) for k, p in arquivos.items()},
                "regras": {n: {"caminho": _rel(regras_pasta / n, raiz), "sha256": compute_file_sha256(regras_pasta / n)} for n in regras_arquivos},
                "erro_provado_divergente": ERRO_PROVADO_DIVERGENTE,
                "correcoes_por_tipo_e_mudanca": {f"{c}|{k}": n for c, k, n in correcoes.group_by("correcao", "mudanca").len().sort("correcao", "mudanca").iter_rows()},
                "erro_provado_ja_na_base": out["erro_provado_ja_na_base"].height,
                "erro_provado_contra_base": contagem_contra_base(contra_base, nova),
                "erro_provado_dezembro": erro_provado_dezembro.height,
                "erro_provado_prova_posterior": {f: tabela.filter((pl.col("finalidade") == f) & pl.col(COLUNAS_DATA_PROVA[1]).fill_null(False)).height
                                                 for f in ("mensal", "dezembro_formacao")},
                "tesouraria_escala_resolvida": _contagem_tesouraria(out["tesouraria_escala_resolvida"]),
                "erro_provado_ainda_nao_aplicavel": {"ultimo_mes_da_base": tabela.filter(pl.col("finalidade") == "mensal")["ano_mes"].max(),
                                                     "linhas": futuro.height, "lista": [list(r) for r in futuro.iter_rows()]},
                "estrutura_antes_da_prova": out["estrutura_antes_da_prova"].height,
                "causas_B": dict(sorted(out["contagens_b"]["causas_B"].items())), "eventos_B": dict(sorted(out["contagens_b"]["eventos_B"].items())),
                "salto_conferido_sem_salto": [list(k) for k in out["contagens_b"]["salto_conferido_sem_salto"]],
                "casos_para_curadoria": casos.height,
                "meses_incompletos_na_saida": [m for m, ok in completos.items() if not ok],
                "cobertura": [{k: v for k, v in c.items() if k != "somem"} | {"somem": len(c["somem"])} for c in cob],
                "teste_c": ({"limite": regras["LIMITE_C"], "fontes": fontes_c, "por_teste_e_hit": teste_c_contagens(out["teste_c"])}
                            if out["teste_c"] is not None else {"nao_rodou": "sem_teste_c dito por quem chamou: nenhuma linha passou pela parte C"}),
                "diferencas_vigente_por_tipo": None if dif is None else {k: n for k, n in dif.group_by("tipo").len().sort("tipo").iter_rows()},
                "saidas_sha256": {n: compute_file_sha256(parcial / n) for n in saidas},
                "saidas_sha256_dados": {SAIDA_TABELA: sha256_parquet_dados(parcial / SAIDA_TABELA)}}
    return _fechar(saida, parcial, manifest)


def _json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
