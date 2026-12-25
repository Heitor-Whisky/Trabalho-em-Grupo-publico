"""Versão 1 dos ITR/DFP reapresentados: o número que o mercado conhecia entre a entrega original e a reapresentação (achado A2 do estresse de
08/12/2026; decisão do pesquisador de 08/12/2026, cartão: "entre a versão 1 e a reapresentação vale o número da versão 1").

Mecanismo. Quando uma companhia reapresenta um ITR ou uma DFP, os dados abertos da CVM guardam só a última versão. Sem a versão 1, a leitura PIT
conhecia o período na data da reapresentação e já com os números corrigidos (Copel 1T19 em 17/12/2020; WEG 1T18 em 05/11/2018). O RAD da CVM serve
cada entrega; as 309 versões 1 e as 87 versões intermediárias desses documentos foram baixadas em 08/12/2026, com sha256
(versionado/audits/rad_versao1_20261208/pc). Aqui elas viram documentos novos de uma rodada, pelo mesmo caminho de uma safra (marketdata/live/vintage.py):
pasta liberada, projeção de cada etapa, anexação às contas candidatas e às listas de documentos, controles. A regra é igual para todas as companhias:
da entrega de cada versão até a entrega da seguinte vale o número dela.

Passos, cada um com causa no recibo para o que fica de fora:

1. ``records``: a lista e o índice do download; cada pacote é conferido pelo sha256 registrado quando foi baixado, e lido como dado não confiável
   (zipfile e xml.etree, nada é extraído nem executado: marketdata/sources/cvm/rad_versions.py).
2. ``canonical``: o pacote no esquema das linhas liberadas, pelo tratamento dos dados abertos (AccountingTreatment), como fazia a montagem da v15
   (versionado/research/rad_versoes_20261024/montar_versoes.py): as janelas que terminam na data de referência (ÚLTIMO) e as comparativas de até
   um ano antes (PENÚLTIMO); a data de entrega da versão é a do RAD; a origem aponta o pacote pelo nome e pelo sha256, nunca por caminho local.
3. Conferências, por versão (``check``):
   - ``conferencia_seis_contas``: as seis contas que a medição do PC leu com outro leitor (regex sobre os bytes; versoes_comparadas.csv) têm de sair
     iguais daqui (ativo, caixa, PL, receita, EBIT e lucro, no escopo da medição). Sem isso a leitura do pacote não está provada e a versão fica fora;
   - ``versao_sem_demonstracao_consolidada``: a versão guardada tem demonstração consolidada e esta não (003190 DFP 2012 e ITR 1T13, 027626 ITR 3T24).
     Valor sem documento não entra: o documento fica como estava, conhecido na reapresentação, até haver regra para ele;
   - escala do pacote: quando o pacote declara uma escala mil vezes diferente da guardada e os números escritos são iguais aos da guardada em ao menos
     metade das linhas comuns diferentes de zero, o rótulo do pacote está errado e vale a escala da guardada (decisão do pesquisador, 14/12/2026; 55
     versões na prova de 13/12, quase todas do formato antigo, cujo formulário diz unidade). O recibo marca ``escala_corrigida``;
   - ``escala_sem_prova``: a escala declarada difere da guardada e nenhuma das duas provas (números escritos iguais, ou valores mil vezes fora, em ao
     menos metade das linhas comuns) a alcança: a versão poderia ficar mil vezes fora até a reapresentação (condição 3 da revisão independente do PR 89);
   - ``escala_trocada``: a regra da v15 (preparar_v15.scale_off_versions): contra a versão seguinte do mesmo documento que fica, ao menos metade das
     linhas comuns diferentes de zero está a exatamente 1.000 vezes. A versão entraria com valores mil vezes fora até a reapresentação; fica fora, e a
     reapresentação continua a observação do período, como nas 283 versões da v15.1. Aplicada até nada mudar;
   - ``sem_versao_guardada``: a versão guardada do documento não está na lista reapresentada da rodada, ou não tem linhas liberadas; sem ela não há
     contra o que conferir;
   - ``fora_da_selecao``: a companhia não está na seleção da rodada;
   - ``ja_na_rodada``, ``retirada_antes``: a versão já é documento da rodada, ou já foi lida e retirada antes (versoes_fora.json, curadoria, escala
     trocada da v15): fica como está.
4. ``point_in_time``: a seleção de versões da v15.1 (marketdata/sources/cvm/version_selection.py), igual à das versões que já estão na rodada:
   a versão substituída até a primeira formação depois da própria entrega e a versão com trimestre provado errado pela versão seguinte não entram na
   lista PIT; a lista reapresentada recebe todas. As contas candidatas recebem todas, como na v16.
5. ``cloned_rules`` e ``cloned_metadata``: a regra curada (de controle ou de metadados) da versão guardada vale para a versão nova quando a linha é a
   mesma (demonstração, escopo, conta, janela, ordem, moeda e escala) e o valor bruto é o mesmo: é o mesmo erro da fonte. A cópia aponta a regra de
   origem (``cloned_from``). A regra de metadados cuja prova é a receita do próprio documento vale, na cópia, desde a entrega da versão nova
   (``_own_evidence_date``). Linha com outro valor não recebe a regra e passa pelos controles como qualquer linha. As regras de controle copiadas
   ficam em ``COPIED``, ao lado dos controles da rodada, e as safras seguintes as somam ao catálogo (vintage.release_catalog); as de metadados vão numa
   cópia do catálogo de metadados nas entradas, que as configurações passam a ler.

Constantes da regra em versionado/live/versao1.json (versão, decisão, início das formações); os insumos pelo nome em config/insumos.json (rad_versao1).
Uso: ``python -m marketdata atualizar preparar <rotulo> --versao1 --a-partir <rodada anterior> --quebras-receita``.
"""
from __future__ import annotations

