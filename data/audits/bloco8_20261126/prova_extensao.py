"""Bloco 8, etapa 8.1: prova da extensão por emenda (marketdata/live/market.py) e do gerador de configurações.

Executar da raiz: python data/audits/bloco8_20261126/prova_extensao.py
Cada insumo de mercado da formação v17 é cortado em 30/06/2026 (a parte congelada) e estendido até 01/10/2026 com as fontes brutas
que o geraram, pelas funções de market.py. O trecho de 01/07 a 01/10 tem de sair igual ao da v17:
- preços do Yahoo: as próprias capturas (chart.json) do fontes.csv; igual, sem tolerância;
- volumes de liquidez: COTAHIST à vista da v11, BDI v2; igual;
- séries de retorno total da B3, origem por origem, cada uma com a política de BDI e os eventos da receita (os documentados da v15 nas
  três origens refeitas); colunas de número real até 1e-9 (a soma dos proventos muda nos últimos bits com a ordem, LEIA_ME da v15), as
  demais iguais. As origens sem papel vivo em 30/06 não têm trecho;
- preços suplementares: projeção das séries de referência estendidas;
- candidatos: os da v16 = os da v14 + RUMO3 (preparar_insumos_formacao_v16.py), byte a byte;
- configurações: as duas da v17 refeitas byte a byte, e uma derivada noutra pasta cujos insumos apontam para os mesmos arquivos.
Os eventos das recuperadas e da Azul (eventos_b3_recuperadas_20261003) saíram da árvore na limpeza 25ca24c4 e são lidos do git, do commit
anterior. Saída: prova_extensao.json. Falha se alguma prova não passar.
"""
import io
import json
import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from marketdata.live import market  # noqa: E402

O = Path(__file__).resolve().parent
FORMATION = ROOT / "data/audits/formacao_v17_20261030/formacao_v17.json"
BASE = ROOT / "examples/prepare_didactic_panel_v17.json"
CUT, END = date(2026, 6, 30), date(2026, 10, 1)
VISTA = sorted((ROOT / "data/research/cotahist_vista_v11_20261004/anos").glob("*.parquet"))
DOCUMENTED = ROOT / "data/research/eventos_documentados_v15_20261024/eventos_documentados.csv"
R = ROOT / "data/research"
# Origem da série de referência: (BDI, BDI com alerta, pasta dos eventos ou commit:pasta, eventos documentados da v15)
ORIGINS = {
    "serie_b3_v15_20261024/serie_b3_20261002": (market.BDI_V1, (), R / "eventos_b3_20261002", True),
    "serie_b3_recuperadas_20261003": (market.BDI_V1, ("58",), "25ca24c4^:data/research/eventos_b3_recuperadas_20261003", False),
    "serie_b3_v15_20261024/serie_b3_v11_20261004": (market.BDI_V1, (), R / "eventos_b3_v11_20261004", True),
    "serie_b3_sucessoes_v11_20261004": (market.BDI_V1, ("58",), "25ca24c4^:data/research/eventos_b3_recuperadas_20261003", False),
    "serie_b3_fictor_v11_20261004": None,
    "serie_b3_smiles_v11_2_20261005": None,
    "serie_b3_v15_20261024/serie_b3_v12_20261017": (market.BDI_V1, (), R / "eventos_b3_v12_20261017", True),
    "serie_b3_v12_1_20261017": None,
}
FLOAT_TOLERANCE = 1e-9


def config():
    return json.loads(FORMATION.read_text(encoding="utf8"))


def path_of(value):
    return Path(os.path.normpath(os.path.join(str(FORMATION.parent), value)))


def events(source):
    if isinstance(source, Path):
        return pl.read_parquet(source / "eventos_dinheiro.parquet"), pl.read_parquet(source / "eventos_acoes.parquet")
    commit, folder = source.split(":")
    read = lambda name: pl.read_parquet(io.BytesIO(subprocess.run(["git", "show", f"{commit}:{folder}/{name}"], cwd=ROOT, capture_output=True, check=True).stdout))
    return read("eventos_dinheiro.parquet"), read("eventos_acoes.parquet")


