"""E19 (revisão v11.1): fatos mecânicos das sete trocas de código e varredura dos candidatos da formação v11.

Executar da raiz do projeto (um processo; PYTHONUTF8=1):
  python data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos/analisar.py
Só lê:
  - candidatos da formação v11 (data/audits/formacao_v11_20261004/candidatos/candidatos_formacao_v11.csv);
  - calendário da formação v11 (resultado/calendario.parquet) e o painel da formação (resultado/painel_formacao.parquet);
  - COTAHIST à vista da v11 (data/research/cotahist_vista_v11_20261004/anos, mercado 010), com filtro por código;
  - arquivos brutos COTAHIST_A<ano>.ZIP listados no manifest da COTAHIST à vista (sha256 conferido), todos os mercados, só
    linhas dos radicais dos casos e numa janela de 40 pregões em torno de cada troca;
  - preços do Yahoo da v11 (precos_yahoo_v11_20261004/precos.parquet), só os símbolos novos.
Grava nesta pasta: juncoes.csv, pregoes_juncoes.csv, cotahist_bruto_juncoes.csv, liquidez_formacoes.csv, yahoo_pre_troca.csv,
varredura.csv e analise.json.

Convenções:
  - pregões = datas do calendário da formação v11; "pregões entre" = pregões estritamente entre o último negócio do código
    antigo e o primeiro do novo;
  - negócio = linha da COTAHIST à vista (mercado 010) com BDI da política v2 (02, 05, 06, 07, 08, 58), uma por código e pregão
    (a primeira do arquivo), como em liquidez_cotahist/montar_volumes.py da formação v11;
  - salto na junção = ln(fechamento do 1º pregão do novo x proporção / fechamento do último pregão do antigo), por ação
    (close_per_unit); também com a abertura do novo;
  - presença (regra E14): pregões com negócio / pregões da janela [year_before(f), f - 1 dia]; "ligada" = negócios do código
    antigo antes da data de sucessão e do código novo a partir dela (o código novo antes da sucessão não conta).
"""
import calendar as calmod
import hashlib
import io
import json
import math
import zipfile
from datetime import date, timedelta
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
FORM = ROOT / "data/audits/formacao_v11_20261004"
CAND = FORM / "candidatos/candidatos_formacao_v11.csv"
CAL = FORM / "resultado/calendario.parquet"
PAINEL = FORM / "resultado/painel_formacao.parquet"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004"
YAHOO = ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"
BDI_V2 = ["02", "05", "06", "07", "08", "58"]
CUTOFF = "2026-10-01"
RAW_WINDOW = 40  # pregões antes e depois da troca no recorte dos arquivos brutos

# Os sete casos da varredura mecânica (enunciado do tema). proporcao = ações novas por ação antiga e data_efetiva = primeiro pregão
# do código novo como sucessor, ambos pelos documentos (decidir.py cita cada um); o último pregão do antigo é o último negócio antes
# dessa data, o primeiro do novo é o primeiro negócio nela ou depois.
CASES = [
    {"id": "E19-01", "company_id": "BR_CVM_002461", "empresa": "Celesc", "antigo": "CLSC6", "novo": "CLSC4", "proporcao": 1.0, "data_efetiva": "2012-01-20"},
    {"id": "E19-02", "company_id": "BR_CVM_013986", "empresa": "Suzano", "antigo": "SUZB5", "novo": "SUZB3", "proporcao": 1.0, "data_efetiva": "2017-11-10"},
    {"id": "E19-03", "company_id": "BR_CVM_017892", "empresa": "Santos Brasil", "antigo": "STBP11", "novo": "STBP3", "proporcao": 5.0, "data_efetiva": "2016-08-22"},
    {"id": "E19-04", "company_id": "BR_CVM_018970", "empresa": "AES Tietê", "antigo": "GETI3", "novo": "TIET11", "proporcao": 1.0, "data_efetiva": "2016-01-04"},
    {"id": "E19-05", "company_id": "BR_CVM_002100", "empresa": "Cambuci", "antigo": "CAMB4", "novo": "CAMB3", "proporcao": 1.0, "data_efetiva": "2019-12-23"},
    {"id": "E19-06", "company_id": "BR_CVM_008575", "empresa": "Metal Leve", "antigo": "LEVE4", "novo": "LEVE3", "proporcao": 1.0, "data_efetiva": "2011-01-10"},
    {"id": "E19-07", "company_id": "BR_CVM_014826", "empresa": "GPA", "antigo": "PCAR5", "novo": "PCAR4", "proporcao": 1.0, "data_efetiva": "2011-04-01"},
]
# Junções de contexto (não são casos do tema): o que cada ação da AES Tietê S.A. recebeu e a linhagem GETI4 -> TIET4 da v6.
CONTEXT = [{"id": "AES-GETI4-TIET11", "company_id": "BR_CVM_018970", "antigo": "GETI4", "novo": "TIET11", "proporcao": 1.0, "data_efetiva": "2016-01-04"},
           {"id": "AES-GETI4-TIET4", "company_id": "BR_CVM_018970", "antigo": "GETI4", "novo": "TIET4", "proporcao": 1.0, "data_efetiva": "2016-01-04"}]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def year_before(day):  # marketdata.services.liquidity.year_before
    d = date.fromisoformat(day)
    return d.replace(year=d.year - 1, day=min(d.day, calmod.monthrange(d.year - 1, d.month)[1])).isoformat()


