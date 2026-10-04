"""Eventos corporativos da B3 da BR_CVM_015423 (Atom Empreendimentos e Participações, ATOM3; depois Fictor Alimentos/FASA) para a
formação v11.

Cópia adaptada de data/research/eventos_b3_v11_20261004/coletar_eventos.py (as 32 companhias novas), que copia a coleta das 277
(data/research/eventos_b3_20261002/coletar_eventos.py): mesma regra de consulta, de nome e de paginação e o mesmo endpoint
público da B3. Só mudam as entradas:
- códigos: as quatro letras do ticker do candidato (ATOM, de
  data/audits/formacao_v11_20261004/candidatos/fictor/candidatos_fictor_base.csv) e, como códigos AUXILIARES do mesmo emissor
  (CVM 015423), os que o sucederam na COTAHIST depois do período: FICT (FICT3, desde 19/12/2024) e FASA (FASA3, desde
  31/08/2026). A B3 guarda o cadastro e o histórico de proventos sob o código e o nome de pregão atuais; os auxiliares só
  servem para achar esse cadastro (código CVM igual) e os proventos com data com no período do ATOM3. Nenhum candidato usa
  esses códigos; os eventos deles entram na série do ATOM3 pela companhia e classe (dinheiro) e pelo ISIN dos pregões (ações),
  como os de TRAD/ECOM e LVTC/WDCN nas 32. O ATED (Atom Educação, CVM 027677, outro emissor) não é consultado;
- nomes de pregão da COTAHIST: da COTAHIST à vista local (data/research/cotahist_vista_v11_20261004/anos), com os BDI da
  política v1 do round5 (02, 05, 06, 07, 08); o último nome de cada código.
Nenhum código coincide com os das coletas das 277 (eventos_b3_20261002), das 58 (eventos_b3_recuperadas_20261003) e das 32
(eventos_b3_v11_20261004): o script confere as três e não lê nem regrava as respostas delas. Nada é reaproveitado.

Texto original da coleta das 277:
Eventos corporativos da B3 (proventos em dinheiro e em ações) por código de emissor.
Fonte: as consultas públicas que o site de empresas listadas da B3 usa
(sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall):
- GetListedSupplementCompany {issuingCompany}: nome de pregão e eventos em ações (desdobramento,
  grupamento, bonificação, cisão etc.) com fator, data com e ISIN. A lista não é completa: há
  eventos que a B3 não registra (tratados pelas marcas ex da COTAHIST na série de retorno total);
- GetListedCashDividends {tradingName, página}: proventos em dinheiro (dividendo, JCP, rendimento,
  restituição de capital) por espécie, com valor por ação e data com, paginado.
Nome usado na consulta de proventos em dinheiro:
- o nome de pregão do cadastro da B3, quando o cadastro é do mesmo emissor: código CVM igual ao da
  companhia do candidato, ou nome igual a um dos nomes do código na COTAHIST (sucessões da mesma linhagem);
- o nome de pregão da COTAHIST (último nome do código) quando não há cadastro (status "nome_cotahist") ou quando o
  código hoje pertence a outro emissor (status "nome_cotahist_emissor_divergente"; os eventos em ações desse cadastro
  são descartados);
- sem a barra: a consulta com "S/A" no nome não devolve nenhum registro.
Cada resposta é guardada como veio em respostas/ com sha256 em manifest.json; 0,6 s entre consultas; respostas diferentes
de 200 (inclusive limite de taxa) são repetidas com espera crescente, e cada repetição fica no log.

Executar da raiz: python data/research/eventos_b3_fictor_v11_20261004/coletar_eventos.py
Saídas: eventos_dinheiro.parquet, eventos_acoes.parquet, emissores.parquet e manifest.json. Retoma sem repetir consultas já salvas.
"""
import base64
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import polars as pl
import requests

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = "https://sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall/"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MarketData/1.0"}
CANDIDATES = "data/audits/formacao_v11_20261004/candidatos/fictor/candidatos_fictor_base.csv"
VISTA = "data/research/cotahist_vista_v11_20261004"
POLICY_V1 = "data/research/round5/research_policy_v1.json"
PREVIOUS = ["data/research/eventos_b3_20261002/emissores.parquet", "data/research/eventos_b3_recuperadas_20261003/emissores.parquet",
            "data/research/eventos_b3_v11_20261004/emissores.parquet"]
