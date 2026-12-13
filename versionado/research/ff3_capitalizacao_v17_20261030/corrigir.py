"""Capitalização documental do FF3 da v17 (30/10/2026): a da v15.3 com o valor de mercado de 77 formações corrigido por documento entregue até a
data, as linhas `corrigir` da curadoria (data/audits/v17_20261030/curadoria/capitalizacao/decisoes.csv).

Executar da raiz: python data/research/ff3_capitalizacao_v17_20261030/corrigir.py
Origem: data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet (não é alterada; o sha256 é conferido
contra o saida_sha256 do manifesto da v15.3). Molde: os corrigir.py da v15 (dicionário EVIDENCE) e da v15.3 (travas, idempotência, manifesto).
Regra: em cada linha `corrigir`, a linha mensal (company_id, mês de formacao_de) passa de me_atual a me_proposto em me_documental. A quantidade
de ações e o valor por classe (q_*, me_*, emitidas_*, circ_*) ficam como o FF3 os leu: descrevem o documento lido por ele, e as três falhas de
lógica do FF3 (classe sem coluna, reconstrução por eventos, precedência do documento) ficam registradas na curadoria. A formação só lê
me_documental (marketdata.services.market_signals.market_value). As linhas dezembro_formacao ficam como estão.
Colunas de registro acrescentadas ao fim do esquema: me_documental_antes_v17 (o valor anterior, nulo fora das 77 linhas) e correcao_v17 (a regra).
EVIDENCE: os documentos citados por sha256, com o caminho e a entrega. As pastas fontes/ da curadoria ficam fora do git: num clone sem elas o
arquivo é listado em evidencias_ausentes no manifesto, sem falha; um arquivo presente com outro sha256 falha. Os zips abertos da CVM cobrem muitas
companhias: a entrega deles não é conferida contra a linha, que traz a da própria companhia.
Travas (SystemExit): sha256 da origem; contagem por regra e por ticker diferente de EXPECTED; formacao_de diferente de formacao_ate; sha256 da linha
fora de EVIDENCE; disponibilidade depois da data do valor (d) ou da formação; linha mensal ausente ou repetida; me_documental diferente de me_atual
(a correção não casa) ou igual a me_proposto; me_atual diferente do market_value da base v16.2; contagem na base e no mercado diferente de
EXPECTED_BASE; coluna fora de me_documental e das de registro alterada; linha fora das 77 alterada; ordem das linhas alterada.
Saídas: capitalizacao_documental_contemporanea.parquet, correcoes_capitalizacao_v17.csv e manifest.json. Idempotente: com as saídas iguais ao
recalculado, nada é gravado; com saídas diferentes ou incompletas, recusa.
"""
import json
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V153 = ROOT / "data/research/ff3_capitalizacao_v15_3_20261027"
SRC = V153 / "capitalizacao_documental_contemporanea.parquet"
SRC_SHA256 = "56d2f818cc50670c44158f9b601bac96c8b97ab6a39013751e2008aaff3cba81"  # saida_sha256 do manifesto da v15.3
DECISIONS = ROOT / "data/audits/v17_20261030/curadoria/capitalizacao/decisoes.csv"
BASE = ROOT / "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet"
OUT = O / "capitalizacao_documental_contemporanea.parquet"
CSV = O / "correcoes_capitalizacao_v17.csv"
MANIFEST = O / "manifest.json"
KEY = ["company_id", "ano_mes", "finalidade"]
RECORD_COLUMNS = ["me_documental_antes_v17", "correcao_v17"]
TOL = 1e-9
EXPECTED = {"SHUL4": 48, "TCNO3": 5, "TCNO4": 6, "EALT4": 6, "POSI3": 6, "GMAT3": 1, "PRIO3": 1, "RDNI3": 1, "DOTZ3": 1, "JFEN3": 1, "NEXP3": 1}
EXPECTED_RULES = {"classe_pn_fora_da_soma": 48, "quantidade_reconstruida_errada": 18, "fre_defasado": 6, "campo_do_formulario_errado": 4,
                  "documento_mais_novo_ignorado": 1}