def vista_bars(tickers):
    """Uma linha por código e pregão (mercado 010, BDI v2, a primeira do arquivo), como montar_volumes.py da formação v11."""
    return (pl.scan_parquet(VISTA / "anos/*.parquet")
            .filter(pl.col("ticker").is_in(tickers) & (pl.col("market_type_code") == "010") & pl.col("bdi_code").is_in(BDI_V2)
                    & (pl.col("date") <= CUTOFF))
            .select("ticker", "date", "bdi_code", "share_spec", "isin", "quote_factor", "dist_number", "open", "close_raw", "close_per_unit",
                    "trades_count", "quantity", "volume", "source_file", "source_line")
            .collect().sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True))


def raw_scan(years, roots, windows):
    """Linhas brutas (todos os mercados) cujo código começa por um dos radicais, em pregões dentro de alguma janela."""
    manifest = json.loads((VISTA / "manifest.json").read_text("utf8"))
    paths = {Path(k.replace("\\", "/")).name: (ROOT / k.replace("\\", "/"), v) for k, v in manifest["source_files_sha256"].items()}
    rows, checked = [], {}
    for y in sorted(years):
        name = f"COTAHIST_A{y}.ZIP"
        path, expected = paths[name]
        got = sha(path)
        if got != expected:
            raise SystemExit(f"sha256 do bruto diverge: {name}")
        checked[name] = got
        with zipfile.ZipFile(path) as z:
            member = [n for n in z.namelist() if n.upper().endswith(".TXT")][0]
            with z.open(member) as fh:
                for i, raw in enumerate(io.TextIOWrapper(fh, encoding="latin1"), start=1):
                    if not raw.startswith("01"):
                        continue
                    code = raw[12:24].strip()
                    if code[:4] not in roots:
                        continue
                    d = f"{raw[2:6]}-{raw[6:8]}-{raw[8:10]}"
                    if not any(lo <= d <= hi for lo, hi in windows.get(code[:4], [])):
                        continue
                    fat = int(raw[210:217])
                    rows.append({"date": d, "codneg": code, "tpmerc": raw[24:27], "bdi": raw[10:12], "especi": raw[39:49].strip(),
                                 "isin": raw[230:242], "dismes": int(raw[242:245]), "fatcot": fat,
                                 "abertura": int(raw[56:69]) / 100, "fechamento": int(raw[108:121]) / 100,
                                 "fechamento_por_acao": int(raw[108:121]) / 100 / fat, "negocios": int(raw[147:152]),
                                 "quantidade": int(raw[152:170]), "volume": int(raw[170:188]) / 100, "arquivo": name, "linha": i})
    return pl.DataFrame(rows).sort("codneg", "date", "tpmerc"), checked


