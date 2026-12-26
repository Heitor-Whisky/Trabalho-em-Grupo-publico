"""Mundo de ensaio da coleta de mercado de 05/01/2027: os dados reais até 25/11/2026 e pregões SIMULADOS de 26/11/2026 a 04/01/2027.

Nenhum valor simulado pode entrar numa rodada. A raiz é uma pasta própria, fora do repositório (MARKETDATA_ROOT). As respostas dos sites são imitadas
em memória, no formato em que a coleta de 26/11/2026 as recebeu: nada aqui acessa a rede.
"""
import io
import json
import shutil
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import numpy as np
import polars as pl

HOJE = date(2027, 1, 5)
CORTE, FIM = date(2026, 11, 25), date(2027, 1, 4)
SEM_PREGAO = {date(2026, 12, 24), date(2026, 12, 25), date(2026, 12, 31), date(2027, 1, 1)}
PROVENTO = {"ticker": "PETR4", "com": date(2026, 12, 10), "valor": 1.0}  # um dividendo simulado, para ver se ele atravessa a coleta inteira


def pregoes() -> list:
    dias = (CORTE + timedelta(days=n) for n in range(1, (FIM - CORTE).days + 1))
    return [d for d in dias if d.weekday() < 5 and d not in SEM_PREGAO]


def ligar(origem: Path, destino: Path) -> None:
    """Cópia da árvore: o ensaio nunca escreve num insumo."""
    shutil.copytree(origem, destino, dirs_exist_ok=True)


def linhas(quadro: pl.DataFrame) -> list:
    """As linhas de 245 caracteres da COTAHIST, pela ordem do layout da B3."""
    c = lambda v: int(round((v or 0) * 100))
    out = []
    for r in quadro.iter_rows(named=True):
        d = r["date"].replace("-", "")
        texto = (f"01{d}{r['bdi_code']:<2}{r['ticker']:<12}{r['market_type_code']}{r['short_name'][:12]:<12}{r['share_spec'][:10]:<10}{'':3}{r['currency'][:4]:<4}"
                 + "".join(f"{c(r[k]):013d}" for k in ("open", "high", "low", "average", "close_raw", "best_bid", "best_ask"))
                 + f"{min(r['trades_count'], 99999):05d}{r['quantity']:018d}{c(r['volume']):018d}{0:013d}099991231{r['quote_factor']:07d}{0:013d}{r['isin']:<12}{r['dist_number']:03d}")
        assert len(texto) == 245, (len(texto), r)
        out.append(texto)
    return out


def zip_cotahist(quadro: pl.DataFrame, ano: int) -> bytes:
    corpo = [f"00COTAHIST.{ano}BOVESPA ".ljust(245), *linhas(quadro)]
    corpo.append(f"99COTAHIST.{ano}BOVESPA {FIM:%Y%m%d}{len(corpo) + 1:011d}".ljust(245))
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"COTAHIST_A{ano}.TXT", "\r\n".join(corpo).encode("latin1"))
    return memoria.getvalue()


def estender_vista(real: pl.DataFrame) -> pl.DataFrame:
    """O à vista de 2026 e os pregões simulados: cada papel negociado nos dez últimos pregões reais anda ao acaso (1% ao dia) a partir do último fechamento."""
    rng, dias = np.random.default_rng(20270105), pregoes()
    recentes = sorted(real["date"].unique())[-10:]
    base = real.filter(pl.col("date").is_in(recentes)).sort("ticker", "date", "source_line").group_by("ticker", maintain_order=True).last()
    partes, linha = [real], int(real["source_line"].max())
    fator = np.ones(base.height)
    eh = (base["ticker"] == PROVENTO["ticker"]).to_numpy()
    for d in dias:
        fator = fator * np.exp(rng.normal(0, .01, base.height))
        ex = d > PROVENTO["com"]
        preco = np.maximum(np.round(base["close_raw"].to_numpy() * fator - np.where(eh & ex, PROVENTO["valor"], 0), 2), .01)
        dia = base.with_columns(pl.lit(d.isoformat()).alias("date"), *[pl.Series(k, preco) for k in ("open", "high", "low", "average", "close_raw", "best_bid", "best_ask")],
                                (pl.int_range(pl.len()) + linha + 1).alias("source_line"))
        if ex:
            primeiro = d == min(x for x in dias if x > PROVENTO["com"])
            dia = dia.with_columns(pl.when(pl.col("ticker") == PROVENTO["ticker"]).then(pl.col("dist_number") + 1).otherwise("dist_number").alias("dist_number"),
                                   pl.when((pl.col("ticker") == PROVENTO["ticker"]) & primeiro).then(pl.lit("PN  ED  N2")).otherwise("share_spec").alias("share_spec"))
        linha += dia.height
        partes.append(dia.select(real.columns))
    return pl.concat(partes)


