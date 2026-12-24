"""Betas e quantidade de ações de antes de 2020, refeitos de fora (parte de conferir_base.py). Não importa o pacote marketdata, de propósito.

Betas: retorno do último negócio de cada mês (série da B3), meses seguidos do mesmo trecho de ajuste, até 60 e no mínimo 24, com a janela acabando no
mês anterior ao da formação, contra os fatores do NEFIN compostos entre as mesmas duas datas.

Quantidade: o valor de mercado contra as ações dos formulários de referência (FRE) dos dados abertos vezes o fechamento da B3. O FRE do ano traz a
história do capital; o de anos depois reescreve a quantidade pela base nova, e por isso só vale o do ano da data do preço, o anterior e o seguinte.
"""
from itertools import combinations

import numpy as np
import pandas as pd

from comum import VER, casos_de, data

FATORES = ("Rm", "Risk_Free", "SMB", "HML")
BETAS = ("beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml")
MESES, MINIMO = 60, 24
QUADRO = 0  # no lugar do ano do formulário: posição do quadro de capital do ITR ou da DFP
# ações por unit, dos estatutos (versionado/live/capitalizacao/composicao_units.json e os prospectos): só para a unit que é a única série do emissor
ACOES_POR_UNIT = {"STBP11": 5, "TAEE11": 3, "ABRE11": 3, "RNEW11": 3, "ALUP11": 3, "VVAR11": 3}
# a ON vale uma fração da PN no estatuto (cartão "Fração do estatuto"): Gol, desde o desdobramento da ON, Azul e Track & Field
FRACAO_DA_ON = {"GOLL": (35, "2015-03-23"), "AZUL": (75, "2017-01-01"), "TFCO": (10, "2020-01-01")}


def betas_b3(b, series, fatores):
    """Uma linha por linha da base: meses usados e os betas do CAPM e do FF3."""
    f = fatores.assign(date=data(fatores["Date"])).sort_values("date")
    f["Rm"] = f["Rm_minus_Rf"] + f["Risk_Free"]
    acumulado = pd.DataFrame({"date": f["date"], **{c: np.log1p(f[c]).cumsum() for c in FATORES}})
    s = series.assign(date=data(series["date"]), simbolo=series["provider_symbol"].str.removesuffix(".B3"))
    s = s[s["simbolo"].isin(set(b["ticker"]))].sort_values(["simbolo", "date"]).drop_duplicates(["simbolo", "date"])
    s["quebras_ate"] = (s["event_break"].astype(bool) | s["break_reason"].notna()).groupby(s["simbolo"]).cumsum()
    s = s[s["volume"] > 0]
    s["mes"] = s["date"].dt.year * 12 + s["date"].dt.month
    m = s.drop_duplicates(["simbolo", "mes"], keep="last")
    m = pd.merge_asof(m.sort_values("date"), acumulado, on="date").sort_values(["simbolo", "date"])
    g = m.groupby("simbolo")
    seguido = g["mes"].diff().eq(1) & g["quebras_ate"].diff().eq(0) & g["adjustment_segment"].diff().eq(0) & (m["date"] <= acumulado["date"].iloc[-1])
    d = {c: np.expm1(g[c].diff()) for c in FATORES}
    m = m.assign(y=g["adjusted_close"].pct_change(fill_method=None) - d["Risk_Free"], mkt=d["Rm"] - d["Risk_Free"], smb=d["SMB"], hml=d["HML"], um=1.0)[seguido]
    por = {k: (v["mes"].to_numpy(), v["y"].to_numpy(), v[["um", "mkt", "smb", "hml"]].to_numpy()) for k, v in m.groupby("simbolo")}
    sinal = data(b["signal_date"])
    saida = np.full((len(b), 5), np.nan)
    for n, (simbolo, mes_do_sinal) in enumerate(zip(b["ticker"], sinal.dt.year * 12 + sinal.dt.month)):
        if simbolo not in por:
            continue
        mes, y, x = por[simbolo]
        usa = (mes < mes_do_sinal) & (mes >= mes_do_sinal - MESES)
        saida[n, 0] = usa.sum()
        if usa.sum() >= MINIMO:
            saida[n, 1] = np.linalg.lstsq(x[usa][:, :2], y[usa], rcond=None)[0][1]
            saida[n, 2:] = np.linalg.lstsq(x[usa], y[usa], rcond=None)[0][1:]
    return pd.DataFrame(saida, b.index, ["meses_b3", *BETAS])


