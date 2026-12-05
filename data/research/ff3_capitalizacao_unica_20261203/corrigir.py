"""Capitalização única da base viva (plano de melhorias de 28/11/2026, combinada com o pesquisador em 29/11/2026): a capitalização da auditoria de
28/11/2026 com as decisões de quantidade de ações tomadas depois dela, numa só passada, por regra igual para todas as companhias.

Executar da raiz: python data/research/ff3_capitalizacao_unica_20261203/corrigir.py [--parte A] [--parte B] [--parte C]
Origem: data/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet (não é alterada; sha256 conferido).
Explicação em português simples, contagens e pendências: data/audits/capitalizacao_unica_20261203/LEIA_ME.md.

Partes (aplicadas nesta ordem; cada parte vê o resultado das anteriores):
- A, erros provados de 2011 a 2019 e das linhas vizinhas (data/audits/capital_2011_2019_20261129/revisao_36.csv, veredito erro_provado; os vereditos
  foram conferidos por revisao/scripts/decidir.py contra os documentos baixados da CVM, com as regras escolhidas pelo pesquisador em 29 e 30/11/2026:
  ata como prova, linha vazia ganha valor quando provado, tesouraria pela data de posição). Na linha mensal (company_id, ano_mes da formação),
  me_documental passa de valor_de_mercado_antes a valor_de_mercado_depois. Linha sem preço continua vazia (Renova, 31/12/2012 e 31/03/2013).
  base_certa e sem_prova não mudam nada.
- B, o recuo do valor de mercado com os FREs de 2010 a 2012: a união de insumos_7d/fre_capital_lido.csv (lote do 7d) e
  complemento_fre_20261203/fre_capital_lido.csv (207 FREs de 23 das 25 companhias sem FRE lido, baixados e lidos no computador do pesquisador com o
  mesmo leitor em 03/12/2026), lidos dos pacotes do RAD por ler_fre.py; um documento presente nos dois conjuntos com conteúdo diferente para. Escopo
  (ESCOPO_B, decisão do pesquisador de 04/12/2026): as linhas mensais dos meses que a formação lê com me_documental vazio depois de A. Regras,
  iguais para todas as companhias: posição = entre as posições de todos os FREs da companhia entregues até a, de tipo emitido, integralizado ou
  subscrito (autorizado nunca), com total > 0 e aprovação até a entrega do próprio FRE, a de aprovação mais recente; na mesma data, Emitido,
  Integralizado, Subscrito; depois a entrega mais recente. Filtro de aumento (K_AUMENTO): a posição é "só aumento" se outra posição conhecida
  (entrega até a, aprovação até a dela) tem total e capital em reais maiores que 1/K vezes os dela; se a posição escolhida for só aumento, vale
  outra posição não marcada da mesma data de aprovação, e sem ela a linha fica NA (AUMENTO_OUTRA_POSICAO = True, decisão do pesquisador de
  05/12/2026; dá valor às 4 linhas da 022454). Eventos da B3 (EVENTOS) com data ex entre a aprovação da posição e d: aprovado e com data ex depois
  da entrega, até d, aplica o fator na classe do ISIN; data ex mais de JANELA_EX_DIAS dias antes da entrega: presume-se que já está no FRE (decisão
  do pesquisador de 05/12/2026); janela ambígua (aprovado até a entrega com ex depois, ex nos JANELA_EX_DIAS dias antes da entrega ou sem data ex)
  só passa com prova (outro FRE entregue até a e antes da data ex cuja quantidade da classe vezes a razão dá a da posição), senão NA. Classes de PN
  pela divisão do próprio FRE; cada classe com ações precisa de preço próprio na linha (p_ON, p_PN sem divisão, p_PNA..p_PND com divisão; preço
  marcado estimada_* é de outra classe e não vale). Tesouraria (TESOURARIA): T2 = zero com a marca sem_tes (decisão do pesquisador de 04/12/2026);
  T1 = NA. me = soma de quantidade × preço. Causas de NA: sem_fre_lido (nenhum FRE da companhia lido e entregue até a), sem_quantidade,
  posicao_so_aumento, posicao_ambigua (o mesmo documento, tipo e data com duas quantidades), documento_mais_novo_nao_lido (a própria linha cita
  documento de quantidade entregue depois do FRE escolhido e até a, que não foi lido aqui), evento_sem_prova, classe_sem_preco e, com T1,
  tesouraria_sem_documento.
  Travas de conferência de B (param, não decidem): numa linha com valor, o FRE escolhido tem de ser o último FRE lido da companhia entregue até
  a (os dois conjuntos lidos têm cobertura diferente: no 7d, só a última versão por fim de trimestre; no complemento, todas); e o preço de cada
  classe usada, mês a mês, do mês anterior à entrega do FRE até o mês de d, não pode saltar mais que FATOR_SALTO vezes entre dois meses sem
  evento da B3 com data ex entre eles, salvo linha conferida em SALTO_CONFERIDO (a lista da B3 é incompleta).
- C, escala de preço que contradiz o capital (decisão do pesquisador de 29/11/2026, 7d item 2, opção a; limite medido em limite_escala/NOTA.md):
  linha mensal com me_documental > 0 depois de A e B fica NA quando me / capital social em reais > LIMITE_C e me / patrimônio líquido (> 0) >
  LIMITE_C, sem documento que prove o fator de cotação (FATOR_PROVADO). Capital e patrimônio conhecidos até a: para as linhas que já tinham valor,
  os de limite_escala/casos_extremos.csv (medir_limite.py: capital do FRE dos dados abertos, equity_total do painel bloco8_3); linha fora desse
  arquivo tinha as duas razões até 100 ou uma delas vazia. Para as linhas de B, o capital vem dos FREs lidos; se a razão do capital passar do
  limite, o patrimônio não está neste repositório e o script para (o teste tem de rodar no computador do pesquisador).

Só a linha mensal muda: a formação lê apenas finalidade == "mensal", e dela só company_id, ano_mes, me_documental, d e, como referência,
mktcap_serie_v2 (marketdata/services/market_signals.py, market_value). Por isso só me_documental muda; as quantidades e o valor por classe
ficam como o FF3 os leu, como na v17, no Bloco 8 e na auditoria, e as quantidades de B ficam nas colunas de registro.
Colunas de registro acrescentadas ao fim: me_documental_antes_unica, correcao_unica ("A:erro_provado", "B:recuo_fre", "B:NA:<causa>",
"C:NA:escala_contradiz_capital") e, em B, fre_doc_unica, fre_versao_unica, fre_entrega_unica, fre_sha256_unica, fre_aprovacao_unica,
fre_tipo_unica, fre_quantidades_unica (ações por classe usadas, depois de eventos), fre_eventos_unica e tesouraria_unica; em C, razao_capital_unica
e razao_pl_unica.
Travas (SystemExit): sha256 de origem, decisão ou insumo diferente; linha decidida sem documento ou sha256; linha mensal ausente ou repetida;
me_documental da origem diferente do valor antes (vazio só com vazio); linha decidida em mais de uma parte; contagem diferente de EXPECTED
(mudanças, causas, eventos e o teste de C); FRE com total diferente de ON + PN ou divisão por classe que não soma a PN; casos_extremos.csv com
me_documental diferente da origem; linha de B com razão do capital acima do limite (falta patrimônio); linha de B com valor cujo FRE não é o
último lido entregue até a; salto de preço acima de FATOR_SALTO sem evento e fora de SALTO_CONFERIDO (ou SALTO_CONFERIDO sem o salto); alteração
fora das linhas decididas ou em outra coluna; ordem das linhas alterada.
Saídas: capitalizacao_documental_contemporanea.parquet, correcoes_capitalizacao_unica.csv, revisao_b_documento_seguinte.csv (linhas de B com
total do FRE fora de [0,5; 2] contra o documento seguinte; só revisão, porque o seguinte é posterior a a), c_nao_testadas.csv (linhas de A sem
capital ou patrimônio aqui) e manifest.json (sha256 de todos os insumos). Com as três partes grava na pasta do script; com menos, em rascunho_<partes>.
Idempotente.
"""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet"
SRC_SHA256 = "2b6d4b36bde2e7245874dba6d037b4d86efb5a97da4d8dd5e2b07eec0fa7246e"
REVIEW = ROOT / "data/audits/capital_2011_2019_20261129/revisao_36.csv"
REVIEW_SHA256 = "054e415e8219fec1a27bf1b2f186d75182902f5809dac1899e53488c2790de4c"
I7D = ROOT / "data/audits/capitalizacao_unica_20261203/insumos_7d"
FRE = I7D / "fre_capital_lido.csv"
FRE_SHA256 = "c5626f574e88a0f7c87dc977e38180049dbf78f2b8d0926e9efb1a909cd6b200"
FRE_DOCS = I7D / "fre_capital_documentos.csv"
FRE_DOCS_SHA256 = "f77cd621cfc720ab186496a1090aad2342bff73d054f27153f1db9848c8200e2"
COMP = ROOT / "data/audits/capitalizacao_unica_20261203/complemento_fre_20261203"  # mesmas colunas, mesmo leitor (LEIA_ME.md de lá)
FRE_COMP = COMP / "fre_capital_lido.csv"
FRE_COMP_SHA256 = "a09f619966df6b1e436541f61402b689a91284f332d58f26021f579661d539e7"
FRE_DOCS_COMP = COMP / "fre_capital_documentos.csv"
FRE_DOCS_COMP_SHA256 = "b5a96c4e380e4907bf6e0144e89c1ffc0a3f5a99d95945852cfc1bd996d59fde"
FRE_SETS = ((FRE, FRE_SHA256, FRE_COMP, FRE_COMP_SHA256), (FRE_DOCS, FRE_DOCS_SHA256, FRE_DOCS_COMP, FRE_DOCS_COMP_SHA256))
EV = ROOT / "data/research/eventos_b3_20261126/eventos_acoes.parquet"
EV_SHA256 = "6529849dc196e00f2573fdbbf1627ddbdb99d01675fe1f34163dcb41852c39cc"
EMISSORES = ROOT / "data/research/eventos_b3_20261126/emissores.parquet"
EMISSORES_SHA256 = "5d1a08c70d516b334c93e5495c27c67ae6bf49760de39263352225b8b8cb6b24"
EXTREMOS = I7D / "limite_escala/casos_extremos.csv"
EXTREMOS_SHA256 = "4426e5e407757eb3901807cf76500d7f9011bbe0ee4d2c166501cd43d87908d9"
# só para contar o efeito na v17 (manifest); não entram no valor
V17_BASE = ROOT / "data/exports/mestrado_didatico_v17_20261030/base_principal.parquet"
V17_PAINEL = ROOT / "data/audits/formacao_v17_20261030/resultado/painel_formacao.parquet"
PARTS = ("A", "B", "C")