import copy
import csv
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.utils.files import atomic_write_parquet

RULE = Path("versionado/live/versao1.json")
COPIED = "regras_copiadas_versao1.json"  # the control rules copied to the new versions, next to the controls of a run (vintage.FIRST_VERSION_RULES)
METADATA_COPY = "metadados_versao1.json"
COMPARATIVE_DAYS = 400  # a comparative window ends one year before the reference; the third year of the old DFPs stays out (montar_versoes.py)
MATCH = ["company_id", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order"]
SIX = {"ativo_total": ("BPA", "1"), "caixa": ("BPA", "1.01.01"), "pl": ("BPP", "2.03"), "receita": ("DRE", "3.01"), "ebit": ("DRE", "3.05"),
       "lucro": ("DRE", "3.11")}
CONSOLIDATED = ("BPA", "BPP", "DRE")
LIST_FIELDS = ("id_rad", "company_id", "cnpj14", "tipo_doc", "data_referencia", "versao", "versao_guardada", "data_entrega")
STORED_COLUMNS = ["canonical_id", "company_id", "cd_cvm", "cnpj", "document_id", "document_type", "reference_date", "filing_version", "filing_date",
                  "statement_type", "consolidated", "account_code", "start_date", "end_date", "exercise_order", "equity_column", "currency", "scale",
                  "value_original_canonical", "analytic_value"]
CAUSES = ("fora_da_selecao", "ja_na_rodada", "retirada_antes", "sem_versao_guardada", "conferencia_seis_contas", "versao_sem_demonstracao_consolidada", "escala_trocada",
          "escala_sem_prova")


class FirstVersionError(ValueError):
    """Insumo da versão 1 que não prova o que traz."""


def settings(root: Path) -> dict:
    path = Path(root) / RULE
    data = json.loads(path.read_text("utf8"))
    for field in ("versao", "data", "decisao", "inicio_formacoes"):
        if not data.get(field):
            raise FirstVersionError(f"{RULE}: falta {field}")
    date.fromisoformat(data["data"])
    date.fromisoformat(data["inicio_formacoes"])
    return data


def _csv(path: Path) -> list:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def records(lista: Path, indice: Path, folder: Path) -> list:
    """One dict per version of ``lista`` with its package file and the sha256 the download recorded (``indice``), sorted by type, reference, company and version."""
    index = {r["id_rad"]: r for r in _csv(indice)}
    out, seen = [], set()
    for row in _csv(lista):
        missing = [f for f in LIST_FIELDS if not row.get(f)]
        if missing:
            raise FirstVersionError(f"{Path(lista).name}: {row.get('id_rad')}: faltam {missing}")
        got = index.get(row["id_rad"])
        if got is None or got.get("status") != "ok" or not got.get("sha256"):
            raise FirstVersionError(f"{row['id_rad']}: pacote sem download ok no índice")
        if row["id_rad"] in seen:
            raise FirstVersionError(f"{row['id_rad']}: versão repetida na lista")
        seen.add(row["id_rad"])
        date.fromisoformat(row["data_entrega"][:10])
        if int(row["versao"]) >= int(row["versao_guardada"]):
            raise FirstVersionError(f"{row['id_rad']}: versão {row['versao']} não é anterior à guardada ({row['versao_guardada']})")
        out.append({"document_id": str(int(row["id_rad"])), "company_id": row["company_id"], "cnpj": row["cnpj14"], "document_type": row["tipo_doc"],
                    "reference_date": row["data_referencia"][:10], "filing_version": int(row["versao"]), "stored_version": int(row["versao_guardada"]),
                    "filing_date": row["data_entrega"][:10], "file": Path(folder) / got["arquivo"], "sha256": got["sha256"]})
    return sorted(out, key=lambda r: (r["document_type"], r["reference_date"], r["company_id"], r["filing_version"]))


def package(record: dict) -> bytes:
    """The package bytes, after the sha256 recorded at the download. Untrusted data: only read."""
    from marketdata.sources.cvm import rad_versions as rv

    content = Path(record["file"]).read_bytes()
    if rv.sha256(content) != record["sha256"]:
        raise FirstVersionError(f"{record['document_id']}: pacote diferente do que o download registrou")
    return content


def raw_rows(parsed: dict, record: dict, cd_cvm: str, source_name: str) -> list:
    """One version's parse as the raw frame of the CVM parser (the columns AccountingTreatment reads), as montar_versoes.raw_rows did."""
    ref = record["reference_date"]
    oldest = (date.fromisoformat(ref) - timedelta(days=COMPARATIVE_DAYS)).isoformat()
    out = []
    for n, r in enumerate(parsed["rows"]):
        if r["end_date"] < oldest or r["end_date"] > ref:
            continue
        out.append({"company_id": record["company_id"], "cd_cvm": cd_cvm, "cnpj": record["cnpj"], "document_id": record["document_id"],
                    "document_type": record["document_type"], "period_type": "ANNUAL" if record["document_type"] == "DFP" else "QUARTERLY",
                    "reference_date": ref, "filing_version": record["filing_version"], "statement_type": r["statement_type"],
                    "consolidated": r["consolidated"], "account_code": r["account_code"], "start_date": r["start_date"], "end_date": r["end_date"],
                    "exercise_order": "ÚLTIMO" if r["end_date"] == ref else "PENÚLTIMO", "equity_column": None, "currency": "REAL",
                    "scale": parsed["scale"], "account_name": r["account_name"], "fixed_account": None, "filing_date": record["filing_date"],
                    "source_file": f"rad/{Path(record['file']).name}", "source_sha256": record["sha256"], "source_csv": source_name, "source_row": n,
                    "value_original_text": format(r["value"], "f")})
    return out


def canonical(content: bytes, record: dict, cd_cvm: str, scale: Optional[str] = None) -> pl.DataFrame:
    """The canonical rows of one version (AccountingTreatment), in the columns of a vintage's released rows. ``scale`` replaces the scale the package declares
    (stored_scale)."""
    import io
    import zipfile

    from marketdata.services.accounting_treatment import AccountingTreatment
    from marketdata.sources.cvm import rad_versions as rv

    reduced = rv.reduce_package(content)
    parsed = rv.parse_package(reduced)
    names = zipfile.ZipFile(io.BytesIO(reduced)).namelist()
    source = next((n for n in names if rv.NEW_XML.search(n)), "InfoFinaDFin.xml")
    rows = raw_rows(parsed | ({"scale": scale} if scale else {}), record, cd_cvm, source)
    if not rows:
        return pl.DataFrame()
    frame = pl.DataFrame(rows, schema_overrides={"filing_version": pl.Int32, "source_row": pl.Int64, "start_date": pl.String, "equity_column": pl.String,
                                                 "fixed_account": pl.String, "cd_cvm": pl.String}, infer_schema_length=None)
    return AccountingTreatment().transform(frame)["canonical"]


def stored_rows(paths: list, companies: list) -> pl.DataFrame:
    """The released rows of every version of the companies' documents (the accounting_released of v17, marketdata/live/update.py RELEASED, and the
    released rows of later vintages), without the DMPL, one row per canonical_id."""
    frames = []
    for path in paths:
        lazy = pl.scan_parquet(path)
        names = lazy.collect_schema().names()
        lazy = lazy.filter(pl.col("company_id").is_in(companies) & pl.col("equity_column").fill_null("").eq("")
                           & pl.col("statement_type").is_in(["BPA", "BPP", "DRE", "DRA", "DFC_MD", "DFC_MI", "DVA"]))
        frames.append(lazy.select([pl.col(c) if c in names else pl.lit(None).alias(c) for c in STORED_COLUMNS]).collect()
                      .with_columns(pl.col("document_id").cast(pl.String), pl.col("cd_cvm").cast(pl.String), pl.col("filing_version").cast(pl.Int64)))
    if not frames:
        return pl.DataFrame()
    return pl.concat(frames, how="vertical_relaxed").unique("canonical_id", keep="first", maintain_order=True)


def six_accounts(frame: pl.DataFrame, consolidated: bool, reference: str) -> dict:
    """{account: raw value} of the current period: the balance at the reference, the income statement year to date (the window ending at the reference
    with the earliest start)."""
    out = {}
    current = frame.filter((pl.col("consolidated") == consolidated) & (pl.col("end_date") == reference) & (pl.col("exercise_order") == "ÚLTIMO"))
    for name, (statement, code) in SIX.items():
        rows = current.filter((pl.col("statement_type") == statement) & (pl.col("account_code") == code) & pl.col("value_original_canonical").is_not_null())
        if statement == "DRE" and rows.height:
            rows = rows.sort("start_date").head(1)
        if rows.height:
            out[name] = Decimal(str(rows["value_original_canonical"][0]))
    return out


def measured(row: dict) -> dict:
    """{account: value} that the PC's comparison read from the same package with another reader (versoes_comparadas.csv)."""
    return {name: Decimal(row[f"{name}_v1"]) for name in SIX if row.get(f"{name}_v1") not in (None, "", "nan")}


def six_accounts_agree(built: dict, pc: dict) -> list:
    """The accounts in which the two readers of the same package disagree; empty when they agree."""
    out = []
    for name in sorted(set(built) | set(pc)):
        a, b = built.get(name), pc.get(name)
        if a is None or b is None or abs(a - b) > Decimal("1e-6") * max(Decimal(1), abs(b)):
            out.append({"conta": name, "aqui": None if a is None else str(a), "pc": None if b is None else str(b)})
    return out


def has_consolidated(frame: pl.DataFrame) -> bool:
    if frame.is_empty():
        return False
    rows = frame.filter(pl.col("consolidated") & pl.col("statement_type").is_in(CONSOLIDATED) & (pl.col("exercise_order") == "ÚLTIMO"))
    return bool(rows.filter(pl.col("value_original_canonical").cast(pl.Float64) != 0).height)


def stored_scale(frame: pl.DataFrame, rows: pl.DataFrame) -> Optional[dict]:
    """The scale of the stored version (``rows``) when the package of the new one (``frame``) declares another, 1000 times apart, and the written figures are
    the same in at least half of the common non-zero lines (decision of the researcher, 14/12/2026): the package's label is wrong, not the figure. None
    otherwise, and the version keeps its declared scale (the rule of the swapped scale then decides)."""
    lines = ["statement_type", "consolidated", "account_code", "start_date", "end_date", "exercise_order"]
    declared, kept = set(frame["scale"].unique().to_list()), set(rows["scale"].unique().to_list())
    if len(declared) != 1 or len(kept) != 1 or declared == kept or {*declared, *kept} not in ({"UNIDADE", "MIL"}, {"MIL", "MILHAO"}):
        return None

    def shaped(f, name):
        return f.select([pl.col(c).cast(pl.String) for c in lines] + [pl.col("value_original_canonical").cast(pl.Float64).alias(name)])
    j = shaped(frame, "nova").join(shaped(rows, "guardada"), on=lines, how="inner", nulls_equal=True).filter((pl.col("nova") != 0) | (pl.col("guardada") != 0))
    same = j.filter((pl.col("nova") - pl.col("guardada")).abs() < 1e-6).height
    if not j.height or same * 2 < j.height:
        return None
    return {"escala_declarada": next(iter(declared)), "escala_da_guardada": next(iter(kept)), "linhas_comuns": j.height, "iguais": same}


def scale_off_versions(new: pl.DataFrame, stored: pl.DataFrame) -> dict:
    """preparar_v15.scale_off_versions over the new versions (``new``) and every stored version of the same documents (``stored``): versions whose figures are
    1000 times off the next version of the same document that stays, in at least half of the common non-zero lines. Applied until nothing changes.
    Returns {document_id: (scale, next scale, common lines, lines 1000 times apart)}."""
    keys = ["company_id", "document_type", "reference_date"]
    lines = ["statement_type", "consolidated", "account_code", "start_date", "end_date", "exercise_order"]
    cols = keys + ["document_id", "filing_version", "scale"] + lines + ["analytic_value"]

    def shaped(frame):
        return frame.select(cols).with_columns(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64),
                                               pl.col("analytic_value").cast(pl.Float64), pl.col("consolidated").cast(pl.Boolean))
    docs = new.select(keys).unique()
    every = pl.concat([shaped(new), shaped(stored.join(docs, on=keys, how="semi"))], how="vertical_relaxed").unique()
    every = every.filter(pl.col("analytic_value") != 0)
    versions = every.select(keys + ["filing_version", "document_id", "scale"]).unique(keys + ["filing_version"]).sort(keys + ["filing_version"])
    new_ids = sorted(set(new["document_id"].cast(pl.String).to_list()))
    b = every.select(keys + [pl.col("filing_version").alias("next_version")] + lines
                     + [pl.col("analytic_value").alias("next_value"), pl.col("scale").alias("next_scale")])
    ratio = pl.col("next_value") / pl.col("analytic_value")
    off = {}
    while True:
        staying = versions.filter(~pl.col("document_id").is_in(sorted(off)))
        mine = staying.with_columns(pl.col("filing_version").shift(-1).over(keys).alias("next_version")).filter(
            pl.col("document_id").is_in(new_ids) & pl.col("next_version").is_not_null())
        a = every.join(mine.select("document_id", "next_version"), on="document_id")
        j = a.join(b, on=keys + ["next_version"] + lines, how="inner", nulls_equal=True)
        s = j.group_by("document_id").agg(pl.len().alias("n"), (((ratio - 1000).abs() < 1e-6) | ((ratio - 0.001).abs() < 1e-9)).sum().alias("off"),
                                          pl.col("scale").first(), pl.col("next_scale").first())
        found = {r["document_id"]: (r["scale"], r["next_scale"], r["n"], r["off"])
                 for r in s.filter(pl.col("off") * 2 >= pl.col("n")).iter_rows(named=True) if r["document_id"] not in off}
        if not found:
            return off
        off.update(found)