def betas(b, series, fatores, r):
    meses = pd.to_numeric(b["beta_months"]).fillna(0)
    errado = pd.concat([b[c].notna() & (meses < MINIMO) for c in BETAS], axis=1).any(axis=1) | (meses > MESES) | ((meses >= MINIMO) & b["beta_capm"].isna())
    r.grava("beta_fora_da_regra_dos_meses", "O beta existe só com 24 a 60 meses?", len(b), casos_de(b, errado, [*VER, "beta_months", "beta_capm"]))
    if fatores is None:
        r.falta("beta_longe_da_b3", "Com os mesmos meses, os betas batem com a B3 e o NEFIN?", "nefin_factors.csv (--repositorio)")
        return
    c = betas_b3(b, series, fatores)
    dif = (b[list(BETAS)] - c[list(BETAS)]).abs()
    tem, iguais = b["beta_capm"].notna() & c["beta_capm"].notna(), meses.eq(c["meses_b3"])
    colunas = [*VER, "beta_months", "beta_months_replaced", "beta_months_excluded", "beta_months_predecessor", "beta_capm"]
    novas = dict(meses_b3=c["meses_b3"], beta_b3=c["beta_capm"], maior_diferenca=dif.max(axis=1))
    # 0,10 no CAPM; os outros dois fatores têm erro padrão perto do dobro, e a folga acompanha
    longe = (dif["beta_capm"] > 0.10) | (dif["beta_ff3_mkt"] > 0.10) | (dif[["beta_ff3_smb", "beta_ff3_hml"]].max(axis=1) > 0.20)
    r.grava("beta_longe_da_b3", "Com os mesmos meses, os betas batem com a B3 e o NEFIN?", int((tem & iguais).sum()), casos_de(b, tem & iguais & longe, colunas, **novas), grave=False,
            nota="folga de 0,10 no mercado e 0,20 nos outros fatores")
    r.grava("beta_com_outros_meses", "E onde os meses diferem?", int((tem & ~iguais).sum()), casos_de(b, tem & ~iguais & longe, colunas, **novas), grave=False,
            nota="mês trocado ou tirado por evento, série da antecessora e quebra da B3 explicam parte")
    r.grava("beta_so_de_um_lado", "O beta existe dos dois lados?", len(b), casos_de(b, b["beta_capm"].notna() ^ c["beta_capm"].notna(), colunas, meses_b3=c["meses_b3"], beta_b3=c["beta_capm"]),
            grave=False)


def _fracao(simbolo, dia):
    fracao, desde = FRACAO_DA_ON.get(simbolo[:4], (1, "2000-01-01"))
    return fracao if dia >= pd.Timestamp(desde) else 1


def _ultimo(t, dia):
    """Posição da última linha até o dia, ou -1."""
    return t["date"].searchsorted(dia, "right") - 1


def _precos(series, companhia, simbolo, dia):
    """[(preço da ON, preço da PN, a mais negociada)]: primeiro só com negócio em 30 dias, depois com o último negócio de cada espécie."""
    achados = {}
    for especie in ("ON", "PN"):
        t = series.get((companhia, especie))
        i = -1 if t is None else _ultimo(t, dia)
        if i >= 0:
            achados[especie] = (t["close"].iloc[i], (dia - t["date"].iloc[i]).days, t["financial_volume"].iloc[max(0, i - 60):i + 1].sum())
    saida = []
    for prazo in (30, 10_000):
        validos = {k: v for k, v in achados.items() if v[1] <= prazo}
        if not validos:
            continue
        mais = max(validos.values(), key=lambda v: v[2])[0]
        on, pn = (validos.get(k, (mais,))[0] for k in ("ON", "PN"))
        if _fracao(simbolo, dia) > 1 and "PN" in validos:
            on = pn / _fracao(simbolo, dia)
        if (on, pn, mais) not in saida:
            saida.append((on, pn, mais))
    if not saida and simbolo in ACOES_POR_UNIT and (t := series.get((companhia, "UN"))) is not None and (i := _ultimo(t, dia)) >= 0 and (dia - t["date"].iloc[i]).days <= 30:
        saida = [(t["close"].iloc[i] / ACOES_POR_UNIT[simbolo],) * 3]
    return saida


