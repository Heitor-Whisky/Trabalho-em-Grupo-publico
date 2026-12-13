"""v15, B8/C3: séries de retorno total da B3 refeitas com os proventos e eventos em ações que a B3 não registra, documentados nos avisos
da própria companhia (data/research/eventos_documentados_v15_20261024/eventos_documentados.csv, cada um com o documento do IPE da CVM,
o sha256 e o trecho).

Cada série é refeita pelo construtor que a gerou (data/research/serie_b3_20261002/construir.py, serie_b3_v11_20261004/construir.py e
serie_b3_v12_20261017/construir.py; este último e os insumos que a limpeza 25ca24c tirou foram restaurados do commit fc97ac4, com os sha256
do manifest congelado da v12), importado sem mudança de regra: os eventos documentados entram como registros no formato das respostas da B3, ao lado dos da B3
(dinheiro: companhia, espécie, data com e valor por ação; ações: ISIN do pregão anterior, rótulo, fator e data com). Antes, o mesmo
construtor sem os eventos novos tem de reproduzir a série congelada (conferência do método). As quebras que os eventos documentados
resolvem somem; as demais ficam (subscrições, cisões, eventos sem documento).

Saídas: <origem>/series_b3.parquet e os demais arquivos do construtor; series_b3_formacao_v15.parquet = as séries da formação v14 com
as séries dos símbolos refeitos substituídas; resolvidas.csv (quebras que saíram) e manifest.json.

Uso (da raiz): python data/research/serie_b3_v15_20261024/construir.py
"""
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EVENTS = ROOT / "data/research/eventos_documentados_v15_20261024"
FORMATION_SERIES = ROOT / "data/audits/formacao_v14_20261019/series_b3_formacao_v14.parquet"
ORIGINS = ["serie_b3_20261002", "serie_b3_v11_20261004", "serie_b3_v12_20261017"]
sys.path.insert(0, str(ROOT))
from marketdata.utils.files import compute_file_sha256  # noqa: E402


def br(d):
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}"


def records(origin_series):
    """The documented events as B3 response records (cash_events / stock_events input)."""
    e = pl.read_csv(EVENTS / "eventos_documentados.csv", infer_schema_length=0)
    index = json.loads((EVENTS / "avisos.json").read_text(encoding="utf8"))
    missing = sorted(set(e["source_id"]) - set(index))
    if missing:
        raise ValueError(f"evento sem documento baixado: {missing}")
    cash, stock = [], []
    for r in e.iter_rows(named=True):
        if r["kind"] == "cash":
            cash.append({"company_id": r["company_id"], "typeStock": r["share_type"], "corporateAction": r["action"], "lastDatePriorEx": br(r["com_date"]),
                         "valueCash": r["value"].replace(".", ","), "quotedPerShares": "1", "dateApproval": br(r["approved_on"])})
            continue
        bars = origin_series.filter((pl.col("provider_symbol") == r["provider_symbol"]) & (pl.col("date") <= pl.lit(r["com_date"]).str.to_date()))
        if bars.height == 0:
            continue  # the symbol is in another origin
        isin = bars.sort("date")["isin"][-1]
        stock.append({"company_id": r["company_id"], "isinCode": isin, "label": r["action"], "factor": r["value"].replace(".", ","),
                      "lastDatePrior": br(r["com_date"]), "approvedOn": br(r["approved_on"]), "assetIssued": isin})
    return cash, stock


def same_series(a, b, tolerance=1e-9):
    """Same rows and values; floats within ``tolerance`` (the sums of cash per bar can differ in the last bits by summation order)."""
    k = ["provider_symbol", "date"]
    if a.schema != b.schema or a.height != b.height:
        return False
    a, b = a.sort(k), b.sort(k).select(a.columns)
    for c in a.columns:
        if a[c].dtype == pl.Float64:
            if (((a[c] - b[c]).abs() > tolerance) | (a[c].is_null() != b[c].is_null())).any():
                return False
        elif not a[c].equals(b[c]):
            return False
    return True


def run(origin, extra):
    spec = importlib.util.spec_from_file_location(f"construir_{origin}", ROOT / "data/research" / origin / "construir.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    target = O / origin if extra else O / "conferencia" / origin
    target.mkdir(parents=True, exist_ok=True)
    quotes = ROOT / "data/research" / origin / "cotacoes.parquet"
    if quotes.exists() and not (target / quotes.name).exists():  # the v11 builder hashes its own quotes among the outputs
        shutil.copyfile(quotes, target / quotes.name)
    m.O = target
    cash_events, stock_events = m.cash_events, m.stock_events
    if extra:
        cash, stock = extra
        m.cash_events = lambda recs: cash_events(list(recs) + cash)
        m.stock_events = lambda recs: stock_events(list(recs) + stock)
    m.main()
    return pl.read_parquet(target / "series_b3.parquet")


def main():
    manifest = {"origens": {}, "eventos": str((EVENTS / "eventos_documentados.csv").relative_to(ROOT)),
                "eventos_sha256": compute_file_sha256(EVENTS / "eventos_documentados.csv")}
    replaced = []
    for origin in ORIGINS:
        frozen = pl.read_parquet(ROOT / "data/research" / origin / "series_b3.parquet")
        again = run(origin, None)
        same = same_series(frozen, again)
        if not same:
            raise ValueError(f"{origin}: o construtor de hoje não reproduz a série congelada")
        cash, stock = records(frozen)
        new = run(origin, (cash, stock))
        old_breaks = pl.read_csv(ROOT / "data/research" / origin / "quebras.csv", infer_schema_length=0)
        new_breaks = pl.read_csv(O / origin / "quebras.csv", infer_schema_length=0)
        resolved = old_breaks.join(new_breaks.select("provider_symbol", "date"), on=["provider_symbol", "date"], how="anti").with_columns(pl.lit(origin).alias("origem"))
        added = new_breaks.join(old_breaks.select("provider_symbol", "date"), on=["provider_symbol", "date"], how="anti")
        if added.height:
            raise ValueError(f"{origin}: quebras novas com os eventos documentados: {added.to_dicts()[:5]}")
        changed = sorted(set(resolved["provider_symbol"]))
        replaced.append((new.filter(pl.col("provider_symbol").is_in(changed)), resolved))
        manifest["origens"][origin] = {"conferencia_identica": same, "eventos_dinheiro": len(cash), "eventos_acoes": len(stock),
                                       "quebras_resolvidas": resolved.height, "simbolos": changed}
        print(origin, manifest["origens"][origin], flush=True)
    resolved = pl.concat([r for _, r in replaced], how="diagonal_relaxed")
    resolved.write_csv(O / "resolvidas.csv")
    formation = pl.read_parquet(FORMATION_SERIES)
    symbols = sorted({s for f, _ in replaced for s in f["provider_symbol"].unique().to_list()})
    if not set(symbols) <= set(formation["provider_symbol"].unique().to_list()):
        raise ValueError("símbolo refeito fora das séries da formação")
    new_rows = pl.concat([f for f, _ in replaced]).select(formation.columns).cast(formation.schema)
    out = pl.concat([formation.filter(~pl.col("provider_symbol").is_in(symbols)), new_rows]).sort("provider_symbol", "date")
    out.write_parquet(O / "series_b3_formacao_v15.parquet", compression="zstd")
    manifest |= {"simbolos_substituidos": symbols, "series_formacao_v14_sha256": compute_file_sha256(FORMATION_SERIES),
                 "series_formacao_v15_sha256": compute_file_sha256(O / "series_b3_formacao_v15.parquet"), "barras": out.height}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