def _same_lines(new: pl.DataFrame, source: pl.DataFrame) -> pl.DataFrame:
    """Rows of ``new`` with the same line (MATCH, type and reference) and the same raw value as a ``source`` row; the source's canonical_id comes as ``_from_canonical``
    and its document as ``_from``."""
    ident = MATCH + ["document_type", "reference_date"]
    s = source.select(ident + [pl.col("document_id").cast(pl.String).alias("_from"), pl.col("canonical_id").alias("_from_canonical"),
                               pl.col("value_original_canonical").cast(pl.Decimal(38, 10)).alias("_value")])
    n = new.select(ident + [pl.col("document_id").cast(pl.String), "filing_version", "canonical_id",
                            pl.col("value_original_canonical").cast(pl.Decimal(38, 10))])
    j = n.join(s, on=ident, how="inner", nulls_equal=True)
    return j.filter(pl.col("value_original_canonical") == pl.col("_value"))


def _clone(rule: dict, match: dict, tag: str) -> dict:
    c = copy.deepcopy(rule)
    c["rule_id"] = f"{rule['rule_id']}-{tag}"
    c["match"] = match
    c["cloned_from"] = rule["rule_id"]
    c["reason"] = rule["reason"] + " | versão 1 (A2): mesma linha e mesmo valor bruto numa versão anterior do mesmo documento (RAD); regra copiada."
    return c