def _quantidades(fre, dia):
    """[(ordem, nome, data, ON, PN)] que os FREs do ano da data, do anterior e do seguinte sustentam, e a série dos quadros de ITR e DFP."""
    dia = dia + pd.offsets.MonthEnd(0)  # o preço é do último pregão do mês, e o quadro do balanço, do último dia
    saida, aumentos = [], fre[fre["tipo"].eq("aumento")].drop_duplicates(["dia", "on", "pn"]).sort_values("dia")
    for _, t in fre[fre["tipo"].eq("estado") & (fre["ano_fre"].between(dia.year - 1, dia.year + 1) | fre["ano_fre"].eq(QUADRO))].groupby("ano_fre"):
        t = t.sort_values("dia")
        ate = t["dia"].searchsorted(dia, "right")
        vigente = t["dia"].iloc[ate - 1] if ate else None
        for x in t.iloc[max(0, ate - 3):ate + 2].itertuples():
            if x.dia == vigente:
                saida.append((0, "vigente", x.dia, x.on, x.pn))
                depois = aumentos[(aumentos["dia"] > x.dia) & (aumentos["dia"] <= dia)]
                saida += [(1, "vigente mais aumentos", a.dia, x.on + a.on, x.pn + a.pn) for a in depois.assign(on=depois["on"].cumsum(), pn=depois["pn"].cumsum()).itertuples()]
            elif x.dia < dia:
                saida.append((3, "anterior", x.dia, x.on, x.pn))
            elif (x.dia - dia).days <= 200:
                # sem posição anterior no formulário, a data é a da assembleia que só confirmou o capital que já havia
                saida.append((2, "seguinte" if ate else "única do formulário", x.dia, x.on, x.pn))
        if t["ano_fre"].iloc[0] == QUADRO:  # é o primeiro grupo; o quadro não diz se está em unidades ou em milhares, e valem as duas leituras
            saida += [(ordem, nome, quando, 1000 * on, 1000 * pn) for ordem, nome, quando, on, pn in saida if on + pn < 1e7]
    return saida


def _do_quadro(capital):
    """O quadro de capital dos ITR e DFP no formato das posições do FRE."""
    q = capital.sort_values("VERSAO").drop_duplicates(["company_id", "DT_REFER"], keep="last")
    return pd.DataFrame({"company_id": q["company_id"], "dia": data(q["DT_REFER"]), "on": pd.to_numeric(q["QT_ACAO_ORDIN_CAP_INTEGR"]), "pn": pd.to_numeric(q["QT_ACAO_PREF_CAP_INTEGR"]).fillna(0.0),
                         "tipo": "estado", "ano_fre": QUADRO})


