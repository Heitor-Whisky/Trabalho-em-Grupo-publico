"""Auditoria independente da base (F6, itens 3, 4 e 6): conferências escritas das regras decididas, sem importar o motor.

Uso:
  python -I conferir_base.py --base <pasta da base ou base_principal.parquet> --cvm <pasta do extrair_cvm.py>
      --series-b3 <series_b3.parquet> --saida <pasta> [--metadados <metadados_regressoras.parquet>]
      [--limites <limites_winsorizacao.parquet>] [--repositorio <raiz do repositório>]
      [--referencia <leituras_rodada5.csv>] [--base40]
      [--catalogo <documentary_accounts_reviewed.json>]

Cada conferência grava <saida>/<nome>.csv com os casos e uma linha em resumo_base.csv. Situações:
  passa      nenhum caso
  reprova    há caso que contradiz uma regra decidida: bloqueia até cada um ser lido
  ler        há caso que pode ter causa documentada: cada um se lê antes de concluir
  nao_rodou  faltou insumo (nunca conta como aprovação)
``--base40`` liga o que só vale na Base 4.0: retorno e momento pela B3 em toda janela completa e dívida sem arrendamento.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I não põe a pasta do script no caminho
from arquivo_cvm import Arquivo, codigos_do_indice  # noqa: E402
from betas_e_quantidade import betas, quantidade_fre  # noqa: E402
from comum import CHAVE, VER, Relatorio, casos_de, data, perto  # noqa: E402
from documentos_substituidos import junta_rad, substituidos  # noqa: E402
from doze_meses import doze_meses  # noqa: E402

REGRESSORAS = ["roa_pct", "equity_assets_pct", "ln_assets", "cfo_assets_pct", "revenue_growth_pct", "debt_assets_pct", "cash_assets_pct",
               "asset_turnover", "ln_me", "bm", "ln_bm", "bm_pl_total", "mom_pct", "beta_capm"]
# data do componente mais novo do painel inteiro, usado ou não: informa, e não entra em conta alguma
SO_INFORMA = ["last_component_available_from"]
MILHAO = 1e6  # letras_carrefour.csv está em milhões de reais
# operandos de cada regressora no painel (dicionário da base)
OPERANDOS = {
    "roa_pct": ["net_income_total_ttm", "assets_average"], "equity_assets_pct": ["equity_total", "assets"], "ln_assets": ["assets"],
    "cfo_assets_pct": ["cfo_ttm", "assets_average"], "debt_assets_pct": ["financial_debt_identified", "gross_debt_without_leases", "assets"],
    "cash_assets_pct": ["cash", "assets"], "asset_turnover": ["revenue_ttm", "assets_average"],
}


def coluna_da_divida(b):
    """A 4.0 troca a dívida identificada pela dívida sem arrendamento."""
    return "gross_debt_without_leases" if "gross_debt_without_leases" in b else "financial_debt_identified"


def chaves(b, r):
    r.grava("chave_repetida", "Uma linha por companhia e data de formação?", len(b), b[b.duplicated(CHAVE, keep=False)][VER])
    cnpj = b.groupby("cnpj_digits")["company_id"].nunique()
    cvm = b.groupby("company_id")[["cnpj_digits", "cvm_code"]].nunique().max(axis=1)
    r.grava("identidade_dupla", "CNPJ, código da CVM e companhia andam juntos?", len(cvm),
            pd.concat([cnpj[cnpj > 1].rename("n").reset_index(), cvm[cvm > 1].rename("n").reset_index()]))
    sinal = data(b["signal_date"])
    r.grava("data_de_formacao", "Toda formação é fim de trimestre civil?", len(b), b[~sinal.dt.is_quarter_end][VER])
    idade = (sinal - data(b["reference_date"])).dt.days
    r.grava("idade_do_balanco", "Balanço de até 200 dias, e anterior à formação?", len(b), b[(idade > 200) | (idade < 0)][VER])
    r.grava("presenca_minima", "Presença de 90% ou mais nos pregões (a liquidez flexível tem janela de 6 meses)?", len(b),
            b[~(b["presence"] >= 0.9)][[*VER, "presence", "liquidez_flexivel"]])


def futuro(b, r):
    """Look-ahead pelas datas que a própria base traz."""
    sinal, casos, n = data(b["signal_date"]), [], 0
    for c in [c for c in b if c.endswith("_available_from") and c not in SO_INFORMA] + ["knowledge_date", "market_value_date", "mom_end_date", "window_end"]:
        if c not in b:
            continue
        depois = data(b[c]) > sinal
        n += int(b[c].notna().sum())
        variavel = c.removesuffix("_available_from")
        conhecida = b.get(f"{variavel}_known_at_signal")
        usada = b[variavel].notna() if variavel in b else pd.Series(True, b.index)
        # valor que só se conheceu depois é aceito se a base o marca como não conhecido e não o deixa entrar na estimação
        winsor = b.get(f"{variavel}_winsor")
        marcada = pd.Series(False, b.index) if conhecida is None else (~conhecida.astype("boolean").fillna(False).astype(bool) & (winsor.isna() if winsor is not None else False))
        if variavel in ("last_component", "model"):
            marcada |= b.get("model_all_known_at_signal", pd.Series(True, b.index)).astype("boolean").fillna(False).eq(False)
        casos.append(casos_de(b, depois & usada & ~marcada.astype(bool), coluna=c, data=b[c]))
    r.grava("dado_posterior_ao_sinal", "Alguma variável usada só ficou disponível depois da formação?", n, pd.concat(casos))
    entrada, saida = data(b["entry_date"]), data(b["exit_date"])
    alvo = data(b["target_date"])
    r.grava("janela_fora_de_ordem", "Formação, entrada e saída em ordem, com a saída a até 8 dias do alvo?", len(b),
            b[~((entrada > sinal) & (saida > entrada) & ((saida - alvo).dt.days.abs() <= 8))][[*VER, "entry_date", "target_date", "exit_date"]])


def documentos(b, cvm, meta, r):
    """Look-ahead pela data de recebimento do índice da CVM, que o motor não gravou."""
    d = cvm["documentos"]
    receb = d.drop_duplicates("ID_DOC").set_index("ID_DOC")
    o = b["observation_document"].str.split("|", expand=True)
    o.columns = ["cia", "tipo", "ref", "versao", "id"]
    achado = o["id"].isin(receb.index)
    x = b[VER].assign(documento=b["observation_document"], recebido=data(o["id"].map(receb["DT_RECEB"])), sinal=data(b["signal_date"]),
                      ref_cvm=o["id"].map(receb["DT_REFER"]), versao=o["versao"].astype(int), versao_cvm=o["id"].map(receb["VERSAO"]),
                      cnpj_cvm=o["id"].map(receb["CNPJ_CIA"].str.replace(r"\D", "", regex=True)), cnpj=b["cnpj_digits"], tipo=o["tipo"], conhecido=data(b["knowledge_date"]))
    r.grava("documento_fora_do_indice", "O documento da linha está no índice da CVM?", len(b), x[~achado], grave=False)
    y = x[achado]
    r.grava("documento_recebido_depois", "A CVM recebeu o documento até a formação?", len(y), y[y["recebido"] > y["sinal"]])
    r.grava("documento_trocado", "CNPJ, referência, versão e data de entrega batem com o índice da CVM?", len(y),
            y[(y["cnpj_cvm"] != y["cnpj"]) | ((data(y["ref_cvm"]) - data(y["reference_date"])).dt.days.abs() > 1) | (y["versao"] != y["versao_cvm"]) | (y["recebido"] != y["conhecido"])])
    # na primeira formação de uma referência, vale a versão mais recente recebida até a data
    primeira = y.sort_values("sinal").drop_duplicates(["company_id", "reference_date"]).copy()
    e = d.assign(recebido=data(d["DT_RECEB"]))
    j = primeira[["company_id", "ref_cvm", "sinal", "versao", "tipo"]].reset_index().merge(e[["company_id", "DT_REFER", "VERSAO", "recebido", "tipo"]], left_on=["company_id", "ref_cvm", "tipo"], right_on=["company_id", "DT_REFER", "tipo"])
    maior = j[j["recebido"] <= j["sinal"]].groupby("index")["VERSAO"].max()
    primeira["versao_mais_recente"] = maior
    r.grava("versao_velha", "Na primeira formação da referência, vale a última versão já entregue?", len(primeira), primeira[primeira["versao"] < primeira["versao_mais_recente"]], grave=False)
    # nenhuma referência mais nova já entregue
    e = e[["company_id", "DT_REFER", "recebido"]].drop_duplicates()
    j = y[["company_id", "ref_cvm", "sinal"]].reset_index().merge(e, on="company_id")
    j = j[(j["recebido"] <= j["sinal"]) & (j["DT_REFER"] > j["ref_cvm"])]
    nova = j.groupby("index")["DT_REFER"].max()
    r.grava("balanco_mais_novo_ignorado", "Havia balanço de período mais novo já entregue?", len(y), y.loc[nova.index].assign(ref_mais_nova=nova), grave=False)
    if meta is None:
        return r.falta("componente_recebido_depois", "Cada documento que compõe a variável foi recebido até a formação?", "metadados_regressoras.parquet")
    partes = []
    for v, ops in OPERANDOS.items():
        usa = b[b[f"{v}_winsor" if f"{v}_winsor" in b else v].notna()][VER]
        m = meta[meta["variable"].isin(ops)][["company_id", "reference_date", "variable", "component_documents"]].explode("component_documents").dropna()
        m = m.assign(reference_date=m["reference_date"].astype(str).str[:10])
        partes.append(usa.assign(regressora=v, reference_date=usa["reference_date"].astype(str).str[:10]).merge(m, on=["company_id", "reference_date"]))
    p = pd.concat(partes)
    p["id"] = p["component_documents"].str.rsplit("|", n=1).str[-1]
    p["recebido"] = data(p["id"].map(receb["DT_RECEB"]))
    r.grava("componente_fora_do_indice", "Todo documento componente está no índice da CVM?", len(p), p[p["recebido"].isna()], grave=False)
    r.grava("componente_recebido_depois", "Cada documento que compõe a variável foi recebido até a formação?", int(p["recebido"].notna().sum()), p[p["recebido"] > data(p["signal_date"])])


def divida_esperada(b, z, notas):
    """Dívida do balanço; na 4.0, menos o arrendamento que está dentro dela e mais as linhas que uma nota lida ou o nome da conta mandam somar."""
    total = z["2.01.04"].fillna(0) + z["2.02.01"].fillna(0)
    if coluna_da_divida(b) == "financial_debt_identified":
        return total
    total = total - z["2.01.04.03"].fillna(0) - z["2.02.01.03"].fillna(0)
    chave = pd.MultiIndex.from_arrays([b["company_id"], b["reference_date"].astype(str).str[:10]])
    for tabela, colunas in notas.values():
        soma = tabela.drop_duplicates(["company_id", "reference_date"]).set_index(["company_id", "reference_date"])[colunas].sum(axis=1)
        total = total + soma.reindex(chave).fillna(0).to_numpy()
    return total


def contas_do_documento(b, cvm, que_sobrou=False):
    """As contas do documento de cada linha, uma coluna por conta; ou as da versão que sobrou do mesmo documento, qualquer que seja o número dela."""
    c = cvm["contas"]
    o = b["observation_document"].str.split("|", expand=True)
    # a companhia que trocou de registro tem o código novo na base e o antigo no documento
    x = b[VER].assign(cia=codigos_do_indice(cvm["documentos"], b["observation_document"]), tipo=o[1], versao=o[3].astype(int), ref=o[2],
                      escopo=np.where(b["source_scope_label"].eq("Consolidado"), "con", "ind"))
    if que_sobrou:
        ultima = c.groupby(["company_id", "tipo", "DT_REFER"])["VERSAO"].max()
        x["versao"] = ultima.reindex(pd.MultiIndex.from_frame(x[["cia", "tipo", "ref"]])).to_numpy()
    k = ["company_id", "tipo", "DT_REFER", "VERSAO", "escopo"]
    fim = c[c["DT_FIM_EXERC"] == c["DT_REFER"]]
    saldo = fim[fim["quadro"].isin(["BPA", "BPP", "DMPL"])].drop_duplicates([*k, "CD_CONTA"]).pivot(index=k, columns="CD_CONTA", values="valor")
    # receita acumulada do exercício: a janela que começa primeiro
    receita = fim[fim["CD_CONTA"].eq("3.01")].sort_values("inicio").drop_duplicates(k).set_index(k)["valor"].rename("receita")
    return x.merge(saldo.join(receita), left_on=["cia", "tipo", "ref", "versao", "escopo"], right_index=True, how="left").loc[b.index]


def pares_da_base(b, z, notas):
    """{nome: (coluna da base, o que o documento dá)}"""
    return {
        "ativo": ("assets", z["1"]), "patrimonio": ("equity_total", z["2.03"]), "patrimonio_controladores": ("equity_controlling", z["2.03"] - z["2.03.09"].fillna(0)),
        "caixa": ("cash", z["1.01.01"]), "divida": (coluna_da_divida(b), divida_esperada(b, z, notas)),
        "receita_acumulada": ("revenue_ytd_same_doc", z["receita"]),
    }


def valores_cvm(b, cvm, r, notas):
    """O valor da base contra o do próprio documento: os dados abertos, que só trazem a última versão de cada período, e os pacotes do RAD já lidos."""
    z = contas_do_documento(b, cvm)
    nao_ha = z["1"].isna()
    r.grava("sem_documento_para_comparar", "O documento está nos dados abertos na mesma versão e escopo?", len(b), z[nao_ha][VER], grave=False,
            nota="versão substituída sem pacote do RAD, ou escopo ausente: não é defeito, só não se confere aqui")
    # documento que declara unidade e escreve em milhares: a base corrige, e os valores se comparam na escala corrigida
    mil = perto(b["assets"], z["1"] * 1000) & ~nao_ha
    r.grava("escala_corrigida", "Em que documentos a base multiplicou por mil o que a CVM traz como unidade?", len(b), casos_de(z, mil, base=b["assets"], cvm=z["1"]), grave=False)
    numeros = [c for c in z if c[0].isdigit()] + ["receita"]
    z[numeros] = z[numeros].mul(np.where(mil, 1000.0, 1.0), axis=0)
    for nome, (coluna, esperado) in pares_da_base(b, z, notas).items():
        tem = ~nao_ha & b[coluna].notna() & esperado.notna()
        ruim = tem & ~perto(b[coluna], esperado, rel=1e-6, abs_=1000)
        if nome == "patrimonio":  # a linha 2.03 às vezes vem errada; o saldo final da mutação é a segunda testemunha
            ruim &= ~perto(b[coluna], z["5.07"], rel=1e-6, abs_=1000)
        casos = casos_de(z, ruim, base=b[coluna], cvm=esperado, diferenca=b[coluna] - esperado, sobre_ativo=(b[coluna] - esperado).abs() / z["1"].abs())
        r.grava(f"valor_{nome}", f"{coluna} é o número do documento?", int(tem.sum()), casos, grave=nome in ("ativo", "patrimonio", "receita_acumulada"),
                nota={"caixa": "a base pode somar as aplicações (1.01.02) ou usar a DFC com nota", "divida": "na 4.0, dívida da CVM menos o arrendamento, mais as linhas das listas de nota e de outras obrigações"}.get(nome, ""))


def doze_meses_e_substituidos(b, cvm, r, notas, catalogo):
    parcelas = []
    if "janelas" in cvm:
        cias = codigos_do_indice(cvm["documentos"], b["observation_document"])
        arq = Arquivo(cvm["documentos"], cvm["janelas"], set(cias), catalogo)
        parcelas = [arq.id_doc[chave, versao] for _, _, chave, versao in doze_meses(b, arq, cias, r)]
    else:
        r.falta("doze_meses_nao_refeito", "O valor de doze meses sai dos documentos entregues até a data?", "janelas.parquet (extrair_janelas.py)")
    z = contas_do_documento(b, cvm, que_sobrou=True)
    substituidos(b, cvm, r, {nome: (b[coluna], valor) for nome, (coluna, valor) in pares_da_base(b, z, notas).items()}, parcelas)


def contas(b, r, base40):
    """Refaz cada razão com os operandos da própria linha."""
    pct = 100.0
    ativo, medio, mv = b["assets"], b["assets_average"], b["market_value"]
    divida = b[coluna_da_divida(b)]
    if base40 and "gross_debt_without_leases" not in b:
        r.falta("divida_sem_arrendamento", "A dívida sobre ativo está sem arrendamento?", "coluna gross_debt_without_leases na base")
    ec = b["equity_controlling"].where(b["equity_controlling"] > 0)
    et = b["equity_total"].where(b["equity_total"] > 0)
    formulas = {
        "assets_average": (ativo + b["assets_prior_year_at_current_cutoff"]) / 2,
        "roa_pct": pct * b["net_income_total_ttm"] / medio, "equity_assets_pct": pct * b["equity_total"] / ativo, "ln_assets": np.log(ativo.where(ativo > 0)),
        "cfo_assets_pct": pct * b["cfo_ttm"] / medio, "debt_assets_pct": pct * divida / ativo, "cash_assets_pct": pct * b["cash"] / ativo,
        "asset_turnover": b["revenue_ttm"] / medio,
        "revenue_growth_pct": pct * (b["revenue_ytd_same_doc"] / b["revenue_ytd_same_doc_prior_year"].where(b["revenue_ytd_same_doc_prior_year"] > 0) - 1),
        "ln_me": np.log(mv.where(mv > 0)), "bm": ec / mv, "ln_bm": np.log(ec / mv), "bm_pl_total": et / mv, "mom_pct": pct * b["mom_12_1"],
        "return_future_pct": pct * b["return_raw"], "excess_return_pct": b["return_future_pct"] - b["benchmark_return_pct"],
        "excess_rf_pct": b["return_future_pct"] - b["risk_free_pct"],
    }
    if {"ret_capm_3m", "beta_capm", "factor_mkt_3m", "factor_rf_3m"} <= set(b):
        formulas["ret_capm_3m"] = b["return_raw"] - b["factor_rf_3m"] - b["beta_capm"] * b["factor_mkt_3m"]
    casos, n = [], 0
    for c, esperado in formulas.items():
        ambos = b[c].notna() & esperado.notna()
        so_base = b[c].notna() & esperado.isna()
        n += int((ambos | so_base).sum())
        ruim = so_base | (ambos & ~perto(b[c], esperado, rel=1e-6, abs_=1e-6))
        casos.append(casos_de(b, ruim, coluna=c, base=b[c], refeito=esperado))
    r.grava("conta_nao_fecha", "Cada razão sai dos operandos da própria linha?", n, pd.concat(casos))
    if not (0 < len(b)):
        return
    cont = {"assets": b["assets"] <= 0, "assets_average": medio <= 0, "market_value": mv <= 0}
    r.grava("denominador_nao_positivo", "Ativo e valor de mercado positivos?", len(b), pd.concat([casos_de(b, m, coluna=c) for c, m in cont.items()]))


def winsor(b, limites, r):
    if limites is None:
        return r.falta("winsorizacao", "Cada coluna _winsor é o valor cortado nos limites da data?", "limites_winsorizacao.parquet")
    lim = limites.assign(signal_date=data(limites["signal_date"])).drop_duplicates(["variable", "signal_date"]).set_index(["variable", "signal_date"])
    casos, n = [], 0
    for v in lim.index.get_level_values(0).unique():
        w = f"{v}_winsor"
        if w not in b or v not in b:
            continue
        l = lim.loc[v].reindex(data(b["signal_date"]))
        esperado = b[v].clip(pd.Series(l["lower"].to_numpy(), b.index), pd.Series(l["upper"].to_numpy(), b.index))
        if f"{v}_admissible" in b:
            esperado = esperado.where(b[f"{v}_admissible"].astype("boolean").fillna(False).astype(bool))
        n += int(b[w].notna().sum())
        casos.append(casos_de(b, ~perto(b[w], esperado), coluna=w, base=b[w], refeito=esperado))
    r.grava("winsorizacao", "Cada coluna _winsor é o valor cortado nos limites da data?", n, pd.concat(casos))


def retornos(b, series, r, base40):
    """Retorno total da janela pela série da B3, com a definição de série completa decidida em 24/12/2026."""
    s = series.assign(date=data(series["date"]))
    s["simbolo"] = s["provider_symbol"].str.removesuffix(".B3")  # o símbolo atual reúne a linhagem dos códigos antigos
    cal = pd.DatetimeIndex(sorted(s["date"].unique()))
    sinal, alvo = data(b["signal_date"]), data(b["target_date"])
    ini = pd.Series(cal[np.minimum(cal.searchsorted(sinal, side="right"), len(cal) - 1)], b.index)
    fim = pd.Series(cal[np.minimum(cal.searchsorted(alvo, side="left"), len(cal) - 1)], b.index)
    dentro = alvo <= cal[-1]
    fora = dentro & ((data(b["entry_date"]) != ini) | (data(b["exit_date"]) != fim))
    r.grava("pregao_de_entrada_e_saida", "Entrada no 1º pregão depois da formação e saída no 1º a partir do alvo?", int(dentro.sum()),
            casos_de(b, fora, [*VER, "entry_date", "exit_date", "return_source"], entrada_esperada=ini, saida_esperada=fim), grave=False, nota="a ponta pode rolar até 3 pregões")
    s["quebra"] = s["event_break"].astype(bool) | s["break_reason"].notna()
    s = s.sort_values(["simbolo", "date"]).drop_duplicates(["simbolo", "date"])
    s["quebras_ate"] = s.groupby("simbolo")["quebra"].cumsum()
    k = s.set_index(["simbolo", "date"])[["adjusted_close", "adjustment_segment", "quebras_ate", "close", "volume"]]
    e = k.reindex(pd.MultiIndex.from_arrays([b["ticker"], data(b["entry_date"])])).set_index(b.index)
    f = k.reindex(pd.MultiIndex.from_arrays([b["ticker"], data(b["exit_date"])])).set_index(b.index)
    completa = e["close"].notna() & f["close"].notna() & (e["volume"] > 0) & (f["volume"] > 0) & (e["adjustment_segment"] == f["adjustment_segment"]) & (e["quebras_ate"] == f["quebras_ate"])
    b3 = 100 * (f["adjusted_close"] / e["adjusted_close"] - 1)
    dif = b["return_future_pct"] - b3
    fonte_b3 = b["return_source"].str.startswith("B3 COTAHIST") | b.get("return_correction_type_3m", pd.Series(index=b.index, dtype=object)).isin(["b3_series", "b3_window"])
    outra = ~fonte_b3 & ~b["return_source"].str.startswith("Yahoo")
    x = b[[*VER, "entry_date", "exit_date", "return_future_pct", "return_source"]].assign(b3=b3, diferenca=dif)
    r.grava("retorno_b3_nao_bate", "A janela que a base diz ser da B3 tem o retorno da série da B3?", int((fonte_b3 & completa).sum()),
            x[fonte_b3 & completa & (dif.abs() > (0.01 if base40 else 0.1))], grave=base40)
    yahoo = ~fonte_b3 & ~outra
    if base40:
        r.grava("yahoo_com_serie_completa", "Sobrou janela do Yahoo com a série da B3 completa?", int((completa & (yahoo | fonte_b3)).sum()), x[yahoo & completa])
    else:
        r.grava("yahoo_longe_da_b3", "Janela do Yahoo a mais de 1 ponto da B3?", int((yahoo & completa).sum()), x[yahoo & completa & (dif.abs() > 1)], grave=False)
    r.grava("retorno_sem_conferencia", "Janela que a série da B3 não confere?", len(b), x[~completa].assign(tipo=np.where(outra, "documental", "sem série completa")[~completa]), grave=False,
            nota="lista para leitura, com a fonte de cada uma")


def momento(b, series, r, base40):
    """Refaz mom_12_1 (do último pregão de 12 meses antes ao do mês anterior) na série da B3, quando ela é completa."""
    s = series.assign(date=data(series["date"]), simbolo=series["provider_symbol"].str.removesuffix(".B3"))
    s = s.sort_values(["simbolo", "date"]).drop_duplicates(["simbolo", "date"])
    s["quebras_ate"] = (s["event_break"].astype(bool) | s["break_reason"].notna()).groupby(s["simbolo"]).cumsum()
    k = s.set_index(["simbolo", "date"])[["adjusted_close", "adjustment_segment", "quebras_ate"]]
    pontas = [k.reindex(pd.MultiIndex.from_arrays([b["ticker"], data(b[c])])).set_index(b.index) for c in ("mom_start_date", "mom_end_date")]
    completa = pontas[0]["adjusted_close"].notna() & (pontas[0]["adjustment_segment"] == pontas[1]["adjustment_segment"]) & (pontas[0]["quebras_ate"] == pontas[1]["quebras_ate"])
    b3 = 100 * (pontas[1]["adjusted_close"] / pontas[0]["adjusted_close"] - 1)
    tem = completa & b3.notna() & b["mom_pct"].notna()
    # na 4.0 o mês completo é da B3 (cartão "B3 em todo mês completo"): o período inteiro completo tem de dar o mesmo número
    r.grava("momento_longe_da_b3", f"O momento fica a até {'0,01' if base40 else '1'} ponto da série da B3?", int(tem.sum()),
            casos_de(b, tem & ((b["mom_pct"] - b3).abs() > (0.01 if base40 else 1)), base=b["mom_pct"], b3=b3, diferenca=b["mom_pct"] - b3, ajuste=b.get("mom_adjustment")), grave=base40)


def valor_de_mercado(b, cvm, series, r):
    """Ações do quadro de capital da CVM (2020 em diante) vezes o fechamento da B3. Indício, e não prova: a base usa o FRE e os atos."""
    if "capital" not in cvm:
        r.falta("valor_de_mercado", "O valor de mercado é compatível com o quadro de capital?", "capital.parquet")
        return None
    s = series.assign(date=data(series["date"]))
    q = cvm["capital"].copy()
    for c in [c for c in q if c.startswith("QT_")]:
        q[c] = pd.to_numeric(q[c])
    q = q.sort_values("VERSAO").drop_duplicates(["company_id", "DT_REFER"], keep="last").set_index(["company_id", "DT_REFER"])
    linhas = q.reindex(pd.MultiIndex.from_arrays([b["company_id"], b["reference_date"].astype(str).str[:10]])).set_index(b.index)
    dia = data(b["market_value_date"])
    preco = {}
    for classe in ("ON", "PN"):
        t = s[s["share_type"].astype(str).str.startswith(classe)].sort_values(["date", "financial_volume"]).drop_duplicates(["company_id", "date"], keep="last")
        t = t.sort_values("date")[["company_id", "date", "close"]]
        esq = pd.DataFrame({"company_id": b["company_id"], "date": dia, "i": b.index}).dropna(subset=["date"]).sort_values("date")
        j = pd.merge_asof(esq, t, on="date", by="company_id", tolerance=pd.Timedelta(days=30)).set_index("i")["close"]
        preco[classe] = j.reindex(b.index)
    p_on, p_pn = preco["ON"].fillna(preco["PN"]), preco["PN"].fillna(preco["ON"])
    on = linhas["QT_ACAO_ORDIN_CAP_INTEGR"] - linhas["QT_ACAO_ORDIN_TESOURO"].fillna(0)
    pn = linhas["QT_ACAO_PREF_CAP_INTEGR"] - linhas["QT_ACAO_PREF_TESOURO"].fillna(0)
    conta = on * p_on + pn.fillna(0) * p_pn.fillna(0)
    # desdobramento, grupamento e bonificação entre o balanço e o preço mudam a quantidade: aplica a razão de cada evento
    ev = s[s["share_ratio"].ne(1) & s["share_ratio"].notna()].drop_duplicates(["company_id", "date"])[["company_id", "date", "share_ratio"]]
    j = pd.DataFrame({"company_id": b["company_id"], "de": data(b["reference_date"]), "ate": dia, "i": b.index}).merge(ev, on="company_id")
    fator = j[(j["date"] > j["de"]) & (j["date"] <= j["ate"])].groupby("i")["share_ratio"].prod().reindex(b.index).fillna(1.0)
    razao = b["market_value"] / conta.where(conta > 0)
    # testa com e sem o evento (o quadro pode já trazê-lo) e as escalas de unidade e milhar
    opcoes = pd.concat([razao / f / e for f in (1.0, fator) for e in (1.0, 1000.0, 0.001)], axis=1)
    opcoes.columns = range(6)
    longe = np.log(opcoes.where(opcoes > 0)).abs()
    razao = pd.Series(np.where(longe.notna().any(axis=1), opcoes.to_numpy()[np.arange(len(b)), longe.fillna(np.inf).to_numpy().argmin(axis=1)], np.nan), b.index)
    tem = razao.notna()
    fora = tem & ~razao.between(0.9, 1.1)
    casos = casos_de(b, fora, [*VER, "market_value", "market_value_date"], pelo_quadro=conta, evento=fator, razao=razao)
    r.grava("valor_de_mercado", "O valor de mercado fica a 10% do quadro de capital da CVM vezes o preço da B3?", int(tem.sum()), casos, grave=False,
            nota="aumento, desdobramento ou recompra depois do balanço e unit explicam parte; quantidade_fre separa os que nenhum documento explica")
    return fora


def principal(argv=None):
    a = argparse.ArgumentParser()
    for n in ("base", "cvm", "series-b3", "saida"):
        a.add_argument(f"--{n}", required=True)
    a.add_argument("--metadados")
    a.add_argument("--limites")
    a.add_argument("--repositorio", help="raiz do repositório, para as listas de linhas de nota (só na 4.0)")
    a.add_argument("--referencia", help="casos já lidos numa base anterior, com a leitura de cada um")
    a.add_argument("--catalogo", help="documentary_accounts_reviewed.json: números lidos de anexos, como o quarto trimestre do release")
    a.add_argument("--base40", action="store_true")
    a = a.parse_args(argv)
    base = Path(a.base)
    pasta = base if base.is_dir() else base.parent
    b = pd.read_parquet(pasta / "base_principal.parquet" if base.is_dir() else base).reset_index(drop=True)

    def opcional(dado, nome):
        caminho = Path(dado) if dado else pasta / nome
        return pd.read_parquet(caminho) if caminho.exists() else None

    cvm = junta_rad({p.stem: pd.read_parquet(p) for p in Path(a.cvm).glob("*.parquet")})
    series = pd.read_parquet(a.series_b3, columns=["company_id", "provider_symbol", "share_type", "share_ratio", "date", "close", "volume", "financial_volume", "adjusted_close",
                                                   "adjustment_segment", "event_break", "break_reason"])
    r = Relatorio(a.saida, a.referencia)
    notas, fatores = {}, None
    if a.repositorio:
        fatores = pd.read_csv(Path(a.repositorio) / "versionado/research/nefin_20261018/nefin_factors.csv")
        audits = Path(a.repositorio) / "versionado/audits"
        notas = {"nota": (pd.read_csv(audits / "divida_pela_nota_20261224/linhas.csv"), ["soma"]),
                 "letras": (pd.read_csv(audits / "divida_pela_nota_20261224/letras_carrefour.csv"), ["soma_curto", "soma_longo"]),
                 "outras": (pd.read_csv(audits / "divida_outras_obrigacoes_20261223/linhas.csv"), ["fora"])}
        notas["letras"][0][["soma_curto", "soma_longo"]] *= MILHAO
    elif coluna_da_divida(b) == "gross_debt_without_leases":
        raise SystemExit("a base tem dívida sem arrendamento: passe --repositorio, para somar as linhas de nota")
    chaves(b, r)
    futuro(b, r)
    documentos(b, cvm, opcional(a.metadados, "metadados_regressoras.parquet"), r)
    valores_cvm(b, cvm, r, notas)
    doze_meses_e_substituidos(b, cvm, r, notas, json.loads(Path(a.catalogo).read_text("utf8"))["records"] if a.catalogo else ())
    contas(b, r, a.base40)
    winsor(b, opcional(a.limites, "limites_winsorizacao.parquet"), r)
    retornos(b, series, r, a.base40)
    momento(b, series, r, a.base40)
    betas(b, series, fatores, r)
    quantidade_fre(b, cvm, series, r, valor_de_mercado(b, cvm, series, r))
    t = r.fecha("resumo_base.csv")
    return int(t["situacao"].isin(["reprova", "nao_rodou"]).any())


if __name__ == "__main__":
    raise SystemExit(principal())