def cloned_rules(rules: list, new: pl.DataFrame, stored_version: pl.DataFrame) -> list:
    """Control rules (accounting_controls.SELECTORS) of the stored versions copied to the rows of the new versions with the same line and raw value."""
    targets = {(str(r["match"]["document_id"]), int(r["match"]["filing_version"])) for r in rules}
    source = stored_version.filter(pl.struct(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64))
                                   .is_in([{"document_id": d, "filing_version": v} for d, v in sorted(targets)]))
    if source.is_empty() or new.is_empty():
        return []
    index = {}
    for row in _same_lines(new, source).iter_rows(named=True):
        index.setdefault((row["_from"],) + tuple(row[k] for k in MATCH), []).append(row)
    out = []
    for rule in rules:
        m = rule["match"]
        for row in index.get((str(m["document_id"]),) + tuple(m.get(k) for k in MATCH), []):
            match = m | {"document_id": row["document_id"], "filing_version": int(row["filing_version"])}
            if "canonical_id" in m:
                match["canonical_id"] = row["canonical_id"]
            out.append(_clone(rule, match, f"V1RAD{row['document_id']}"))
    ids = [r["rule_id"] for r in out]
    if len(ids) != len(set(ids)) or set(ids) & {r["rule_id"] for r in rules}:
        raise FirstVersionError("regra copiada com o id de outra regra")
    return out