def quantidade_fre(b, cvm, series, r, longe_do_quadro=None):
    """O valor de mercado onde o quadro de capital do balanço (2020 em diante) não alcança ou não explica. Indício, e não prova: a base usa também os atos."""
    pergunta = "Onde o quadro do balanço falta ou não bate, o valor de mercado fica a 10% das ações do FRE vezes o preço da B3?"
    if "capital_fre" not in cvm or "capital" not in cvm:
        return r.falta("quantidade_fre", pergunta, "capital_fre.parquet (extrair_cvm.py com os zips do FRE)")
    s = series.assign(date=data(series["date"]), especie=series["share_type"].astype(str).str[:2])
    s = s[s["company_id"].isin(set(b["company_id"]))].sort_values(["date", "financial_volume"])
    precos = dict(iter(s.drop_duplicates(["company_id", "especie", "date"], keep="last").groupby(["company_id", "especie"])))
    eventos = dict(iter(s[s["share_ratio"].ne(1) & s["share_ratio"].notna()].drop_duplicates(["company_id", "date"]).groupby("company_id")))
    fre = dict(iter(pd.concat([cvm["capital_fre"], _do_quadro(cvm["capital"])], ignore_index=True).groupby("company_id")))
    tesouraria = dict(iter(cvm["tesouraria_fre"].sort_values("dia").groupby("company_id")))
    quadro = pd.MultiIndex.from_frame(cvm["capital"][["company_id", "DT_REFER"]].drop_duplicates())
    alvo = b["market_value"].gt(0) & ~pd.MultiIndex.from_arrays([b["company_id"], b["reference_date"].astype(str).str[:10]]).isin(quadro)
    if longe_do_quadro is not None:
        alvo |= longe_do_quadro
    limite, linhas = np.log(1.1), {}
    for i, companhia, simbolo, dia, valor in zip(b.index[alvo], b.loc[alvo, "company_id"], b.loc[alvo, "ticker"], data(b.loc[alvo, "market_value_date"]), b.loc[alvo, "market_value"]):
        p, q = _precos(precos, companhia, simbolo, dia), _quantidades(fre[companhia], dia) if companhia in fre else []
        if not p or not q:
            linhas[i] = ("sem preço da B3" if not p else "sem FRE",)
            continue
        t = tesouraria.get(companhia)
        t = t[(t["dia"] <= dia) & (t["dia"] > dia - pd.Timedelta(days=550))].tail(1) if t is not None else ()
        em_tesouraria = [(t["on"].iloc[0], t["pn"].iloc[0]), (0, 0)] if len(t) else [(0, 0)]
        # desdobramento e grupamento por perto: o FRE pode já trazer o que o preço ainda não tem, e o contrário
        e = eventos.get(companhia)
        razoes = [] if e is None else e.loc[(e["date"] > dia - pd.Timedelta(days=400)) & (e["date"] <= dia + pd.Timedelta(days=400)), "share_ratio"].tolist()
        fatores = {1.0} | {float(np.prod(c)) ** s for n in (1, 2) for c in combinations(razoes, n) for s in (1, -1)}
        opcoes = []
        for ordem, nome, quando, on, pn in q:
            for t_on, t_pn in em_tesouraria:
                o, n = on - (t_on if t_on < on else 0), pn - (t_pn if t_pn < pn else 0)
                for k, (p_on, p_pn, mais) in enumerate(p):
                    for f in fatores:
                        # com espécie sem negócio, a base põe as ações todas ao preço da mais negociada; não onde o estatuto dá outro valor à ON
                        for conta, preco in ((o * p_on + n * p_pn, 0), ((o + n) * mais, 1))[:1 if _fracao(simbolo, dia) > 1 else 2]:
                            razao = valor / conta * f
                            opcoes.append((ordem + 0.5 * (f != 1), preco, k, abs(np.log(razao)), razao, nome + (" com evento" if f != 1 else ""), quando, on, pn))
        boas = [x for x in opcoes if x[3] <= limite]
        melhor = min(boas or [x for x in opcoes if x[0] == min(opcoes)[0]])
        linhas[i] = (melhor[5] if boas else "nenhuma", melhor[4], melhor[6], melhor[7], melhor[8], valor / p[0][2])
    t = pd.DataFrame.from_dict(linhas, orient="index", columns=["quantidade", "razao", "data_do_fre", "on_do_fre", "pn_do_fre", "acoes_implicitas"]).reindex(b.index)
    colunas, novas = [*VER, "market_value", "market_value_date"], {c: t[c] for c in t}
    conferidas = int(t["razao"].notna().sum())
    r.grava("quantidade_fre", pergunta, conferidas, casos_de(b, t["quantidade"].eq("nenhuma"), colunas, **novas), grave=False, nota="aumento já homologado e ausente do FRE, unit e espécie sem negócio explicam parte")
    r.grava("quantidade_fre_de_outra_data", "Ou só bate com a quantidade anterior ou a seguinte do FRE?", conferidas,
            casos_de(b, t["quantidade"].astype(str).str.startswith(("anterior", "seguinte")), colunas, **novas), grave=False, nota="a data do FRE é a da aprovação, e a da base é a da entrega")
    r.grava("quantidade_sem_fre", "Que linhas ficam sem FRE ou sem preço para comparar?", int(alvo.sum()), casos_de(b, t["quantidade"].astype(str).str.startswith("sem "), colunas, motivo=t["quantidade"]), grave=False)