# Parte B. Escopo: só os meses que a formação lê (decisão do pesquisador, 04/12/2026). A alternativa recusada, recuar até 12/2010, seria acrescentar
# "2010-12" e "2011-03" (a formação não lê esses meses)
ESCOPO_B = ("2011-06", "2011-09", "2011-12", "2012-03")
TIPOS_B = ("emitido", "integralizado", "subscrito")  # ordem de desempate na mesma data de aprovação (a da auditoria 2011-2019)
K_AUMENTO = 0.5
# True (decisão do pesquisador, 05/12/2026): se a posição escolhida é só aumento, vale outra posição não marcada da mesma data de aprovação, na
# ordem de TIPOS_B e depois a entrega mais recente; sem outra, NA. Nas linhas com valor, a trava do último FRE lido faz dela uma posição do mesmo
# FRE (dá valor às 4 linhas da 022454, 2011-06 a 2012-03). False: posição escolhida só aumento sempre vira NA (recuo 103, so_aumento 13).
AUMENTO_OUTRA_POSICAO = True
TESOURARIA = "T2"  # "T2" (decisão do pesquisador, 04/12/2026): zero, marca sem_tes (convenção da capitalização atual); "T1": NA, tesouraria_sem_documento
CLASSES_FRE = {"1": "PNA", "2": "PNB", "3": "PNC", "4": "PND"}  # CodigoClasseAprf do FRE; outro código não tem coluna de preço
EVENTOS = ("DESDOBRAMENTO", "GRUPAMENTO", "BONIFICACAO")
# ex até tantos dias antes da entrega: o quadro de capital pode estar desatualizado, janela ambígua; ex mais de tantos dias antes: presume-se que o
# evento já está no FRE (decisão do pesquisador, 05/12/2026; presunção, não prova documental)
JANELA_EX_DIAS = 30
FATOR_SALTO = 2.0  # trava de continuidade de preço: o menor desdobramento usual (1:2); escolha de implementação, não validada
# linhas com valor de B cujo salto de preço foi conferido um a um: não há evento não aplicado (a quantidade não muda)
SALTO_CONFERIDO = {("BR_CVM_007544", "2011-06"): "ON de 0,41 (05/2011) a 2,98 (06/2011) e 3,10 (07/2011), volta a 0,57 em 08/2011; a PN não salta; "
                                                 "o FRE 9378 traz 14.566.031 ON e 28.026.779 PN, as mesmas do FRE 11631 de 09/2011; nenhum evento na lista"}
