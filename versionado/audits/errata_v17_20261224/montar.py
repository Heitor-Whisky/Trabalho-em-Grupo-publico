"""Reúne numa lista única as erratas da v17 que estavam espalhadas.

Só lê arquivos versionados. Não corrige a v17: registra o valor entregue, o valor certo
(quando existe prova ou medição) e a fonte. Cada `valor_v17` é conferido contra o arquivo
entregue; divergência numa célula que a entrega tem interrompe o programa.

    python versionado/audits/errata_v17_20261224/montar.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[3]
AQUI = Path(__file__).resolve().parent
AUD = RAIZ / "versionado" / "audits"
CAP = RAIZ / "versionado" / "live" / "capitalizacao"
BASE = RAIZ / "versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet"
PAINEL = RAIZ / "versionado/exports/v17_20261030/painel_fundamentos.parquet"

PROVADO = "provado"
MEDIDO = "medido, a confirmar na rodada nova"
CONFIRMADO = "confirmado na Base 4.0"
VAZIO = "o certo é ficar sem valor"
DEPENDE = "depende da rodada nova"

COLUNAS = [
    "onde", "company_id", "companhia", "ticker", "data_formacao", "data_referencia", "variavel",
    "unidade", "valor_v17", "valor_certo", "situacao", "natureza", "causa", "fonte",
    "tambem_mudam", "observacao", "conferido_na_v17",
]
# Colunas calculadas a partir da variável corrigida: mudam junto e não viram linha própria.
DERIVADAS = {
    "market_value": "ln_me, bm, ln_bm, bm_pl_total",
    "return_future_pct": "return_future e as cópias winsorizadas",
    "cash": "cash_assets_pct",
    "debt_assets_pct": "financial_debt_identified",
    "net_income_total_ttm": "roa_pct",
    "revenue_ttm": "asset_turnover",
    "cfo_ttm": "cfo_assets_pct",
}

linhas: list[dict] = []


def texto(valor: object) -> str:
    return "" if valor is None or (isinstance(valor, float) and np.isnan(valor)) else " ".join(str(valor).split())


def numero(valor: object) -> float:
    return float(pd.to_numeric(valor, errors="coerce"))


def iguais(a: float, b: float, rtol: float = 1e-6, atol: float = 0.0) -> bool:
    if np.isnan(a) or np.isnan(b):
        return bool(np.isnan(a) and np.isnan(b))
    return bool(np.isclose(a, b, rtol=rtol, atol=atol))


def ler(caminho: Path) -> pd.DataFrame:
    return pd.read_csv(caminho, sep=None, engine="python")


base = pd.read_parquet(BASE)
base["formacao"] = base["formation_date"].astype(str).str[:10]
base["referencia"] = base["reference_date"].astype(str).str[:10]
B = base.set_index(["company_id", "formacao"], drop=False)
FORMACAO_DE = base.groupby(["company_id", "referencia"])["formacao"].agg("; ".join).to_dict()
painel = pd.read_parquet(PAINEL)
painel["referencia"] = painel["reference_date"].astype(str).str[:10]
P = painel.set_index(["company_id", "referencia"], drop=False)
NOMES = {**painel.groupby("company_id")["name"].last().to_dict(), **base.groupby("company_id")["name"].last().to_dict()}


def na_base(company_id: str, formacao: str, variavel: str, valor: float, certo: float, *, situacao: str,
            natureza: str, causa: object, fonte: str, observacao: str = "", unidade: str = "", atol: float = 0.0) -> None:
    """Linha da base didática. Sai da lista o que não está na base ou que não muda."""
    if (company_id, formacao) not in B.index:
        return
    linha = B.loc[(company_id, formacao)]
    entregue = numero(linha[variavel])
    if not iguais(entregue, valor, atol=atol):
        raise SystemExit(f"{fonte}: {company_id} {formacao} {variavel}: v17 {entregue}, fonte {valor}")
    if situacao not in (DEPENDE,) and iguais(entregue, certo, atol=atol):
        return
    linhas.append({
        "onde": "base", "company_id": company_id, "companhia": NOMES.get(company_id, ""), "ticker": texto(linha["ticker"]),
        "data_formacao": formacao, "data_referencia": linha["referencia"], "variavel": variavel, "unidade": unidade,
        "valor_v17": entregue, "valor_certo": np.nan if situacao == DEPENDE else certo, "situacao": situacao,
        "natureza": natureza, "causa": texto(causa), "fonte": fonte, "tambem_mudam": DERIVADAS.get(variavel, ""),
        "observacao": observacao, "conferido_na_v17": "sim",
    })


def no_painel(company_id: str, referencia: str, variavel: str, valor: float, certo: float, *, situacao: str,
              natureza: str, causa: object, fonte: str, observacao: str = "", unidade: str = "",
              reapresentada: bool = False) -> None:
    """Célula do painel, na visão da data ou na reapresentada."""
    coluna = f"{variavel}_restated" if reapresentada else variavel
    tem = (company_id, referencia) in P.index and coluna in P.columns
    if tem:
        entregue = numero(P.loc[(company_id, referencia), coluna])
        if not iguais(entregue, valor):
            raise SystemExit(f"{fonte}: {company_id} {referencia} {coluna}: v17 {entregue}, fonte {valor}")
    if situacao != DEPENDE and iguais(valor, certo):
        return
    formacao = "" if reapresentada else formacoes_iguais(company_id, referencia, variavel, valor)
    ticker = texto(B.loc[(company_id, formacao.split("; ")[0]), "ticker"]) if formacao else ""
    linhas.append({
        "onde": "painel, reapresentado" if reapresentada else "base e painel" if formacao else "painel, na data",
        "company_id": company_id,
        "companhia": NOMES.get(company_id, ""), "ticker": ticker, "data_formacao": formacao,
        "data_referencia": referencia, "variavel": variavel, "unidade": unidade, "valor_v17": valor,
        "valor_certo": np.nan if situacao == DEPENDE else certo, "situacao": situacao, "natureza": natureza,
        "causa": texto(causa), "fonte": fonte,
        "tambem_mudam": DERIVADAS.get(variavel, "") if formacao else "", "observacao": observacao,
        "conferido_na_v17": "sim" if tem else "não: a coluna não está no painel entregue",
    })


def formacoes_iguais(company_id: str, referencia: str, variavel: str, valor: float) -> str:
    """Formações da base que leem este mesmo valor do painel (a base pode ter outro, da data dela)."""
    if variavel not in B.columns:
        return ""
    datas = [f for f in FORMACAO_DE.get((company_id, referencia), "").split("; ") if f]
    return "; ".join(f for f in datas if iguais(numero(B.loc[(company_id, f), variavel]), valor))


def situacao_de(certo: float, normal: str) -> str:
    return VAZIO if np.isnan(certo) else normal


contagem: dict[str, int] = {"retorno: saída da bolsa que a v17 não tinha na base (versionado/live/deslistagem)": len(
    ler(AUD / "b10_formula_dia_ex_20261223/saidas/medicao_janelas_rodada.csv"))}


def fora(motivo: str, quantidade: int = 1) -> None:
    contagem[motivo] = contagem.get(motivo, 0) + quantidade


# --- valor de mercado ------------------------------------------------------------------------------------------
registro = pd.read_csv(CAP / "erro_provado.csv").drop_duplicates(["company_id", "ano_mes"], keep="last")
contra = pd.read_csv(CAP / "erro_provado_contra_base.csv")
contra = contra[contra["finalidade"] == "mensal"].set_index(["company_id", "ano_mes"])
datas = pd.read_csv(CAP / "erro_provado_datas.csv")
datas = datas[datas["arquivo"] == "erro_provado.csv"].drop_duplicates(["company_id", "ano_mes"], keep="last")
datas = datas.set_index(["company_id", "ano_mes"])["data_prova"].to_dict()
FORMACAO_NO_MES = {(c, f[:7]): f for c, f in B.index}
vistos: set[tuple[str, str]] = set()
for r in registro.itertuples():
    chave = (r.company_id, r.ano_mes)
    formacao = FORMACAO_NO_MES.get(chave)
    if formacao is None:
        continue
    vistos.add(chave)
    v17, certo = numero(B.loc[(r.company_id, formacao), "market_value"]), numero(r.depois)
    situacao, observacao = PROVADO, ""
    if chave in contra.index:
        c = contra.loc[chave]
        if c["vale"] == "linha_base" and c["causa"] != "arredondamento":
            # A FF3 2.25 definitiva lê documento mais novo que o do registro.
            situacao = MEDIDO
            observacao = f"O registro de erros provados dava {certo:.0f}; a FF3 2.25 lê documento mais novo ({texto(c['documento'])})."
            certo = numero(c["me_linha_base"])
    prova = texto(datas.get(chave, ""))
    if situacao == PROVADO and prova and prova > formacao:
        observacao = f"O último documento da prova foi entregue em {prova}, depois da formação."
    natureza = "faltava" if np.isnan(v17) else "em aberto" if iguais(v17, certo) else "erro"
    na_base(r.company_id, formacao, "market_value", v17, certo, situacao=situacao, natureza=natureza, unidade="R$",
            causa=r.motivo, fonte=f"versionado/live/capitalizacao/erro_provado.csv ({r.camada}); {texto(r.documento)}",
            observacao=observacao)
# Linhas que o registro não tem e que a FF3 2.25 definitiva mede. A ON sem pregão próprio vale a fração que o estatuto
# lhe dá (`on_por_pn`, de estruturais.json). Diferença de três vezes ou mais não é aceita sem ler o documento.
ff3 = pd.read_csv(AQUI / "insumos" / "ff3_2_25_linhas_da_auditoria.csv").set_index(["company_id", "ano_mes"])
ESTRUTURAIS = {r["company_id"]: r for r in json.loads((CAP / "estruturais.json").read_text(encoding="utf-8"))["regras"]}


def pela_ff3(company_id: str, formacao: str, causa: str, fonte: str) -> None:
    v17, f = numero(B.loc[(company_id, formacao), "market_value"]), ff3.loc[(company_id, formacao[:7])]
    fonte += "; FF3 2.25 definitiva, extrato em versionado/audits/errata_v17_20261224/insumos/ff3_2_25_linhas_da_auditoria.csv"
    certo, regra = numero(f["me_documental"]), ESTRUTURAIS.get(company_id, {}).get("regra")
    if regra and regra["tipo"] == "direitos_economicos":
        if f["on_por_pn"] != regra["denominador"]:
            raise SystemExit(f"{company_id}: fração do estatuto diferente da de estruturais.json")
        certo = (f["q_ON"] / f["on_por_pn"] + f["q_PN_total"]) * f["p_PN"]
    elif regra:
        na_base(company_id, formacao, "market_value", v17, np.nan, situacao=DEPENDE, natureza="em aberto", unidade="R$",
                causa=causa, fonte=fonte, observacao="A classe sem pregão vale pela unit, e essa conta só sai na rodada nova.")
        return
    if abs(certo / v17 - 1) < 0.01:
        fora("valor de mercado: a auditoria duvidou da quantidade e a FF3 2.25 definitiva confirma a v17 (até 1%)")
    elif max(certo / v17, v17 / certo) >= 3:
        na_base(company_id, formacao, "market_value", v17, np.nan, situacao=DEPENDE, natureza="em aberto", unidade="R$",
                causa=causa, fonte=fonte, observacao=f"A FF3 2.25 dá {certo:.0f}, três vezes ou mais de distância da v17: "
                "falta ler o documento antes de aceitar um dos dois.")
    else:
        na_base(company_id, formacao, "market_value", v17, certo, situacao=MEDIDO, natureza="erro", unidade="R$",
                causa=causa, fonte=fonte)


for company_id, mes in [("BR_CVM_021482", "2013-12"), ("BR_CVM_025160", "2025-12"), ("BR_CVM_027740", "2017-12")]:
    if (company_id, mes) in vistos:
        raise SystemExit(f"{company_id} {mes} entrou no registro: rever a linha de espera")
    formacao = FORMACAO_NO_MES[(company_id, mes)]
    pela_ff3(company_id, formacao,
             "A triagem dos dezembros apontou a quantidade de ações da linha como errada; o valor certo não está no registro.",
             "docs/pesquisa/pendencias/capitalizacao_no_pacote.md; "
             "versionado/audits/conferencia_20261209/pc/parte_p11/triagem_dezembro_p11.csv")

base3 = pd.read_csv(AQUI / "insumos" / "base_3_0_contra_v17.csv")
F3 = "Base 3.0 (rodada5); extrato em versionado/audits/errata_v17_20261224/insumos/base_3_0_contra_v17.csv"
for r in base3[base3["variavel"] == "market_value"].itertuples():
    if (r.company_id, r.formation_date[:7]) in vistos:
        continue
    if not np.isnan(r.valor_v17):
        raise SystemExit(f"valor de mercado da Base 3.0 sem linha no registro: {r}")
    na_base(r.company_id, r.formation_date, "market_value", r.valor_v17, r.valor_base3, situacao=MEDIDO, natureza="faltava",
            unidade="R$", causa="A v17 não tinha a quantidade de ações entregue até a data; a Base 3.0 tem.", fonte=F3)

# Casos lidos na auditoria da Base 4.0: a auditoria viu a quantidade de ações como antiga; quem decide é a FF3 2.25.
F_AUD = "versionado/audits/auditoria_base40_20261224/leituras_rodada5.csv"
leituras = pd.read_csv(RAIZ / F_AUD)
leituras = leituras[leituras["na_4_0"] == "some"]
QUANTIDADE = ["quantidade_fre", "quantidade_fre_de_outra_data", "valor_de_mercado"]
mercado_mudou = set(zip(*[base3.loc[base3["variavel"] == "market_value", c] for c in ("company_id", "formation_date")]))
listados = {(x["company_id"], x["data_formacao"]) for x in linhas}
for r in leituras[leituras["conferencia"].isin(QUANTIDADE)].drop_duplicates(["company_id", "signal_date"]).itertuples():
    chave = (r.company_id, r.signal_date)
    if chave in listados:
        continue
    if chave in mercado_mudou:
        raise SystemExit(f"auditoria: {chave} mudou entre a v17 e a Base 3.0; a leitura não vale para a v17")
    pela_ff3(*chave, "A auditoria da Base 4.0 apontou a quantidade de ações como desatualizada.", F_AUD + f" ({r.conferencia})")

# --- retorno da janela seguinte --------------------------------------------------------------------------------
retornos: dict[tuple[str, str], dict] = {}


def retorno(company_id: str, formacao: str, v17: float, certo: float, situacao: str, natureza: str, causa: object,
            fonte: str, observacao: str = "") -> None:
    """A primeira fonte que chega vale; as seguintes só completam a fonte."""
    if (company_id, formacao) not in B.index:
        return
    anterior = retornos.get((company_id, formacao))
    if anterior is None:
        retornos[(company_id, formacao)] = {"v17": v17, "certo": certo, "situacao": situacao, "natureza": natureza,
                                            "causa": causa, "fonte": fonte, "observacao": observacao}
        return
    if fonte not in anterior["fonte"]:
        anterior["fonte"] += "; " + fonte
    if situacao == anterior["situacao"] and not np.isnan(certo) and abs(certo - anterior["certo"]) > 0.01:
        anterior["observacao"] = (anterior["observacao"] + f" {fonte} mede {certo:.4f}.").strip()


A = "versionado/audits/"
d = ler(AUD / "avisos_ipe_20261224/direitos_janelas.csv")
for r in d[d["decisao"].isin(["corrigir", "suspender"])].itertuples():
    suspende = r.decisao == "suspender"
    retorno(r.company_id, r.formation_date, r.v17_pct, np.nan if suspende else r.com_o_direito_pct,
            VAZIO if suspende else PROVADO, "erro",
            "Direito de subscrição sem preço que o meça: a janela fica suspensa." if suspende
            else f"O retorno não trazia o valor do direito de subscrição {r.direito}, dia ex {r.dia_ex}.",
            A + "avisos_ipe_20261224/direitos_janelas.csv")
# A janela suspensa que só está no registro dos direitos (a B3 não marcou o dia ex).
F_DIR = "versionado/live/direitos_subscricao/direitos_subscricao.csv"
d = ler(RAIZ / F_DIR)
for r in d[(d["tipo"] == "direito") & (d["decisao"] == "suspender")].itertuples():
    chave = (r.company_id, r.formation_date)
    if chave in B.index and chave not in retornos:
        retorno(*chave, numero(B.loc[chave, "return_future_pct"]), np.nan, VAZIO, "erro",
                "Direito de subscrição sem preço que o meça: a janela fica suspensa.", F_DIR, texto(r.motivo))
d = ler(AUD / "avisos_ipe_20261224/acoes_janelas.csv")
for r in d[d["decisao"] == "corrigir"].itertuples():
    retorno(r.company_id, r.formation_date, r.v17_pct, r.com_a_acao_pct, PROVADO, "erro",
            f"O retorno não media direito as ações {r.acao_recebida} entregues ao acionista, dia ex {r.dia_ex} ({r.documento}).",
            A + "avisos_ipe_20261224/acoes_janelas.csv")
d = ler(AUD / "proventos_fras_le_20261224/janelas.csv")
for r in d[d["diferenca"].abs() > 1].itertuples():
    company_id = base.loc[(base["ticker"] == "FRAS3") & (base["formacao"] == r.formation_date), "company_id"].iloc[0]
    retorno(company_id, r.formation_date, r.v17_pct, r.b3_pct, PROVADO, "erro",
            "O Yahoo aplica provento da Fras-le que o documento desmente.", A + "proventos_fras_le_20261224/janelas.csv")
d = ler(AUD / "eventos_acoes_b3_20261223/janelas.csv")
fora("retorno: janela da série com eventos em ações, diferença de até 1 ponto", int((d["difference"].abs() <= 1).sum()))
for r in d[d["difference"].abs() > 1].itertuples():
    retorno(r.company_id, r.formation_date, r.return_future_pct, r.return_b3_pct, PROVADO, "erro",
            f"Grupamento, desdobramento ou bonificação e provento do dia ex {r.ex_dates} mal medidos na série usada.",
            A + "eventos_acoes_b3_20261223/janelas.csv")
d = ler(AUD / "causas_estresse_20261223/proventos_errados_no_yahoo.csv")
for r in d.itertuples():
    retorno(r.company_id, r.data, r.retorno_base_pct, r.retorno_b3_pct, PROVADO, "erro", r.causa,
            A + "causas_estresse_20261223/proventos_errados_no_yahoo.csv")
FORMULA = "causas_estresse_20261223/quedas_sem_conferencia.csv"
bhia = base[(base["ticker"] == "BHIA3") & (base["formacao"] == "2023-06-30")].iloc[0]
retorno(bhia["company_id"], "2023-06-30", numero(bhia["return_future_pct"]), -71.10, PROVADO, "erro",
        "O preço ajustado do Yahoo não acompanha a oferta de ações de setembro de 2023; vale a série da B3.",
        A + FORMULA, "Valor certo com duas casas, como está na fonte.")
d = ler(AUD / "yahoo_b3_completa_20261224/maiores.csv")
for r in d.itertuples():
    retorno(r.company_id, r.formation_date, r.yahoo_pct, r.b3_pct, MEDIDO, "série de preços",
            "A v17 usou o preço ajustado do Yahoo; a série da B3, completa na janela, dá outro retorno.",
            A + "yahoo_b3_completa_20261224/maiores.csv")
d = ler(AUD / "proventos_fras_le_20261224/fator_yahoo_sem_ex.csv")
for r in d[d["diferenca"].abs() > 1e-4].itertuples():
    linha = base[(base["ticker"] == r.ticker) & (base["formacao"] == r.formation_date)]
    if len(linha):
        retorno(linha["company_id"].iloc[0], r.formation_date, r.v17_pct, r.b3_pct, MEDIDO, "série de preços",
                f"O Yahoo aplica em {r.data_do_fator} um ajuste sem dia ex na B3.",
                A + "proventos_fras_le_20261224/fator_yahoo_sem_ex.csv",
                "A série da B3 para dentro da janela." if r.serie_b3_para_na_janela != "nao" else "")
d = ler(AUD / "b10_formula_dia_ex_20261223/saidas/janelas_refeitas.csv")
for r in d.itertuples():
    if iguais(100 * r.na_v17, 100 * r.refeito, atol=1e-4):
        continue
    so_formula = r.causa == "formula"
    retorno(r.company_id, r.formation_date, 100 * r.na_v17, 100 * r.refeito, MEDIDO, "fórmula" if so_formula else "erro",
            ("A fórmula do dia ex passou a somar o provento ao preço, (P + D) / P anterior." if so_formula
             else "Fórmula do dia ex e provento ou preço corrigido na série da B3.") + f" {texto(r.dias_ex)}",
            A + "b10_formula_dia_ex_20261223/saidas/janelas_refeitas.csv")
d = ler(AUD / "parcelas_b3_20261223/janelas_v17.csv")
for r in d.itertuples():
    linha = B.loc[(r.company_id, r.formation_date)] if (r.company_id, r.formation_date) in B.index else None
    if linha is not None:
        retorno(r.company_id, r.formation_date, numero(linha["return_future_pct"]), np.nan, DEPENDE, "erro",
                f"Provento pago em parcelas iguais contado uma vez só: devido {r.devido_pct}% do preço, usado {r.usado_pct}%.",
                A + "parcelas_b3_20261223/janelas_v17.csv")
for (company_id, formacao), r in sorted(retornos.items()):
    na_base(company_id, formacao, "return_future_pct", r["v17"], r["certo"], situacao=r["situacao"], natureza=r["natureza"],
            causa=r["causa"], fonte=r["fonte"], observacao=r["observacao"], unidade="%", atol=6e-3)

# --- alerta da janela do retorno: 0 = sem alerta, 1 = com alerta ---------------------------------------------------
F_ALERTA = A + "janelas_sem_rotulo_20261224/janelas.csv"
F_MARCAS = A + "janelas_sem_rotulo_20261224/marcas_refeitas.csv"
MARCAS = {"restituicao_capital_na_janela": "restituição de capital", "situacao_especial_na_janela": "pregões em situação especial",
          "bdi58_na_janela": "pregões no boletim 58"}
d = ler(RAIZ / F_ALERTA)
fora("retorno: janela sem o rótulo que compara as duas fontes (return_cross_check), sem alerta de evento",
     int((~d["alerta_por_evento"]).sum()))
alertas = {(r["company_id"], r["formation_date"]): ([t for c, t in MARCAS.items() if r[c]], F_ALERTA)
           for r in d[d["alerta_por_evento"]].to_dict("records")}
for r in ler(RAIZ / F_MARCAS).itertuples():
    if r.na_base_nova and r.coluna in MARCAS:
        # A janela já podia ter alerta por outro motivo; o que está errado é a marca.
        na_base(r.company_id, r.formation_date, r.coluna, 0.0, 1.0, situacao=PROVADO, natureza="erro", unidade="0 não, 1 sim",
                causa="O evento existe e a janela aparecia sem ele: " + MARCAS[r.coluna] + ".", fonte=F_MARCAS,
                observacao="O retorno não muda por isso.")
        chave = (r.company_id, r.formation_date)
        if not B.loc[chave, "janela_com_alerta"]:
            alertas.setdefault(chave, ([], F_MARCAS))[0].append(MARCAS[r.coluna])
for (company_id, formacao), (marcas, fonte) in sorted(alertas.items()):
    na_base(company_id, formacao, "janela_com_alerta", 0.0, 1.0, situacao=PROVADO, natureza="erro", unidade="0 não, 1 sim",
            causa="A janela tem evento e aparecia sem alerta: " + ", ".join(marcas) + ".", fonte=fonte,
            observacao="O retorno não muda por isso.")

# --- momento e beta --------------------------------------------------------------------------------------------
d = ler(AUD / "sinais_b3_20261224/saidas/sinais_que_mudam.csv")
fora("momento e beta: muda na série nova, mas a formação não está na base",
     sum((r.company_id, r.formation_date) not in B.index for r in d.itertuples()))
for r in d.itertuples():
    na_base(r.company_id, r.formation_date, r.medida, numero(r.antes), numero(r.depois),
            situacao=situacao_de(numero(r.depois), MEDIDO), natureza="faltava" if np.isnan(numero(r.antes)) else "série de preços",
            unidade="fração" if r.medida == "mom_12_1" else "beta", atol=6e-6,
            causa="Refeito com a série completa da B3 no lugar do preço ajustado do Yahoo.",
            fonte=A + "sinais_b3_20261224/saidas/sinais_que_mudam.csv")

# --- dívida sobre ativo ----------------------------------------------------------------------------------------
parcelas: dict[tuple[str, str], list[tuple[float, str, str, float]]] = {}
F_OUTRAS, F_NOTA = A + "divida_outras_obrigacoes_20261223/linhas.csv", A + "divida_pela_nota_20261224/linhas.csv"
F_CORR = "versionado/live/correcoes_valor/correcoes_notas_20261223.csv"
F_CAIXA = A + "caixa_divida_20261223/LEIA_ME.md"
for r in ler(RAIZ / F_OUTRAS).itertuples():
    parcelas.setdefault((r.company_id, r.formation_date), []).append(
        (r.falta_pct, "Empréstimo lançado em Outras obrigações: " + texto(r.contas), F_OUTRAS, r.debt_assets_pct))
mrv_espera = {"2021-12-31", "2022-03-31", "2022-06-30", "2022-09-30"}
espera: set[tuple[str, str]] = set()
for r in ler(RAIZ / F_NOTA).itertuples():
    chave = (r.company_id, r.formation_date)
    parcelas.setdefault(chave, []).append(
        (r.soma_pct, "Dívida que só a nota explicativa mostra: " + texto(r.contas), F_NOTA, r.debt_assets_pct))
    if r.ticker == "MRVE3" and r.reference_date in mrv_espera:
        espera.add(chave)
for company_id, formacao, diferenca, causa, fonte in [
    ("BR_CVM_012319", "2020-09-30", 4_614_000, "O consolidado veio sem a dívida; a nota mostra R$ 4.614 mil.", F_CORR),
    ("BR_CVM_020702", "2022-03-31", 15_000_000, "", F_CAIXA),
    ("BR_CVM_025470", "2021-09-30", 1_149_000, "A conta-mãe da dívida veio zerada, com a filha de arrendamento preenchida.", F_CAIXA),
]:
    if company_id == "BR_CVM_020702":
        diferenca = 226_200_000 - 211_226_000
        causa = "O longo prazo veio zerado na conta-mãe; pelas filhas a dívida é R$ 226,2 mi (valor arredondado na fonte)."
    linha = B.loc[(company_id, formacao)]
    parcelas.setdefault((company_id, formacao), []).append(
        (100 * diferenca / numero(linha["assets"]), causa, fonte, numero(linha["debt_assets_pct"])))
for (company_id, formacao), partes in sorted(parcelas.items()):
    if (company_id, formacao) not in B.index:
        raise SystemExit(f"dívida: {company_id} {formacao} não está na base")
    v17 = partes[0][3]
    depende = (company_id, formacao) in espera
    na_base(company_id, formacao, "debt_assets_pct", v17, v17 + sum(p[0] for p in partes),
            situacao=DEPENDE if depende else PROVADO if all(p[2] in (F_CORR, F_CAIXA) for p in partes) else MEDIDO,
            natureza="erro", unidade="% do ativo", causa=" | ".join(p[1] for p in partes),
            fonte="; ".join(dict.fromkeys(p[2] for p in partes)), atol=6e-5,
            observacao="Vale a versão do balanço conhecida na data, que mostra valor menor que a última." if depende else "")

# --- caixa -----------------------------------------------------------------------------------------------------
notas = json.loads((RAIZ / "versionado/live/dicionario_rodada6.json").read_text(encoding="utf-8"))["cash_from_cash_flow"]["notes"]
d = ler(AUD / "caixa_divida_20261223/caixa_linhas.csv")
CAIXA = "O balanço só traz o dinheiro em banco; o saldo da DFC e a nota incluem as aplicações de liquidez imediata."
feitas: set[tuple[str, str]] = set()
for r in d[d["classe"].isin(["linha inteira", "subconta"])].itertuples():
    if any(n["company_id"] == r.company_id and n["start"] <= r.DT_REFER <= n["end"] for n in notas):
        na_base(r.company_id, r.formation_date, "cash", r.caixa_balanco, r.caixa_final_dfc, situacao=MEDIDO, natureza="erro",
                unidade="R$", causa=CAIXA, fonte=A + "caixa_divida_20261223/caixa_linhas.csv e notas_caixa.csv")
        feitas.add((r.company_id, r.DT_REFER))
F_VALORES = A + "causas_estresse_20261223/valores_a_corrigir.csv"
for company_id, referencia, v17, certo in [
    ("BR_CVM_000701", "2016-12-31", 3e3, 29_685e3), ("BR_CVM_002577", "2021-12-31", 202e3, 428_231e3),
    ("BR_CVM_020150", "2011-12-31", 20e3, 5_522e3), ("BR_CVM_022179", "2011-12-31", 66e3, 34_728e3),
    ("BR_CVM_022799", "2020-12-31", 998e3, 321_063e3),
]:
    if (company_id, referencia) not in feitas:
        no_painel(company_id, referencia, "cash", v17, certo, situacao=PROVADO, natureza="erro", unidade="R$", causa=CAIXA,
                  fonte=F_VALORES)

# --- painel: dívida, componentes e notas lidas ------------------------------------------------------------------
for r in pd.read_csv(RAIZ / F_CORR).itertuples():
    reap = r.variable.endswith("_restated")
    no_painel(r.company_id, r.reference_date, r.variable.removesuffix("_restated"), r.valor_original, r.new_value,
              situacao=PROVADO, natureza="erro", unidade="R$", causa=r.reason, fonte=F_CORR, reapresentada=reap)
for company_id, referencia, v17, certo, causa in [
    ("BR_CVM_002577", "2022-06-30", 2_089_588e3, 2_094_357e3, "O consolidado não somou o arrendamento na conta-mãe da dívida."),
    ("BR_CVM_002577", "2022-12-31", 0.0, 2_064_145e3, "Contas-mãe da dívida entregues zeradas, com as filhas preenchidas."),
    ("BR_CVM_025470", "2021-06-30", 0.0, 1_149e3, "Conta-mãe da dívida zerada, com a filha de arrendamento preenchida."),
]:
    no_painel(company_id, referencia, "gross_debt_reported", v17, certo, situacao=PROVADO, natureza="erro", unidade="R$",
              causa=causa, fonte=F_VALORES)
no_painel("BR_CVM_011932", "2020-12-31", "gross_debt_reported", 5_120_389e3, np.nan, situacao=DEPENDE, natureza="erro", unidade="R$",
          causa="Suspeita de debêntures de curto prazo negativas, cerca de R$ 49 mil; a DFP de 2020 ainda não foi lida.",
          fonte=F_VALORES, observacao="Falta ler o documento, não só rodar.")

# --- painel: CEG, colunas trocadas no ITR 09/2024 -----------------------------------------------------------------
# A coluna dos nove meses de 2024 repete a do trimestre, e os nove meses certos estão na coluna do trimestre de 2023.
# O valor certo sai do próprio painel: tira-se de cada fluxo o que a troca somou a mais.
CEG = "BR_CVM_016616"
F_CEG = ("docs/pesquisa/pendencias/v17_errata_e_antigos.md, item 0l; ITR 09/2024 (colunas trocadas) e ITR 09/2025 "
         "(comparativo dos nove meses de 2024)")
CAUSA_CEG = ("No ITR 09/2024, a demonstração dos nove meses repete a do trimestre, e os nove meses de 2024 saíram na coluna do "
             "trimestre de 2023.")
RAZOES = "Mudam junto as margens, os crescimentos, o ROE, o ROA, o ROIC e a dívida sobre EBITDA da mesma data."


def ceg(coluna: str, referencia: str) -> float:
    return numero(P.loc[(CEG, referencia), coluna])


def corrigir_ceg(variavel: str, referencia: str, certo: float, reapresentada: bool = False) -> None:
    no_painel(CEG, referencia, variavel, ceg(variavel + "_restated" * reapresentada, referencia), certo, situacao=PROVADO,
              natureza="erro", unidade="R$", causa=CAUSA_CEG, fonte=F_CEG, observacao=RAZOES, reapresentada=reapresentada)


for fluxo in ["revenue", "ebit", "profit_before_tax", "income_tax", "net_income_total"]:
    semestre = ceg(f"{fluxo}_quarter", "2024-03-31") + ceg(f"{fluxo}_quarter", "2024-06-30")
    com_ebitda = fluxo == "ebit"
    for nome in [f"{fluxo}_quarter"] + ["ebitda_quarter", "ebitda_estimated_quarter"] * com_ebitda:
        corrigir_ceg(nome, "2024-12-31", ceg(nome, "2024-12-31") - semestre)
    for nome in [f"{fluxo}_ttm"] + ["ebitda", "ebitda_ttm", "ebitda_estimated_ttm"] * com_ebitda:
        for referencia in ["2025-03-31", "2025-06-30", "2025-09-30"]:
            corrigir_ceg(nome, referencia, ceg(nome, referencia) - semestre)
    if fluxo in ("profit_before_tax", "income_tax"):
        continue
    nove_meses = ceg(f"{fluxo}_ytd_same_doc_prior_year", "2025-09-30")
    trimestre_2023 = ceg(f"{fluxo}_quarter", "2023-09-30")
    if not iguais(nove_meses, semestre + ceg(f"{fluxo}_quarter", "2024-09-30")):
        raise SystemExit(f"CEG {fluxo}: os três trimestres de 2024 não somam o comparativo do ITR 09/2025")
    corrigir_ceg(f"{fluxo}_ytd_same_doc", "2024-09-30", nove_meses)
    corrigir_ceg(f"{fluxo}_quarter_same_doc_prior_year", "2024-09-30", trimestre_2023)
    corrigir_ceg(f"{fluxo}_quarter", "2023-09-30", trimestre_2023, reapresentada=True)
    for nome in [f"{fluxo}_ttm"] + ["ebitda_ttm", "ebitda_estimated_ttm"] * com_ebitda:
        for referencia in ["2023-09-30", "2024-03-31", "2024-06-30"]:
            corrigir_ceg(nome, referencia, ceg(nome + "_restated", referencia) - (nove_meses - trimestre_2023), reapresentada=True)

# --- painel: Afluente, trimestre e nove meses trocados no ITR 09/2014 ----------------------------------------------
# O ITR 09/2015 traz as duas janelas de 2014 no lugar certo. Os doze meses certos seguem o acumulado.
# A receita do trimestre pede mais uma conta: o publicado (8.419) traz a perda na desativação de bens, que os nove meses
# menos o semestre (24.882 - 19.128) não têm; vale a diferença, lida no documento em 25/12/2026.
AFLUENTE = "BR_CVM_022179"
F_AFL = ("docs/pesquisa/pendencias/v17_errata_e_antigos.md, item 0l; ITR 09/2014 (colunas trocadas) e ITR 09/2015 "
         "(comparativo de 2014); a receita do trimestre, em versionado/audits/janelas_fora_do_catalogo_20261225")
CAUSA_AFL = "O ITR 09/2014 traz os nove meses na coluna do trimestre e o trimestre na coluna dos nove meses."


def afluente(coluna: str, referencia: str) -> float:
    return numero(P.loc[(AFLUENTE, referencia), coluna])


def corrigir_afluente(variavel: str, referencia: str, certo: float) -> None:
    no_painel(AFLUENTE, referencia, variavel, afluente(variavel, referencia), certo, situacao=PROVADO, natureza="erro",
              unidade="R$", causa=CAUSA_AFL, fonte=F_AFL, observacao=RAZOES)


for fluxo in ["revenue", "ebit", "profit_before_tax", "income_tax", "net_income_total"]:
    nove_meses, ano = afluente(f"{fluxo}_quarter", "2014-09-30"), afluente(f"{fluxo}_ttm", "2014-12-31")
    trimestre = ano - afluente(f"{fluxo}_quarter", "2014-12-31")  # a v17 tirou do ano o trimestre, achando que eram os nove meses
    a_mais = nove_meses - trimestre
    certo = nove_meses - afluente("revenue_ytd_same_doc", "2014-06-30") if fluxo == "revenue" else trimestre
    tem_ebitda = fluxo == "ebit"
    if fluxo in ("revenue", "ebit", "net_income_total"):
        if not (iguais(nove_meses, afluente(f"{fluxo}_ytd_same_doc_prior_year", "2015-09-30"))
                and iguais(trimestre, afluente(f"{fluxo}_quarter_same_doc_prior_year", "2015-09-30"))):
            raise SystemExit(f"Afluente {fluxo}: o ITR 09/2015 não confirma a troca")
        corrigir_afluente(f"{fluxo}_quarter_same_doc", "2014-09-30", certo)
        corrigir_afluente(f"{fluxo}_ytd_same_doc", "2014-09-30", nove_meses)
    for nome in [f"{fluxo}_quarter"] + ["ebitda_quarter", "ebitda_estimated_quarter"] * tem_ebitda:
        corrigir_afluente(nome, "2014-09-30", certo)
        corrigir_afluente(nome, "2014-12-31", ano - nove_meses)
    for nome in [f"{fluxo}_ttm"] + ["ebitda", "ebitda_ttm", "ebitda_estimated_ttm"] * tem_ebitda:
        for referencia, vezes in [("2014-09-30", 1), ("2015-03-31", 2), ("2015-06-30", 2), ("2015-09-30", 1)]:
            if fluxo == "revenue" and referencia != "2015-09-30":
                continue  # as três já estão na lista, pela prova de receita_apresentacao_20261129
            corrigir_afluente(nome, referencia, afluente(nome, referencia) - vezes * a_mais)

# --- painel: células que as regras novas mudam, em cadeia --------------------------------------------------------
cadeia: dict[tuple[str, str, str, str], dict] = {}


def encadear(caminho: str, col_antes: str, col_depois: str, causa: str, visao: str | None = None) -> None:
    for r in ler(RAIZ / caminho).to_dict("records"):
        chave = (visao or r["visao"], r["company_id"], r["reference_date"], r["variable"])
        antes, depois = numero(r[col_antes]), numero(r[col_depois])
        item = cadeia.setdefault(chave, {"antes": antes, "causas": [], "fontes": []})
        item["depois"] = depois
        item["causas"].append(causa)
        item["fontes"].append(caminho)


E = A + "fase_e_20261213/pc/"
encadear(E + "parte_e9k/celulas_pit_A_para_C.csv", "value", "value_b", "Zero no comparativo desmentido por documento da companhia.", "pit")
encadear(E + "parte_e9l/celulas_pit_C_para_D.csv", "value", "value_d", "Zero do comparativo trocado pelo valor do próprio período.", "pit")
encadear(E + "parte_e9p/celulas_pit_A_para_B.csv", "value", "value_d", "Comparativo copiado do período corrente.", "pit")
encadear(A + "linha_repetida_20261224/celulas.csv", "antes", "depois", "Conta que muda de código entre documentos somada duas ou três vezes.")
encadear(A + "linha_so_no_acumulado_20261224/celulas.csv", "antes", "depois", "Linha da D&A que só existe em outro acumulado erra o trimestre e os 12 meses.")
encadear(A + "linha_provada_no_documento_20261224/celulas.csv", "antes", "depois", "Compra de imobilizado que só o documento mostra (Irani).")
for (visao, company_id, referencia, variavel), item in sorted(cadeia.items()):
    v17, observacao = item["antes"], ""
    coluna = variavel if visao == "pit" else variavel + "_restated"
    if (company_id, referencia) in P.index and coluna in P.columns:
        v17 = numero(P.loc[(company_id, referencia), coluna])
        if not iguais(v17, item["antes"]):
            if iguais(v17, item["depois"]):
                fora("painel: a rodada nova muda a célula, mas a v17 já trazia o valor certo")
                continue
            # A medição partiu de uma rodada posterior, que já tinha mudado a célula; o valor final é o mesmo.
            observacao = "A medição partiu de rodada posterior, em que a célula já não era a da v17."
    no_painel(company_id, referencia, variavel, v17, item["depois"], situacao=situacao_de(item["depois"], MEDIDO),
              natureza="faltava" if np.isnan(v17) else "erro", causa=" | ".join(dict.fromkeys(item["causas"])),
              fonte="; ".join(dict.fromkeys(item["fontes"])), reapresentada=visao != "pit", observacao=observacao)

# --- painel: lucro, receita e fluxo de 12 meses -----------------------------------------------------------------
manual: dict[tuple[str, str, str], tuple[float, str, str, str, str]] = {}
F_IDENT = A + "identidade_lucro_20261208/efeito_regra_rodada4.csv"
v17_de: dict[tuple[str, str, str], float] = {}
for r in ler(RAIZ / F_IDENT).itertuples():
    for mudanca in str(r.mudancas).split(";"):
        if "->" in mudanca:
            variavel, valores = mudanca.split(":", 1)
            antes, depois = (numero(v.strip()) for v in valores.split("->"))
            chave = (r.company_id, r.reference_date, variavel.strip())
            manual[chave] = (depois, situacao_de(depois, MEDIDO), "erro",
                             "Lucro, resultado antes do IR, IR e descontinuadas vinham de rotas diferentes e não fechavam.", F_IDENT)
            v17_de[chave] = antes
F_EXT = A + "receita_apresentacao_20261129/prova_extremos.md"
QUEBRA = "A soma dos quatro trimestres junta receita apresentada de duas formas ou trimestre errado no ITR."
rotas = """001686 2013-06-30 6302 10300;001686 2013-09-30 6262 10260;004448 2025-06-30 11699 392;004448 2025-09-30 11697 390
006815 2015-09-30 4238 8622;006815 2016-03-31 4096 8480;006815 2016-06-30 4096 8278;006815 2016-09-30 4096 8472
006815 2017-03-31 3716 8092;006815 2017-06-30 3716 7249;006815 2017-09-30 3716 5709;006815 2018-03-31 2216 4209
006815 2018-06-30 2216 4031;006815 2018-09-30 2216 4273;006815 2019-03-31 2187 4244;006815 2019-06-30 2187 4433
006815 2019-09-30 2187 4781;006815 2020-03-31 3296 5890;009989 2014-03-31 46648 83786;011207 2012-03-31 40108 88561
011207 2012-06-30 45548 70715;015458 2024-06-30 280751 73165;021180 2024-06-30 21310 114227;021180 2024-09-30 56968 119819
021180 2025-03-31 25813 88664;021393 2016-09-30 107196 403205;021393 2017-03-31 198124 494133;021393 2017-06-30 218432 514441
022179 2015-03-31 71395 34673;022179 2015-06-30 65989 30398;024392 2025-09-30 17661411 31094482;024392 2026-09-30 18821685 32422354
022179 2014-09-30 53671 33412;024392 2024-03-31 21978661 28190677;024392 2024-06-30 15575935 28003916
024392 2024-09-30 16427501 28702187;024392 2025-03-31 17051051 29563066;024392 2025-06-30 17476716 30909787
024392 2026-03-31 18066696 31848921;024392 2026-06-30 18422788 32023457;003182 2013-09-30 17095 nan;003182 2014-03-31 6338 nan"""
for item in rotas.replace("\n", ";").split(";"):
    codigo, referencia, antes, depois = item.split()
    chave = ("BR_CVM_" + codigo, referencia, "revenue_ttm")
    certo = 1000 * float(depois)
    manual[chave] = (certo, situacao_de(certo, PROVADO), "erro",
                     QUEBRA if depois != "nan" else "A receita mudou de base, e o trimestre na base nova não está em nenhum documento.", F_EXT)
    v17_de[chave] = 1000 * float(antes)
F_ERR = "docs/pesquisa/pendencias/v17_errata_e_antigos.md"
ESCALA = "A DFP de 2010 ficou em milhares enquanto os ITRs de 2011 foram corrigidos: os 12 meses misturam escalas."
for chave, valores in {
    ("BR_CVM_018139", "2012-03-31", "revenue_ttm"): (1_200_395e3, PROVADO, "O 1T11 e o 2T11 entraram com a receita bruta, sem as deduções.", F_ERR),
    ("BR_CVM_006815", "2011-03-31", "revenue_ttm"): (76e3, PROVADO, ESCALA, A + "conhecido_depois_20261224/LEIA_ME.md"),
    ("BR_CVM_006815", "2011-03-31", "net_income_total_ttm"): (103_030e3, PROVADO, ESCALA, A + "conhecido_depois_20261224/LEIA_ME.md"),
    ("BR_CVM_006815", "2011-06-30", "revenue_ttm"): (
        -38e3, PROVADO, ESCALA + " Fica negativa porque o acumulado de 2010 é maior que o ano, no próprio documento.", A + "conhecido_depois_20261224/LEIA_ME.md"),
    ("BR_CVM_006815", "2011-06-30", "net_income_total_ttm"): (np.nan, DEPENDE, ESCALA, F_ERR),
    ("BR_CVM_006815", "2011-09-30", "revenue_ttm"): (
        -41e3, PROVADO, ESCALA + " Fica negativa porque o acumulado de 2010 é maior que o ano, no próprio documento.", A + "conhecido_depois_20261224/LEIA_ME.md"),
    ("BR_CVM_006815", "2011-09-30", "net_income_total_ttm"): (np.nan, DEPENDE, ESCALA, F_ERR),
    ("BR_CVM_024260", "2026-06-30", "revenue_quarter"): (2_177_084e3, PROVADO,
        "A versão 1 do ITR traz a receita individual na coluna do consolidado; a versão 2, do dia seguinte, corrige.",
        A + "versoes_erro_20261130/prova_smartfit.md"),
    ("BR_CVM_024260", "2026-06-30", "revenue_ttm"): (np.nan, DEPENDE,
        "Soma o trimestre errado da versão 1 do ITR.", F_ERR),
}.items():
    certo, situacao, causa, fonte = valores
    manual[chave] = (certo, situacao, "erro", causa, fonte)
    v17_de[chave] = numero(P.loc[chave[:2], chave[2]])

mudadas = pd.read_parquet(AUD / "conferencia_20261209/pc/parte_r5/celulas_mudadas.parquet")
mudadas = mudadas[mudadas["lado"] == "pit"].set_index(["company_id", "reference_date", "variable"])["regra_principal"].to_dict()
REGRAS = {
    "rota_unica_dre": "Receita, resultado e lucro da mesma DRE vinham de rotas de 12 meses diferentes; passam a usar uma só.",
    "versao_substituida": "O valor vinha de uma versão do documento já substituída na data.",
    "veiculo": "Os 12 meses anteriores são da companhia-veículo, antes de receber a operação.",
    "primeiro_trimestre": "O primeiro trimestre é desmentido pelo acumulado.",
    "acumulado_contraditado": "O acumulado é desmentido pelo documento seguinte.",
}
TTM = ["net_income_total_ttm", "revenue_ttm", "cfo_ttm"]
SMART = ("BR_CVM_024260", "2023-03-31")
numerador_mudou: set[tuple[str, str, str]] = set()
for r in base3[base3["variavel"].isin(TTM)].itertuples():
    if iguais(r.valor_v17, r.valor_base3) or (r.company_id, r.formation_date) == SMART:
        continue
    numerador_mudou.add((r.company_id, r.formation_date, r.variavel))
    chave = (r.company_id, r.reference_date_v17, r.variavel)
    if chave in manual and manual[chave][1] == PROVADO:
        continue
    regra = str(mudadas.get(chave, "")).removeprefix("derivada:")
    causa = REGRAS.get(regra, "Mudança das regras das rodadas 2 a 5; a causa por célula está no recibo da rodada5."
                       if r.variavel != "revenue_ttm" or not np.isnan(r.valor_base3) else
                       "A receita muda de forma de apresentação dentro dos 12 meses e nenhuma rota fecha.")
    fonte = F3 + "; versionado/audits/conferencia_20261209/pc/parte_r5"
    if chave[:2] in P.index and iguais(numero(P.loc[chave[:2], r.variavel]), r.valor_v17):
        manual[chave] = (r.valor_base3, situacao_de(r.valor_base3, MEDIDO), "erro", causa, fonte)
        v17_de[chave] = r.valor_v17
    else:
        na_base(r.company_id, r.formation_date, r.variavel, r.valor_v17, r.valor_base3, unidade="R$", natureza="erro",
                situacao=situacao_de(r.valor_base3, MEDIDO), causa=causa, fonte=fonte)
F_VEIC = A + "veiculo_20261208/casos_painel_v17.csv"
for r in ler(RAIZ / F_VEIC).to_dict("records"):
    for variavel, valor in r.items():
        if variavel in ("company_id", "reference_date", "assets", "assets_prior_year_at_current_cutoff") or variavel not in P.columns:
            continue
        chave = (r["company_id"], r["reference_date"], variavel)
        if chave[:2] not in P.index:
            continue
        v17, certo = numero(P.loc[chave[:2], variavel]), numero(valor)
        if np.isnan(certo) and "vehicle_company" not in str(valor):
            continue
        if not np.isnan(certo) and np.isclose(v17, certo, rtol=1e-3):
            continue
        manual[chave] = (certo, situacao_de(certo, MEDIDO), "erro",
                         "O valor de 12 meses antes é da companhia-veículo, sem a operação que ela recebeu depois.", F_VEIC)
        v17_de[chave] = v17
for chave, (certo, situacao, natureza, causa, fonte) in sorted(manual.items()):
    antes = v17_de[chave]
    if chave[:2] in P.index:
        entregue = numero(P.loc[chave[:2], chave[2]])
        # As fontes em texto arredondam para R$ mil; vale o número da entrega.
        if fonte == F_EXT and abs(entregue - antes) <= 1000:
            antes = entregue
    no_painel(*chave, antes, certo, situacao=situacao, natureza=natureza, causa=causa, fonte=fonte,
              unidade="R$" if chave[2].endswith(("_ttm", "_quarter")) and "roa" not in chave[2] and "roe" not in chave[2]
              and "turnover" not in chave[2] else "")
# A Smart Fit em 03/2023: a Base 3.0 usa outra demonstração na mesma formação.
na_smart = base3[(base3["company_id"] == SMART[0]) & (base3["formation_date"] == SMART[1])]
for r in na_smart.itertuples():
    na_base(r.company_id, r.formation_date, r.variavel, r.valor_v17, r.valor_base3, situacao=MEDIDO, natureza="erro",
            causa="A v17 leu a versão 1 da DFP de 2022, com a receita individual na coluna do consolidado. Sem ela, "
                  "vale na data a demonstração de 30/09/2022.",
            fonte=F3 + "; versionado/live/versoes_fora.json",
            unidade="%" if r.variavel.endswith("_pct") else "" if r.variavel == "asset_turnover" else "R$")
# Razões que mudam sem o numerador mudar (o ativo médio).
NUMERADOR = {"roa_pct": "net_income_total_ttm", "asset_turnover": "revenue_ttm", "cfo_assets_pct": "cfo_ttm"}
for r in base3[base3["variavel"].isin(NUMERADOR)].itertuples():
    if (r.company_id, r.formation_date) == SMART or iguais(r.valor_v17, r.valor_base3):
        continue
    if (r.company_id, r.formation_date, NUMERADOR[r.variavel]) in numerador_mudou:
        continue
    na_base(r.company_id, r.formation_date, r.variavel, r.valor_v17, r.valor_base3, situacao=situacao_de(r.valor_base3, MEDIDO),
            natureza="erro", causa="Muda o ativo médio, não o numerador (ativo de 12 meses antes).", fonte=F3,
            unidade="%" if r.variavel != "asset_turnover" else "vezes")

# --- data em que o valor ficou conhecido ------------------------------------------------------------------------
F_DATA = A + "conhecido_depois_20261224/sem_data_no_motor.csv"
for r in ler(RAIZ / F_DATA).itertuples():
    v17 = numero(P.loc[(r.company_id, r.reference_date), r.variable])
    if np.isnan(v17):
        fora("data de conhecimento: a célula está vazia no painel entregue")
        continue
    linhas.append({
        "onde": "painel, na data", "company_id": r.company_id, "companhia": NOMES.get(r.company_id, ""), "ticker": "",
        "data_formacao": "", "data_referencia": r.reference_date, "variavel": r.variable, "unidade": "", "valor_v17": v17,
        "valor_certo": v17, "situacao": PROVADO, "natureza": "data",
        "causa": "O valor está certo, mas só ficou conhecido depois da data que o painel informa.", "fonte": F_DATA,
        "tambem_mudam": "", "observacao": f"Conhecido desde {r.known_from}.", "conferido_na_v17": "sim",
    })

# Formações que usaram um balanço mais velho porque a versão 1 do seguinte não estava nos dados abertos.
for r in leituras[leituras["conferencia"] == "balanco_mais_novo_ignorado"].itertuples():
    linha = B.loc[(r.company_id, r.signal_date)]
    linhas.append({
        "onde": "base", "company_id": r.company_id, "companhia": NOMES.get(r.company_id, ""), "ticker": texto(linha["ticker"]),
        "data_formacao": r.signal_date, "data_referencia": linha["referencia"], "variavel": "reference_date", "unidade": "data",
        "valor_v17": np.nan, "valor_certo": np.nan, "situacao": DEPENDE, "natureza": "data", "causa": texto(r.leitura),
        "fonte": F_AUD + "; " + A + "rad_versao1_20261208/pc/formacoes_afetadas.csv",
        "tambem_mudam": "todas as contas do balanço e do resultado da linha",
        "observacao": f"A v17 usa a demonstração de {linha['referencia']}, e já havia uma mais nova entregue.",
        "conferido_na_v17": "sim",
    })

# --- painel da Base 4.0, publicado em 26/12/2026 ----------------------------------------------------------------
# O painel publicado decide o que estava "a confirmar" e traz as células que as leituras de 24 e 25/12 acharam erradas.
# O que um documento provou fica como está; a base didática da 4.0 só sai em janeiro, e as linhas só dela esperam.
F4 = "painel da Base 4.0; extrato em versionado/audits/errata_v17_20261224/insumos/base_4_0_contra_v17.csv"
base4 = pd.read_csv(AQUI / "insumos" / "base_4_0_contra_v17.csv", dtype={"prs": str}).fillna({"prs": ""})
base4 = {(r.visao, r.company_id, r.reference_date, r.variavel): (numero(r.valor_base_4_0), r.prs.split()) for r in base4.itertuples()}
CURADAS = "versionado/live/regras_curadas.json"
# Prefixo da regra do catálogo: causa em português e as contas que ela alcança.
FAMILIAS = {
    "SIGN_FLIP_": ("Conta do resultado publicada com o sinal trocado.", "resultado"),
    "DFC_CONTRADICTS_": ("A demonstração do resultado repete outro período, e o fluxo de caixa a desmente.", "resultado"),
    "DVA_CONTRADICTS_": ("Lucro que a demonstração do valor adicionado do mesmo documento desmente.", "resultado"),
    "STATEMENT_PROOF_": ("Conta que os outros quadros do mesmo documento desmentem.", "resultado"),
    "WRONG_PERIOD_": ("Coluna do resultado com os números de outro período.", "resultado"),
    "WINDOW_READ_": ("Janela lida no documento, com segunda prova.", "resultado"),
    "BLANK_QUARTER_": ("Trimestre isolado todo em zero, que o acumulado desmente.", "resultado"),
    "ISOLATED_QUARTER_": ("Trimestre isolado que não é a diferença entre os acumulados.", "resultado"),
    "NCI_IN_DISCONTINUED_": ("Parte dos minoritários lançada nas operações descontinuadas: o lucro total saía sem ela.", "resultado"),
    "NCI_IN_OPERATING_RESULT_": ("Parte dos minoritários lançada como despesa no resultado operacional.", "resultado"),
    "TOTAL_NOT_OWNERS_SUM_": ("Lucro total que não é a soma das partes dos sócios.", "resultado"),
    "TOTAL_IS_OWNERS_SHARE_": ("Lucro total que é só a parte dos controladores.", "resultado"),
    "OWNERS_": ("Divisão do lucro entre controladores e minoritários que o documento ou o lucro da individual desmente.", "socios"),
    "SPLIT_AFTER_INDIVIDUAL_PROVEN_": ("Divisão do lucro entre controladores e minoritários que o documento ou o lucro da "
                                       "individual desmente.", "socios"),
    "DVA_DEPRECIATION_": ("Depreciação da demonstração do valor adicionado zerada ou com o sinal trocado.", "depreciacao"),
}
CAUSA_PR = {
    "219": "Conta do resultado publicada com o sinal trocado.",
    "222": "Lucro total ou parte dos controladores lançado na linha errada.",
    "226": "Divisão do lucro entre controladores e minoritários que o documento desmente.",
    "231": "Conta do resultado que outro quadro ou o acumulado desmente.",
    "239": "Depreciação da demonstração do valor adicionado zerada ou com o sinal trocado.",
}
regras_de: dict[str, list[tuple[str, str, str, str, bool]]] = {}
for regra in json.loads((RAIZ / CURADAS).read_text(encoding="utf-8"))["rules"]:
    achada = next(((t, g) for prefixo, (t, g) in FAMILIAS.items() if regra["rule_id"].startswith(prefixo)), None)
    if achada:
        m = regra["match"]
        regras_de.setdefault(m["company_id"], []).append((*achada, m["end_date"], m["document_id"], bool(m["consolidated"])))


def causa_no_catalogo(company_id: str, referencia: str, variavel: str, prs: list[str]) -> tuple[str, str]:
    """Regras do catálogo que alcançam a célula: mesma companhia, conta compatível e período dentro da janela dela."""
    grupos = {"resultado"}
    if "owners" in variavel:
        grupos.add("socios")
    if "dda" in variavel or "ebitda" in variavel:
        grupos.add("depreciacao")
    meses = 24 if "prior_year" in variavel or "yoy" in variavel or variavel.startswith("ro") else 12
    inicio = str((pd.Timestamp(referencia) - pd.DateOffset(months=meses)).date())
    achadas = [r for r in regras_de.get(company_id, []) if r[1] in grupos and inicio < r[2] <= referencia]
    achadas = [r for r in achadas if r[4]] or achadas  # a consolidada, quando existe, é a que o painel lê
    if not achadas:
        return " | ".join(dict.fromkeys(CAUSA_PR[p] for p in prs if p in CAUSA_PR)), "PRs " + ", ".join(prs)
    documentos = sorted({r[3] for r in achadas}, key=lambda d: (len(d), d))
    citados = ", ".join(documentos[:6]) + (f" e mais {len(documentos) - 6}" if len(documentos) > 6 else "")
    return " | ".join(dict.fromkeys(r[0] for r in achadas)), f"{CURADAS} (documentos CVM {citados}); PRs " + ", ".join(prs)


def em_reais(variavel: str) -> bool:
    razao = ("roa", "roe", "roic", "margin", "turnover", "yoy", "_ebitda", "rate", "cfo_assets")
    return not any(p in variavel for p in razao)


listadas, mantidas = set(), []
for item in linhas:
    if item["onde"] == "base" or item["natureza"] == "data":
        continue
    visao = "restated" if item["onde"] == "painel, reapresentado" else "pit"
    chave = (visao, item["company_id"], item["data_referencia"], item["variavel"])
    listadas.add(chave)
    if chave not in base4:
        continue
    novo, v17, antes = base4[chave][0], item["valor_v17"], item["valor_certo"]
    if item["situacao"] == PROVADO or item["fonte"] == F_EXT:
        if not iguais(novo, antes) and abs(novo - antes) > 1000:
            item["observacao"] += " A Base 4.0 ainda traz o valor da v17." if iguais(novo, v17) else f" A Base 4.0 traz {novo:.10g}."
        continue
    if iguais(novo, v17):
        if item["situacao"] != DEPENDE:
            mantidas.append(item)
        continue
    if np.isnan(novo):
        if item["situacao"] != VAZIO:
            item["observacao"] += "" if np.isnan(antes) else f" A medição anterior dava {antes:.10g}; a Base 4.0 deixa sem valor."
            item["valor_certo"], item["situacao"] = np.nan, VAZIO
        continue
    if item["situacao"] in (VAZIO, DEPENDE):
        item["observacao"] += " A Base 4.0 dá o valor."
    elif abs(novo - antes) > 0.01 * max(abs(antes), 1e-9):
        item["observacao"] += f" A medição anterior dava {antes:.10g}."
    item["valor_certo"], item["situacao"], item["fonte"] = novo, CONFIRMADO, item["fonte"] + "; " + F4
fora("painel: a medição mudava a célula, mas a Base 4.0 mantém o valor da v17", len(mantidas))
retiradas = {id(item) for item in mantidas}
linhas = [item for item in linhas if id(item) not in retiradas]
for item in linhas:
    item["observacao"] = item["observacao"].strip()
for (visao, company_id, referencia, variavel), (novo, prs) in base4.items():
    if (visao, company_id, referencia, variavel) in listadas or not prs:
        continue
    causa, fonte = causa_no_catalogo(company_id, referencia, variavel, prs)
    coluna = variavel if visao == "pit" else variavel + "_restated"
    no_painel(company_id, referencia, variavel, numero(P.loc[(company_id, referencia), coluna]), novo,
              situacao=situacao_de(novo, CONFIRMADO), natureza="erro", causa=causa, fonte=fonte + "; " + F4,
              unidade="R$" if em_reais(variavel) else "", reapresentada=visao != "pit")

lista = pd.DataFrame(linhas, columns=COLUNAS)
chave = ["onde", "company_id", "data_formacao", "data_referencia", "variavel"]
repetidas = lista[lista.duplicated(chave, keep=False)]
if len(repetidas):
    raise SystemExit("linhas repetidas:\n" + repetidas[chave + ["fonte"]].to_string())
if lista.loc[lista["situacao"].isin([VAZIO, DEPENDE]), "valor_certo"].notna().any():
    raise SystemExit("linha sem valor certo trouxe valor")
sem_valor = lista["valor_certo"].isna() & ~lista["situacao"].isin([VAZIO, DEPENDE]) & (lista["natureza"] != "data")
if sem_valor.any():
    raise SystemExit("valor certo vazio sem situação:\n" + lista[sem_valor].head(20).to_string())
lista = lista.sort_values(["onde", "variavel", "company_id", "data_referencia", "data_formacao"], kind="stable")
lista.to_csv(AQUI / "errata_v17.csv", index=False, lineterminator="\n", float_format="%.10g")

resumo = lista.assign(uma=1).pivot_table(index=["onde", "variavel"], columns="situacao", values="uma", aggfunc="sum", fill_value=0)
resumo.insert(0, "linhas", resumo.sum(axis=1))
resumo.insert(1, "companhias", lista.groupby(["onde", "variavel"])["company_id"].nunique())
par = lista[lista["valor_v17"].notna() & lista["valor_certo"].notna() & (lista["natureza"] != "data")]
em_pontos = par["variavel"].isin(["return_future_pct", "debt_assets_pct", "roa_pct", "cfo_assets_pct", "mom_12_1", "beta_capm"])
tamanho = (par["valor_certo"] - par["valor_v17"]).abs().where(em_pontos, 100 * ((par["valor_certo"] - par["valor_v17"]) / par["valor_v17"].abs().replace(0, np.nan)).abs())
resumo["diferenca_mediana"] = tamanho.groupby([par["onde"], par["variavel"]]).median().round(4)
resumo["medida_da_diferenca"] = ["na unidade da variável" if v in {"return_future_pct", "debt_assets_pct", "roa_pct", "cfo_assets_pct", "mom_12_1", "beta_capm"} else "% do valor da v17" for _, v in resumo.index]
resumo = resumo.reset_index().sort_values(["onde", "linhas"], ascending=[True, False], kind="stable")
resumo.to_csv(AQUI / "resumo_por_variavel.csv", index=False, lineterminator="\n")
pd.Series(contagem, name="celulas").rename_axis("motivo").to_csv(AQUI / "fora_da_lista.csv", lineterminator="\n")

if __name__ == "__main__":
    print(len(lista), "linhas,", lista["company_id"].nunique(), "companhias")
    print(resumo[resumo["onde"] == "base"].to_string())
    print(lista.groupby(["onde", "situacao"]).size().to_string())
    print(lista.groupby(["onde", "conferido_na_v17"]).size().to_string())
    print(contagem)