COMPANY = "BR_CVM_015423"
# Códigos auxiliares do mesmo emissor (posteriores ao período; ticker da COTAHIST de onde vem o nome de pregão).
AUXILIARY = {"FICT": "FICT3", "FASA": "FASA3"}
RETRIES = []


def call(method, payload, name):
    path = O / "respostas" / f"{name}.json"
    if path.exists():
        text = path.read_text("utf8").strip()
        return (json.loads(text) if text else None), True
    encoded = base64.b64encode(json.dumps(payload).encode()).decode()
    for attempt in range(6):
        r = requests.get(BASE + method + "/" + encoded, headers=HEADERS, timeout=40)
        if r.status_code == 200:
            break
        wait = 3 * (attempt + 1) if r.status_code != 429 else 60 * (attempt + 1)
        RETRIES.append({"name": name, "status": r.status_code, "attempt": attempt + 1, "wait_s": wait})
        print(f"  {name}: HTTP {r.status_code}; nova tentativa em {wait} s", flush=True)
        time.sleep(wait)
    r.raise_for_status()
    path.write_bytes(r.content)
    time.sleep(0.6)
    return (r.json() if r.content.strip() else None), False


def normalized(name):
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", (name or "").upper()).split())


def query_name(name):
    return " ".join(name.replace("/", "").split())