EXPECTED_BASE = {"linhas": 77, "mercado": 69}
OPEN_CVM = "_cia_aberta_"  # zips abertos da CVM: um arquivo por ano, para todas as companhias
# sha256: (arquivo, entrega do documento)
EVIDENCE = {
    "2f0419da2da0fc2210419e806fabd14ba080bb56cf2a2f08cb20a395520e4450": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/dotz/124655.zip", "2023-03-27"),
    "64cbeae20235b476b49b27bdd757a34ffe168ba23fe3e612dfda617c6fdf6ebc": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/altona/78571.zip", "2018-11-01"),
    "c463a14800bfb31141dbef80e0a68d7cff0dfb5886f17eb1b199f99797bd0b4f": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/altona/81737.zip", "2019-03-29"),
    "b5dfed207542ffb71f18436d55beac8ae605b164d099c28e613a26eed5d57b70": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/altona/83226.zip", "2019-05-10"),
    "f4976a162b389e73e5809e15ee59d53a8ab19c0dc2e378d924fd6f42a587f162": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/altona/86242.zip", "2019-08-09"),
    "13165e9cd8677e89e8cd10fb7f82733a6de4bfba6edbe779b59d475985b7dfff": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/altona/89427.zip", "2019-11-13"),
    "f7a7caef2311e713ffc292e97ea757b67ec09f296ecc3e355c34d4e7fe77774a": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/altona/91985.zip", "2020-03-30"),
    "edca0188c1ee6ceb2926f0eb36722ceab17d315eae41628e5c1a1d48498183fa": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/gmat/129896.zip", "2023-08-09"),
    "be8a472a15a5bbd7289b9a3cb86dda9905752b793007c1425e77e46cf019cdcb": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/jfen/72850.zip", "2018-03-28"),
    "78a6eda87f4f533e367840c784c362573590322953b07a1f66775b140700fe5c": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/prio/123803.zip", "2023-03-01"),
    "0b5b129347e6d82a09f65721b74bb97350ec0a7bcc32737fbc3a4aaf67f34cb7": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/rdni/56029.zip", "2016-05-11"),
    "71ec545cc0b59b54f23f0b2b36e7014ed155ffbdc393135cc5680caca94bd781": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/schulz/25917.zip", "2013-04-04"),
    "1e30aba7f337c59e1e9c399645f9c4fe758f67a7878bc1a7fab6d9097cecc64b": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/schulz/55660.zip", "2016-05-06"),
    "6c398867f35b4ad9ddf7a7b0bc838b80ae612af088499a336a90329fd90c0a68": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/schulz/73638.zip", "2018-05-02"),
    "3d012ec18dcf589bed871444ac23f56f8ff9d6009440300b8bfa47416c49d64d": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/schulz/ipe_age_20181204.pdf", "2018-12-04"),
    "61870ae0bd403a1418b458e3c768b94fa6028fec6d3a59e1198338e899bbc0ed": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/schulz/81565.zip", "2019-03-27"),
    "16dae2fe731c0ddb355e5ff5932a5918179f0c0b55a38c9eef9dd20dcbe9f952": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/schulz/82129.zip", "2019-04-10"),
    "9803351646da195bc4f4a71f96a7226b62f3d0161363f70b7b9fd297290f648a": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/schulz/91218.zip", "2020-02-27"),
    "4ca11b431eb21aa98f813a3c18086ca600f234f5eb0dcec0c51a8641fccbca0a": ("data/raw/cvm/itr/itr_cia_aberta_2020.zip", "2020-05-27"),
    "8fb97d1887aed1e1e2d85e54cb133baf9f65b9f46f60fa8720f09c1f7a74362e": ("data/raw/cvm/dfp/dfp_cia_aberta_2020.zip", "2021-03-10"),
    "c8723d5ccd4a6e99e9bc1566f2a558139cee1c2d96e4b940c4bcbedcb46a173a": ("data/research/round3/raw/itr_cia_aberta_2021.zip", "2021-07-27"),
    "64b8693b709538a0357c5179ae02231cb380d0000956ee57a873a21d4efda2e4": ("data/research/round3/raw/dfp_cia_aberta_2021.zip", "2022-03-10"),
    "8ab94bda61aafbe74a48187eb579aa48b034d6e8cbd3db1620c8de1611fddb41": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/schulz/113893.zip", "2022-04-22"),
    "f12fabc4842f57f894e339f0e8d8d7a7d5beffecff3cc752b1fdf2d2028ba604": ("data/research/round3/raw/itr_cia_aberta_2022.zip", "2022-11-09"),
    "0938723d8459507c8d31ce84cdc958b175ea019249d437145975f2bd22543932": ("data/research/round3/raw/dfp_cia_aberta_2022.zip", "2023-02-15"),
    "44e00d81aba47d2a4872f88811d8724d987c91a9e497fc177ba2ba5f3a24abcf": ("data/raw/cvm/itr/itr_cia_aberta_2023.zip", "2023-05-11"),
    "d7ecbeb48b132d9e7480236d410d3587f4bd15efdf738e0b857647e178d3a261": ("data/raw/cvm/dfp/dfp_cia_aberta_2023.zip", "2024-02-27"),
    "5082a00a99a2779e2d61e5bfc6c70393d4c6b321468bd54843b71be90b627719": ("data/research/round3/raw/itr_cia_aberta_2024.zip", "2024-05-09"),
    "0dd854dc8766f0c6d13d876316e3583a14779388c3ba214e276b057cef43f0bb": ("data/research/round3/raw/dfp_cia_aberta_2024.zip", "2025-03-21"),
    "1eecb6aeccf0333bd8cdf67ea98ee23a4f484dc772b4eed2ccbf12e517b36386": ("data/research/round3/raw/itr_cia_aberta_2025.zip", "2025-05-15"),
    "37b26bb7ee8354f3f25abb66ae00a75bc98115cce5c5dcf6decce0990b1e520e": ("data/research/round3/raw/dfp_cia_aberta_2025.zip", "2026-03-19"),
    "8d055a5ab316a47dba67d306ab4742b643810b14beb783192c3ed5edb329c23b": ("data/raw/cvm/itr/itr_cia_aberta_2026.zip", "2026-05-14"),
    "73bd0d5dfbd1fa93ea3dadb61cd9b692fa139e6b61afc1693443fe7a05d1fd23": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/tcno/56541.zip", "2016-05-13"),
    "59f377d676bb286d6d0337893d15206acd1eb552a80fa4be06df1c5e3f64154a": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/tcno/59104.zip", "2016-08-12"),
    "eab0bc6b5b542bb630b0c3b264f6dd894a7cbc3c08b55b4f7b08cd6ba90aeb21": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/tcno/64252.zip", "2017-04-12"),
    "a3a87c57ca155b6cb201bf10739522449fd1e52899c04c353ea8c2e18e8b694c": ("data/audits/v17_20261030/curadoria/capitalizacao/fontes/tcno/79326.zip", "2018-11-14"),
}


