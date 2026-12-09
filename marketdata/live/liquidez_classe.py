"""A liquidez da classe na capitalização (decisões do pesquisador de 08/12/2026): o preço que vale para cada classe de ação.

O mecanismo, em português simples: o valor de mercado é a soma, classe por classe, de ações vezes preço no fim do mês. Uma classe que quase não
negocia tem um preço que pode ficar muito longe do da classe líquida (006629 em 2021-09: a ON negociou pela última vez a R$ 96 e a PN estava a
R$ 7,95). Até aqui a classe sem negócio no mês valia pelo preço da mais líquida, e a com qualquer negócio no mês, pelo próprio.

A regra, igual para todas as companhias (liquidez_classe.json na pasta das regras):
- olham-se os MESES_ANTERIORES (11) meses antes do mês da linha; um mês conta quando a classe teve pelo menos um negócio nele;
- a classe com negócio em pelo menos MESES_MINIMOS (9) desses meses vale pelo próprio preço: o do mês, ou, sem negócio no mês, o último
  preço próprio da janela, desde que a quantidade da classe não tenha mudado mais de 1% desde esse negócio (grupamento, desdobramento);
- abaixo disso, vale pelo preço da classe mais líquida, mesmo que tenha tido negócio no mês ou que a linha traga um preço próprio carregado
  de mês anterior;
- a classe mais líquida da linha é medida pela chave MAIS_LIQUIDA_POR da regra: "volume_sem_o_maior_pregao" (o volume em reais dos doze
  meses até o mês, sem o maior pregão da classe na janela; o pregão é a soma das séries da classe no dia) ou "dias_com_negocio" (os dias com
  negócio na janela); nas duas o desempate é o volume inteiro, e no empate exato vale a
  ordem das classes da linha. Vale a primeira (decisão do pesquisador, 09/12/2026, cartão "Trocar: volume
  sem o maior pregão", depois da medição N6). Pelo volume inteiro, um único pregão grande dava o título a uma classe que
  quase não negocia (002909 em 2013-12: a ON, por um pregão de R$ 13,4 milhões em maio; conferências N5 e N6). Ela fica com o próprio preço. O preço dela é o que a regra mede na
  B3: o do mês, quando é igual ao centavo ao da linha, ou, sem negócio no mês, o último da janela (sem mudança de quantidade desde então). Não é a coluna preco_mais_liquida da
  linha, que em 1.128 linhas da v15.3 (COTAHIST inteira, conferência N2) era o de outra classe (014451: a linha trazia o da PNA, 28,50, e a mais líquida era a PNB, a
  18,00); sem preço medido da mais líquida, a classe fica como está;
- quando a unit do emissor negocia na janela mais que a classe mais líquida, a unit é o papel líquido e o preço de uma ação não é o de
  referência (006505 em 2015-10: unit a 4,25, ON a 2,90, PN a 1,07; trocar a PN pela ON poria a soma acima da unit). Sem documento da
  composição da unit não há preço por ação: a classe fica como está e a linha vai à lista de casos;
- a classe mais líquida serve de referência mesmo sem atingir MESES_MINIMOS (decisão do pesquisador, 09/12/2026, cartão "Aceitar como
  está"): não se exige liquidez mínima da referência. Na conferência N5
  (COTAHIST inteira, v15.3) são 745 linhas: 657 passam a mudar (255 em mais de 5%), 35 vão à trava e 53 ficam com o mesmo valor;
- o último preço próprio, ou o da mais líquida, anterior a um pregão do emissor com marcador de grupamento, bonificação, desdobramento ou
  cisão (ESPECI com EG, EB ou EC, sozinho ou composto, ou EX com salto de preço de mais de 20%) não é usado: a tabela já traz a quantidade ajustada e o teste de quantidade não
  vê o evento (011223: a ON a 0,11 de 18/01/2016 e a PN ex-grupamento desde 28/01/2016). Só com cotações que tragam o ESPECI;
- "negócio no mês" é o da B3. A linha que traz preço próprio sem negócio no mês (carregado, sem a marca de estimada) é lida como sem
  negócio; a classe sem preço na linha e sem a marca de estimada (valor por razão entre as classes: 024112) não é trocada;
- a linha cujos meses anteriores as cotações não cobrem (os primeiros meses da série) fica como está.

Como a classe é achada na B3: a série é o ISIN da ação sem o dígito. O ticker e o ISIN mudam com a troca de nome (ELET3 para AXIA3) e o rótulo
da classe nem sempre é o da B3 (Petrobras PNA contra PETR4), então a série de cada companhia-classe é casada pelo preço: o último preço do mês
da série igual, ao centavo, ao p_* da linha em pelo menos CASAMENTO_MESES_MIN meses e em pelo menos CASAMENTO_DENSIDADE_MIN dos meses em que as
duas negociam. O tipo do ISIN da série tem de ser o da classe (OR para a ON, P* para as preferenciais): o preço igual por acaso pôs a série
da ON da 016861 dentro da PN. A série aceita para outra companhia com mais meses casados é dessa outra, e não vale para esta (018309: a
série da PN da 008672, com 69 meses lá, casou 2 meses aqui). A classe sem série aceita não é medida e fica como está ("valor sem documento não entra").

Só me_documental muda, pela diferença das classes que trocam de preço. A linha em que a soma de ações vezes preço de hoje não fecha com
me_documental (TOLERANCIA_SOMA) não é tocada e vai à lista de casos: a quantidade por classe e a do valor de mercado não são a mesma.
Também não é tocada, e vai à lista, a linha cujo valor subiria mais que ALTA_MAXIMA ou cairia mais que QUEDA_MAXIMA (decisão do pesquisador de
09/12/2026): o preço da mais líquida pode estar em outra base por ação, depois de grupamento, desdobramento ou conversão de uma classe com a
quantidade da outra ainda antiga. A linha conferida por uma pessoa é liberada em liquidez_conferida.json, com documento e sha256.
Portado de data/audits/medicoes_dre_liquidez_20261208/scripts/medir_liquidez_classe.py (limite L5).
"""
import io
import json
import zipfile
from datetime import date
from pathlib import Path