def main():
    (O / "respostas").mkdir(exist_ok=True)
    cand = pl.read_csv(ROOT / CANDIDATES, infer_schema_length=0)
    if set(cand["company_id"].to_list()) != {COMPANY}:
        raise ValueError("candidatos de outra companhia")
    pairs = pl.concat([cand.select("company_id", "ticker"),
                       cand.filter(pl.col("predecessor_ticker").is_not_null())
                       .select("company_id", pl.col("predecessor_ticker").str.split(">").alias("ticker")).explode("ticker"),
                       pl.DataFrame({"company_id": [COMPANY] * len(AUXILIARY), "ticker": list(AUXILIARY.values())})])
    company_of = dict(pairs.select(pl.col("ticker").str.slice(0, 4).alias("code"), "company_id").unique().iter_rows())
    codes = sorted(company_of)
    role = {c: ("auxiliar_mesmo_emissor" if c in AUXILIARY else "candidato") for c in codes}
    for previous_path in PREVIOUS:
        previous = set(pl.read_parquet(ROOT / previous_path)["code"].to_list())
        assert not set(codes) & previous, f"código já coletado em {previous_path}: {sorted(set(codes) & previous)}"
    assert pairs.select(pl.col("ticker").str.slice(0, 4).alias("code"), "company_id").unique()["code"].is_unique().all(), "código em duas companhias"
    policy = json.loads((ROOT / POLICY_V1).read_text("utf8"))["price_policy"]
    allowed_bdi = sorted(k for k, v in policy["bdi"].items() if v.get("decision") == "allow")
    tickers = sorted(set(pairs["ticker"].to_list()))
    quotes = (pl.scan_parquet(ROOT / VISTA / "anos" / "*.parquet")
              .filter(pl.col("ticker").is_in(tickers) & pl.col("market_type_code").is_in(policy["markets"]) & pl.col("bdi_code").is_in(allowed_bdi))
              .select("ticker", "date", "short_name").collect())
    by_code = quotes.sort("date").group_by(pl.col("ticker").str.slice(0, 4).alias("code")).agg(
        pl.col("short_name").str.strip_chars().last().alias("last"), pl.col("short_name").str.strip_chars().unique().alias("all"))
    cotahist_last = dict(by_code.select("code", "last").iter_rows())
    cotahist_all = {c: {normalized(n) for n in names} for c, names in by_code.select("code", "all").iter_rows()}
    issuers, cash, stock = [], [], []
    for code in codes:
        data, _ = call("GetListedSupplementCompany", {"issuingCompany": code, "language": "pt-br"}, f"supplement_{code}")
        info = data[0] if data else None
        registered = (info.get("tradingName") or "").strip() if info else ""
        code_cvm = info.get("codeCVM") if info else None
        same_cvm = bool(code_cvm) and f"BR_CVM_{str(code_cvm).zfill(6)}" == company_of[code]
        same_name = normalized(registered) in cotahist_all.get(code, set())
        if info and (same_cvm or same_name):
            trading, status, legacy = registered, "ok", registered
            for s in info.get("stockDividends") or []:
                stock.append({"code": code, **s})
        elif info:
            trading, status, legacy = cotahist_last.get(code) or "", "nome_cotahist_emissor_divergente", registered
        else:
            trading = cotahist_last.get(code) or ""
            status, legacy = ("nome_cotahist" if trading else "sem_dados"), trading
        name = query_name(trading)
        prefix = f"cash_{code}" if name == legacy else f"cash_{code}_{re.sub(r'[^A-Z0-9]+', '_', name.upper()).strip('_')}"
        issuers.append({"code": code, "company_id": company_of[code], "registered_name": registered or None, "code_cvm": code_cvm,
                        "same_cvm": same_cvm, "same_name_as_cotahist": same_name, "query_name": name or None,
                        "first_collection_name": legacy or None, "status": status, "role": role[code]})
        page, pages = 1, 1
        while page <= pages and name:
            j, _ = call("GetListedCashDividends", {"language": "pt-br", "pageNumber": page, "pageSize": 120, "tradingName": name}, f"{prefix}_{page}")
            pages = (j or {}).get("page", {}).get("totalPages", 0) or 0
            for x in (j or {}).get("results", []) or []:
                cash.append({"code": code, "trading_name": name, **x})
            page += 1
        print(code, role[code], status, name, "| dinheiro:", sum(1 for x in cash if x["code"] == code), "| ações:", sum(1 for x in stock if x["code"] == code), flush=True)
    manifest = {"source": BASE, "obtained_at": datetime.now(timezone.utc).isoformat(), "codes": len(codes), "code_list": codes, "code_roles": role,
                "auxiliary_codes": AUXILIARY,
                "inputs_sha256": {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in [CANDIDATES, POLICY_V1, VISTA + "/manifest.json"] + PREVIOUS},
                "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "files": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((O / "respostas").glob("*.json"))}}
    issuers = pl.DataFrame(issuers, infer_schema_length=None)
    issuers.write_parquet(O / "emissores.parquet")
    pl.DataFrame(cash, infer_schema_length=None).write_parquet(O / "eventos_dinheiro.parquet")
    pl.DataFrame(stock, infer_schema_length=None).write_parquet(O / "eventos_acoes.parquet")
    with_cash = {x["code"] for x in cash}
    manifest |= {"cash_events": len(cash), "stock_events": len(stock),
                 "issuers_by_status": issuers.group_by("status").len().sort("status").to_dicts(),
                 "issuers": issuers.select("code", "company_id", "registered_name", "code_cvm", "same_cvm", "query_name", "status", "role").to_dicts(),
                 "issuers_without_cash_records": sorted(set(codes) - with_cash),
                 "query_name_changed_from_first_collection": issuers.filter(pl.col("query_name").ne_missing(pl.col("first_collection_name")))
                 .select("code", "first_collection_name", "query_name", "status").to_dicts(),
                 "retries_this_run": RETRIES,
                 "outputs_sha256": {p: hashlib.sha256((O / p).read_bytes()).hexdigest() for p in ["emissores.parquet", "eventos_dinheiro.parquet", "eventos_acoes.parquet"]}}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: manifest[k] for k in ["codes", "cash_events", "stock_events", "issuers_by_status", "issuers_without_cash_records"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