def decisions():
    d = pl.read_csv(DECISIONS, infer_schema_length=0).filter(pl.col("decisao") == "corrigir")
    got = dict(d.group_by("ticker").len().iter_rows())
    if got != EXPECTED:
        raise SystemExit(f"linhas `corrigir` por ticker diferentes das esperadas: {got}")
    rules = dict(d.group_by("regra").len().iter_rows())
    if rules != EXPECTED_RULES:
        raise SystemExit(f"linhas `corrigir` por regra diferentes das esperadas: {rules}")
    if d.filter(pl.col("formacao_de") != pl.col("formacao_ate")).height or d.filter(pl.col("linhas_base") != "1").height:
        raise SystemExit("linha `corrigir` com mais de uma formação")
    if d.select("company_id", "formacao_de").is_duplicated().any():
        raise SystemExit("formação corrigida duas vezes")
    unknown = sorted(set(d["sha256"]) - set(EVIDENCE))
    if unknown:
        raise SystemExit(f"sha256 fora de EVIDENCE: {unknown}")
    return d.with_columns(pl.col("formacao_de").str.slice(0, 7).alias("ano_mes"), pl.col("me_atual").cast(pl.Float64), pl.col("me_proposto").cast(pl.Float64))


def check_evidence():
    """A file that exists must have its registered sha256; absent files (fontes/ is outside git) are listed."""
    absent = []
    for sha, (path, _) in EVIDENCE.items():
        p = ROOT / path
        if not p.exists():
            absent.append(path)
        elif compute_file_sha256(p) != sha:
            raise SystemExit(f"documento diferente do registrado: {path}")
    return absent