import polars as pl

REGRA = "liquidez_classe.json"
REGRA_CHAVES = {"version", "decisao", "MAIS_LIQUIDA_POR", "MESES_ANTERIORES", "MESES_MINIMOS", "CASAMENTO_MESES_MIN", "CASAMENTO_DENSIDADE_MIN", "TOLERANCIA_SOMA",
                "TOLERANCIA_QUANTIDADE", "ALTA_MAXIMA", "QUEDA_MAXIMA"}
REGRA_OPCIONAIS = set()
CONFERIDAS = "liquidez_conferida.json"  # as linhas da trava liberadas uma a uma, com documento
CLASSES = ("ON", "PN", "PNA", "PNB", "PNC", "PND")
PN_DIVIDIDA = ("PNA", "PNB", "PNC", "PND")
KEY = ["company_id", "ano_mes", "finalidade"]
COTACOES = {"data": pl.Date, "codneg": pl.String, "codisi": pl.String, "preult": pl.Float64, "totneg": pl.Int64, "voltot": pl.Float64}
ESPECI = "especi"  # coluna opcional das cotações: a especificação do papel no pregão, com os marcadores de evento (ler_cotahist a traz)
CORRECAO = "liquidez_classe"
c = pl.col


def validar_regra(regra: dict) -> dict:
    if not isinstance(regra, dict) or set(regra) - REGRA_CHAVES or REGRA_CHAVES - REGRA_OPCIONAIS - set(regra) or not regra["version"]:
        raise SystemExit(f"{REGRA}: chaves esperadas {sorted(REGRA_CHAVES)}")
    if not 0 < int(regra["MESES_MINIMOS"]) <= int(regra["MESES_ANTERIORES"]) or int(regra["CASAMENTO_MESES_MIN"]) < 1:
        raise SystemExit(f"{REGRA}: MESES_MINIMOS entre 1 e MESES_ANTERIORES, e CASAMENTO_MESES_MIN pelo menos 1")
    if regra["MAIS_LIQUIDA_POR"] not in MAIS_LIQUIDA:
        raise SystemExit(f"{REGRA}: MAIS_LIQUIDA_POR é um de {sorted(MAIS_LIQUIDA)}")
    for k in ("CASAMENTO_DENSIDADE_MIN", "TOLERANCIA_SOMA", "TOLERANCIA_QUANTIDADE", "ALTA_MAXIMA", "QUEDA_MAXIMA"):
        if not 0 < float(regra[k]) <= 1:
            raise SystemExit(f"{REGRA}: {k} entre 0 e 1")
    return regra


def ler_regra(pasta) -> dict | None:
    """A regra da pasta das regras, ou None quando o arquivo não existe (a pasta de uma reprodução antiga)."""
    caminho = Path(pasta) / REGRA
    return validar_regra(json.loads(caminho.read_text("utf8"))) if caminho.is_file() else None