def compare(got, expected, keys=("provider_symbol", "date")):
    """Same rows (by key), same columns and types; floats within FLOAT_TOLERANCE with nulls in the same places, the rest equal."""
    keys = list(keys)
    out = {"linhas": [got.height, expected.height], "esquema_igual": got.schema == expected.schema}
    if not out["esquema_igual"] or got.height != expected.height:
        only_got = got.join(expected, on=keys, how="anti").height if got.height else 0
        only_exp = expected.join(got, on=keys, how="anti").height
        return out | {"igual": False, "so_extensao": only_got, "so_v17": only_exp,
                      "simbolos_so_v17": sorted(set(expected["provider_symbol"]) - set(got["provider_symbol"]))[:20],
                      "simbolos_so_extensao": sorted(set(got["provider_symbol"]) - set(expected["provider_symbol"]))[:20]}
    a, b = got.sort(keys), expected.sort(keys)
    diffs, max_float = {}, 0.0
    for c in a.columns:
        if a[c].dtype == pl.Float64:
            nulls = (a[c].is_null() != b[c].is_null()) | (a[c].is_nan() != b[c].is_nan())
            delta = (a[c] - b[c]).abs().fill_nan(0.0)
            m = delta.max()
            max_float = max(max_float, m or 0.0)
            bad = int((nulls | (delta > FLOAT_TOLERANCE)).sum())
        else:
            bad = int((a[c] != b[c]).fill_null(a[c].is_null() != b[c].is_null()).sum())
        if bad:
            diffs[c] = bad
    return out | {"igual": not diffs, "colunas_diferentes": diffs, "maior_diferenca_real": max_float}


def prove_yahoo(cfg):
    prices = pl.read_parquet(path_of(cfg["inputs"]["prices"]))
    sources = pl.read_csv(path_of(cfg["inputs"]["sources"]), infer_schema_length=0).filter(pl.col("status") == "observed")
    captures = {s: ROOT / Path(p.replace("\\", "/")) / "chart.json" for s, p in sources.select("provider_symbol", "snapshot").iter_rows()}
    captures = {s: p for s, p in captures.items() if s in set(prices["provider_symbol"])}
    tail, report = market.extend_yahoo(prices.filter(pl.col("date") <= CUT), captures, CUT, END)
    result = compare(tail, prices.filter(pl.col("date") > CUT))
    spliced = market.splice(prices.filter(pl.col("date") <= CUT), tail)
    result["emenda_igual_a_v17"] = spliced.sort("provider_symbol", "date").equals(prices.sort("provider_symbol", "date"))
    return result | {"relatorio": report}


def prove_volumes(cfg):
    volumes = pl.read_parquet(path_of(cfg["inputs"]["liquidity_volumes"]))
    frozen = volumes.filter(pl.col("date") <= CUT)
    tickers = market.lineage_tickers(market.live_symbols(frozen, CUT))
    quotes = market.vista_quotes(VISTA, tickers, market.BDI_V2, start=CUT - timedelta(days=market.STALE_DAYS + 31), end=END)
    tail, report = market.extend_volumes(frozen, quotes, CUT, END)
    return compare(tail, volumes.filter(pl.col("date") > CUT)) | {"relatorio": report}


def prove_series(cfg):
    out, tails = {}, []
    for path in cfg["inputs"]["signal_reference_series"]:
        origin = path.split("/research/")[1].rsplit("/", 1)[0]
        series = pl.read_parquet(path_of(path))
        frozen = series.filter(pl.col("date") <= CUT)
        live = market.live_symbols(frozen, CUT)
        spec = ORIGINS[origin]
        if spec is None:
            out[origin] = {"vivos": live.height, "linhas_v17_depois_do_corte": series.filter(pl.col("date") > CUT).height}
            if live.height or out[origin]["linhas_v17_depois_do_corte"]:
                raise SystemExit(f"{origin}: origem sem receita de extensão tem papel vivo")
            continue
        bdi, alert, source, documented = spec
        quotes = market.vista_quotes(VISTA, market.lineage_tickers(live), bdi, alert, start=CUT - timedelta(days=market.STALE_DAYS + 31), end=END)
        cash_raw, stock_raw = events(source)
        extra = market.documented_records(DOCUMENTED, series) if documented else ((), ())
        cash, stock = market.b3_events(cash_raw, stock_raw, market.company_codes(series), *extra)
        tail, report = market.extend_b3_series(frozen, quotes, cash, stock, CUT, END)
        out[origin] = compare(tail, series.filter(pl.col("date") > CUT)) | {"relatorio": report}
        tails.append(tail)
        print(origin, out[origin]["igual"], out[origin]["linhas"], flush=True)
    return out, tails


