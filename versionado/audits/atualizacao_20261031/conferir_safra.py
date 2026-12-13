"""Bloco 4: uma safra vira as entradas de uma rodada, partindo do estado de 2026-07-31. O resultado é a v17 nos documentos que vieram dos ZIPs?

Executar da raiz: python data/audits/atualizacao_20261031/conferir_safra.py
Monta uma safra a partir dos ZIPs já guardados, sem baixar nada, com a data de corte da v17, e chama atualizar preparar --safra sobre o estado de corte.
O arquivo de controles não tem coluna de documento e `--ate` não o corta: aqui as linhas dos documentos retidos saem antes, como num estado real.
Os documentos dos pacotes do RAD ficam fora: não estão nos ZIPs, então a v17 tem 10 documentos a mais que esta reconstrução.

Contas e documentos têm de dar a v17. Nos controles o critério é outro: o conjunto de linhas da v17 é a soma das regras de cada versão desde a v12, e nenhum filtro o refaz.
Valem as linhas em comum idênticas e nenhuma linha com efeito de um lado só. O efeito de cada lado é lido no próprio lado: na v17, pelo treatment_timeline do arquivo de controles da v17,
que guarda as regras, restrições, avisos, valor e situação de cada estado; na safra, pelo que os controles refeitos dão. A leitura pela linha do tempo é conferida contra vintage.touched()
nas linhas refeitas, onde as duas existem. As linhas com efeito só na v17 contam nos documentos dos ZIPs; as dos pacotes do RAD saem em separado, porque a reconstrução não os tem.
Em 03/11/2026: 24 linhas com efeito só na v17, todas em 4 dos 10 pacotes do RAD (160180, 160195, 160648 e 160720), e nenhuma nos documentos dos ZIPs. Se uma linha sem efeito muda alguma célula, quem responde é conferir_safra_piloto.py.
Saída: conferencia_safra.json. Trabalho em C:/motor_execucoes/safra_20261031, vivo_corte_limpo e vivo_safra_prova.
"""
import json
import os
import shutil
from pathlib import Path

import polars as pl

from marketdata.live import ingest, update, vintage
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
WORK = Path("C:/motor_execucoes/safra_20261031")
V17 = ROOT / "data/audits/v17_20261030"
RAW = [ROOT / "data/research/round3/raw", ROOT / "data/raw/cvm/dfp", ROOT / "data/raw/cvm/itr"]
CUT = "2026-07-31"
SNAPSHOT = "2026-08-24"
START, PROOF = "corte_limpo", "safra_prova"
MINIMUM_GB = 10


def fake_vintage(names):
    """Uma safra de verdade tem esta forma: <tipo>/<arquivo> e o sha256 de cada um."""
    folder = WORK / "safra"
    files = {}
    for name in names:
        kind = name.split("_")[0]
        source = next(f / name for f in RAW if (f / name).exists())
        target = folder / kind / name
        target.parent.mkdir(parents=True, exist_ok=True)
        os.link(source, target)
        files[f"{kind}/{name}"] = compute_file_sha256(target)
    (folder / "manifest.json").write_text(json.dumps({"baixada_em": SNAPSHOT, "arquivos": files}, indent=1), encoding="utf8")
    return folder


STATE = pl.List(pl.Struct({"available_date": pl.String, "analytic_value": pl.String, "quality_status": pl.String, "control_restrictions": pl.List(pl.String),
                            "control_warnings": pl.List(pl.String), "applied_rule_ids": pl.List(pl.String)}))


def touched_by_timeline(frame):
    """vintage.touched() read from the controls file, which keeps only the raw value and the timeline: a rule, a restriction or a warning in some state, another value or quality, or more
    than one state."""
    states = frame.select("canonical_id", pl.col("raw_analytic_value").cast(pl.Float64).alias("raw"), "raw_quality_status", pl.col("treatment_timeline").str.json_decode(STATE).alias("s")).explode("s").unnest("s")
    value = pl.col("analytic_value").cast(pl.Float64)
    changed = ((value - pl.col("raw")).abs() > 1e-9 * (1 + pl.col("raw").abs())) | (value.is_null() != pl.col("raw").is_null()) | pl.col("quality_status").ne_missing(pl.col("raw_quality_status"))
    marks = pl.any_horizontal(pl.col(c).list.len().fill_null(0).gt(0) for c in ("applied_rule_ids", "control_restrictions", "control_warnings"))
    per_row = states.group_by("canonical_id").agg((marks | changed).any().alias("x"), pl.len().alias("n"))
    return per_row.filter(pl.col("x") | (pl.col("n") > 1)).select("canonical_id")


def compare(old, new, key):
    only_old, only_new = old.join(new, on=key, how="anti"), new.join(old, on=key, how="anti")
    both = old.join(new.select(old.columns), on=key, suffix="@novo")
    changed = {c: both.filter(~pl.col(c).eq_missing(pl.col(c + "@novo"))).height for c in old.columns if c != key}
    changed = {c: n for c, n in changed.items() if n}
    return {"v17": old.height, "refeitas": new.height, "so_v17": only_old.height, "so_refeitas": only_new.height, "colunas_diferentes": changed,
            "identicas": not (only_old.height or only_new.height or changed)}