def ler_conferidas(pasta) -> dict:
    """{(companhia, mês): entrada} das linhas que a trava segurou e uma pessoa liberou, cada uma com documento, sha256 e motivo
    (liquidez_conferida.json na pasta das regras; vazio quando o arquivo não existe). A linha liberada segue a regra como as outras."""
    caminho = Path(pasta) / CONFERIDAS
    if not caminho.is_file():
        return {}
    out = {}
    for e in json.loads(caminho.read_text("utf8")).get("conferidas") or []:
        falta = [k for k in ("company_id", "ano_mes", "documento", "sha256", "motivo") if not e.get(k)]
        if falta or len(str(e.get("sha256"))) != 64 or (e["company_id"], e["ano_mes"]) in out:
            raise SystemExit(f"{CONFERIDAS}: {e.get('company_id')} {e.get('ano_mes')}: faltam {falta}, sha256 inválido ou linha repetida")
        out[(e["company_id"], e["ano_mes"])] = e
    return out


def ler_cotahist(zips) -> pl.DataFrame:
    """O mercado à vista (TPMERC 010) dos COTAHIST anuais da B3, um pregão por linha. Dados não confiáveis: só zipfile e fatias de texto do
    layout de registro tipo 01 (DATA 3-10, CODNEG 13-24, TPMERC 25-27, ESPECI 40-49, PREULT 109-121, TOTNEG 148-152, VOLTOT 171-188, CODISI 231-242)."""
    partes = []
    for zp in zips:
        z = zipfile.ZipFile(zp)
        nomes = [n for n in z.namelist() if n.upper().startswith("COTAHIST")]
        if len(nomes) != 1:
            raise SystemExit(f"{zp}: esperado um arquivo COTAHIST, achei {z.namelist()}")
        cols = {k: [] for k in (*COTACOES, ESPECI)}
        with z.open(nomes[0]) as f:
            for linha in io.TextIOWrapper(f, encoding="latin1"):
                if linha[:2] != "01" or linha[24:27] != "010":
                    continue
                cols["data"].append(linha[2:10])
                cols["codneg"].append(linha[12:24].strip())
                cols["codisi"].append(linha[230:242].strip())
                cols[ESPECI].append(linha[39:49].strip())
                cols["preult"].append(int(linha[108:121]) / 100)
                cols["totneg"].append(int(linha[147:152]))
                cols["voltot"].append(int(linha[170:188]) / 100)
        partes.append(pl.DataFrame(cols).with_columns(c("data").str.strptime(pl.Date, "%Y%m%d")).cast(COTACOES | {ESPECI: pl.String}))
    return pl.concat(partes) if partes else pl.DataFrame(schema=COTACOES | {ESPECI: pl.String})


def ler_cotacoes(caminho) -> pl.DataFrame:
    """As cotações diárias do mercado à vista de um parquet: o de ler_cotahist (data, codneg, codisi, preult, totneg, voltot) ou o de
    data/research/cotahist_b3_20261002 (date, ticker, isin, close_raw, trades_count, volume, market_type_code). Um pregão repetido para."""
    nomes = pl.read_parquet_schema(caminho).names()
    if set(COTACOES) <= set(nomes):
        d = pl.read_parquet(caminho, columns=[*COTACOES, *([ESPECI] if ESPECI in nomes else [])])
    elif {"date", "ticker", "isin", "close_raw", "trades_count", "volume", "market_type_code"} <= set(nomes):
        d = (pl.read_parquet(caminho, columns=["date", "ticker", "isin", "close_raw", "trades_count", "volume", "market_type_code"])
             .filter(c("market_type_code") == "010")
             .select(data=c("date").cast(pl.String).str.slice(0, 10).str.to_date("%Y-%m-%d"), codneg=c("ticker"), codisi=c("isin"),
                     preult=c("close_raw"), totneg=c("trades_count"), voltot=c("volume")))
    else:
        raise SystemExit(f"{caminho}: não é o parquet de cotações à vista (colunas {sorted(COTACOES)})")
    d = d.cast(COTACOES)
    if d.select("data", "codneg").is_duplicated().any():
        raise SystemExit(f"{caminho}: pregão repetido de um mesmo código")
    return d


def _series(cot: pl.DataFrame) -> pl.DataFrame:
    """As cotações das ações (ISIN de ação, ACN), com a série (o ISIN sem os dois caracteres do país e sem o dígito) e o mês."""
    return (cot.filter(c("codisi").str.slice(6, 3) == "ACN", c("totneg") > 0)
            .with_columns(serie=c("codisi").str.slice(2, 9), mes=c("data").dt.strftime("%Y-%m")))