def prove_supplementary(cfg, tails):
    supp = pl.read_parquet(path_of(cfg["inputs"]["supplementary_prices"]))
    expected = supp.filter(pl.col("date") > CUT)
    got = pl.concat([market.project_series(t, supp.filter(pl.col("date") <= CUT)) for t in tails])
    return compare(got, expected)


def prove_candidates():
    v14 = pl.read_csv(ROOT / "data/audits/formacao_v14_20261019/candidatos_v14.csv", infer_schema_length=0)
    rumo = dict(company_id="BR_CVM_023450", ticker="RUMO3", isin="BRRUMOACNOR3", share_class="ON", valid_from="2015-04-01", valid_to="2017-03-10",
                left_censored="false", provider_symbol="RUMO3.B3", predecessor_ticker=None, issuer_name="RUMO LOG",
                price_source="b3_cotahist_total_return")
    buffer = io.BytesIO()
    market.add_candidates(v14, [rumo]).write_csv(buffer)
    return {"igual_byte_a_byte": buffer.getvalue() == (ROOT / "data/audits/formacao_v16_20261028/candidatos_v16.csv").read_bytes()}


def prove_configurations():
    out = {p.name: market.derive_configuration(p, p) == p.read_bytes() for p in (FORMATION, BASE)}
    elsewhere = Path("C:/motor_execucoes/bloco8_prova/formacao.json")
    derived = json.loads(market.derive_configuration(FORMATION, elsewhere, values={"formation_end": "2026-09-30"}))
    original = config()
    same = []
    for k, v in original["inputs"].items():
        for a, b in zip(v if isinstance(v, list) else [v], derived["inputs"][k] if isinstance(v, list) else [derived["inputs"][k]]):
            same.append(os.path.normpath(os.path.join(str(FORMATION.parent), a)) == os.path.normpath(os.path.join(str(elsewhere.parent), b)))
    out["derivada_noutra_pasta"] = {"insumos_no_mesmo_arquivo": all(same), "insumos": len(same), "formation_end": derived["formation_end"],
                                    "exemplo_panel": derived["inputs"]["panel"]}
    return out


def main():
    cfg = config()
    result = {"corte": CUT.isoformat(), "fim": END.isoformat(), "tolerancia_real": FLOAT_TOLERANCE}
    result["yahoo"] = prove_yahoo(cfg)
    print("yahoo", result["yahoo"]["igual"], result["yahoo"]["linhas"], flush=True)
    result["volumes"] = prove_volumes(cfg)
    print("volumes", result["volumes"]["igual"], result["volumes"]["linhas"], flush=True)
    result["series_b3"], tails = prove_series(cfg)
    result["precos_suplementares"] = prove_supplementary(cfg, tails)
    result["candidatos"] = prove_candidates()
    result["configuracoes"] = prove_configurations()
    checks = {"yahoo": result["yahoo"]["igual"] and result["yahoo"]["emenda_igual_a_v17"], "volumes": result["volumes"]["igual"],
              **{f"serie {k}": v["igual"] for k, v in result["series_b3"].items() if "igual" in v},
              "precos_suplementares": result["precos_suplementares"]["igual"], "candidatos": result["candidatos"]["igual_byte_a_byte"],
              **{f"configuracao {k}": v for k, v in result["configuracoes"].items() if isinstance(v, bool)},
              "configuracao derivada": result["configuracoes"]["derivada_noutra_pasta"]["insumos_no_mesmo_arquivo"]}
    result["aprovado"], result["provas"] = all(checks.values()), checks
    (O / "prova_extensao.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    print(json.dumps(checks, ensure_ascii=False, indent=1))
    if not result["aprovado"]:
        raise SystemExit("prova da extensão reprovada")


if __name__ == "__main__":
    main()