def junction(case, bars, sessions, cand):
    old, new, prop = case["antigo"], case["novo"], case["proporcao"]
    o, n = bars.filter(pl.col("ticker") == old).sort("date"), bars.filter(pl.col("ticker") == new).sort("date")
    eff = date.fromisoformat(case["data_efetiva"])
    last_old = o.filter(pl.col("date") < eff)["date"].max()
    lo = o.filter(pl.col("date") == last_old).row(0, named=True)
    first_new = n.filter(pl.col("date") >= eff)["date"].min()
    fn = n.filter(pl.col("date") == first_new).row(0, named=True)
    between = sessions.filter((pl.col("date") > last_old) & (pl.col("date") < first_new))
    before = n.filter(pl.col("date") < eff)
    after_old = o.filter(pl.col("date") >= eff)
    close_old, close_new, open_new = lo["close_per_unit"], fn["close_per_unit"], fn["open"] / fn["quote_factor"]
    return {
        "id": case["id"], "company_id": case["company_id"], "ticker_antigo": old, "ticker_novo": new, "proporcao": prop,
        "data_efetiva_documento": eff,
        "isin_antigo": lo["isin"], "isin_novo": fn["isin"], "espec_antiga": lo["share_spec"], "espec_nova": fn["share_spec"],
        "fator_cotacao_antigo": lo["quote_factor"], "fator_cotacao_novo": fn["quote_factor"],
        "dist_antigo": lo["dist_number"], "dist_novo": fn["dist_number"],
        "primeiro_negocio_antigo": o["date"].min(), "ultimo_pregao_antigo": last_old, "primeiro_pregao_novo": first_new,
        "pregoes_entre": between.height, "datas_entre": "; ".join(between["date"].cast(pl.String).to_list()),
        "novo_negociava_antes": before.height > 0, "novo_pregoes_antes": before.height,
        "novo_primeiro_negocio_antes": before["date"].min() if before.height else None,
        "novo_volume_antes": float(before["volume"].sum()) if before.height else 0.0,
        "antigo_negociou_depois": after_old.height > 0, "antigo_pregoes_depois": after_old.height,
        "fech_antigo": close_old, "fech_novo": close_new, "abert_novo": open_new,
        "ln_salto_fechamento": math.log(close_new * prop / close_old), "ln_salto_abertura": math.log(open_new * prop / close_old),
        "linha_antigo": f"{lo['source_file']} linha {lo['source_line']}", "linha_novo": f"{fn['source_file']} linha {fn['source_line']}",
        "volume_antigo_ultimo": lo["volume"], "volume_novo_primeiro": fn["volume"]}


def presence(chain, sessions, f):
    start, end = date.fromisoformat(year_before(f)), date.fromisoformat(f) - timedelta(days=1)
    s = sessions.filter((pl.col("date") >= start) & (pl.col("date") <= end))
    traded = s.join(chain.filter(pl.col("trades_count") > 0).select("date").unique(), on="date", how="inner").height
    return s.height, traded, (traded / s.height if s.height else None), str(start), str(end)