def _units(cot: pl.DataFrame) -> dict:
    """{emissor: {mês: volume}} das units (ISIN de certificado de depósito de ações, CDA) com negócio."""
    u = (cot.filter(c("codisi").str.slice(6, 3) == "CDA", c("totneg") > 0)
         .group_by(emissor=c("codisi").str.slice(2, 4), mes=c("data").dt.strftime("%Y-%m")).agg(volume=c("voltot").sum()))
    out = {}
    for emissor, mes, volume in u.iter_rows():
        out.setdefault(emissor, {})[mes] = volume
    return out


SALTO_DO_EX = 0.2  # o EX (ex-direitos) só conta como evento com salto de preço maior que isso contra o pregão anterior do papel


def marcador_de_evento(especi) -> str | None:
    """O marcador de evento que muda a base por ação na especificação do pregão: EG (ex-grupamento), EB (ex-bonificação ou desdobramento) ou
    EC (ex-cisão), sozinho ou composto (EDB, EBG), ou EX (ex-direitos). ED, EJ, ES e ER (dividendo, juros, subscrição, rendimento) não
    mudam. O EX quase nunca muda a base (na conferência N3, 5 de 86 eram desdobramento), e quem chama só o conta com salto de preço."""
    for t in str(especi or "").split()[1:]:
        if t == "EX":
            return "EX"
        if len(t) > 1 and t[0] == "E" and set(t[1:]) & set("GBC") and set(t[1:]) <= set("DJSRGBC"):
            return t
    return None


def _eventos(cot: pl.DataFrame) -> dict | None:
    """{emissor: datas dos pregões de ação ou unit com marcador de evento}, ou None quando as cotações não trazem o ESPECI."""
    if ESPECI not in cot.columns:
        return None
    u = (cot.filter(c("codisi").str.slice(6, 3).is_in(["ACN", "CDA"]), c("totneg") > 0).sort("data")
         .with_columns(salto=(c("preult") / c("preult").shift(1).over("codneg") - 1).abs(),
                       marcador=c(ESPECI).map_elements(marcador_de_evento, return_dtype=pl.String))
         .filter(c("marcador").is_not_null() & ((c("marcador") != "EX") | (c("salto") > SALTO_DO_EX)))
         .select(emissor=c("codisi").str.slice(2, 4), data=c("data")).unique())
    out = {}
    for emissor, data in u.iter_rows():
        out.setdefault(emissor, []).append(data)
    return out


def tipo_da_classe(classe: str, serie: str) -> bool:
    """O tipo do ISIN da série (os dois últimos caracteres) é o da classe: OR para a ON, P* para as preferenciais. O rótulo da classe de
    preferencial nem sempre é o da B3 (Petrobras PNA contra PETR4, PR), então entre as preferenciais só a espécie é exigida."""
    return serie[-2:] == "OR" if classe == "ON" else serie[-2:-1] == "P"


def _mensal(tabela: pl.DataFrame) -> pl.DataFrame:
    return tabela.filter(c("finalidade") == "mensal")


def _negociadas(mensal: pl.DataFrame) -> pl.DataFrame:
    """Uma linha por companhia, mês e classe que a linha diz ter negociado no mês, com o preço em centavos."""
    return pl.concat([mensal.filter((c("q_" + k) > 0) & ~c("estimada_" + k).fill_null(False) & c("p_" + k).is_not_null())
                      .select("company_id", mes=c("ano_mes"), classe=pl.lit(k), centavos=(c("p_" + k) * 100).round(0).cast(pl.Int64))
                      for k in CLASSES if "estimada_" + k in mensal.columns and "p_" + k in mensal.columns])