TOL_PROVA = 0.005  # quantidade do FRE anterior × razão do evento igual à da posição, a 0,5%
ISIN_CLASSE = {"ACNOR": "ON", "ACNPR": "PN", "ACNPA": "PNA", "ACNPB": "PNB", "ACNPC": "PNC", "ACNPD": "PND"}
# Parte C
LIMITE_C = 1000
LIMITE_BUSCA_C = 100  # casos_extremos.csv traz toda linha com alguma razão acima de 100 ou abaixo de 1/100
FATOR_PROVADO = {}  # (company_id, ano_mes) -> documento entregue até a que prova o fator de cotação; nenhum até hoje

EXPECTED = {"A": {"valor_para_valor": 119, "vazio_para_valor": 5, "vazio_continua_vazio": 2},
            "B": {"vazio_para_valor": 107, "vazio_continua_vazio": 124},
            "C": {"valor_para_vazio": 6}}
# com o complemento de 03/12/2026 (antes: recuo 91, sem_fre_lido 80, sem_quantidade 31, classe_sem_preco 19, so_aumento 7, documento_mais_novo 3)
# e com AUMENTO_OUTRA_POSICAO = True (decidido em 05/12/2026; com False: recuo 103, so_aumento 13)
EXPECTED_CAUSAS_B = {"B:recuo_fre": 107, "B:NA:sem_fre_lido": 11, "B:NA:sem_quantidade": 58, "B:NA:classe_sem_preco": 46,
                     "B:NA:posicao_so_aumento": 9}
EXPECTED_EVENTOS_B = {"ja_no_fre": 5, "provado_no_fre": 4}  # nenhum evento aplicado nem sem prova no escopo
# C: linhas mensais com valor depois de A e B, por fonte do teste e resultado; nao_testada_aqui vai para c_nao_testadas.csv
EXPECTED_C_TESTE = {"b_capital_ate_limite|False": 107, "extremos|False": 699, "extremos|True": 6, "razoes_ate_100_na_origem|False": 52566,
                    "nao_testada_aqui": 6}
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


def sha(path, expected, name):
    if compute_file_sha256(path) != expected:
        raise SystemExit(f"{name} com outro sha256")