def main():
    cand = pl.read_csv(CAND, infer_schema_length=0).with_columns(pl.col("valid_from").str.to_date(), pl.col("valid_to").str.to_date(strict=False))
    sessions = pl.read_parquet(CAL).select("date").sort("date")
    painel = pl.read_parquet(PAINEL, columns=["company_id", "formation_date", "selection_reason", "ticker", "candidate_ticker", "presence",
                                              "liquidity_95", "full_history", "coverage_fraction"])
    painel = painel.with_columns(pl.col("formation_date").cast(pl.Date))

    # --- COTAHIST à vista: todos os candidatos (varredura) e os códigos dos casos
    tickers = sorted(set(cand["ticker"]) | {c[k] for c in CASES + CONTEXT for k in ("antigo", "novo")} | {"TIET3", "GETI4"})
    bars = vista_bars(tickers).with_columns(pl.col("date").str.to_date())

    juncs = [junction(c, bars, sessions, cand) for c in CASES + CONTEXT]
    jdf = pl.DataFrame(juncs)
    jdf.write_csv(O / "juncoes.csv")

    # pregões em torno de cada junção (15 pregões de cada lado), códigos antigo e novo
    near = []
    for j in juncs:
        idx = sessions.with_row_index("i")
        i0 = idx.filter(pl.col("date") == j["ultimo_pregao_antigo"])["i"][0]
        i1 = idx.filter(pl.col("date") == j["primeiro_pregao_novo"])["i"][0]
        lo, hi = idx.filter(pl.col("i") == max(i0 - 15, 0))["date"][0], idx.filter(pl.col("i") == min(i1 + 15, idx.height - 1))["date"][0]
        near.append(bars.filter(pl.col("ticker").is_in([j["ticker_antigo"], j["ticker_novo"]]) & (pl.col("date") >= lo) & (pl.col("date") <= hi))
                    .with_columns(pl.lit(j["id"]).alias("caso")))
    pl.concat(near).select("caso", "date", "ticker", "isin", "share_spec", "bdi_code", "quote_factor", "dist_number", "open", "close_per_unit",
                           "trades_count", "quantity", "volume", "source_file", "source_line").sort("caso", "date", "ticker").write_csv(O / "pregoes_juncoes.csv")

    # --- arquivos brutos: todos os mercados, radicais dos casos, 40 pregões de cada lado
    idx = sessions.with_row_index("i")
    windows, years = {}, set()
    for j in juncs:
        i0 = idx.filter(pl.col("date") == j["ultimo_pregao_antigo"])["i"][0]
        i1 = idx.filter(pl.col("date") == j["primeiro_pregao_novo"])["i"][0]
        lo = idx.filter(pl.col("i") == max(i0 - RAW_WINDOW, 0))["date"][0]
        hi = idx.filter(pl.col("i") == min(i1 + RAW_WINDOW, idx.height - 1))["date"][0]
        windows.setdefault(j["ticker_antigo"][:4], []).append((str(lo), str(hi)))
        years |= set(range(lo.year, hi.year + 1))
    raw, raw_sha = raw_scan(years, set(windows), windows)
    raw.write_csv(O / "cotahist_bruto_juncoes.csv")
    raw_flags = []
    for j in juncs:
        r = raw.with_columns(pl.col("date").str.to_date())
        base = pl.col("codneg").str.replace(r"^([A-Z]{4}\d{1,2})[A-Z]$", "${1}")  # fracionário (F) e termo (T, S) contam como o código
        old_after = r.filter((base == j["ticker_antigo"]) & (pl.col("date") > j["ultimo_pregao_antigo"]))
        new_before = r.filter((base == j["ticker_novo"]) & (pl.col("date") < j["primeiro_pregao_novo"]))
        root_other = r.filter(pl.col("codneg").str.starts_with(j["ticker_antigo"][:4]) & (pl.col("date") > j["ultimo_pregao_antigo"])
                              & (pl.col("date") < j["primeiro_pregao_novo"]))
        raw_flags.append({"id": j["id"], "bruto_antigo_depois": old_after.height,
                          "bruto_antigo_depois_mercados": ", ".join(sorted(set(old_after["tpmerc"]))) if old_after.height else "",
                          "bruto_novo_antes": new_before.height,
                          "bruto_novo_antes_detalhe": "; ".join(f"{a} {b} {c}" for a, b, c in new_before.select(pl.col("date").cast(pl.String), "codneg", "tpmerc").head(10).rows()),
                          "bruto_entre_pregoes_radical": "; ".join(f"{a} {b} {c} {d}" for a, b, c, d in root_other.select(pl.col("date").cast(pl.String), "codneg", "tpmerc", "especi").rows())})
    jdf = jdf.join(pl.DataFrame(raw_flags), on="id", how="left")
    jdf.write_csv(O / "juncoes.csv")

    # --- liquidez por formação: sem ligação (só o código novo) e ligada (antigo antes da sucessão, novo a partir dela)
    lrows = []
    for c, j in zip(CASES, juncs):
        succ = j["primeiro_pregao_novo"]
        o = bars.filter((pl.col("ticker") == c["antigo"]) & (pl.col("date") < succ))
        n_all = bars.filter(pl.col("ticker") == c["novo"])
        n = n_all.filter(pl.col("date") >= succ)
        fdates = painel.filter((pl.col("company_id") == c["company_id"]) & (pl.col("formation_date") > j["ultimo_pregao_antigo"])).sort("formation_date")["formation_date"].head(6)
        for f in fdates:
            fs = str(f)
            exp, t_new, p_new, ws, we = presence(n_all, sessions, fs)
            _, t_link, p_link, _, _ = presence(pl.concat([o, n]), sessions, fs)
            pv = painel.filter((pl.col("company_id") == c["company_id"]) & (pl.col("formation_date") == f)).row(0, named=True)
            lrows.append({"id": c["id"], "company_id": c["company_id"], "formation_date": fs, "janela": f"{ws} a {we}", "pregoes": exp,
                          "v11_selection_reason": pv["selection_reason"], "v11_ticker": pv["ticker"], "v11_candidate_ticker": pv["candidate_ticker"],
                          "v11_presence": pv["presence"], "v11_full_history": pv["full_history"],
                          "presenca_so_novo": p_new, "pregoes_negociados_so_novo": t_new,
                          "presenca_ligada": p_link, "pregoes_negociados_ligada": t_link, "ligada_passa_95": (p_link or 0) >= 0.95,
                          "janela_comeca_antes_da_sucessao": date.fromisoformat(ws) < succ})
    pl.DataFrame(lrows).write_csv(O / "liquidez_formacoes.csv")

    # --- histórico do Yahoo antes da troca nos símbolos novos .SA (o candidato ligado herda esse símbolo)
    yrows = []
    ycand = cand.filter(pl.col("ticker").is_in([c["novo"] for c in CASES]) & pl.col("provider_symbol").str.ends_with(".SA"))
    ysyms = ycand["provider_symbol"].unique().to_list()
    y = pl.scan_parquet(YAHOO).filter(pl.col("provider_symbol").is_in(ysyms)).select("provider_symbol", "date", "close", "adjusted_close", "volume").collect()
    for c, j in zip(CASES, juncs):
        sym = ycand.filter((pl.col("company_id") == c["company_id"]) & (pl.col("ticker") == c["novo"]))["provider_symbol"]
        if not sym.len():
            continue
        s = sym[0]
        pre = y.filter((pl.col("provider_symbol") == s) & (pl.col("date") < j["primeiro_pregao_novo"]) & pl.col("adjusted_close").is_not_null())
        pre_y = pre.filter(pl.col("date") >= j["primeiro_pregao_novo"] - timedelta(days=365))
        sess_y = sessions.filter((pl.col("date") >= j["primeiro_pregao_novo"] - timedelta(days=365)) & (pl.col("date") < j["primeiro_pregao_novo"])).height
        yrows.append({"id": c["id"], "provider_symbol": s, "primeira_barra_yahoo": y.filter(pl.col("provider_symbol") == s)["date"].min(),
                      "barras_antes_da_troca": pre.height, "barras_com_volume_antes": pre.filter(pl.col("volume") > 0).height,
                      "fechamentos_distintos_antes": pre["close"].n_unique() if pre.height else 0,
                      "barras_ano_anterior": pre_y.height, "pregoes_ano_anterior": sess_y,
                      "barras_com_volume_ano_anterior": pre_y.filter(pl.col("volume") > 0).height,
                      "fechamentos_distintos_ano_anterior": pre_y["close"].n_unique() if pre_y.height else 0})
    pl.DataFrame(yrows).write_csv(O / "yahoo_pre_troca.csv")

    # --- varredura dos candidatos
    # (a) pelas janelas da aba: antigo termina, novo começa até 3 pregões depois, novo sem antecessor, antigo não é antecessor de ninguém
    preds = {(r["company_id"], t) for r in cand.iter_rows(named=True) if r["predecessor_ticker"] for t in r["predecessor_ticker"].split(">")}
    sl = sessions["date"].to_list()
    pos = {d: i for i, d in enumerate(sl)}
    def between_sessions(a, b):
        ia = max(i for i, d in enumerate(sl) if d <= a) if a not in pos else pos[a]
        ib = min(i for i, d in enumerate(sl) if d >= b) if b not in pos else pos[b]
        return ib - ia - 1
    known = {(c["company_id"], c["antigo"], c["novo"]) for c in CASES}
    sweep = []
    for comp, g in cand.group_by("company_id", maintain_order=True):
        comp = comp[0]
        rows = g.to_dicts()
        for a in rows:
            if a["valid_to"] is None:
                continue
            for b in rows:
                if b["ticker"] == a["ticker"] or b["valid_from"] <= a["valid_to"]:
                    continue
                gap = between_sessions(a["valid_to"], b["valid_from"])
                if gap <= 3 and not b["predecessor_ticker"] and (comp, a["ticker"]) not in preds:
                    sweep.append({"criterio": "a_janelas_da_aba", "company_id": comp, "ticker_antigo": a["ticker"], "classe_antiga": a["share_class"],
                                  "ticker_novo": b["ticker"], "classe_nova": b["share_class"], "fim_antigo": a["valid_to"], "inicio_novo": b["valid_from"],
                                  "pregoes_entre": gap, "novo_negociou_antes_cotahist": None, "presenca_novo_250_antes": None,
                                  "entre_os_sete": (comp, a["ticker"], b["ticker"]) in known})
    # (b) pela COTAHIST (presenças contadas nos pregões do calendário da formação): o antigo para de negociar e o novo (da mesma companhia) negocia até 3 pregões depois, sem ser ativo antes
    #     (presença < 50% nos 250 pregões antes do fim do antigo), novo sem antecessor e antigo não é antecessor de ninguém.
    span = bars.group_by("ticker").agg(pl.col("date").min().alias("ini"), pl.col("date").max().alias("fim"))
    span = {r["ticker"]: r for r in span.iter_rows(named=True)}
    for comp, g in cand.group_by("company_id", maintain_order=True):
        comp = comp[0]
        tks = sorted(set(g["ticker"]))
        for a in tks:
            if a not in span or str(span[a]["fim"]) >= "2026-09-01" or (comp, a) in preds:
                continue
            x = span[a]["fim"]
            for b in tks:
                if b == a or b not in span or g.filter(pl.col("ticker") == b)["predecessor_ticker"].drop_nulls().len():
                    continue
                nb = bars.filter((pl.col("ticker") == b) & (pl.col("date") > x)).sort("date")
                if not nb.height:
                    continue
                gap = between_sessions(x, nb["date"][0])
                if gap > 3:
                    continue
                i = pos.get(x)
                prev = sessions.filter((pl.col("date") <= x) & (pl.col("date") > sl[max(i - 250, 0)]))
                tb = prev.join(bars.filter(pl.col("ticker") == b).select("date"), on="date", how="semi").height
                pres = tb / prev.height
                if pres >= 0.5:
                    continue
                before_all = bars.filter((pl.col("ticker") == b) & (pl.col("date") <= x)).height
                ta = prev.join(bars.filter(pl.col("ticker") == a).select("date"), on="date", how="semi").height
                after = sessions.filter((pl.col("date") > x) & (pl.col("date") <= sl[min(i + 250, len(sl) - 1)]))
                tb_after = after.join(bars.filter(pl.col("ticker") == b).select("date"), on="date", how="semi").height
                lost = painel.filter((pl.col("company_id") == comp) & (pl.col("formation_date") > x)
                                     & (pl.col("formation_date") <= x + timedelta(days=370))).sort("formation_date")
                lost = lost.filter(pl.col("selection_reason").is_in(["below_threshold", "history_incomplete"]))
                ra, rb = g.filter(pl.col("ticker") == a).row(0, named=True), g.filter(pl.col("ticker") == b).row(0, named=True)
                sweep.append({"criterio": "b_cotahist", "company_id": comp, "ticker_antigo": a, "classe_antiga": ra["share_class"], "ticker_novo": b,
                              "classe_nova": rb["share_class"], "fim_antigo": x, "inicio_novo": nb["date"][0], "pregoes_entre": gap,
                              "novo_negociou_antes_cotahist": before_all, "presenca_novo_250_antes": pres,
                              "presenca_antigo_250_antes": ta / prev.height, "presenca_novo_250_depois": tb_after / after.height if after.height else None,
                              "formacoes_v11_sem_instrumento_12m_depois": "; ".join(f"{d} {r} {t}" for d, r, t in lost.select(
                                  pl.col("formation_date").cast(pl.String), "selection_reason", pl.col("candidate_ticker").fill_null("")).rows()),
                              "entre_os_sete": (comp, a, b) in known})
    pl.DataFrame(sweep).sort("criterio", "company_id", "fim_antigo").write_csv(O / "varredura.csv")

    out = {"insumos": {str(p.relative_to(ROOT)).replace("\\", "/"): sha(p) for p in [CAND, CAL, PAINEL, VISTA / "manifest.json"]},
           "brutos_conferidos": raw_sha, "linhas_brutas": raw.height,
           "codigo": {str(Path(__file__).relative_to(ROOT)).replace("\\", "/"): sha(Path(__file__))}}
    (O / "analise.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    pl.Config.set_tbl_cols(40)
    pl.Config.set_tbl_width_chars(250)
    print(jdf.select("id", "ticker_antigo", "ticker_novo", "ultimo_pregao_antigo", "primeiro_pregao_novo", "pregoes_entre", "novo_negociava_antes",
                     "antigo_negociou_depois", "fech_antigo", "fech_novo", "ln_salto_fechamento", "ln_salto_abertura", "bruto_antigo_depois", "bruto_novo_antes"))
    print(pl.DataFrame(sweep).sort("criterio", "company_id"))


if __name__ == "__main__":
    main()