def mapa_series(tabela: pl.DataFrame, cot: pl.DataFrame, regra: dict) -> pl.DataFrame:
    """A série (ou as séries, na troca de nome) da B3 de cada companhia-classe, casada pelo preço de fim de mês. Coluna aceita: a regra do
    casamento. As rejeitadas ficam na tabela, para a conferência."""
    s = _series(cot)
    fim = s.sort("data").group_by("serie", "mes").agg(centavos=(c("preult").last() * 100).round(0).cast(pl.Int64))
    neg = _negociadas(_mensal(tabela))
    mapa = (neg.join(fim, on=["mes", "centavos"], how="inner").group_by("company_id", "classe", "serie")
            .agg(meses_casados=pl.len(), de=c("mes").min(), ate=c("mes").max()))
    juntos = (mapa.select("company_id", "classe", "serie").join(neg.select("company_id", "classe", "mes"), on=["company_id", "classe"])
              .join(fim.select("serie", "mes"), on=["serie", "mes"], how="semi").group_by("company_id", "classe", "serie").agg(meses_juntos=pl.len()))
    # a série é da companhia em que mais meses casam: a aceita lá não vale para outra companhia com menos meses
    dona = mapa.group_by("serie").agg(meses_da_dona=c("meses_casados").max())
    return (mapa.join(juntos, on=["company_id", "classe", "serie"], how="left").join(dona, on="serie", how="left")
            .with_columns(da_companhia=c("meses_casados").max().over("company_id", "serie") == c("meses_da_dona")).drop("meses_da_dona")
            .with_columns(densidade=c("meses_casados") / c("meses_juntos"),
                          tipo_da_classe=pl.struct("classe", "serie").map_elements(lambda x: tipo_da_classe(x["classe"], x["serie"]), return_dtype=pl.Boolean))
            .with_columns(aceita=(c("meses_casados") >= int(regra["CASAMENTO_MESES_MIN"])) & (c("densidade") >= float(regra["CASAMENTO_DENSIDADE_MIN"]))
                          & c("tipo_da_classe") & c("da_companhia"))
            .sort("company_id", "classe", "de", "serie"))


def _mes(ano_mes: str, delta: int) -> str:
    n = int(ano_mes[:4]) * 12 + int(ano_mes[5:7]) - 1 + delta
    return f"{n // 12:04d}-{n % 12 + 1:02d}"


# como a regra mede a classe mais líquida da linha; o desempate é o volume inteiro da janela
MAIS_LIQUIDA = {"volume_sem_o_maior_pregao": lambda m: (m["volume_janela"] - m["maior_pregao_janela"], m["volume_janela"]),
                "dias_com_negocio": lambda m: (m["dias_janela"], m["volume_janela"])}


def classes_da_linha(r: dict) -> list:
    """As classes com quantidade da linha; a PN genérica fica fora quando há PNA, PNB..., que a detalham."""
    dividida = any((r.get("q_" + k) or 0) > 0 for k in PN_DIVIDIDA)
    return [k for k in CLASSES if (r.get("q_" + k) or 0) > 0 and not (k == "PN" and dividida)]