def check_rows(d, cap):
    """Every correction must meet its monthly row: one row, the value it says it replaces, a document delivered by the date of the value."""
    m = cap.filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", pl.col("d"), pl.col("me_documental").alias("_me"), "mktcap_serie_v2")
    j = d.join(m, on=["company_id", "ano_mes"], how="left")
    if j.height != d.height:
        raise SystemExit("linha mensal repetida na capitalização")
    for r in j.iter_rows(named=True):
        tag = f"{r['ticker']} {r['formacao_de']}"
        if r["_me"] is None:
            raise SystemExit(f"correção sem valor na linha mensal: {tag}")
        if abs(r["_me"] / r["me_atual"] - 1) > TOL:
            raise SystemExit(f"correção não casa: {tag}: {r['_me']} na capitalização contra {r['me_atual']} na decisão")
        if abs(r["me_proposto"] / r["_me"] - 1) <= TOL:
            raise SystemExit(f"correção sem efeito: {tag}")
        available = date.fromisoformat(r["disponibilidade"])
        if available > r["d"] or available > date.fromisoformat(r["formacao_de"]):
            raise SystemExit(f"documento depois da data: {tag}: entregue em {available}, valor de {r['d']}")
        path, delivered = EVIDENCE[r["sha256"]]
        if OPEN_CVM not in path and delivered != r["disponibilidade"]:
            raise SystemExit(f"entrega diferente da de EVIDENCE: {tag}")
    return j


def apply(cap, j):
    """me_documental replaced on the monthly rows of the decisions, the previous value and the rule in the record columns."""
    fixes = j.select("company_id", "ano_mes", pl.lit("mensal").alias("finalidade"), pl.col("me_proposto").alias("_novo"), pl.col("regra").alias("_regra"))
    out = cap.join(fixes, on=KEY, how="left", maintain_order="left")
    hit = pl.col("_novo").is_not_null()
    out = out.with_columns(pl.when(hit).then(pl.col("_novo")).otherwise(pl.col("me_documental")).alias("me_documental"),
                           pl.when(hit).then(pl.col("me_documental")).alias("me_documental_antes_v17"), pl.col("_regra").alias("correcao_v17"))
    return out.select(cap.columns + RECORD_COLUMNS)


def base_rows(j):
    """The rows of the base v16.2 that read a corrected month (the formation joins company and month of formation_date)."""
    b = pl.read_parquet(BASE, columns=["company_id", "formation_date", "market_value", "complete_mercado"]).with_columns(
        pl.col("formation_date").cast(pl.Date).cast(pl.String).alias("formacao_de"))
    hit = b.join(j.select("company_id", "formacao_de", "me_atual", "ticker"), on=["company_id", "formacao_de"], how="inner")
    wrong = hit.filter((pl.col("market_value") / pl.col("me_atual") - 1).abs() > TOL)
    if wrong.height:
        raise SystemExit(f"me_atual diferente do market_value da base v16.2: {wrong.select('ticker', 'formacao_de').rows()[:5]}")
    found = {"linhas": hit.height, "mercado": int(hit["complete_mercado"].sum())}
    if found != EXPECTED_BASE:
        raise SystemExit(f"linhas da base alcançadas: {found}, esperadas {EXPECTED_BASE}")
    return found