def part_a(cur) -> pl.DataFrame:
    sha(REVIEW, REVIEW_SHA256, "revisao_36.csv")
    r = pl.read_csv(REVIEW, infer_schema_length=0).filter(pl.col("veredito") == "erro_provado")
    for x in r.iter_rows(named=True):
        if not (x["documentos"] or "").strip() or not (x["sha256"] or "").strip() or not (x["motivo"] or "").strip():
            raise SystemExit(f"{x['company_id']} {x['formacao']}: erro provado sem documento, sha256 ou motivo")
    return r.select("company_id", pl.col("formacao").str.slice(0, 7).alias("ano_mes"), pl.lit("mensal").alias("finalidade"),
                    pl.col("valor_de_mercado_antes").cast(pl.Float64).alias("@antes"), pl.col("valor_de_mercado_depois").cast(pl.Float64).alias("@depois"),
                    pl.lit("A:erro_provado").alias("@correcao"))


def read_union(p7d, s7d, pcomp, scomp):
    """União do lote do 7d e do complemento (sha256 de ambos conferidos). Um documento nos dois só é aceito com conteúdo idêntico (e entra uma
    vez); com conteúdo diferente, para."""
    sha(p7d, s7d, p7d.relative_to(ROOT).as_posix())
    sha(pcomp, scomp, pcomp.relative_to(ROOT).as_posix())
    a, b = pl.read_csv(p7d, infer_schema_length=0), pl.read_csv(pcomp, infer_schema_length=0)
    if a.columns != b.columns:
        raise SystemExit(f"{pcomp.name}: colunas diferentes do 7d")
    for d in sorted(set(a["doc"]) & set(b["doc"])):
        x, y = (f.filter(pl.col("doc") == d).sort(a.columns) for f in (a, b))
        if not x.equals(y):
            raise SystemExit(f"{pcomp.name}: documento {d} com conteúdo diferente no 7d e no complemento")
    return pl.concat([a, b.filter(~pl.col("doc").is_in(a["doc"].implode()))])