def medir(tabela: pl.DataFrame, cot: pl.DataFrame, regra: dict) -> tuple[pl.DataFrame, pl.DataFrame]:
    """(classes, mapa): uma linha por linha mensal com duas classes ou mais e por classe, com a liquidez medida, a origem do preço que a regra
    dá e o preço novo; e o mapa das séries."""
    mapa = mapa_series(tabela, cot, regra)
    aceitas = mapa.filter(c("aceita")).select("company_id", "classe", "serie")
    s = _series(cot)
    por_mes = (s.sort("data").group_by("serie", "mes").agg(dias=c("data").n_unique(), volume=c("voltot").sum(), ultimo_preco=c("preult").last(),
                                                           ultima_data=c("data").last()))
    serie_mes = {}
    for cid, classe, serie in aceitas.iter_rows():
        serie_mes.setdefault((cid, classe), []).append(serie)
    meses = {}
    for serie, mes, dias, volume, preco, data in por_mes.iter_rows():
        meses.setdefault(serie, {})[mes] = (dias, volume, preco, data)
    # o maior pregão e os dias com negócio de cada classe em cada mês: o pregão é a soma das séries da classe no dia, e o dia conta uma vez
    maior_pregao, dias_classe = {}, {}
    for cid, k, mes, v, n in (s.join(aceitas.unique(), on="serie").group_by("company_id", "classe", "mes", "data").agg(v=c("voltot").sum())
                              .group_by("company_id", "classe", "mes").agg(c("v").max(), n=pl.len()).iter_rows()):
        maior_pregao[cid, k, mes], dias_classe[cid, k, mes] = v, n
    chave = MAIS_LIQUIDA[regra["MAIS_LIQUIDA_POR"]]
    units = _units(cot)
    eventos = _eventos(cot)
    fim_do_mes = lambda am: date(int(am[:4]) + (am[5:7] == "12"), int(am[5:7]) % 12 + 1, 1)  # noqa: E731  (o primeiro dia do mês seguinte)
    mensal = _mensal(tabela)
    quantidade = {(r["company_id"], r["ano_mes"]): r for r in mensal.select("company_id", "ano_mes", *[f"q_{k}" for k in CLASSES if f"q_{k}" in mensal.columns])
                  .iter_rows(named=True)}
    anteriores, minimos = int(regra["MESES_ANTERIORES"]), int(regra["MESES_MINIMOS"])
    inicio = cot["data"].min().strftime("%Y-%m") if cot.height else "9999-12"
    linhas = []
    for r in mensal.iter_rows(named=True):
        classes = classes_da_linha(r)
        if len(classes) < 2:
            continue
        am = r["ano_mes"]
        janela = [_mes(am, -i) for i in range(anteriores, -1, -1)]  # os meses anteriores e o da linha
        medidas = []
        for k in classes:
            series = serie_mes.get((r["company_id"], k), [])
            por = {}
            for serie in series:
                for mes in janela:
                    if mes in meses.get(serie, {}):
                        dias, volume, preco, data = meses[serie][mes]
                        antes = por.get(mes)
                        por[mes] = (dias + (antes[0] if antes else 0), volume + (antes[1] if antes else 0),
                                    *((preco, data) if antes is None or data > antes[3] else antes[2:]))
            ultimo = max(por.items(), key=lambda kv: kv[1][3]) if por else None
            q = r["q_" + k]
            q_ultimo = (quantidade.get((r["company_id"], ultimo[0])) or {}).get("q_" + k) if ultimo else None
            # pregão do emissor com marcador de evento depois do último negócio da classe e até o fim do mês: o preço é de antes do evento
            evento = bool(ultimo) and eventos is not None and any(ultimo[1][3] < d < fim_do_mes(am) for e in {x[:4] for x in series} for d in eventos.get(e, ()))
            p_atual = r.get("p_" + k)
            estimada = bool(r.get("estimada_" + k))
            # negócio no mês é o da B3: a linha que traz preço próprio sem negócio no mês (carregado, sem a marca) é lida como sem negócio
            carregado = bool(series) and am not in por and not estimada and p_atual is not None
            medidas.append({**{x: r[x] for x in KEY}, "classe": k, "q": q, "p_atual": p_atual, "sem_negocio_no_mes": estimada or carregado,
                            "estimada_na_linha": estimada, "preco_carregado_sem_marca": carregado,
                            "p_hoje": p_atual if p_atual is not None else (r["me_" + k] / q if r.get("me_" + k) is not None else None),
                            "medida": bool(series), "series": ",".join(sorted(series)),
                            "meses_anteriores_com_negocio": sum(1 for mes in por if mes < am), "volume_janela": sum(v[1] for v in por.values()),
                            "dias_janela": sum(dias_classe.get((r["company_id"], k, mes), 0) for mes in janela),
                            "maior_pregao_janela": max((maior_pregao.get((r["company_id"], k, mes), 0.0) for mes in janela), default=0.0),
                            "dias_no_mes": por[am][0] if am in por else 0,
                            "ultimo_preco": ultimo[1][2] if ultimo else None, "ultima_data": ultimo[1][3] if ultimo else None,
                            "q_mudou_desde_ultimo": (q_ultimo is not None and abs(q_ultimo / q - 1) > float(regra["TOLERANCIA_QUANTIDADE"])) or evento,
                            "marcador_de_evento_depois_do_ultimo": evento,
                            "preco_mais_liquida": r.get("preco_mais_liquida"), "me_documental": r.get("me_documental")})
        maior = max((m for m in medidas if m["volume_janela"] > 0), key=chave, default=None)
        # o preço de referência é o da classe que a regra mede como mais líquida: o do mês, ou, sem negócio no mês, o último da janela
        referencia = None
        if maior is not None and maior["ultimo_preco"] is not None:
            if maior["dias_no_mes"]:  # negociou no mês: o preço da linha tem de ser o da B3, ao centavo; se não for, a série não prova o preço
                if maior["p_atual"] is not None and round(maior["p_atual"] * 100) == round(maior["ultimo_preco"] * 100):
                    referencia = maior["p_atual"]
            elif not maior["q_mudou_desde_ultimo"] and maior["p_hoje"] is not None and round(maior["p_hoje"] * 100) == round(maior["ultimo_preco"] * 100):
                # sem negócio no mês: o preço que a linha dá à mais líquida tem de ser o último dela na B3; se a linha a estima por outro
                # preço, as outras classes iriam a um preço que a própria mais líquida não tem na linha (009415 em 2022-04, conferência N3)
                referencia = maior["ultimo_preco"]
        emissores = {serie[:4] for k in classes for serie in serie_mes.get((r["company_id"], k), [])}
        volume_unit = sum(units.get(e, {}).get(mes, 0.0) for e in emissores for mes in janela)
        unit_liquida = maior is not None and volume_unit > maior["volume_janela"]
        for m in medidas:
            atinge = m["meses_anteriores_com_negocio"] >= minimos
            proprio = m["sem_negocio_no_mes"] and m["ultimo_preco"] is not None
            if janela[0] < inicio:
                origem = "janela_sem_cotacao"  # as cotações não cobrem os meses anteriores: a liquidez não foi medida e a linha fica como está
            elif m is maior:
                origem = "mais_liquida"
            elif not m["medida"]:
                origem = "nao_medida"
            elif proprio and atinge:
                origem = "preco_proprio_antes_de_evento_de_quantidade" if m["q_mudou_desde_ultimo"] else "passa_a_preco_proprio"
            elif not atinge and not m["estimada_na_linha"]:
                origem = ("sem_preco_na_linha_e_sem_marca_de_estimada" if m["p_atual"] is None else
                          "abaixo_do_limite_com_unit_mais_liquida" if unit_liquida else
                          "passa_a_preco_da_mais_liquida" if referencia is not None else "abaixo_do_limite_sem_preco_de_referencia")
            else:
                origem = "igual"
            novo = m["ultimo_preco"] if origem == "passa_a_preco_proprio" else referencia if origem == "passa_a_preco_da_mais_liquida" else m["p_hoje"]
            linhas.append({**m, "mais_liquida": m is maior, "atinge_limite": atinge, "origem": origem, "preco_novo": novo,
                           "preco_de_referencia": referencia, "volume_unit_janela": volume_unit})
    esquema = {"company_id": pl.String, "ano_mes": pl.String, "finalidade": pl.String, "classe": pl.String, "q": pl.Float64, "p_atual": pl.Float64,
               "sem_negocio_no_mes": pl.Boolean, "estimada_na_linha": pl.Boolean, "preco_carregado_sem_marca": pl.Boolean, "p_hoje": pl.Float64, "medida": pl.Boolean, "series": pl.String,
               "meses_anteriores_com_negocio": pl.Int64, "volume_janela": pl.Float64, "dias_janela": pl.Int64, "maior_pregao_janela": pl.Float64, "dias_no_mes": pl.Int64, "ultimo_preco": pl.Float64,
               "ultima_data": pl.Date, "q_mudou_desde_ultimo": pl.Boolean, "marcador_de_evento_depois_do_ultimo": pl.Boolean, "preco_mais_liquida": pl.Float64, "me_documental": pl.Float64,
               "mais_liquida": pl.Boolean, "atinge_limite": pl.Boolean, "origem": pl.String, "preco_novo": pl.Float64,
               "preco_de_referencia": pl.Float64, "volume_unit_janela": pl.Float64}
    return pl.DataFrame(linhas, schema=esquema), mapa