def build():
    if compute_file_sha256(SRC) != SRC_SHA256:
        raise SystemExit("origem diferente da capitalização v15.3 registrada (sha256)")
    if json.loads((V153 / "manifest.json").read_text("utf8"))["saida_sha256"][SRC.name] != SRC_SHA256:
        raise SystemExit("sha256 da origem diferente do manifesto da v15.3")
    cap = pl.read_parquet(SRC)
    if cap.select(KEY).is_duplicated().any():
        raise SystemExit("chave repetida na origem")
    d = decisions()
    absent = check_evidence()
    j = check_rows(d, cap)
    out = apply(cap, j)
    if out.height != cap.height or out.select(cap.columns).schema != cap.schema:
        raise SystemExit("esquema ou número de linhas alterado")
    if not out.select(KEY).equals(cap.select(KEY)):
        raise SystemExit("ordem das linhas alterada")
    mask = out["correcao_v17"].is_not_null()
    if int(mask.sum()) != d.height:
        raise SystemExit(f"linhas alteradas: {int(mask.sum())}, esperadas {d.height}")
    if not out.filter(~mask).select(cap.columns).equals(cap.filter(~mask)):
        raise SystemExit("linha fora das correções alterada")
    changed = [c for c in cap.columns if not out.filter(mask)[c].equals(cap.filter(mask)[c])]
    if changed != ["me_documental"]:
        raise SystemExit(f"colunas alteradas fora de me_documental: {changed}")
    rows = j.sort("company_id", "ano_mes").select(
        "company_id", "ano_mes", pl.lit("todas").alias("classe"), pl.col("regra").alias("tipo"), (pl.col("me_proposto") / pl.col("me_atual")).alias("fator"),
        pl.lit(None, pl.Float64).alias("q_antes"), pl.lit(None, pl.Float64).alias("q_depois"), pl.col("me_atual").alias("me_antes_mes"),
        pl.col("me_proposto").alias("me_depois_mes"), "evidencia", pl.col("formacao_de").alias("formation_date"), "ticker", "sha256", "disponibilidade", "confianca")
    reached = base_rows(j)
    summary = {"linhas_alteradas": int(mask.sum()), "companhias": d["company_id"].n_unique(), "colunas_alteradas": changed, "colunas_de_registro": RECORD_COLUMNS,
               "por_ticker": dict(sorted(EXPECTED.items())), "por_regra": dict(sorted(EXPECTED_RULES.items())), "base_v16_2_alcancada": reached,
               "razao_me_novo_atual": {"min": float(rows["fator"].min()), "max": float(rows["fator"].max())}, "evidencias_ausentes": absent}
    return cap, out, rows, summary


def main():
    cap, out, rows, summary = build()
    csv_text = rows.write_csv()
    present = [p.exists() for p in (OUT, CSV, MANIFEST)]
    if any(present):
        if not all(present):
            raise SystemExit("saídas incompletas na pasta: apagar e rodar de novo, conferindo o motivo")
        if not (pl.read_parquet(OUT).equals(out) and CSV.read_text("utf8") == csv_text):
            raise SystemExit("saídas existentes com conteúdo diferente do recalculado: recusado, nada gravado")
        print(json.dumps({"saidas": "existentes e idênticas ao recalculado; nada gravado", **summary}, ensure_ascii=False, indent=1, default=str))
        return
    out.write_parquet(OUT, compression="zstd")
    CSV.write_text(csv_text, encoding="utf8", newline="\n")
    manifest = {"origem": {SRC.relative_to(ROOT).as_posix(): compute_file_sha256(SRC)},
                "decisoes": {DECISIONS.relative_to(ROOT).as_posix(): compute_file_sha256(DECISIONS)},
                "base_conferida": {BASE.relative_to(ROOT).as_posix(): compute_file_sha256(BASE)}, **summary,
                "evidencias": {path: {"sha256": sha, "entrega": delivered} for sha, (path, delivered) in EVIDENCE.items()},
                "code_sha256": compute_file_sha256(Path(__file__)),
                "saida_sha256": {OUT.name: compute_file_sha256(OUT), CSV.name: compute_file_sha256(CSV)},
                "nota": "conteúdo reproduzível; os bytes do parquet mudam a cada gravação (a conferência de uma nova execução é pelo conteúdo)"}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("origem", "evidencias")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