def fre_positions():
    f = read_union(*FRE_SETS[0]).with_columns(
        pl.col("entrega", "aprovacao").str.to_date("%Y-%m-%d"), pl.col("versao").cast(pl.Int64),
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


def capital_known(ps, a):
    """Capital social em reais conhecido até a, como medir_limite.py: por documento, a aprovação mais recente (empate, o maior valor), autorizado
    fora, aprovação até a entrega; vale o último documento entregue até a."""
    by_doc = {}
    for p in ps:
        if p["entrega"] <= a and p["tipo"] != "autorizado" and (p["valor_capital"] or 0) > 0 and p["aprovacao"] <= p["entrega"]:
            k = (p["entrega"], p["doc"])
            if k not in by_doc or (p["aprovacao"], p["valor_capital"]) > (by_doc[k]["aprovacao"], by_doc[k]["valor_capital"]):
                by_doc[k] = p
    return by_doc[max(by_doc)]["valor_capital"] if by_doc else None


def b3_events():
    sha(EV, EV_SHA256, "eventos_acoes.parquet")
    sha(EMISSORES, EMISSORES_SHA256, "emissores.parquet")
    ev = pl.read_parquet(EV).filter(pl.col("label").is_in(EVENTOS)).join(pl.read_parquet(EMISSORES).select("code", "company_id").unique(), on="code")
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


def choose(ps, a):
    """Posição do FRE para a data a (regra da parte B). Devolve (posição ou None, causa ou None)."""
    known = [p for p in ps if p["entrega"] <= a and p["tipo"] in TIPOS_B and p["total"] > 0 and p["aprovacao"] <= p["entrega"]]
    if not known:
        return None, "sem_quantidade"
    m = max(p["aprovacao"] for p in known)

    def so_aumento(p):
        return p["valor_capital"] is not None and any(
            q["aprovacao"] <= p["aprovacao"] and q["valor_capital"] is not None and p["total"] < K_AUMENTO * q["total"]
            and p["valor_capital"] < K_AUMENTO * q["valor_capital"] for q in known)
    ok = sorted((p for p in known if p["aprovacao"] == m), key=lambda p: (TIPOS_B.index(p["tipo"]), -p["entrega"].toordinal(), -int(p["doc"])))
    if AUMENTO_OUTRA_POSICAO:
        ok = [p for p in ok if not so_aumento(p)]
    if not ok or so_aumento(ok[0]):
        return None, "posicao_so_aumento"
    top = ok[0]
    same = {(p["on"], p["pn"], tuple(sorted(p["cl"].items()))) for p in ok if p["doc"] == top["doc"] and p["tipo"] == top["tipo"]}
    return (top, "posicao_ambigua") if len(same) > 1 else (top, None)


def class_qty(p, classe):
    if classe in (None, "ON", "PN"):
        return {"ON": p["on"], "PN": p["pn"], None: p["total"]}[classe]
    return sum(v for k, v in p["cl"].items() if CLASSES_FRE.get(k) == classe)


def events_for(evs, pos, ps, d, a):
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
        if ex_known and e["ultimo_com"] < E - timedelta(days=JANELA_EX_DIAS):
            desc.append("ja_no_fre " + tag)
            continue
        alvo = class_qty(pos, e["classe"])
        prova = [p for p in ps if ex_known and p["doc"] != pos["doc"] and p["entrega"] <= min(a, e["ultimo_com"]) and p["tipo"] in TIPOS_B
                 and alvo > 0 and abs(class_qty(p, e["classe"]) * e["razao"] / alvo - 1) < TOL_PROVA]
        if prova:
            desc.append(f"provado_no_fre {tag} (FRE {prova[0]['doc']} de {prova[0]['entrega']} antes da data ex)")
            continue
        return None, "sem_prova " + tag, "evento_sem_prova"
    return fat, "; ".join(desc) or None, None


def prev_month(ym):
    y, m = int(ym[:4]), int(ym[5:7]) - 1
    return f"{y - (m == 0):04d}-{m or 12:02d}"


def price_jump(prices, evs, cid, p, ym, classes):
    """Trava de continuidade: maior salto de preço entre dois meses seguidos, de cada classe usada, do mês anterior à entrega do FRE até ym, sem
    evento da B3 (qualquer um de EVENTOS, aplicado ou não) com data ex entre os dois fins de mês. Devolve (fator, descrição) ou None."""
    months, m = [], ym
    while m >= prev_month(p["entrega"].strftime("%Y-%m")):
        months.append(m)
        m = prev_month(m)
    worst = None
    for k in classes:
        ser = [(m, prices[(cid, m)][1].get(k)) for m in reversed(months) if (cid, m) in prices]
        ser = [(m, prices[(cid, m)][0], v) for m, v in ser if v is not None and v > 0]
        for (m0, d0, v0), (m1, d1, v1) in zip(ser, ser[1:]):
            f = max(v1 / v0, v0 / v1)
            if f > FATOR_SALTO and not any(e["ultimo_com"] is not None and d0 <= e["ultimo_com"] < d1 for e in evs):
                if worst is None or f > worst[0]:
                    worst = (f, f"{k} de {v0:g} ({m0}) a {v1:g} ({m1})")
    return worst


def part_b(cur) -> tuple[pl.DataFrame, dict]:
    pos, evs = fre_positions(), b3_events()
    docs = read_union(*FRE_SETS[1]).with_columns(pl.col("entrega").str.to_date("%Y-%m-%d"))
    first_doc = dict(docs.group_by("company_id").agg(pl.col("entrega").min()).iter_rows())
    docs_by = {}
    for x in docs.iter_rows(named=True):
        docs_by.setdefault(x["company_id"], []).append((x["entrega"], int(x["doc"])))
    pcols = [c for c in cur.columns if c.startswith("p_")]
    prices = {(r["company_id"], r["ano_mes"]): (r["d"], {c[2:]: r[c] for c in pcols})
              for r in cur.filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "d", *pcols).iter_rows(named=True)}
    saltos = set()
    scope = cur.filter((pl.col("finalidade") == "mensal") & pl.col("ano_mes").is_in(ESCOPO_B) & pl.col("me_documental").is_null())
    rows, n_ev = [], {}
    for r in scope.iter_rows(named=True):
        x = dict.fromkeys(FIX_SCHEMA) | {k: r[k] for k in KEY} | {"@antes": None}
        ps = pos.get(r["company_id"], [])
        if not ps or first_doc.get(r["company_id"], date.max) > r["a"]:
            rows.append(x | {"@correcao": "B:NA:sem_fre_lido"})
            continue
        p, causa = choose(ps, r["a"])
        if p is not None:
            x |= {"@fre_doc_unica": p["doc"], "@fre_versao_unica": p["versao"], "@fre_entrega_unica": p["entrega"], "@fre_sha256_unica": p["sha256"],
                  "@fre_aprovacao_unica": p["aprovacao"], "@fre_tipo_unica": p["tipo"]}
        novo = [r[c] for c in ("pub_ON", "pub_PN") if r[c] is not None and r[c] <= r["a"]]
        if not causa and novo and max(novo) > p["entrega"]:
            causa = "documento_mais_novo_nao_lido"  # a própria linha cita documento de quantidade entregue depois do FRE e até a
        if causa:
            rows.append(x | {"@correcao": "B:NA:" + causa})
            continue
        fat, desc, causa = events_for(evs.get(r["company_id"], []), p, ps, r["d"], r["a"])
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
        if TESOURARIA == "T1":
            rows.append(x | {"@correcao": "B:NA:tesouraria_sem_documento"})
            continue
        ultimo = max(e for e in docs_by[r["company_id"]] if e[0] <= r["a"])
        if (p["entrega"], int(p["doc"])) != ultimo:
            raise SystemExit(f"parte B: {r['company_id']} {r['ano_mes']} usa o FRE {p['doc']}, mas o último FRE lido entregue até a é o {ultimo[1]}; "
                             "conferir (cobertura dos FREs lidos)")
        salto = price_jump(prices, evs.get(r["company_id"], []), r["company_id"], p, r["ano_mes"], q)
        if salto is not None:
            if (r["company_id"], r["ano_mes"]) not in SALTO_CONFERIDO:
                raise SystemExit(f"parte B: {r['company_id']} {r['ano_mes']}: preço salta {salto[0]:.1f} vezes ({salto[1]}) entre a entrega do FRE e d, "
                                 "sem evento da B3; conferir e registrar em SALTO_CONFERIDO")
            saltos.add((r["company_id"], r["ano_mes"]))
        rows.append(x | {"@correcao": "B:recuo_fre", "@depois": sum(q[k] * price[k] for k in q), "@tesouraria_unica": "sem_tes"})
    if saltos != set(SALTO_CONFERIDO):
        raise SystemExit(f"parte B: SALTO_CONFERIDO {sorted(SALTO_CONFERIDO)} diferente dos saltos achados {sorted(saltos)}")
    out = pl.DataFrame(rows, schema=FIX_SCHEMA)
    causas = dict(out.group_by("@correcao").len().iter_rows())
    if causas != EXPECTED_CAUSAS_B or n_ev != EXPECTED_EVENTOS_B:
        raise SystemExit(f"parte B: causas {causas} != {EXPECTED_CAUSAS_B} ou eventos {n_ev} != {EXPECTED_EVENTOS_B}")
    return out, pos