MUDA = ("passa_a_preco_proprio", "passa_a_preco_da_mais_liquida")
UNIT = "abaixo_do_limite_com_unit_mais_liquida"


def decisoes(classes: pl.DataFrame, regra: dict, decididas: set = frozenset(), conferidas: dict | None = None) -> tuple[pl.DataFrame, pl.DataFrame]:
    """(fix, casos): as linhas cujo me_documental a regra muda (@antes, @depois, @correcao, @documento) e as que ela mudaria mas não toca: a
    linha já decidida pelo erro provado ou pela estrutura, a sem valor, e aquela em que ações vezes preço de hoje não fecha com me_documental."""
    fix, casos = [], []
    tolerancia = float(regra["TOLERANCIA_SOMA"])
    for (cid, am, fin), g in classes.group_by(KEY, maintain_order=True):
        mudam = g.filter(c("origem").is_in(MUDA) & (c("preco_novo") != c("p_hoje")))
        me = g["me_documental"][0]
        chave = {"company_id": cid, "ano_mes": am, "finalidade": fin, "me_documental": me}
        if g.filter(c("origem") == UNIT).height:
            # a unit é o papel líquido: a classe abaixo do limite fica como está até haver o documento da composição da unit; as outras seguem
            casos.append(chave | {"caso": "liquidez_classe_unit_e_o_papel_liquido"})
        if not mudam.height:
            continue
        if (cid, am) in decididas:
            casos.append(chave | {"caso": "liquidez_classe_linha_ja_decidida"})
            continue
        if me is None:
            casos.append(chave | {"caso": "liquidez_classe_linha_sem_valor"})
            continue
        if g["p_hoje"].null_count():
            casos.append(chave | {"caso": "liquidez_classe_classe_sem_preco"})
            continue
        soma = float((g["q"] * g["p_hoje"]).sum())
        if me <= 0 or abs(soma / me - 1) > tolerancia:
            casos.append(chave | {"caso": "liquidez_classe_soma_nao_fecha"})
            continue
        depois = me + float((mudam["q"] * (mudam["preco_novo"] - mudam["p_hoje"])).sum())
        # a trava (decisão de 09/12/2026): o preço da mais líquida pode estar em outra base por ação (grupamento, desdobramento ou conversão de
        # uma classe com a quantidade da outra ainda antiga); a linha fica como está até uma pessoa conferir e liberar, com documento
        liberada = (conferidas or {}).get((cid, am))
        variacao = depois / me - 1
        if liberada is None and (variacao > float(regra["ALTA_MAXIMA"]) or variacao < -float(regra["QUEDA_MAXIMA"])):
            casos.append(chave | {"caso": "liquidez_classe_alta_acima_do_limite" if variacao > 0 else "liquidez_classe_queda_acima_do_limite"})
            continue
        detalhe = "; ".join(f"{k} {o} ({n} de {regra['MESES_ANTERIORES']} meses, {a:.2f} -> {p:.2f}, série {s or '-'})" for k, o, n, a, p, s in
                            mudam.select("classe", "origem", "meses_anteriores_com_negocio", "p_hoje", "preco_novo", "series").iter_rows())
        fix.append({"company_id": cid, "ano_mes": am, "finalidade": fin, "@antes": me, "@depois": depois, "@correcao": CORRECAO,
                    "@documento": f"COTAHIST B3 | regra {regra['version']} | {detalhe}"
                                  + (f" | trava liberada: {liberada['documento']} sha256 {liberada['sha256']}" if liberada else "")})
    esquema_fix = {"company_id": pl.String, "ano_mes": pl.String, "finalidade": pl.String, "@antes": pl.Float64, "@depois": pl.Float64,
                   "@correcao": pl.String, "@documento": pl.String}
    esquema_casos = {"company_id": pl.String, "ano_mes": pl.String, "finalidade": pl.String, "me_documental": pl.Float64, "caso": pl.String}
    return pl.DataFrame(fix, schema=esquema_fix), pl.DataFrame(casos, schema=esquema_casos)