def _own_evidence_date(rule: dict, target: str, consolidated: bool, filed: dict, values: dict) -> Optional[str]:
    """The date the evidence of a copied metadata rule was public in the version it is copied to, or None when it stays the rule's own. Only for the evidence E2 of
    docs/DOCUMENTARY_METADATA.md, which is the document's own revenue against the nine months of an earlier ITR: when the rule is dated by the filing of its own document (the
    stored version) and the first version carries the same revenue in the same line (``values``: document and scope -> revenue of the shared lines, in reais), it proved the same on its own
    filing, or on the ITR's if later."""
    try:
        evidence = json.loads(rule["source"]["locator"])
        nine_months, revenue = evidence["nine_months_document"], Decimal(evidence["revenue_window"])
    except (KeyError, TypeError, ValueError):
        return None
    source = rule["match"]["document_key"].split("|")[-1]
    dates = [filed.get(target), filed.get(nine_months.split("|")[-1])]
    if rule["evidence_available_date"] != filed.get(source) or None in dates or revenue not in values.get((target, consolidated), ()):
        return None
    return max(dates)


def cloned_metadata(rules: list, new: pl.DataFrame, stored_version: pl.DataFrame, filed: Optional[dict] = None) -> list:
    """Metadata rules (documentary_metadata.SELECTORS, by canonical_id) of the stored versions copied to the new versions' rows with the same line and raw value. ``filed``
    ({document_id: filing date}): a copy whose evidence is the document itself is dated by its own filing (_own_evidence_date)."""
    by_canonical = {}
    for rule in rules:
        by_canonical.setdefault(rule["match"]["canonical_id"], []).append(rule)
    source = stored_version.filter(pl.col("canonical_id").is_in(sorted(by_canonical)))
    if source.is_empty() or new.is_empty():
        return []
    out, values = [], {}
    shared = list(_same_lines(new, source).iter_rows(named=True))
    for row in shared:
        if row["statement_type"] == "DRE" and row["account_code"] == "3.01":
            values.setdefault((row["document_id"], row["consolidated"]), set()).add(row["value_original_canonical"] * {"MIL": 1000, "MILHAO": 1000000}.get(row["scale"], 1))
    for row in shared:
        for rule in by_canonical[row["_from_canonical"]]:
            key = rule["match"]["document_key"].split("|")
            match = rule["match"] | {"canonical_id": row["canonical_id"], "filing_version": int(row["filing_version"]),
                                     "document_key": "|".join(key[:3] + [str(row["filing_version"]), row["document_id"]])}
            copy_ = _clone(rule, match, f"V1RAD{row['document_id']}")
            if since := _own_evidence_date(rule, row["document_id"], row["consolidated"], filed or {}, values):
                copy_["evidence_available_date"] = since
                copy_["reason"] += " A prova é a receita do próprio documento contra a dos nove meses, e a versão 1 já a trazia: vale desde a entrega dela."
            out.append(copy_)
    return out