class Baixador:
    """No lugar do BaseDownloader: entrega os ZIPs montados; ``faltam`` responde 404 como a B3."""

    def __init__(self, zips: dict, faltam=()):
        self.zips, self.faltam = zips, set(faltam)

    def download_file(self, url, destination, **kwargs):
        ano = int(url.rsplit("_A", 1)[1][:4])
        if ano in self.faltam or ano not in self.zips:
            return SimpleNamespace(success=False, error_message="Resource not found")
        Path(destination).write_bytes(self.zips[ano])
        return SimpleNamespace(success=True, error_message=None)


def b3(eventos: Path, falha_no_codigo: str = None, dezembro: bool = True):
    """As consultas da B3 respondidas com a coleta guardada e, com ``dezembro``, o provento simulado."""
    import base64

    emissores = {r["code"]: r for r in pl.read_parquet(eventos / "emissores.parquet").iter_rows(named=True)}
    dinheiro = pl.read_parquet(eventos / "eventos_dinheiro.parquet")
    acoes = pl.read_parquet(eventos / "eventos_acoes.parquet").partition_by("code", as_dict=True)
    por_nome = {}
    for r in dinheiro.iter_rows(named=True):
        por_nome.setdefault((r["code"], r["trading_name"]), []).append({k: v for k, v in r.items() if k not in ("code", "trading_name")})
    nomes = {}
    for (codigo, nome), registros in por_nome.items():
        nomes.setdefault(nome, registros)
    com = PROVENTO["com"].strftime("%d/%m/%Y")
    modelo = next(r for r in nomes[emissores["PETR"]["query_name"]] if r["typeStock"] == "PN")
    if dezembro:
        nomes[emissores["PETR"]["query_name"]].append(modelo | {"valueCash": "1,00000000000", "corporateAction": "DIVIDENDO", "lastDatePriorEx": com, "dateApproval": com,
                                                                "dateClosingPricePriorExDate": "", "closingPricePriorExDate": "", "quotedPerShares": "1", "ratio": "1"})

    def responder(pedido: httpx.Request) -> httpx.Response:
        metodo, carga = pedido.url.path.rsplit("/", 2)[-2:]
        carga = json.loads(base64.b64decode(carga))
        if metodo == "GetListedSupplementCompany":
            codigo = carga["issuingCompany"]
            if codigo == falha_no_codigo:
                return httpx.Response(503)
            e = emissores.get(codigo)
            if e is None or e["registered_name"] is None:
                return httpx.Response(200, content=b"")
            tabela = acoes.get((codigo,))
            return httpx.Response(200, json=[{"tradingName": e["registered_name"], "codeCVM": e["code_cvm"],
                                              "stockDividends": tabela.drop("code").to_dicts() if tabela is not None else []}])
        registros = nomes.get(carga["tradingName"], [])
        n = carga["pageSize"]
        i = (carga["pageNumber"] - 1) * n
        return httpx.Response(200, json={"page": {"totalPages": -(-len(registros) // n)}, "results": registros[i:i + n]})
    return httpx.MockTransport(responder)


def bcb(cdi: pl.DataFrame, ate: date, falha_no_ano: int = None):
    """A série 12 guardada e, depois dela, a última taxa repetida nos pregões até ``ate``; intervalo sem dado responde 404, como a API."""
    valores = dict(cdi.select("date", cdi.columns[1]).iter_rows())
    ultima = valores[max(valores)]
    valores |= {d: ultima for d in pregoes() if d not in valores and d <= ate}

    def responder(pedido):
        lido = lambda k: datetime.strptime(pedido.url.params[k], "%d/%m/%Y").date()
        de, a = lido("dataInicial"), lido("dataFinal")
        if de.year == falha_no_ano:
            return httpx.Response(503)
        linhas_ = [{"data": f"{d:%d/%m/%Y}", "valor": repr(v)} for d, v in sorted(valores.items()) if de <= d <= a]
        return httpx.Response(200, json=linhas_) if linhas_ else httpx.Response(404, json={"error": "Value(s) not found"})
    return httpx.MockTransport(responder)


def graficos(precos: pl.DataFrame, vista: pl.DataFrame) -> dict:
    """{símbolo: resposta do gráfico do Yahoo}: o histórico guardado e os pregões simulados, com o mesmo fechamento da COTAHIST simulada."""
    fechamentos = {}
    for t, d, c in vista.filter((pl.col("date") > CORTE.isoformat()) & (pl.col("market_type_code") == "010")).select("ticker", "date", pl.col("close_raw") / pl.col("quote_factor")).iter_rows():
        fechamentos.setdefault(t, {})[date.fromisoformat(d)] = c
    out = {}
    for (simbolo,), g in precos.sort("provider_symbol", "date").partition_by("provider_symbol", as_dict=True).items():
        ultimo = g.row(-1, named=True)
        dias, fecha, ajuste = g["date"].to_list(), g["close"].to_list(), g["adjusted_close"].to_list()
        volume = g["volume"].to_list()
        if ultimo["date"] == CORTE:
            novos = fechamentos.get(simbolo.removesuffix(".SA")) or ({d: ultimo["close"] for d in pregoes()} if simbolo.startswith("^") else {})
            for d, c in novos.items():
                ex = simbolo == PROVENTO["ticker"] + ".SA" and d > PROVENTO["com"]
                dias.append(d), fecha.append(c), ajuste.append(c + PROVENTO["valor"] if ex else c), volume.append(1000)
        carimbo = lambda d: int(datetime(d.year, d.month, d.day, 13, tzinfo=timezone.utc).timestamp())
        out[simbolo] = {"meta": {"exchangeTimezoneName": ultimo["timezone"] or "America/Sao_Paulo", "symbol": simbolo, "currency": ultimo["currency"]},
                        "timestamp": [carimbo(d) for d in dias],
                        "indicators": {"quote": [{k: fecha for k in ("open", "high", "low", "close")} | {"volume": volume}], "adjclose": [{"adjclose": ajuste}]}}
    return out


def yahoo_falso(respostas: dict, recusar=(), sem_ultimo=()):
    """Um yfinance de mentira para o adaptador do projeto: ``recusar`` responde 429; ``sem_ultimo`` devolve o gráfico sem a barra do último pregão."""
    import pandas as pd

    class Dados:
        def get(self, url, params=None, **k):
            s = url.rsplit("/", 1)[1]
            if s in recusar:
                corpo, estado = b"Too Many Requests", 429
            elif s not in respostas:
                corpo, estado = json.dumps({"chart": {"result": None, "error": {"code": "Not Found", "description": "x"}}}).encode(), 404
            else:
                r = respostas[s]
                if s in sem_ultimo:
                    r = json.loads(json.dumps(r))
                    r["indicators"]["quote"][0]["close"][-1] = r["indicators"]["adjclose"][0]["adjclose"][-1] = None
                corpo, estado = json.dumps({"chart": {"result": [r], "error": None}}).encode(), 200
            return SimpleNamespace(content=corpo, status_code=estado, json=lambda: json.loads(corpo))

    class Ticker:
        def __init__(self, simbolo):
            self.simbolo, self._data = simbolo, Dados()

        def history(self, **k):
            r = self._data.get(url=f"https://x/v8/finance/chart/{self.simbolo}", params={"period1": 1})
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            return pd.DataFrame({"a": [1]})
    return Ticker