def clean_state(zip_rows, all_held):
    """O estado de corte com as linhas de controle dos documentos retidos fora. Os pacotes do RAD só são encontrados pelas candidatas."""
    run = update.Run(START, ROOT)
    update.prepare(START, CUT, ROOT, MINIMUM_GB)
    held = pl.concat([pl.scan_parquet(V17 / Path(stage["accounts"]).name).filter(pl.col("document_id").cast(pl.String).is_in(all_held)).select("canonical_id").collect()
                      for name in ("run_pit", "run_restated") for stage in json.loads(run.config(name).read_text("utf8"))["stages"]] + [zip_rows.select("canonical_id")]).unique()
    source = update._controls(run)
    target = run.work / "insumos" / source.name
    full = pl.read_parquet(source)
    full.join(held, on="canonical_id", how="anti").write_parquet(target)
    used = {}
    for path in run.configs.glob("*.json"):
        path.write_text(json.dumps(update.replace_paths(json.loads(path.read_text("utf8")), {str(source): str(target)}, used), ensure_ascii=False, indent=1), encoding="utf8")
    if not used:
        raise ValueError("nenhuma configuração lia os controles")
    return full.join(held, on="canonical_id", how="semi"), target


def main():
    for folder in (WORK, update.Run(START, ROOT).work, update.Run(PROOF, ROOT).work):
        if folder.exists():
            shutil.rmtree(folder)
    WORK.mkdir()
    documents = pl.read_parquet(ROOT / update.DOCUMENTS)
    held = documents.filter(pl.col("filing_date").cast(pl.String).str.slice(0, 10) > CUT).with_columns(pl.col("source_file").list.first().alias("arquivo"))
    from_zip = held.filter(pl.col("arquivo").str.ends_with(".zip") & pl.col("arquivo").str.contains("cia_aberta"))
    wanted = from_zip["document_id"].unique().to_list()
    folder = fake_vintage(sorted({Path(a).name for a in from_zip["arquivo"].to_list()}))
    targets = set(pl.read_parquet(ROOT / ingest.SELECTION)["company_id"].to_list())
    frames = vintage.released(vintage.archives(folder), wanted, ingest.load_reference(ROOT, targets))
    released = pl.concat(list(frames.values()), how="diagonal_relaxed").with_columns(pl.col("document_id").cast(pl.String))
    v17_held, start_controls = clean_state(released, held["document_id"].to_list())

    receipt = update.prepare_vintage(PROOF, folder, START, ROOT, MINIMUM_GB)
    proof = update.Run(PROOF, ROOT)
    report = {"corte": CUT, "documentos_retidos": held.height, "dos_zips": len(wanted), "recibo": receipt, "etapas": {}}
    for variant, name in (("pit", "run_pit"), ("restated", "run_restated")):
        for stage in json.loads(proof.config(name).read_text("utf8"))["stages"]:
            file = Path(stage["accounts"]).name
            read = lambda path: pl.scan_parquet(path).filter(pl.col("document_id").cast(pl.String).is_in(wanted)).collect()
            report["etapas"][f"{variant}_{stage['name']}"] = compare(read(V17 / file), read(proof.work / "insumos" / file), "canonical_id")
    for name, source in (("documentos_pit", ROOT / update.DOCUMENTS), ("documentos_restated", ROOT / update.DOCUMENTS_RESTATED)):
        read = lambda path: pl.read_parquet(path).filter(pl.col("document_id").is_in(wanted))
        report["etapas"][name] = compare(read(source), read(proof.work / "insumos" / source.name), "document_key")

    new_controls = pl.read_parquet(update._controls(proof)).join(pl.read_parquet(start_controls).select("canonical_id"), on="canonical_id", how="anti")
    catalog = json.loads((ROOT / vintage.CATALOG).read_text("utf8"))
    basic = json.loads((V17 / "basic_config_v17.json").read_text("utf8"))
    allowance = json.loads((V17 / "policy_B_v17.json").read_text("utf8"))["comparison_allowance"]
    effect = ingest.accounting_controls(released, catalog, basic, allowance).filter(vintage.touched()).select("canonical_id")
    v17_effect = touched_by_timeline(v17_held)  # read in the v17 file itself: a rule of v17 the redone catalog lost shows up here
    timeline_new = touched_by_timeline(new_controls)
    same_rule = timeline_new.join(effect, on="canonical_id", how="anti").height + effect.join(timeline_new, on="canonical_id", how="anti").height
    facts = compare(v17_held, new_controls, "canonical_id")
    only_v17, only_new = v17_held.join(new_controls, on="canonical_id", how="anti"), new_controls.join(v17_held, on="canonical_id", how="anti")
    zip_ids = released.select("canonical_id")
    facts |= {"com_efeito": effect.height, "com_efeito_na_v17": v17_effect.height, "so_v17_dos_zips": only_v17.join(zip_ids, on="canonical_id", how="semi").height,
              "so_v17_com_efeito": only_v17.join(v17_effect, on="canonical_id", how="semi").join(zip_ids, on="canonical_id", how="semi").height,
              "so_v17_com_efeito_nos_pacotes_rad": only_v17.join(v17_effect, on="canonical_id", how="semi").join(zip_ids, on="canonical_id", how="anti").height,
              "so_refeitas_com_efeito": only_new.join(effect, on="canonical_id", how="semi").height, "linha_do_tempo_contra_touched_divergentes": same_rule}
    report["controles"] = facts
    report["tudo_ok"] = all(v["identicas"] for v in report["etapas"].values()) and not facts["colunas_diferentes"] and not facts["so_v17_com_efeito"] and not facts["so_refeitas_com_efeito"] and not same_rule
    (O / "conferencia_safra.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in report.items() if k != "recibo"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