def conferir_cobertura(tabela: pl.DataFrame, cot: pl.DataFrame, regra: dict) -> dict:
    """As cotações têm de ir até o mês da última linha mensal (para, se não forem). Os meses do começo da tabela cuja janela as cotações não cobrem
    ficam como estão (origem janela_sem_cotacao) e são listados aqui."""
    meses = _mensal(tabela)["ano_mes"]
    if not meses.len() or not cot.height:
        raise SystemExit("liquidez da classe: tabela sem linha mensal ou cotações vazias")
    primeiro, ultimo = _mes(meses.min(), -int(regra["MESES_ANTERIORES"])), meses.max()
    de, ate = cot["data"].min().strftime("%Y-%m"), cot["data"].max().strftime("%Y-%m")
    if ate < ultimo:
        raise SystemExit(f"liquidez da classe: as cotações vão até {ate} e a tabela até {ultimo}")
    return {"cotacoes_de": de, "cotacoes_ate": ate, "janela_de": primeiro, "janela_ate": ultimo,
            "meses_da_tabela_com_janela_incompleta": sorted(m for m in set(meses) if _mes(m, -int(regra["MESES_ANTERIORES"])) < de)}


def contagens(classes: pl.DataFrame, fix: pl.DataFrame, casos: pl.DataFrame, mapa: pl.DataFrame) -> dict:
    return {"linhas_com_duas_classes_ou_mais": classes.select(KEY).unique().height, "classes": classes.height,
            "classes_por_origem": {k: n for k, n in classes.group_by("origem").len().sort("origem").iter_rows()},
            "classes_nao_medidas": classes.filter(~c("medida")).height,
            "classes_com_preco_carregado_sem_marca": classes.filter(c("preco_carregado_sem_marca")).height,
            "linhas_mudadas": fix.height, "companhias_mudadas": fix["company_id"].n_unique(),
            "linhas_mudam_mais_de_20_por_cento": fix.filter(((c("@depois") / c("@antes")) - 1).abs() > 0.20).height,
            "casos": {k: n for k, n in casos.group_by("caso").len().sort("caso").iter_rows()},
            "series_aceitas": mapa.filter(c("aceita")).height, "series_rejeitadas": mapa.filter(~c("aceita")).height}
