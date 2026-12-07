"""A capitalização única no pacote: as partes A, B e C, as travas e o log da marca, com as regras num arquivo (pendência 0o, etapas 1 a 3).

    python -m marketdata atualizar capitalizacao <rotulo> --base-capitalizacao <parquet> --regras data/live/capitalizacao \
        --esperado data/live/capitalizacao/esperado/<safra>.json --saida <pasta>

O módulo reproduz data/research/ff3_capitalizacao_unica_20261203/corrigir.py (que fica intocado, como registro histórico) e o log da marca na
regra b de data/audits/base_capunica_20261204/comum.py (mark_log). Nenhuma regra muda aqui: as constantes que valiam no script estão em
data/live/capitalizacao/regras.json (iguais para todas as companhias), os casos conferidos um a um em conferidos.json (cada um com documento e
motivo) e as contagens esperadas em esperado/<safra>.json. Contagem diferente da esperada para a execução, como o EXPECTED do script.

O mecanismo, em português simples (detalhe em data/audits/capitalizacao_unica_20261203/LEIA_ME.md): o valor de mercado é a soma, classe por classe,
de ações vezes preço no fim do mês. A formação lê só a linha mensal, e dela só me_documental, por isso só me_documental muda.
- A: erros provados (veredito erro_provado de revisao_36.csv, com documento, sha256 e motivo): me_documental passa do valor antes ao depois.
- B: linhas mensais sem valor nos meses de ESCOPO_B ganham o valor pelo quadro de capital do FRE entregue até a data a, com o filtro de aumento,
  os eventos da B3 e o preço próprio de cada classe; o que não passa fica NA com causa.
- C: valor de mercado mais de LIMITE_C vezes o capital social e o patrimônio líquido é preço em escala errada: fica NA, salvo fator provado.
A trava de cobertura (cobertura) para quando o mês não tem linha mensal nenhuma: a formação junta a capitalização à esquerda, e um mês ausente daria
valor de mercado vazio a todas as companhias sem erro.

Fora daqui, por depender de decisões pendentes do pesquisador (plano da 0o, D1 a D8): a emenda do mês novo, o mês 2026-10, as correções de
estrutura e as fontes de C para meses novos (etapas 4 e 5).
"""
import json
import math
import re
import shutil
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.utils.files import compute_file_sha256

# os insumos de 03/12/2026 (corrigir.py), relativos à raiz do projeto: o padrão dos argumentos do subcomando
INSUMOS_PADRAO = {
    "revisao": "data/audits/capital_2011_2019_20261129/revisao_36.csv",
    "fre": ["data/audits/capitalizacao_unica_20261203/insumos_7d", "data/audits/capitalizacao_unica_20261203/complemento_fre_20261203"],
    "eventos": "data/research/eventos_b3_20261126",
    "extremos": "data/audits/capitalizacao_unica_20261203/insumos_7d/limite_escala/casos_extremos.csv",
    "log_auditoria": "data/research/ff3_capitalizacao_auditoria_20261128/correcoes_capitalizacao_auditoria.csv",
    # os logs que FlagSources.live_capitalization lê antes deste (Bloco 8, auditoria, capitalização única); o log novo entra no fim
    "logs_anteriores": ["data/research/ff3_capitalizacao_bloco8_20261126/correcoes_capitalizacao_bloco8.csv",
                        "data/research/ff3_capitalizacao_auditoria_20261128/correcoes_capitalizacao_auditoria.csv",
                        "data/audits/base_capunica_20261204/marcas/log_marca.csv"],
}
FRE_LIDO, FRE_DOCUMENTOS = "fre_capital_lido.csv", "fre_capital_documentos.csv"
EVENTOS_ARQUIVO, EMISSORES_ARQUIVO = "eventos_acoes.parquet", "emissores.parquet"
SAIDA_TABELA = "capitalizacao_documental_contemporanea.parquet"
SAIDA_CORRECOES = "correcoes_capitalizacao_unica.csv"
SAIDA_LOG = "log_marca.csv"

REGRAS_CHAVES = {"id", "data", "decisao", "ESCOPO_B", "TIPOS_B", "K_AUMENTO", "AUMENTO_OUTRA_POSICAO", "TESOURARIA", "EVENTOS", "JANELA_EX_DIAS", "TOL_PROVA",
                 "FATOR_SALTO", "FATOR_SALTO_nota", "LIMITE_C", "LIMITE_BUSCA_C", "REGRA_MARCA", "TOLERANCIA_MARCA"}