def part_c(cur, fix_b, pos) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Linhas mensais com me > 0 depois de A e B: as duas razões acima de LIMITE_C, sem prova do fator, ficam NA."""
    sha(EXTREMOS, EXTREMOS_SHA256, "casos_extremos.csv")
    ext = pl.read_csv(EXTREMOS, infer_schema_length=None).select(*KEY, pl.col("me_documental").alias("@me_ext"), "capital",
                                                                  pl.col("equity_total").cast(pl.Float64))
    src = pl.read_parquet(SRC, columns=KEY + ["me_documental"])
    j = ext.join(src, on=KEY, how="left")
    if j["me_documental"].null_count() or ((j["me_documental"] - j["@me_ext"]).abs() > TOL * j["@me_ext"].abs()).any():
        raise SystemExit("casos_extremos.csv com me_documental diferente da origem")
    m = (cur.filter((pl.col("finalidade") == "mensal") & (pl.col("me_documental") > 0))
         .join(src.rename({"me_documental": "@me_src"}), on=KEY, how="left").join(ext.drop("@me_ext"), on=KEY, how="left")
         .join(fix_b.select(*KEY, pl.lit(True).alias("@b")), on=KEY, how="left"))
    rows, falta = [], []
    for r in m.iter_rows(named=True):
        me = r["me_documental"]
        if r["@b"]:
            cap, pl_ = capital_known(pos.get(r["company_id"], []), r["a"]), None
            teste = "b_sem_capital" if cap is None else "b_capital_ate_limite" if me / cap <= LIMITE_C else "b_falta_patrimonio"
            if teste == "b_falta_patrimonio":
                raise SystemExit(f"parte C: {r['company_id']} {r['ano_mes']} de B com valor/capital > {LIMITE_C}; o patrimônio não está aqui")
        elif r["capital"] is not None or r["equity_total"] is not None:
            cap, pl_ = r["capital"], r["equity_total"]
            teste = "extremos"
        elif r["@me_src"] is not None and me <= r["@me_src"] * LIMITE_C / LIMITE_BUSCA_C:
            cap, pl_, teste = None, None, "razoes_ate_100_na_origem"
        else:
            falta.append({k: r[k] for k in KEY} | {"me_documental": me, "me_documental_origem": r["@me_src"], "motivo":
                          "vazio_na_origem" if r["@me_src"] is None else f"valor de A mais de {LIMITE_C // LIMITE_BUSCA_C} vezes o da origem"})
            continue
        rc = me / cap if cap else None
        rp = me / pl_ if pl_ is not None and pl_ > 0 else None
        hit = rc is not None and rp is not None and rc > LIMITE_C and rp > LIMITE_C and (r["company_id"], r["ano_mes"]) not in FATOR_PROVADO
        rows.append({k: r[k] for k in KEY} | {"teste": teste, "hit": hit, "@antes": me, "rc": rc, "rp": rp})
    t = pl.DataFrame(rows, schema={**{k: pl.String for k in KEY}, "teste": pl.String, "hit": pl.Boolean, "@antes": pl.Float64,
                                   "rc": pl.Float64, "rp": pl.Float64})
    got = {f"{k}|{h}": n for k, h, n in t.group_by("teste", "hit").len().sort("teste", "hit").iter_rows()} | {"nao_testada_aqui": len(falta)}
    if got != EXPECTED_C_TESTE:
        raise SystemExit(f"parte C: teste {got} != {EXPECTED_C_TESTE}")
    fix = t.filter("hit").select(*KEY, "@antes", pl.lit(None, pl.Float64).alias("@depois"), pl.lit("C:NA:escala_contradiz_capital").alias("@correcao"),
                                 pl.col("rc").alias("@razao_capital_unica"), pl.col("rp").alias("@razao_pl_unica"))
    return fix, pl.DataFrame(falta, schema={**{k: pl.String for k in KEY}, "me_documental": pl.Float64, "me_documental_origem": pl.Float64,
                                            "motivo": pl.String})


def kind(before: pl.Expr, after: pl.Expr) -> pl.Expr:
    return (pl.when(before.is_null() & after.is_null()).then(pl.lit("vazio_continua_vazio")).when(before.is_null()).then(pl.lit("vazio_para_valor"))
            .when(after.is_null()).then(pl.lit("valor_para_vazio")).otherwise(pl.lit("valor_para_valor")))


def apply(src, fix):
    """Aplica as decisões sobre src, com as travas de casamento e de alteração. Devolve a saída com as colunas de registro."""
    if fix.select(KEY).is_duplicated().any():
        raise SystemExit("linha decidida em mais de uma parte")
    out = src.with_row_index("_i").join(fix, on=KEY, how="left")
    decided = pl.col("@correcao").is_not_null()
    hit = out.filter(decided)
    if hit.height != fix.height or out.height != src.height:
        raise SystemExit("linha mensal ausente ou repetida")
    both = hit.filter(pl.col("me_documental").is_not_null() | pl.col("@antes").is_not_null())
    if both["me_documental"].null_count() or both["@antes"].null_count() or ((both["me_documental"] - both["@antes"]).abs() > TOL * both["@antes"].abs()).any():
        raise SystemExit("me_documental da origem diferente do valor antes da decisão: a correção não casa")
    out = out.with_columns(pl.when(decided).then(pl.col("me_documental")).otherwise(None).alias("me_documental_antes_unica"),
                           pl.col("@correcao").alias("correcao_unica"), *[pl.col("@" + k).alias(k) for k in EXTRA],
                           pl.when(decided).then(pl.col("@depois")).otherwise(pl.col("me_documental")).alias("me_documental")).sort("_i")
    out = out.select(*src.columns, *RECORD)
    same = out.select(src.columns).drop("me_documental").equals(src.drop("me_documental"))
    changed = out.filter(pl.col("me_documental").ne_missing(src["me_documental"]))
    if not same or changed.height != fix.filter(pl.col("@antes").ne_missing(pl.col("@depois"))).height:
        raise SystemExit("alteração fora das linhas decididas")
    return out


def build(parts=PARTS):
    sha(SRC, SRC_SHA256, "origem")
    src = pl.read_parquet(SRC)
    norm = lambda f: f.select([pl.col(c) if c in f.columns else pl.lit(None, t).alias(c) for c, t in FIX_SCHEMA.items()])  # noqa: E731
    fix, extra = norm(part_a(src) if "A" in parts else pl.DataFrame(schema=FIX_SCHEMA)), {}
    cur = apply(src, fix)
    fix_b, pos = pl.DataFrame(schema=FIX_SCHEMA), {}
    if "B" in parts:
        fix_b, pos = part_b(cur)
        fix = pl.concat([fix, fix_b])
        cur = apply(src, fix)
    if "C" in parts:
        if "B" not in parts:
            pos = fre_positions()
        fix_c, extra["c_nao_testadas"] = part_c(cur, fix_b, pos)
        fix = pl.concat([fix, norm(fix_c)])  # C só toca linha que A e B não decidiram (trava de duplicidade em apply): o valor antes é o da origem
        cur = apply(src, fix)
    for p in parts:
        got = dict(fix.filter(pl.col("@correcao").str.starts_with(p + ":")).group_by(kind(pl.col("@antes"), pl.col("@depois"))).len().iter_rows())
        if got != EXPECTED[p]:
            raise SystemExit(f"parte {p}: contagem {got} != {EXPECTED[p]}")
    record = (cur.filter(pl.col("correcao_unica").is_not_null())
              .select("company_id", "ano_mes", "finalidade", "d", "a", "me_documental_antes_unica", "me_documental", "correcao_unica",
                      kind(pl.col("me_documental_antes_unica"), pl.col("me_documental")).alias("mudanca"), *EXTRA))
    if "B" in parts:
        extra["revisao_b_documento_seguinte"] = review_next(cur)
    return cur, record, extra


def review_next(out):
    """Linhas de B com posição do FRE: total usado contra as emitidas (ON + PN) da primeira linha mensal seguinte com me_documental. Só revisão:
    o documento seguinte é posterior a a e não muda valor."""
    b = out.filter(pl.col("correcao_unica").str.starts_with("B:") & pl.col("fre_doc_unica").is_not_null())
    tot = pl.col("fre_quantidades_unica").str.extract_all(r"=(\d+)").list.eval(pl.element().str.slice(1).cast(pl.Float64)).list.sum()
    b = b.with_columns(tot.alias("total_fre"))
    nxt = (out.filter((pl.col("finalidade") == "mensal") & pl.col("me_documental").is_not_null() & pl.col("emitidas_ON").is_not_null())
           .select("company_id", pl.col("ano_mes").alias("mes_seguinte"), (pl.col("emitidas_ON") + pl.col("emitidas_PN").fill_null(0)).alias("total_seguinte"),
                   "doc_ON", "tipo_doc_ON", "pub_ON"))
    j = (b.select("company_id", "ano_mes", "a", "correcao_unica", "fre_doc_unica", "fre_entrega_unica", "fre_aprovacao_unica", "fre_tipo_unica",
                  "fre_quantidades_unica", "total_fre").join(nxt, on="company_id", how="left").filter(pl.col("mes_seguinte") > pl.col("ano_mes"))
         .sort("mes_seguinte").group_by("company_id", "ano_mes", maintain_order=True).first())
    j = b.select("company_id", "ano_mes").join(j, on=["company_id", "ano_mes"], how="left").with_columns(
        (pl.col("total_seguinte") / pl.col("total_fre")).alias("razao_seguinte_sobre_fre"))
    return (j.filter((pl.col("razao_seguinte_sobre_fre") < 0.5) | (pl.col("razao_seguinte_sobre_fre") > 2) | pl.col("total_fre").is_null()
                     | pl.col("total_seguinte").is_null()).sort("company_id", "ano_mes"))


def v17_effect(out):
    """Linhas de B e C lidas pelo painel de formação da v17 e formações da base v17 que ganham ou perdem valor (contagem, não entra no valor)."""
    res = {}
    if not V17_BASE.exists() or not V17_PAINEL.exists():
        return {"v17": "base ou painel da v17 ausente neste computador"}
    rec = out.filter(pl.col("correcao_unica").is_not_null() & (pl.col("finalidade") == "mensal")).select("company_id", "ano_mes", "correcao_unica", "me_documental")
    for nome, path in (("painel_formacao", V17_PAINEL), ("base_principal", V17_BASE)):
        v = pl.read_parquet(path, columns=["company_id", "formation_date", "market_value"]).with_columns(
            pl.col("formation_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes"))
        j = rec.join(v, on=["company_id", "ano_mes"], how="inner").with_columns(pl.col("correcao_unica").str.extract(r"^(B:recuo_fre|B:NA|[A-C])").alias("g"))
        res[nome] = {"sha256": compute_file_sha256(path), "lidas_por_correcao": dict(sorted(j.group_by("g").len().iter_rows())),
                     "ganham_valor_por_correcao_e_mes": {f"{g}|{m}": n for g, m, n in j.filter(pl.col("market_value").is_null() & pl.col("me_documental").is_not_null())
                                                         .group_by("g", "ano_mes").len().sort("g", "ano_mes").iter_rows()},
                     "perdem_valor": j.filter(pl.col("market_value").is_not_null() & pl.col("me_documental").is_null()).height}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parte", action="append", choices=PARTS)
    a = ap.parse_args()
    parts = tuple(p for p in PARTS if p in (a.parte or PARTS))
    out_dir = O if parts == PARTS == ("A", "B", "C") else O / ("rascunho_" + "".join(parts))
    out, record, extra = build(parts)
    path = out_dir / "capitalizacao_documental_contemporanea.parquet"
    if path.exists() and pl.read_parquet(path).equals(out):
        print("já gravado, igual ao recalculado")
        return
    if path.exists():
        raise SystemExit("saída existente diferente do recalculado")
    out_dir.mkdir(exist_ok=True)
    out.write_parquet(path, compression="zstd")
    record.write_csv(out_dir / "correcoes_capitalizacao_unica.csv")
    for name, frame in extra.items():
        frame.write_csv(out_dir / f"{name}.csv")
    inputs = {SRC: SRC_SHA256, REVIEW: REVIEW_SHA256}
    if "B" in parts or "C" in parts:
        inputs |= {FRE: FRE_SHA256, FRE_COMP: FRE_COMP_SHA256}
    if "B" in parts:
        inputs |= {FRE_DOCS: FRE_DOCS_SHA256, FRE_DOCS_COMP: FRE_DOCS_COMP_SHA256, EV: EV_SHA256, EMISSORES: EMISSORES_SHA256}
    if "C" in parts:
        inputs |= {EXTREMOS: EXTREMOS_SHA256}
    (out_dir / "manifest.json").write_text(json.dumps({
        "origem": SRC.relative_to(ROOT).as_posix(), "origem_sha256": SRC_SHA256, "partes": list(parts),
        "insumos": {p.relative_to(ROOT).as_posix(): s for p, s in inputs.items()},
        "regras": {"ESCOPO_B": list(ESCOPO_B), "TIPOS_B": list(TIPOS_B), "K_AUMENTO": K_AUMENTO, "TESOURARIA": TESOURARIA, "EVENTOS": list(EVENTOS),
                   "JANELA_EX_DIAS": JANELA_EX_DIAS, "AUMENTO_OUTRA_POSICAO": AUMENTO_OUTRA_POSICAO,
                   "FATOR_SALTO": FATOR_SALTO, "SALTO_CONFERIDO": {f"{k[0]}|{k[1]}": v for k, v in SALTO_CONFERIDO.items()}, "LIMITE_C": LIMITE_C, "FATOR_PROVADO": {f"{k[0]}|{k[1]}": v for k, v in FATOR_PROVADO.items()}},
        "linhas": out.height, "decididas": record.height,
        "por_parte_e_mudanca": {f"{c}|{k}": n for c, k, n in record.group_by("correcao_unica", "mudanca").len().sort("correcao_unica", "mudanca").iter_rows()},
        "eventos_b": EXPECTED_EVENTOS_B, "teste_c": EXPECTED_C_TESTE, "efeito_v17": v17_effect(out),
        "saidas_sha256": {f.name: compute_file_sha256(f) for f in sorted(out_dir.glob("*.csv")) if f.stem in ("correcoes_capitalizacao_unica", *extra)}
        | {path.name: compute_file_sha256(path)}}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(record.group_by("correcao_unica", "mudanca").len().sort("correcao_unica", "mudanca"))


if __name__ == "__main__":
    main()