def point_in_time(documents: pl.DataFrame, new_keys: list, lines: pl.DataFrame, start: str) -> dict:
    """{document_key: cause} of the new versions the point-in-time list leaves out by the version selection of v15.1: superseded before the first formation
    after their own filing (``substituida_antes_da_formacao``), or with a quarter the next version proves wrong (``trimestre_provado_errado``)."""
    from marketdata.sources.cvm import version_selection as vs

    last = max(documents["filing_date"].cast(pl.String).str.slice(0, 10).to_list())
    calendar = vs.formation_calendar(start, (date.fromisoformat(last) + timedelta(days=366)).isoformat())
    out = {}
    superseded = vs.superseded_before_first_formation(documents, calendar)
    for key in superseded.filter(pl.col("document_key").is_in(new_keys))["document_key"].to_list():
        out[key] = "substituida_antes_da_formacao"
    remaining = [k for k in new_keys if k not in out]
    if remaining and not lines.is_empty():
        for key in vs.self_evident_quarter_errors(documents, lines, remaining)["document_key"].unique().to_list():
            out[key] = "trimestre_provado_errado"
    return out


def income_lines(frame: pl.DataFrame) -> pl.DataFrame:
    """The income statement lines of the current period for self_evident_quarter_errors (value in reais, unit of the document's scale)."""
    from marketdata.services.quarterly_research import document_key_expr

    if frame.is_empty():
        return pl.DataFrame()
    return (frame.filter((pl.col("statement_type") == "DRE") & (pl.col("exercise_order") == "ÚLTIMO") & pl.col("analytic_value").is_not_null())
            .with_columns(pl.col("document_id").cast(pl.String), document_key_expr())
            .select("document_key", "consolidated", "account_code", "start_date", "end_date", pl.col("analytic_value").cast(pl.Float64).alias("value"),
                    pl.when(pl.col("scale") == "MIL").then(1000.0).otherwise(1.0).alias("unit")))


def assemble(records_: list, known: pl.DataFrame, restated: pl.DataFrame, stored: pl.DataFrame, measured_rows: dict, left_out: set) -> tuple:
    """(new rows by version, receipt by version) after the checks of the module docstring. ``known``: document_id of every version the run has (both
    lists); ``restated``: the restated list of documents (every version); ``stored``: stored_rows of the companies; ``measured_rows``: versoes_comparadas.csv
    by id_rad; ``left_out``: document_ids read and taken out before (versoes_fora, curation, the swapped-scale versions of v15)."""
    built, outcome, unproven = {}, {}, {}
    known_ids = set(known["document_id"].cast(pl.String).to_list())
    stored_ids = set(stored["document_id"].to_list()) if stored.height else set()
    for record in records_:
        doc = record["document_id"]
        if doc in known_ids:
            outcome[doc] = {"causa": "ja_na_rodada"}
            continue
        if doc in left_out or doc in stored_ids:
            outcome[doc] = {"causa": "retirada_antes"}
            continue
        surviving = restated.filter((pl.col("company_id") == record["company_id"]) & (pl.col("document_type") == record["document_type"])
                                    & (pl.col("reference_date").cast(pl.String).str.slice(0, 10) == record["reference_date"])
                                    & (pl.col("filing_version").cast(pl.Int64) == record["stored_version"]))
        if surviving.height != 1:
            outcome[doc] = {"causa": "sem_versao_guardada", "detalhe": f"{surviving.height} linhas na lista reapresentada"}
            continue
        surviving_id = str(surviving["document_id"][0])
        rows = stored.filter(pl.col("document_id") == surviving_id) if stored.height else stored
        if rows.is_empty():
            outcome[doc] = {"causa": "sem_versao_guardada", "detalhe": f"{surviving_id} sem linhas liberadas"}
            continue
        frame = canonical(package(record), record, record["company_id"].removeprefix("BR_CVM_"))
        pc = measured_rows.get(doc)
        if pc is None:
            outcome[doc] = {"causa": "conferencia_seis_contas", "detalhe": "versão fora da medição do PC"}
            continue
        disagree = six_accounts_agree(six_accounts(frame, pc["base"] == "con", record["reference_date"]) if frame.height else {}, measured(pc))
        if disagree:
            outcome[doc] = {"causa": "conferencia_seis_contas", "detalhe": disagree}
            continue
        if has_consolidated(rows) and not has_consolidated(frame):
            outcome[doc] = {"causa": "versao_sem_demonstracao_consolidada", "guardada": surviving_id}
            continue
        relabel = stored_scale(frame, rows)
        if not relabel and set(frame["scale"].unique().to_list()) != set(rows["scale"].unique().to_list()):
            unproven[doc] = (sorted(frame["scale"].unique().to_list()), sorted(rows["scale"].unique().to_list()))
        if relabel:
            frame = canonical(package(record), record, record["company_id"].removeprefix("BR_CVM_"), scale=relabel["escala_da_guardada"])
        built[doc] = frame
        outcome[doc] = {"guardada": surviving_id, "linhas": frame.height} | ({"escala_corrigida": relabel} if relabel else {})
    if built:
        new = pl.concat(list(built.values()), how="diagonal_relaxed")
        for doc, (scale, next_scale, n, k) in scale_off_versions(new, stored).items():
            built.pop(doc)
            outcome[doc] = {"causa": "escala_trocada", "escala": scale, "escala_seguinte": next_scale, "linhas_comuns": n, "linhas_x1000": k}
        for doc in [d for d in unproven if d in built]:  # neither proof reached half of the lines: the version could be 1000 times off until the restatement
            built.pop(doc)
            outcome[doc] = {"causa": "escala_sem_prova", "escala": unproven[doc][0], "escala_da_guardada": unproven[doc][1]}
    return built, outcome