REGRAS_OBRIGATORIAS = REGRAS_CHAVES - {"FATOR_SALTO_nota"}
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
    livres = ("decisao", "FATOR_SALTO_nota")  # texto livre: só o identificador da companhia conta (um número de seis dígitos pode ser outra coisa)
    citam = [t for k, v in regras.items() for t in _textos({k: v}) if (COMPANHIA if k not in livres else COMPANHIA_TEXTO).search(t)]
    if citam:
        raise SystemExit(f"regras.json cita companhia ({citam}): caso por companhia vai em conferidos.json, com documento e motivo")
    if regras["TESOURARIA"] not in ("T1", "T2") or regras["REGRA_MARCA"] != "b":
        raise SystemExit("regras.json: TESOURARIA tem de ser T1 ou T2, e REGRA_MARCA, b (a única implementada)")
    if any(t not in ("emitido", "integralizado", "subscrito") for t in regras["TIPOS_B"]):
        raise SystemExit("regras.json: TIPOS_B só aceita emitido, integralizado e subscrito (autorizado nunca)")
    return regras


def validar_conferidos(conferidos: dict) -> dict:
    """conferidos.json: salto_conferido e fator_provado, listas de {company_id, ano_mes, documentos, motivo}; documento e motivo obrigatórios."""
    if set(conferidos) - {"id", "data", "nota", "salto_conferido", "fator_provado"} or not {"salto_conferido", "fator_provado"} <= set(conferidos):
        raise SystemExit("conferidos.json: as listas são salto_conferido e fator_provado")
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


def capital_conhecido(ps: list, a) -> Optional[float]:
    """Capital social em reais conhecido até a, como medir_limite.py: por documento, a aprovação mais recente (empate, o maior valor), autorizado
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


def parte_b(tabela: pl.DataFrame, posicoes: dict, documentos_fre: pl.DataFrame, eventos: dict, regras: dict, conferidos: dict):
    """O recuo com os FREs sobre a tabela depois de A. Devolve (fix_b, contagens): as decisões e as contagens por causa e por evento.

    posicoes: posicoes_fre da união de fre_capital_lido.csv; documentos_fre: a união de fre_capital_documentos.csv (texto); eventos: eventos_b3."""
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
    if saltos != set(salto_conferido):
        raise SystemExit(f"parte B: salto_conferido {sorted(salto_conferido)} diferente dos saltos achados {sorted(saltos)}")
    out = pl.DataFrame(rows, schema=FIX_SCHEMA)
    return out, {"causas_B": dict(out.group_by("@correcao").len().iter_rows()), "eventos_B": n_ev}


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
            cap, pl_ = capital_conhecido(posicoes.get(r["company_id"], []), r["a"]), None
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


# --- leitura dos insumos e execução --------------------------------------------------------------------------------------------------------------

def _raiz() -> Path:
    from marketdata.fundamentals.release import project_root

    return project_root()


def _caminho(p, raiz: Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else raiz / p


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
             logs_anteriores=None, anterior=None, meses_cobertura=None, raiz: Optional[Path] = None) -> dict:
    """O subcomando atualizar capitalizacao: lê e confere os insumos, calcula, confere o esperado e a cobertura e grava a pasta de saída. Idempotente:
    uma pasta existente com as mesmas saídas é aceita; com outras, para. Devolve o manifest."""
    raiz = Path(raiz or _raiz())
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
    if anterior is not None:
        arquivos["anterior"] = _caminho(anterior, raiz)  # registrada; a emenda do mês novo é a etapa 4 (D1 a D3), ainda não implementada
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
                   _ler_csv(arquivos["log_auditoria"], **texto), regras, conferidos, {k: v for k, v in sha.items() if k != "anterior"}, esp)
    tabela = out["tabela"]
    if not meses_cobertura:  # o último mês da própria tabela sempre tem linha: a trava só vale com o mês da formação dado por quem chama
        raise SystemExit("capitalizacao pede o mês da formação da trava de cobertura (--mes-cobertura AAAA-MM)")
    meses = list(meses_cobertura)
    cob = [cobertura(tabela, m) for m in meses]

    saida = _caminho(saida, raiz)
    parcial = saida.with_name(saida.name + ".parcial")
    if parcial.exists():
        raise SystemExit(f"{parcial} existe (execução interrompida): apague-a só com autorização do pesquisador e rode de novo")
    parcial.mkdir(parents=True)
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
                "fora_desta_execucao": "emenda do mês novo, 2026-10, correções de estrutura e fontes de C para meses novos (etapas 4 e 5 da pendência 0o)"}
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


def _json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