def write_copied(inputs: Path, rules: list, earlier: list) -> Optional[Path]:
    """The copied control rules of this run (``rules``) after those of the earlier run (``earlier``), next to the controls in ``inputs``."""
    every = earlier + rules
    if not every:
        return None
    ids = [r["rule_id"] for r in every]
    if len(ids) != len(set(ids)):
        raise FirstVersionError("regra copiada repetida")
    path = Path(inputs) / COPIED
    path.write_text(json.dumps({"regra": "versao1", "rules": every}, ensure_ascii=False, indent=1), encoding="utf8")
    return path


def build(root: Path, runs: dict, controls: Path, allowance: dict, inputs: Path, work: Path, released: list, measured_path: Path, lista: Path, indice: Path,
          folder: Path) -> dict:
    """Writes to ``inputs`` the accounts, documents and controls of a run: those of the earlier run (``runs``, its run configurations {"pit": ..., "restated": ...})
    plus the first and intermediate versions of the RAD that pass the checks. ``released``: paths of the released rows of every stored version. Returns the receipt,
    with {old path: new path} under "trocas". The earlier files are not touched."""
    from marketdata.live import ingest, versions, vintage

    root, inputs, work = Path(root), Path(inputs), Path(work)
    rule = settings(root)
    all_records = records(lista, indice, folder)
    measured_rows = {str(int(r["id_rad"])): r for r in _csv(measured_path)}
    pit_documents = pl.read_parquet(runs["pit"]["documents"])
    restated = pl.read_parquet(runs["restated"]["documents"])
    known = pl.concat([pit_documents.select(pl.col("document_key").str.split("|").list.last().alias("document_id")),
                       restated.select(pl.col("document_key").str.split("|").list.last().alias("document_id"))])
    restated = restated.with_columns(pl.col("document_key").str.split("|").list.last().alias("document_id"))
    companies = sorted({r["company_id"] for r in all_records})
    stored = stored_rows(released, companies)
    left_out = set(versions.ids(root)) | set(ingest.CURATED_OUT)
    selected = set(pl.read_parquet(root / ingest.SELECTION)["company_id"].to_list())
    outside = {r["document_id"]: {"causa": "fora_da_selecao"} for r in all_records if r["company_id"] not in selected}
    built, outcome = assemble([r for r in all_records if r["document_id"] not in outside], known, restated, stored, measured_rows, left_out)
    outcome |= outside
    by_id = {r["document_id"]: r for r in all_records}
    receipt = {"regra": rule["versao"], "versoes_na_lista": len(all_records), "entram": len(built),
               "fora": {c: sorted(d for d, o in outcome.items() if o.get("causa") == c) for c in CAUSES},
               "por_versao": {d: o | {"versao": by_id[d]["filing_version"], "documento": f"{by_id[d]['company_id']}|{by_id[d]['document_type']}|{by_id[d]['reference_date']}"}
                              for d, o in sorted(outcome.items())},
               "linhas": {}, "trocas": {}}
    if not built:
        raise RuntimeError("nenhuma versão da lista passa nas conferências: nada a somar à rodada")
    frames = {}
    for doc, frame in built.items():
        record = by_id[doc]
        frames.setdefault(f"rad_{record['document_type'].lower()}_{record['reference_date'][:4]}", []).append(frame)
    frames = {name: pl.concat(parts, how="diagonal_relaxed") for name, parts in sorted(frames.items())}
    new = pl.concat(list(frames.values()), how="diagonal_relaxed")
    surviving_ids = sorted({o["guardada"] for o in outcome.values() if o.get("guardada") and not o.get("causa")})
    stored_version = stored.filter(pl.col("document_id").is_in(surviving_ids))
    # curated rules of the stored version: control rules (the release catalog and the earlier copies) and metadata rules
    catalog = vintage.release_catalog(root)
    earlier_copied = vintage.first_version_rules(controls)
    catalog = catalog | {"rules": catalog["rules"] + earlier_copied}
    rules = [r for r in catalog["rules"] if str(r["match"]["document_id"]) in set(surviving_ids)]
    control_copies = cloned_rules(rules, new, stored_version)
    receipt["regras_copiadas"] = {"controle": len(control_copies), "de_origem": sorted({r["cloned_from"] for r in control_copies})}
    from marketdata.utils.paths import localizar_textos

    # every stage configuration read with its paths where the files are now (data/ or versionado/) and written to the work folder: the projection reads these copies
    stage_settings = {stage["config"]: localizar_textos(json.loads(Path(stage["config"]).read_text("utf8")), root) for config in runs.values() for stage in config["stages"]}
    basic_stage = next(stage for stage in runs["pit"]["stages"] if stage["engine"] == "basic")
    basic_config = stage_settings[basic_stage["config"]]
    stage_configs = {}
    metadata_path = basic_config.get("documentary_metadata_catalog")
    metadata_copies = []
    if metadata_path:
        metadata = json.loads(Path(metadata_path).read_text("utf8"))
        filed = {d: str(day)[:10] for d, day in restated.select("document_id", "filing_date").iter_rows()} | {d: by_id[d]["filing_date"] for d in built}
        metadata_copies = cloned_metadata([r for r in metadata["rules"] if r["match"]["document_key"].split("|")[-1] in set(surviving_ids)], new, stored_version, filed)
        if metadata_copies:
            target = inputs / METADATA_COPY
            copied = metadata | {"version": f"{metadata['version']}+{rule['versao']}", "rules": metadata["rules"] + metadata_copies}
            target.write_text(json.dumps(copied, ensure_ascii=False, indent=1), encoding="utf8")
            from marketdata.services.documentary_metadata import DocumentaryMetadata

            DocumentaryMetadata(target)
            receipt["trocas"][metadata_path] = str(target)
    for n, (source, settings_) in enumerate(sorted(stage_settings.items())):  # the projection of the new documents reads the copied metadata rules too
        if metadata_copies and settings_.get("documentary_metadata_catalog") == metadata_path:
            settings_ = settings_ | {"documentary_metadata_catalog": str(inputs / METADATA_COPY)}
        path = work / "configuracoes" / f"{n:02d}_{Path(source).name}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings_, ensure_ascii=False), encoding="utf8")
        stage_configs[source] = str(path)
    receipt["regras_copiadas"]["metadados"] = len(metadata_copies)
    receipt["catalogo_de_metadados"] = {"lido": metadata_path, "copia": str(inputs / METADATA_COPY) if metadata_copies else None}
    # the version selection of v15.1 on the point-in-time list
    added_keys = (new.select("company_id", "document_type", "reference_date", "filing_version", pl.col("document_id").cast(pl.String)).unique()
                  .with_columns(pl.concat_str([pl.col(c).cast(pl.String) for c in ("company_id", "document_type", "reference_date", "filing_version", "document_id")],
                                              separator="|").alias("document_key")))
    every_version = pl.concat([restated.select("document_key", "company_id", "document_type", pl.col("reference_date").cast(pl.String),
                                               pl.col("filing_version").cast(pl.Int64), pl.col("filing_date").cast(pl.String)),
                               added_keys.join(pl.DataFrame([{"document_id": d, "filing_date": by_id[d]["filing_date"]} for d in built]), on="document_id")
                               .select("document_key", "company_id", "document_type", "reference_date", pl.col("filing_version").cast(pl.Int64), "filing_date")],
                              how="vertical_relaxed")
    lines = pl.concat([f for f in (income_lines(stored), income_lines(new)) if f.height], how="vertical_relaxed") if stored.height or new.height else pl.DataFrame()
    pit_out = point_in_time(every_version, added_keys["document_key"].to_list(), lines, rule["inicio_formacoes"])
    receipt["fora_da_lista_pit"] = dict(sorted(pit_out.items()))
    # the same path as a vintage: release folder, projection of each stage, appended candidates and documents, controls
    folder_ = ingest.write_release_folder(work / "liberado", frames, root)
    minority = ingest.minority_rows(list(frames.values()))
    new_documents = None
    for variant, config in runs.items():
        for stage in config["stages"]:
            projected = stage | {"config": stage_configs.get(stage["config"], stage["config"])}
            accounts, documents = ingest.project(folder_, projected, work / "projecao" / variant)
            if stage["engine"] == "basic":
                new_documents = documents if new_documents is None else new_documents
            source = Path(stage["accounts"])
            frame = ingest.append(source, ingest.with_minority(accounts, minority), f"{variant} {stage['name']}")
            atomic_write_parquet(inputs / source.name, frame)
            receipt["linhas"][f"{variant}_{stage['name']}"] = frame.height
            receipt["trocas"][str(source)] = str(inputs / source.name)
    missing = sorted(set(added_keys["document_key"].to_list()) - set(new_documents["document_key"].to_list()))
    if missing:
        raise RuntimeError(f"versões sem documento na projeção: {missing[:10]}")
    for variant, config in runs.items():
        source = Path(config["documents"])
        added = new_documents if variant != "pit" else new_documents.filter(~pl.col("document_key").is_in(sorted(pit_out)))
        receipt["linhas"][f"documentos_{variant}"] = vintage.appended_documents(source, added, inputs / source.name)
        receipt["trocas"][str(source)] = str(inputs / source.name)
    target = inputs / Path(controls).name
    receipt["linhas"]["controles"] = vintage.appended_controls(Path(controls), frames, catalog | {"rules": catalog["rules"] + control_copies}, basic_config,
                                                               allowance, target)
    receipt["trocas"][str(controls)] = str(target)
    copied_path = write_copied(inputs, control_copies, earlier_copied)
    receipt["regras_copiadas"]["arquivo"] = None if copied_path is None else copied_path.name
    ledger = Path(controls).parent / vintage.APPLIED_RULES  # the ledger of the curated rules the earlier controls were written with: unchanged
    if ledger.exists():
        (inputs / vintage.APPLIED_RULES).write_bytes(ledger.read_bytes())
    return receipt
