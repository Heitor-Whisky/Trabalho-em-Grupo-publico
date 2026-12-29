"""The accounting run as one command, in place of the scripts of each version (preparar_v17.py, rodar_v17.sh).

    python -m marketdata atualizar preparar <rotulo> [--ate 2026-07-31] [--dicionario <arquivo>] [--versoes-fora] [--juiz-ebitda <catálogo>]
    python -m marketdata atualizar preparar <rotulo> --safra <pasta> --a-partir <rotulo_anterior> [--versoes-fora]
    python -m marketdata atualizar preparar <rotulo> --versao1 --a-partir <rotulo_anterior> [--safra-guardada <pasta> ...] [--quebras-receita]
    python -m marketdata atualizar rodar <rotulo> [--piloto] [--destacado]
    python -m marketdata atualizar comparar <rotulo> [--piloto]
    python -m marketdata atualizar rodar <rotulo> --a-partir <rotulo_anterior>
    python -m marketdata atualizar reescrita <rotulo> --a-partir <rotulo_anterior>
    python -m marketdata atualizar atribuir <rotulo> --a-partir <rotulo_anterior> [--regra <arquivo.json> ...] [--saida <pasta>]
    python -m marketdata atualizar publicar <rotulo> [--anterior <release>] [--so-montar]
    python -m marketdata atualizar mercado <rotulo> --mercado <pasta> [--anterior <release>] [--so-montar]
    python -m marketdata atualizar base <rotulo> --base <pasta> [--anterior <release>] [--so-montar]
    python -m marketdata atualizar capitalizacao <rotulo> --base-capitalizacao <parquet> --regras <pasta> --esperado <json> --saida <pasta> [--fre <pasta>] [...]
    python -m marketdata atualizar capitalizacao <rotulo> --base-capitalizacao <linha-base nova> --anterior <tabela vigente> --regras <pasta> --saida <pasta> [--ultimo-mes-congelado AAAA-MM]
        (--fre-capital <pasta> --patrimonio <release> | --sem-teste-c)
    python -m marketdata atualizar capitalizacao <rotulo> --base-inteira --base-capitalizacao <linha-base nova> --regras <pasta> --saida <pasta> --mes-cobertura AAAA-MM
        (--fre-capital <pasta> --patrimonio <release> | --sem-teste-c) (--cotahist <parquet> [<parquet> ...] | --sem-liquidez-classe) [--comparar <tabela vigente>]
    python -m marketdata atualizar fre-capital <rotulo> --saida <pasta nova>
    python -m marketdata atualizar ebitda-divulgado <rotulo> --coleta <csv> --documentos <csv> --pdfs <pasta> --revisado-em AAAA-MM-DD --saida <pasta nova>
        [--exercicio-nao-civil <csv>]

preparar writes the inputs and configurations of a run under C:/motor_execucoes/vivo_<rotulo>: the v17 configurations with their paths replaced, each replacement counted. --ate takes out the documents filed
after that date, which gives the state an update starts from: this is how the replay against v17 works. rodar runs the steps of the run in order, one heavy step at a time, with the memory watchdog of
executar_limitado.py, and resumes from the engine's checkpoints. comparar reads the final cells of the run against the v17 ones.

--destacado hands rodar to a detached job (marketdata/services/job_runner.py), which outlives the terminal and the session: a run takes hours. The job folder is written to job.txt in the folder of the run.

--versoes-fora takes out of the inputs the document versions of versionado/live/versoes_fora.json, first versions with a proven filling error whose restatement takes
their place (marketdata/live/versions.py). The researcher's rule, not a default: without the flag the inputs keep every version.

--quebras-receita finds the revenue presentation breaks in the run's own first versions (marketdata/live/breaks.py) and writes them as
presentation_break_guard in copies of both contracts: a TTM summed from four quarters that holds a break takes the accumulated route, marked, or
stays empty with its cause (the researcher's rule of 29/11/2026). Without the flag the contracts are those of v17. The same copies carry, under
profit_identity_family, the rule of versionado/live/identidade_lucro.json when it exists: the four profit TTMs on one route (decision of 08/12/2026),
and, under route_conflict_accumulated, the rule of versionado/live/conflito_rotas.json: a TTM whose accumulated route and quarter sum disagree takes the
accumulated route instead of the sum of the accepted quarters (decision of 08/12/2026), and, under dre_single_route, the rule of
versionado/live/rota_dre.json: one twelve-month route for the whole income statement, which replaces the rule of the four profit TTMs (decisions of 08/12/2026).
Only the restated contract carries, under route_conflict_next_document, the witnesses of versionado/live/conflito_rotas_desempate.json
(marketdata/live/next_document.py): in that conflict the side an independent later document confirms holds; without it, the accumulated route (decision of 13/12/2026).

--safra makes a real update: the inputs of the earlier run plus the new documents of a dated vintage (marketdata/live/vintage.py), with the restated cutoff at the day of the download.

--versao1 adds to the inputs of the earlier run the first and intermediate versions of the RAD of the documents the open data keep only restated
(marketdata/live/versao1.py, decision of 08/12/2026: between the first version and the restatement, the first version's figures hold). --safra-guardada
gives the vintages whose archives hold stored versions filed after v17, read only to check the first versions against them.

--a-partir is the incremental run: companies whose inputs did not change take their partitions from the earlier run (marketdata/live/incremental.py). A change shared by all companies refuses it, and the
full run stays the path that needs nothing else. A moved restated cutoff refuses reuse only in the restated steps. reescrita is the gate pit_no_rewrite: a cell of the earlier run can only change if it was empty or became available after the earlier run's last document.
atribuir compares the final cells of two whole runs, both views, and gives each changed cell its cause: a rule by its marks, a document, or the cell it is derived from
(marketdata/live/atribuicao.py). It exits with an error when a cell stays without a cause.

capitalizacao applies parts A, B and C of the single capitalization (marketdata/live/capitalizacao.py) with the rules of versionado/live/capitalizacao and stops on a
count other than the expected one; it reproduces versionado/research/ff3_capitalizacao_unica_20261203 byte for byte. With --anterior (the current table) it runs the
new month instead: the months up to the last complete one stay frozen and only later lines of the new FF3 base enter (decisions D1 to D5 of 07/12/2026).
Part C on the new lines reads the share capital of the CVM open-data FRE of every year (fre-capital downloads it to a new folder, untrusted data that is
only read) and the equity of a release known up to the date (decisions D7 and D8).

ebitda-divulgado turns a collection in the contract of the 6a calibration into the catalog of disclosed EBITDA read by the engine's judge between the
DVA and the DFC D&A and by the last resort inside ebitda_* (marketdata/live/ebitda_divulgado.py; every line of the collection must pass the contract of
marketdata/live/ebitda_coleta first; keys disclosed_ebitda_judge and disclosed_ebitda_last_resort of
the dictionary, key disclosed_ebitda_judge of the configuration). It changes no value.
"""
import hashlib
from collections import Counter
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.fundamentals.release import project_root
from marketdata.live import versions
from marketdata.utils.files import atomic_write_parquet, compute_file_sha256
from marketdata.utils.insumos import insumo
from marketdata.utils.paths import localizar, localizar_textos

ENGINE_ROOT = Path("C:/motor_execucoes")
BASE = Path(insumo("v17_rodada"))
BASE_RUN = insumo("v17_rodada_motor")
BASE_PILOT = r"C:\motor_execucoes\v17_piloto"
DOCUMENTS = Path(insumo("documentos_v16"))
DOCUMENTS_RESTATED = Path(insumo("documentos_v16_reapresentado"))
CURRENT_CONFIG = "current_config_v17.json"
RELEASED, RELEASED_FILES = "research/round*/**/accounting_released/*.parquet", 205  # the released rows of v17 (preparar_v17.nci_rows), under data/ or versionado/


def released_paths(root: Path) -> list:
    """The released rows of v17 (RELEASED) under both roots: a file git keeps is in versionado/, the rest in data/, the same path below each (13/12/2026,
    docs/operacao/VERSIONADO.md). Before, only data/ was read, and the 10 files of round16 that git kept left the disk with the reorganization of 12/12/2026
    (PR 68), which stopped the preparation of the first versions (193 of 205). A file in both roots stops: one of them would be read twice."""
    found = {}
    for base in ("versionado", "data"):
        for path in sorted((Path(root) / base).glob(RELEASED)):
            relative = path.relative_to(Path(root) / base)
            if relative in found:
                raise ValueError(f"accounting_released em data/ e em versionado/: {relative}")
            found[relative] = path
    return [found[k] for k in sorted(found)]
CURRENT_DICTIONARY = Path(insumo("dicionario_v10d"))
LIMITED = Path(insumo("executar_limitado_v10d"))
STAGES = ("basic", "legacy", "current")
VARIANTS = {"pit": "", "restated": "_reapresentado"}
RUN_CONFIGS = ["run_pit", "run_restated", "run_icpc09", "reintegrar_pit", "reintegrar_restated", "lacunas_pit", "lacunas_restated", "lacunas_pit_final"]
PILOT_CONFIGS = ["run_pit_piloto", "run_restated_piloto", "reintegrar_pit_piloto", "reintegrar_restated_piloto"]
STEPS = [("pit_regeneracao", "regenerar", "run_pit", 2), ("pit_reintegracao", "reintegrar", "reintegrar_pit", 4), ("pit_lacunas", "lacunas", "lacunas_pit", 0),
         ("restated_regeneracao", "regenerar", "run_restated", 2), ("restated_reintegracao", "reintegrar", "reintegrar_restated", 4), ("restated_lacunas", "lacunas", "lacunas_restated", 0),
         ("icpc09_regeneracao", "regenerar", "run_icpc09", 2), ("pit_lacunas_final", "lacunas", "lacunas_pit_final", 0)]
PILOT_STEPS = [("pit_regeneracao", "regenerar", "run_pit_piloto", 2), ("pit_reintegracao", "reintegrar", "reintegrar_pit_piloto", 4),
               ("restated_regeneracao", "regenerar", "run_restated_piloto", 2), ("restated_reintegracao", "reintegrar", "reintegrar_restated_piloto", 4)]
MEMORY_FLOORS = {"regenerar": 4, "reintegrar": 2}
MIN_FREE_INCREMENTAL_GB = 35
JOB_FREE_MEMORY_GB = 1.5  # low, so that the watchdog of the run, which resumes, acts before that of the job, which ends it
RETRIES = 15
MIN_FREE_GB = 52  # a run writes about 27 GB, and the plan keeps 25 GB free
# Num painel point-in-time, a célula é o valor e também quando ele foi conhecido e de qual documento veio.
ORIGIN = ["knowledge_date", "observation_document", "filing_version", "first_version_missing", "result_available_from", "component_documents"]
COMPARED = ["company_id", "reference_date", "variable", "value", "status", *ORIGIN]
COMPARE_BATCH = 40


@dataclass(frozen=True)
class Run:
    label: str
    root: Path

    @property
    def work(self) -> Path:
        return ENGINE_ROOT / f"vivo_{self.label}"

    @property
    def configs(self) -> Path:
        return self.work / "configs"

    @property
    def base(self) -> Path:
        return self.root / BASE

    def anchor(self, *parts) -> Path:
        """Um arquivo da rodada da v17: em versionado/ se o git o guarda (as configurações, os contratos), senão em data/ (as contas candidatas e a
        trilha, só no PC). As configurações da v17 citam data/; quem as lê passa o conteúdo por paths.localizar_textos."""
        return localizar(self.base.joinpath(*parts), self.root)

    def anchor_json(self, *parts):
        """O JSON de ``anchor``, com os caminhos que ele cita trocados para onde os arquivos estão (paths.localizar_textos)."""
        return localizar_textos(json.loads(self.anchor(*parts).read_text("utf8")), self.root)

    def config(self, name: str) -> Path:
        return self.configs / f"{name}.json"


def replace_paths(value, table: dict, used: dict):
    """A copy of a JSON value with every string that holds a key of ``table`` rewritten, and the count of each replacement."""
    if isinstance(value, dict):
        return {k: replace_paths(v, table, used) for k, v in value.items()}
    if isinstance(value, list):
        return [replace_paths(v, table, used) for v in value]
    if isinstance(value, str):
        # one pass, the longest key first: a replaced path is never replaced again. Before, vivo_rodada4_1/insumos (a file of the new run) still held the
        # folder of the earlier run vivo_rodada4 and became vivo_rodada4_1_1/insumos (11/12/2026)
        keys = sorted((k for k in table if k in value), key=len, reverse=True)
        if not keys:
            return value

        def swap(found):
            used[found.group(0)] = used.get(found.group(0), 0) + 1
            return table[found.group(0)]

        value = re.sub("|".join(map(re.escape, keys)), swap, value)
    return value


def held_documents(run: Run, until: str) -> list:
    """The documents filed after ``until``, in both lists: the restated one keeps versions the point-in-time list left out (the version
    selection of v15.1 takes out a version superseded before its first formation, 2,825 of them in v16), and a version filed after the cut must
    leave the restated inputs too, or the restated view of a cut run reads it (10/12/2026)."""
    documents = pl.concat([pl.read_parquet(run.root / source, columns=["document_id", "filing_date"]) for source in (DOCUMENTS, DOCUMENTS_RESTATED)])
    return documents.filter(pl.col("filing_date").cast(pl.String).str.slice(0, 10) > until)["document_id"].cast(pl.String).unique().sort().to_list()


def _write_without(source: Path, target: Path, column: str, values: list) -> dict:
    frame = pl.read_parquet(source)
    kept = frame.filter(~pl.col(column).cast(pl.String).is_in(values))
    kept.write_parquet(target, compression="zstd")
    return {"antes": frame.height, "depois": kept.height}


def _versions_out(root: Path, inputs: Path) -> dict:
    """The versions of versions.FILE taken out of every input of a vintage preparation that has a document_id: the candidates of each stage and the documents."""
    out = versions.ids(root)
    if not out:
        raise ValueError(f"--versoes-fora sem versão listada em {versions.FILE}")
    receipt = {"versoes": out, "linhas": {}}
    for path in sorted(Path(inputs).glob("*.parquet")):
        if "document_id" in pl.read_parquet_schema(path):
            frame = pl.read_parquet(path)
            kept = frame.filter(~pl.col("document_id").cast(pl.String).is_in(out))
            if kept.height != frame.height:
                atomic_write_parquet(path, kept)
                receipt["linhas"][path.name] = {"antes": frame.height, "depois": kept.height}
    return receipt


def _new_folders(run: Run, minimum_gb: float) -> Path:
    if run.work.exists():
        raise FileExistsError(f"a rodada já existe: {run.work}")
    free = shutil.disk_usage(ENGINE_ROOT.anchor).free / 1e9
    if free < minimum_gb:
        raise RuntimeError(f"{free:.0f} GB livres: a rodada pede {minimum_gb} GB")
    inputs = run.work / "insumos"
    inputs.mkdir(parents=True)
    run.configs.mkdir()
    return inputs


def _strings(value) -> list:
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return [value] if isinstance(value, str) else []


def _carry_inputs(earlier: Run, inputs: Path) -> list:
    """The files of the earlier run's inputs that its configurations read and the vintage did not write (a dictionary copy, the catalog of disclosed EBITDA, a
    contract), copied to the new inputs. The configurations of the new run take the earlier run's folder for its own, so without the copy they would point at
    a file that is not there (11/12/2026)."""
    prefix = str(earlier.work / "insumos").replace("\\", "/") + "/"
    carried = []
    for path in sorted(earlier.configs.glob("*.json")):
        for text in _strings(json.loads(path.read_text("utf8"))):
            text = text.replace("\\", "/")
            if text.startswith(prefix):
                target = Path(inputs) / text[len(prefix):]
                if not target.exists() and Path(text).is_file():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(text, target)
                    carried.append(text[len(prefix):])
    return sorted(set(carried))


def prepare_vintage(label: str, folder: Path, after: str, root: Optional[Path] = None, minimum_gb: Optional[float] = None, versions_out: bool = False,
                    revenue_breaks: bool = False) -> dict:
    """Inputs and configurations of a run from a dated vintage: those of the earlier run plus the new documents of the vintage, with the restated cutoff at the day of the download. The earlier run is not touched.
    Free disk: the incremental floor, or the full-run one when the selection changes, because then the run must be whole; ``minimum_gb`` overrides both."""
    from marketdata.live import vintage

    run, earlier = Run(label, Path(root or project_root())), Run(after, Path(root or project_root()))
    if _guard_contracts(earlier) and not revenue_breaks:
        raise ValueError(f"a rodada {after} tem a trava das quebras da receita: a safra precisa de --quebras-receita, que a refaz com os documentos novos")
    downloaded = json.loads((Path(folder) / "manifest.json").read_text("utf8"))["baixada_em"]
    configs = {variant: json.loads(earlier.config(name).read_text("utf8")) for variant, name in (("pit", "run_pit"), ("restated", "run_restated"))}
    if downloaded < configs["restated"]["snapshot_cutoff"]:
        raise ValueError(f"a safra de {downloaded} é anterior ao corte da rodada {after}")
    selection, current = configs["pit"]["selection"], str((run.root / vintage.ingest.SELECTION).resolve())
    whole = Path(selection).resolve() != Path(current)  # the selection the vintage was built for, which all companies share: a change in it is a shared change, so the run is whole
    inputs = _new_folders(run, minimum_gb if minimum_gb is not None else MIN_FREE_GB if whole else MIN_FREE_INCREMENTAL_GB)
    allowance = json.loads(Path(configs["pit"]["comparability_policy"]).read_text("utf8"))["comparison_allowance"]
    receipt = vintage.build(run.root, Path(folder), configs, _controls(earlier), allowance, inputs, run.work / "trabalho")
    receipt["herdados"] = _carry_inputs(earlier, inputs)
    if versions_out:
        receipt["versoes_fora"] = _versions_out(run.root, inputs)
    table = {**receipt.pop("trocas"), str(earlier.work): str(run.work)}
    if whole:
        table[selection] = current
        receipt["selecao"] = {"antes": selection, "depois": current}
    used = {}
    for path in sorted(earlier.configs.glob("*.json")):
        config = replace_paths(json.loads(path.read_text("utf8")), table, used)
        if "snapshot_cutoff" in config:
            config["snapshot_cutoff"] = downloaded
        (run.configs / path.name).write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf8")
    unread = [path for path in table if not used.get(path)]
    if unread:
        raise ValueError(f"arquivo novo que nenhuma configuração lê: {unread}")
    if (run.work / "trabalho").exists():  # a vintage with no new document writes no work folder (R1b, 11/12/2026)
        shutil.rmtree(run.work / "trabalho")
    if revenue_breaks:
        receipt["quebras_receita"] = _vintage_breaks(run, inputs)
    receipt["zero_comparativo"] = _contradicted_zero(run)
    receipt["razoes_da_linha"] = _row_ratios(run)
    receipt |= {"rotulo": label, "a_partir": after, "safra": str(folder), "corte_reapresentado": downloaded, "trava_regras_curadas": curated_rules_guard(run),
                "codigo_vivo": _live_code(), "regras_vivas": _live_rules(run.root)}
    (run.work / "preparo.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf8")
    return receipt


def _stored_from_vintages(root: Path, folders: list, companies: list, work: Path) -> list:
    """The released rows of the selected companies in the archives of dated vintages, written to ``work``: the stored versions filed after v17 are not in
    RELEASED, and the first versions are checked against them (marketdata/live/versao1.py)."""
    from marketdata.live import ingest, vintage

    if not folders:
        return []
    reference = ingest.load_reference(root, set(pl.read_parquet(root / ingest.SELECTION)["company_id"].to_list()))
    work.mkdir(parents=True, exist_ok=True)
    out = []
    for n, folder in enumerate(folders):
        folder = Path(folder) if Path(folder).is_absolute() else Path(root) / folder  # relative to the project root, not to the working folder
        for kind, year, path in vintage.archives(folder):
            frame = ingest.treat(path, kind, year, reference, f"{year}-01-01", f"{year}-12-31")
            if frame is None or not (part := frame.filter(pl.col("company_id").is_in(companies))).height:
                continue
            target = work / f"safra{n}_{kind}_{year}.parquet"
            atomic_write_parquet(target, part.with_columns(pl.col("document_id").cast(pl.String)))
            out.append(target)
    return out


def prepare_first_versions(label: str, after: str, root: Optional[Path] = None, minimum_gb: Optional[float] = None, revenue_breaks: bool = False,
                           vintages: tuple = ()) -> dict:
    """Inputs and configurations of a run: those of the earlier run plus the first and intermediate versions of the RAD of the documents the open data keep
    only restated (marketdata/live/versao1.py; decision of the researcher of 08/12/2026). The restated cutoff stays that of the earlier run. ``vintages``: the
    vintage folders whose archives hold stored versions filed after v17, read for the checks. The earlier run is not touched.

    The run configurations write paths relative to the project root, and the engines read them against the working folder: the preparation runs in the
    project root (MARKETDATA_ROOT), so that code from another checkout (a worktree, as in the proof on the PC) reads the same files."""
    import contextlib

    with contextlib.chdir(Path(root or project_root())):
        return _prepare_first_versions(label, after, root, minimum_gb, revenue_breaks, vintages)


def _prepare_first_versions(label, after, root, minimum_gb, revenue_breaks, vintages) -> dict:
    from marketdata.live import versao1

    run, earlier = Run(label, Path(root or project_root())), Run(after, Path(root or project_root()))
    if _guard_contracts(earlier) and not revenue_breaks:
        raise ValueError(f"a rodada {after} tem a trava das quebras da receita: a versão 1 precisa de --quebras-receita, que a refaz com os documentos novos")
    released = released_paths(run.root)
    if len(released) != RELEASED_FILES:
        raise ValueError(f"accounting_released: {len(released)} arquivos, esperados {RELEASED_FILES}")
    sources = {k: (lambda p: p if p.is_absolute() else run.root / p)(localizar(Path(v), run.root)) for k, v in insumo("rad_versao1").items()}
    # the earlier run's configurations cite data/ paths that may have moved to versionado/ (PR 78, 13/12/2026): read and rewritten where the files are now
    configs = {variant: localizar_textos(json.loads(earlier.config(name).read_text("utf8")), run.root) for variant, name in (("pit", "run_pit"), ("restated", "run_restated"))}
    inputs = _new_folders(run, minimum_gb if minimum_gb is not None else MIN_FREE_INCREMENTAL_GB)
    allowance = json.loads(Path(configs["pit"]["comparability_policy"]).read_text("utf8"))["comparison_allowance"]
    companies = sorted({r["company_id"] for r in versao1.records(sources["lista"], sources["indice"], sources["pacotes"])})
    released += _stored_from_vintages(run.root, list(vintages), companies, run.work / "trabalho" / "guardadas")
    receipt = versao1.build(run.root, configs, localizar(_controls(earlier), run.root), allowance, inputs, run.work / "trabalho", released, sources["comparadas"],
                            sources["lista"], sources["indice"], sources["pacotes"])
    receipt["herdados"] = _carry_inputs(earlier, inputs)
    table = {**receipt.pop("trocas"), str(earlier.work): str(run.work)}
    used = {}
    for path in sorted(earlier.configs.glob("*.json")):
        config = localizar_textos(json.loads(path.read_text("utf8")), run.root)
        (run.configs / path.name).write_text(json.dumps(replace_paths(config, table, used), ensure_ascii=False, indent=1), encoding="utf8")
    unread = [path for path in table if not used.get(path)]
    if unread:
        raise ValueError(f"arquivo novo que nenhuma configuração lê: {unread}")
    copy = receipt["catalogo_de_metadados"]["copia"]
    if copy:  # every stage reads the metadata rules copied to the first versions, in both views
        read = {json.loads(p.read_text("utf8")).get("documentary_metadata_catalog") for p in run.configs.glob("*.json")} - {None}
        if read != {copy}:
            raise ValueError(f"configuração que não lê o catálogo de metadados com as regras copiadas: {sorted(read - {copy})}")
    shutil.move(str(run.work / "trabalho" / "liberado"), str(run.work / "versao1_liberado"))  # the rows that entered, for the conference (versionado/audits/versao1_20261213)
    shutil.rmtree(run.work / "trabalho")
    if revenue_breaks:
        receipt["quebras_receita"] = _vintage_breaks(run, inputs)
    receipt["zero_comparativo"] = _contradicted_zero(run)
    receipt |= {"rotulo": label, "a_partir": after, "versao1": {k: str(v) for k, v in sources.items()}, "safras_guardadas": [str(v) for v in vintages],
                "trava_regras_curadas": curated_rules_guard(run), "codigo_vivo": _live_code(), "regras_vivas": _live_rules(run.root)}
    (run.work / "preparo.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    return receipt


def prepare(label: str, until: Optional[str] = None, root: Optional[Path] = None, minimum_gb: float = MIN_FREE_GB, dictionary: Optional[Path] = None,
            versions_out: bool = False, revenue_breaks: bool = False, disclosed_judge: Optional[Path] = None, v17_contracts: bool = False) -> dict:
    """Inputs and configurations of a run. Without ``until`` the inputs are those of v17 and only the output changes.
    ``dictionary`` puts another dictionary of the current stage in place of the v17 one (v10d), in every configuration that reads it: a change shared by all companies, so the run is whole.
    The rule of the concession works in the contract asset (versionado/live/capex_obra_concessao.json, marketdata/live/concession.py), when the file exists, is written as the key
    capex_concession_works of a copy of the dictionary of the current stage (the given one, or that of v17), with a version of its own, in the inputs; ``v17_contracts`` leaves it off.
    The contract rules registered in data/live (CONTRACT_RULES: vehicle company, profit identity, route conflict, income statement route, superseded version, contradicted year to date, later document of the route conflict) are written to the contracts together with the
    revenue breaks. Without ``revenue_breaks`` the contracts are those of v17 and those rules are off: the preparation stops unless ``v17_contracts`` says so
    (the replay against v17), so a whole run never leaves them out in silence (audit of 08/12/2026, finding 2).
    The controls are those of v17 with the documents a curated rule or the change of the control policy reaches done again from the released rows of v17,
    with proof (vintage.full_controls, 19/12/2026); with ``v17_contracts`` the v17 file stays."""
    run = Run(label, Path(root or project_root()))
    registered = [str(path) for path in CONTRACT_RULES if (run.root / path).exists()]
    if revenue_breaks and v17_contracts:
        raise ValueError("--contratos-v17 e --quebras-receita se excluem: os contratos da v17 não levam a trava nem as regras de data/live")
    if registered and not revenue_breaks and not v17_contracts:
        raise ValueError(f"as regras de contrato registradas ({', '.join(registered)}) só entram com --quebras-receita; sem ela a rodada sairia sem elas. "
                         "Use --quebras-receita, ou --contratos-v17 para reproduzir a v17 com as regras desligadas")
    cut = []
    table = {BASE_RUN: str(run.work), BASE_PILOT: str(run.work / "piloto")}
    keys = json.loads(Path(dictionary).read_text("utf8")) if dictionary is not None else {}
    # the judge and the last resort column (D9 revisited, 08/12/2026) read the same catalog of disclosed EBITDA
    judge_on = any((keys.get(k) or {}).get("enabled") for k in ("disclosed_ebitda_judge", "disclosed_ebitda_last_resort"))
    if judge_on != (disclosed_judge is not None):
        raise ValueError("o juiz do EBITDA divulgado e o último recurso pedem as duas coisas juntas: --dicionario com disclosed_ebitda_judge "
                         "ou disclosed_ebitda_last_resort ligado e --juiz-ebitda com o catálogo")
    if disclosed_judge is not None:
        from marketdata.analytics.disclosed_values import DisclosedValues

        DisclosedValues.load(disclosed_judge)  # antes do trabalho: confere o sha256 de cada PDF citado
    if dictionary is not None:
        dictionary = Path(dictionary).resolve()
        old = run.anchor_json(CURRENT_CONFIG)["dictionary"]
        version = json.loads(dictionary.read_text("utf8")).get("version")
        if not version or version == json.loads((run.root / CURRENT_DICTIONARY).read_text("utf8")).get("version"):
            raise ValueError(f"o dicionário novo precisa de versão própria: {dictionary}")
        table[old] = str(dictionary)
        cut.append(old)
    out = versions.ids(run.root) if versions_out else []
    if versions_out and not out:
        raise ValueError(f"--versoes-fora sem versão listada em {versions.FILE}")
    from marketdata.live import concession

    # concession works in the contract asset counted as capex (decision of 09/12/2026): a dictionary key, off in the replay against v17
    works = None if v17_contracts else concession.settings(run.root)
    if works is not None:
        works_old = run.anchor_json(CURRENT_CONFIG)["dictionary"]
        works_dictionary = concession.with_rule(json.loads(Path(dictionary or works_old).read_text("utf8")), works)  # before the folders: it may stop
    inputs = _new_folders(run, minimum_gb)
    receipt = {"rotulo": label, "ate": until, "linhas": {}}
    if dictionary is not None:
        receipt["dicionario"] = {"antes": old, "depois": str(dictionary), "versao": version}
    if works is not None:
        target = inputs / "dicionario_obra_concessao.json"
        target.write_text(json.dumps(works_dictionary, ensure_ascii=False, indent=1), encoding="utf8")
        table[works_old] = str(target)
        if works_old not in cut:
            cut.append(works_old)
        receipt["obra_concessao"] = {"regra": works["version"], "dicionario_de_origem": str(dictionary or works_old), "origem_dada_por_dicionario": dictionary is not None,
                                     "dicionario": str(target),
                                     "versao": works_dictionary["version"], "sha256": compute_file_sha256(target)}
    if out:
        receipt["versoes_fora"] = out
    if until or out:
        after = held_documents(run, until) if until else []
        if until:
            receipt["documentos_retirados"] = len(after)
        held = sorted(set(after) | set(out))
        for variant, suffix in VARIANTS.items():
            for stage in STAGES:
                name = f"{stage}_candidate_accounts_v17{suffix}.parquet"
                receipt["linhas"][f"{variant}_{stage}"] = _write_without(run.anchor(name), inputs / name, "document_id", held)
                table[str(run.anchor(name))] = str(inputs / name)
                cut.append(str(run.anchor(name)))
        for source in (DOCUMENTS, DOCUMENTS_RESTATED):
            receipt["linhas"][source.stem] = _write_without(run.root / source, inputs / source.name, "document_id", held)
            table[str(run.root / source)] = str(inputs / source.name)
            cut.append(str(run.root / source))
    if dictionary is not None:
        receipt["dicionario"] |= _dictionary_rows(run, table, cut, inputs, bool(until or out), dictionary)
    if revenue_breaks:
        receipt["quebras_receita"] = _revenue_breaks(run, table, cut, inputs)
    if not v17_contracts:  # the replay against v17 keeps the v17 controls (and the guard stops it when a curated rule reaches a v17 document, as before)
        controls = _full_controls(run, table, cut, inputs)
        if controls is not None:
            receipt["controles"] = controls
    stage_names = [f"{s}_config_v17{x}.json" for s in STAGES for x in VARIANTS.values()] + ["individual_config_icpc09_v17.json"]
    used = {}
    for name in stage_names:
        target = run.configs / name
        target.write_text(json.dumps(replace_paths(run.anchor_json(name), table, used), ensure_ascii=False, indent=1), encoding="utf8")
        table_key = str(run.anchor(name))
        table.setdefault(table_key, str(target))
    for name in RUN_CONFIGS + PILOT_CONFIGS:
        source = ("configs", "lacunas_pit_v17_final.json" if name == "lacunas_pit_final" else f"{name}_v17.json")
        run.config(name).write_text(json.dumps(replace_paths(run.anchor_json(*source), table, used), ensure_ascii=False, indent=1), encoding="utf8")
    if revenue_breaks:
        receipt["quebras_receita"]["trocas_reapresentado"] = _point_restated(run, inputs)
    if disclosed_judge is not None:
        receipt["juiz_ebitda"] = _disclosed_judge(run, inputs, Path(disclosed_judge))
    receipt["zero_comparativo"] = _contradicted_zero(run)
    if not v17_contracts:  # the replay against v17 keeps the preserved ratios
        receipt["razoes_da_linha"] = _row_ratios(run)
    receipt["regras_de_contrato"] = ({"ligadas": registered} if revenue_breaks else
                                     {"ligadas": [], "desligadas": registered,
                                      "motivo": "contratos da v17 (--contratos-v17)" if v17_contracts else "sem --quebras-receita e sem regra de contrato registrada"})
    receipt["trocas"] = {k.rsplit("\\", 1)[-1]: v for k, v in used.items()}
    if not used.get(BASE_RUN):
        raise ValueError("nenhuma configuração apontava para a saída da v17")
    unread = [path for path in cut if not used.get(path)]
    if unread:
        raise ValueError(f"arquivo trocado que nenhuma configuração lê: {unread}")
    receipt["trava_regras_curadas"] = curated_rules_guard(run)
    receipt["codigo_vivo"] = _live_code()
    receipt["regras_vivas"] = _live_rules(run.root)
    (run.work / "preparo.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf8")
    return receipt


def _full_controls(run: Run, table: dict, cut: list, inputs: Path) -> Optional[dict]:
    """The controls of a full preparation with the curated rules (vintage.full_controls; fase F, bloqueio B1, 19/12/2026): the documents a curated rule or the
    change of the control policy reaches are done again from the released rows of v17, with proof, and the configurations read the new file. None when
    nothing changes: the v17 file stays."""
    from marketdata.live import vintage

    basic = run.anchor_json("basic_config_v17.json")
    written = basic["account_controls"]
    documents = [table.get(str(run.root / source), str(run.root / source)) for source in (DOCUMENTS, DOCUMENTS_RESTATED)]
    allowance = json.loads(localizar(Path(run.anchor_json("configs", "run_pit_v17.json")["comparability_policy"]), run.root).read_text("utf8"))["comparison_allowance"]

    def released() -> list:
        paths = released_paths(run.root)
        if len(paths) != RELEASED_FILES:
            raise ValueError(f"controles da rodada inteira: accounting_released com {len(paths)} arquivos, esperados {RELEASED_FILES}")
        return paths

    out = vintage.full_controls(run.root, localizar(Path(written), run.root), documents, released, basic, allowance, inputs)
    if out is None:
        return None
    table[written] = out["controles"]
    cut.append(written)
    return out


def _disclosed_judge(run: Run, inputs: Path, catalog: Path) -> dict:
    """The catalog of disclosed EBITDA (atualizar ebitda-divulgado) copied to the inputs and read by the current-stage configurations of both views,
    under disclosed_ebitda_judge: the engine's judge between the DVA and the DFC D&A. Loading it checks the sha256 of every PDF it cites."""
    from marketdata.analytics.disclosed_values import DisclosedValues

    loaded = DisclosedValues.load(catalog)
    target = inputs / "catalogo_ebitda_divulgado.json"
    shutil.copyfile(catalog, target)
    names = [f"current_config_v17{x}.json" for x in VARIANTS.values()]
    for name in names:
        path = run.configs / name
        text = json.loads(path.read_text("utf8"))
        text["disclosed_ebitda_judge"] = str(target)
        path.write_text(json.dumps(text, ensure_ascii=False, indent=1), encoding="utf8")
    return {"catalogo": str(target), "sha256": compute_file_sha256(target), "digest": loaded.digest, "registros": len(loaded.catalog["records"]),
            "configuracoes": names}


CONTRACTS = ("dependency_contract_integracao_v17.json", "dependency_contract_reintegracao_v17.json")
RESTATED_SUFFIX = "_reapresentado"  # the restated view reads its own copy of each contract: an exception may hold in one view only (breaks.VIEWS)


def _contradicted_zero(run: Run) -> Optional[dict]:
    """The comparative zero contradicted by its own period (versionado/live/zero_comparativo.py, decisions of 14/12/2026; the third card, "O valor do
    próprio período"): every stage configuration of both views gets the rule's prefix under contradicted_zero_comparative_rules, so the engine reads the
    own period's row in place of a zero that a curated rule with that prefix marked; and, where the configuration already has the v16 key
    prior_year_balance_zero_comparative_rules, the prefix is added to it (review of PR 104, M3: a marked zero with no own row left counts as the zero
    placeholder of the v14 individual balance; only the rule's own prefix, the older ones already have their keys). The key also takes the older zero marks
    the rule lists under own_period_also (E9l; cards of 14/12/2026 19:20 UTC, "Aceitar o comparativo" and "Aceitar tudo"). None when the rule file does not exist. The curated rules themselves are in regras_curadas.json."""
    from marketdata.live import zero_comparativo

    rule = zero_comparativo.settings(run.root)
    if rule is None:
        return None
    changed = []
    for path in sorted(run.configs.glob("*_config_v17*.json")):
        text = json.loads(path.read_text("utf8"))
        text["contradicted_zero_comparative_rules"] = zero_comparativo.replaced_prefixes(rule)
        if "prior_year_balance_zero_comparative_rules" in text and rule["prefix"] not in text["prior_year_balance_zero_comparative_rules"]:
            text["prior_year_balance_zero_comparative_rules"] = [*text["prior_year_balance_zero_comparative_rules"], rule["prefix"]]
        path.write_text(json.dumps(text, ensure_ascii=False, indent=1), encoding="utf8")
        changed.append(path.name)
    if not changed:
        raise ValueError("nenhuma configuração de estágio para a regra do zero do comparativo")
    return {"versao": rule["version"], "prefixo": rule["prefix"], "prefixos_trocados": zero_comparativo.replaced_prefixes(rule), "configuracoes": changed}


ROW_RATIOS = Path("versionado/live/razoes_da_linha.json")


def _row_ratios(run: Run) -> Optional[dict]:
    """The ratios of versionado/live/razoes_da_linha.json (decision of 29/12/2026, card "Calcular sempre") leave the list of variables that the configuration of the
    current stage preserves from an earlier stage (preserve_variables), in both views: the engine's own ratio, from the numbers of the row, stands. A vintage copies
    the configurations of the earlier run, which may already be without them. None when the file does not exist."""
    path = run.root / ROW_RATIOS
    if not path.exists():
        return None
    rule = json.loads(path.read_text("utf8"))
    if not rule.get("version") or not rule.get("computed"):
        raise ValueError(f"{ROW_RATIOS}: faltam version e computed")
    receipt = {"versao": rule["version"], "configuracoes": {}}
    for view in VARIANTS.values():
        target = run.configs / f"current_config_v17{view}.json"
        config = json.loads(target.read_text("utf8"))
        kept = [v for v in config.get("preserve_variables") or [] if v not in rule["computed"]]
        receipt["configuracoes"][target.name] = {"preservadas": kept, "retiradas": sorted(set(config.get("preserve_variables") or []) - set(kept))}
        config["preserve_variables"] = kept
        target.write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf8")
    return receipt


def _restated_name(name: str) -> str:
    return name.replace(".json", RESTATED_SUFFIX + ".json")


def _point_restated(run: Run, inputs: Path) -> int:
    """The restated configurations of a run read the restated copies of the contracts; the others keep the point-in-time ones. A configuration that
    reads an earlier run's copies (a vintage) is pointed at this run's."""
    used = {}
    configs = sorted(run.configs.glob("*restated*.json"))
    for path in configs:
        text = json.loads(path.read_text("utf8"))
        table = {old: str(inputs / _restated_name(name)) for name in CONTRACTS for end in (name, _restated_name(name))
                 for old in _paths_ending(text, end) if old.replace("\\", "/") != str(inputs / _restated_name(name)).replace("\\", "/")}
        if table:
            path.write_text(json.dumps(replace_paths(text, table, used), ensure_ascii=False, indent=1), encoding="utf8")
    return sum(used.values())


def with_restated_versions(documents: pl.DataFrame, restated: Path) -> pl.DataFrame:
    """The point-in-time list of documents with the versions that only the restated list has, after its own rows, in its columns. The point-in-time
    rows stay as they are: a version in both lists is the point-in-time row."""
    more = pl.read_parquet(restated, columns=documents.columns).filter(~pl.col("document_key").is_in(documents["document_key"].implode()))
    return pl.concat([documents, more.cast(documents.schema)], how="vertical").unique("document_key", keep="first", maintain_order=True)


def _vintage_breaks(run: Run, inputs: Path) -> dict:
    """Step 5a in a vintage: the breaks found again with the new documents, in contracts written to the new inputs. The configurations already written
    are pointed at them, whether they read the v17 contracts or those of the earlier run."""
    config = json.loads(run.config("run_pit").read_text("utf8"))
    accounts = Path(next(s["accounts"] for s in config["stages"] if s["name"] == "current"))
    restated = json.loads(run.config("run_restated").read_text("utf8"))
    # the guards read the vintage's own inputs, the files its configurations point at: the account tables of both views, with the new documents,
    # and the restated list, which keeps the versions the point-in-time list leaves out (10/12/2026; before, the v17 tables and no restated list)
    tables = [Path(stage["accounts"]) for c in (config, restated) for stage in c["stages"]]
    receipt = _revenue_breaks(run, {}, [], inputs, accounts=accounts, documents=Path(config["documents"]), register=False, tables=tables,
                              restated_documents=Path(restated["documents"]))
    used = {}
    for path in sorted(run.configs.glob("*.json")):
        text = json.loads(path.read_text("utf8"))
        table = {}
        for name in CONTRACTS:
            for old in _paths_ending(text, name):
                if Path(old).resolve() != (inputs / name).resolve():
                    table[old] = str(inputs / name)
        if table:
            path.write_text(json.dumps(replace_paths(text, table, used), ensure_ascii=False, indent=1), encoding="utf8")
    read = {Path(x).resolve() for p in run.configs.glob("*.json") for name in CONTRACTS for x in _paths_ending(json.loads(p.read_text("utf8")), name)}
    missing = [name for name in CONTRACTS if (inputs / name).resolve() not in read]
    if missing:
        raise ValueError(f"nenhuma configuração lê os contratos {missing}")
    receipt["trocas"] = len(used) + _point_restated(run, inputs)
    return receipt


def _paths_ending(value, name: str) -> list:
    if isinstance(value, dict):
        return [p for v in value.values() for p in _paths_ending(v, name)]
    if isinstance(value, list):
        return [p for v in value for p in _paths_ending(v, name)]
    return [value] if isinstance(value, str) and value.replace("\\", "/").endswith("/" + name) else []


PROFIT_IDENTITY = Path("versionado/live/identidade_lucro.json")


def _profit_identity_settings(root: Path) -> Optional[dict]:
    """The rule of one route for the four profit TTMs (versionado/live/identidade_lucro.json, decision of 08/12/2026; marketdata/services/profit_identity.py),
    for the accepted-quarter key profit_identity_family of both contracts. None when the file does not exist."""
    from marketdata.services import profit_identity
    path = root / PROFIT_IDENTITY
    if not path.exists():
        return None
    settings = json.loads(path.read_text("utf8"))
    profit_identity.validate(settings)
    return settings


ROUTE_CONFLICT = Path("versionado/live/conflito_rotas.json")


def _route_conflict_settings(root: Path) -> Optional[dict]:
    """The rule of the TTMs whose accumulated route and quarter sum disagree (versionado/live/conflito_rotas.json, decision of 08/12/2026): the accumulated
    route instead of the sum of the accepted quarters, for the accepted-quarter key route_conflict_accumulated. None when the file does not exist."""
    path = root / ROUTE_CONFLICT
    if not path.exists():
        return None
    settings = json.loads(path.read_text("utf8"))
    if not settings.get("version"):
        raise ValueError(f"{ROUTE_CONFLICT}: falta version")
    return settings


DRE_ROUTE = Path("versionado/live/rota_dre.json")
SUPERSEDED = Path("versionado/live/versao_substituida.json")  # marketdata/live/superseded.py: accepted quarters and a version superseded by the cutoff
ACCUMULATED = Path("versionado/live/acumulado_contraditado.json")  # marketdata/live/accumulated.py: the ITR's year to date its own document contradicts
NEXT_DOCUMENT = Path("versionado/live/conflito_rotas_desempate.json")  # marketdata/live/next_document.py: the later document decides the route conflict


def _curated_rules(root: Path) -> list:
    """The curated rules the controls of the preparation apply (marketdata/live/vintage.py, ``release_catalog``; marketdata/live/ingest.py,
    ``CONTROL_RULES``): those of the v17 catalog and those of the live updates; the mechanical zero windows (D4, D11) only with their key in the policy, as
    marketdata/services/accounting_controls.py does. Without the catalog it stops: the live rules alone would bring back, without warning, the rows the
    catalog corrects (86 pairs of the first quarter in a different scale, conference P6 of 11/12/2026)."""
    from marketdata.live import ingest, vintage
    from marketdata.services.accounting_controls import ZERO_WINDOW_RULE_PREFIX

    if not (Path(root) / vintage.CATALOG).exists():
        raise ValueError(f"acumulado contraditado: curated_rules_first pede o catálogo da v17 ({vintage.CATALOG})")
    rules = vintage.release_catalog(root)["rules"]
    return rules if ingest.CONTROL_RULES.get("mechanical_zero_windows") else [r for r in rules if not r["rule_id"].startswith(ZERO_WINDOW_RULE_PREFIX)]


def _dre_route_settings(root: Path) -> Optional[dict]:
    """The rule of one twelve-month route for the whole income statement (versionado/live/rota_dre.json, decisions of 08/12/2026;
    marketdata/services/dre_route.py), for the accepted-quarter key dre_single_route of both contracts. None when the file does not exist."""
    from marketdata.services import dre_route
    path = root / DRE_ROUTE
    if not path.exists():
        return None
    settings = json.loads(path.read_text("utf8"))
    dre_route.validate(settings)
    return settings


MIXED_BASIS = Path("versionado/live/bases_misturadas.json")


def _mixed_basis_settings(root: Path) -> Optional[dict]:
    """The rule of the sums that add quarters of two accounting bases of one fiscal year (versionado/live/bases_misturadas.json, decision of 29/12/2026;
    marketdata/services/mixed_basis.py), for the accepted-quarter key mixed_basis_guard of both contracts. None when the file does not exist."""
    from marketdata.services import mixed_basis
    path = root / MIXED_BASIS
    if not path.exists():
        return None
    settings = json.loads(path.read_text("utf8"))
    mixed_basis.validate(settings)
    return settings


VEHICLE = Path("versionado/live/veiculo.json")
CONTRACT_RULES = (VEHICLE, PROFIT_IDENTITY, ROUTE_CONFLICT, DRE_ROUTE, SUPERSEDED, ACCUMULATED, NEXT_DOCUMENT, MIXED_BASIS)  # written to the contracts by _revenue_breaks, with the revenue breaks


def _vehicle_settings(root: Path) -> Optional[dict]:
    """The rule of the vehicle company's prior-year stock (versionado/live/veiculo.json, decision of 08/12/2026; marketdata/services/vehicle_stock.py), checked
    with the sha256 of every succession's evidence, for the contract key vehicle_prior_year_stock. None when the file does not exist."""
    from marketdata.services import vehicle_stock

    path = Path(root) / VEHICLE
    if not path.exists():
        return None
    settings = json.loads(path.read_text("utf8"))
    for entry in settings.get("successions") or []:
        evidence = localizar(Path(root) / entry["evidence"], root)
        if not evidence.is_file() or hashlib.sha256(evidence.read_bytes()).hexdigest() != entry["evidence_sha256"]:
            raise ValueError(f"{VEHICLE}: evidência ausente ou com sha256 diferente: {entry['evidence']}")
    vehicle_stock.validate(settings, check_evidence=False)
    return settings


def _revenue_breaks(run: Run, table: dict, cut: list, inputs: Path, accounts: Optional[Path] = None, documents: Optional[Path] = None,
                    register: bool = True, tables: Optional[list] = None, restated_documents: Optional[Path] = None) -> dict:
    """Step 5a: the revenue presentation breaks of the run's own first versions (marketdata/live/breaks.py) in the accepted quarters of both contracts.

    ``tables`` are the account tables the engine reads, in both views, and ``restated_documents`` the restated list of documents; by default those
    of the run (v17 base tables and v16 lists, through ``table``). A vintage gives its own."""
    from marketdata.live import accumulated, breaks, curation, next_document, superseded

    def source(path: Path) -> Path:
        return Path(table.get(str(path), str(path)))

    def account_tables(label: str) -> list:
        # every account table the engine reads, in both views: a row that only one of them has must be seen (conference of 09/12/2026)
        found = [Path(t) for t in tables] if tables is not None else [
            source(run.anchor(f"{stage}_candidate_accounts_v17{suffix}.parquet")) for suffix in VARIANTS.values() for stage in STAGES]
        missing = [str(t) for t in found if not t.exists()]
        if missing or len(found) != len(VARIANTS) * len(STAGES):
            raise ValueError(f"{label}: faltam tabelas de contas da rodada: {missing or found}")
        return found

    accumulated_rule = accumulated.settings(run.root)
    superseded_rule = superseded.settings(run.root)
    next_rule = next_document.settings(run.root)
    if next_rule is not None and (accumulated_rule is None or _route_conflict_settings(run.root) is None):
        raise ValueError(f"{NEXT_DOCUMENT}: o desempate pelo documento seguinte pede {ACCUMULATED} (as linhas do ITR) e {ROUTE_CONFLICT} (o conflito que ele decide)")
    reread = bool(superseded_rule and superseded_rule.get("reread_in_force"))  # the rows of each version, by canonical_id
    accounts = pl.read_parquet(accounts or source(run.anchor("current_candidate_accounts_v17.parquet")), columns=curation.ACCOUNT_COLUMNS)
    documents = pl.read_parquet(documents or source(run.root / DOCUMENTS), columns=["document_id", "company_id", "document_type", "reference_date", "filing_version"]
                                + (["document_key", "filing_date"] if superseded_rule is not None or accumulated_rule is not None else []))
    found = breaks.presentation_breaks(accounts, documents)
    found.write_csv(inputs / "quebras_receita.csv")
    superseded_guard = None
    if superseded_rule is not None:
        # the documents of the point-in-time list, with every version the engine may read: the same guard for both views (the restated one reads the
        # last version, which the point-in-time list always has). The versions only the restated list has stay out on purpose: the version selection
        # took them out because no formation saw them as the latest (a later version came before the first formation after them, so their date
        # decides no cutoff) or because their own quarter is proven wrong, and neither may bar or reread a sum (10/12/2026)
        flows = accounts
        if reread:
            reread_tables = account_tables("versão substituída com releitura")
            flows = superseded.flow_rows(reread_tables, documents, superseded_rule)
        replaced = superseded.superseded(documents, flows, superseded_rule)
        replaced.write_csv(inputs / "versoes_substituidas.csv")
        in_force = superseded.in_force(documents, flows, replaced, superseded_rule) if reread else None
        if reread:
            # what proves the side of a difference that the version in force did not change (decision of 09/12/2026)
            in_force["proofs"] = superseded.proofs(reread_tables, documents, flows, in_force, superseded_rule)
        superseded_guard = superseded.guard(replaced, superseded_rule, in_force)
    accumulated_guard = None
    if accumulated_rule is not None:
        # every version of every ITR, by the canonical_id of the year-to-date row: the same guard for both views
        itr_tables = account_tables("acumulado contraditado")
        # the versions that only the restated list has (the version selection of v15.1 takes out of the point-in-time list a version superseded
        # before its first formation: 2,825 in v16, among them the first version of 020036's ITR of March 2022): without them 40 of the 156 pairs of
        # the first quarter were not listed (conference K2 of 09/12/2026), and a restated row could not decide, for want of its filing date. In a
        # vintage too, from the vintage's own restated list (10/12/2026)
        restated_list = Path(restated_documents) if restated_documents is not None else source(run.root / DOCUMENTS_RESTATED)
        if not restated_list.exists():
            raise ValueError(f"acumulado contraditado: falta a lista reapresentada de documentos: {restated_list}")
        documents = with_restated_versions(documents, restated_list)
        itr = accumulated.itr_rows(itr_tables, documents, accumulated_rule)
        curated_rows = None
        if accumulated_rule.get("curated_rules_first"):
            # the rows as the controls leave them: a row a curated rule empties neither contradicts nor decides (decision of 11/12/2026)
            curated_rows = accumulated.curated(itr_tables, documents, _curated_rules(run.root), accumulated_rule)
            curated_rows.write_csv(inputs / "acumulado_linhas_com_regra_curada.csv")
            itr = accumulated.apply_curated(itr, curated_rows)
        company = lambda found: (accumulated.company_rows(itr_tables, found, accumulated_rule) if curated_rows is None
                                 else accumulated.apply_curated(accumulated.company_rows(itr_tables, found, accumulated_rule), curated_rows))
        contradicted = accumulated.contradicted(itr, documents, accumulated_rule)
        # the same wrong number in other rows (the comparative column of the next year), and a restated row that decides
        contradicted = accumulated.extend(contradicted, company(contradicted), documents, accumulated_rule)
        contradicted.write_csv(inputs / "acumulados_contraditados.csv")
        first_quarter = None
        if accumulated_rule["first_quarter"]:
            # the first quarter the next ITR contradicts (decision of 09/12/2026, card K): one row per pair, with the rows that repeat its numbers
            first_quarter = accumulated.first_quarter(itr, documents, accumulated_rule)
            first_quarter = accumulated.extend_first(first_quarter, company(first_quarter), documents, accumulated_rule)
            if accumulated_rule.get("dva_decides"):
                # the value-added statement of the first-quarter document decides a pair left without a side (decision of 11/12/2026)
                # from the account tables and from the released rows of every version, which keep 7.08.04 (decision of 11/12/2026)
                released = released_paths(run.root)
                if len(released) != RELEASED_FILES:
                    raise ValueError(f"acumulado contraditado: accounting_released com {len(released)} arquivos, esperados {RELEASED_FILES}")
                dva = pl.concat([accumulated.dva_rows(itr_tables, first_quarter, accumulated_rule),
                                 accumulated.released_dva(released, first_quarter, accumulated_rule)], how="vertical_relaxed")
                dva = dva.unique("canonical_id", keep="first", maintain_order=True)
                dva_count = dva.height
                if first_quarter.height and not dva_count:
                    print("aviso: acumulado contraditado: dva_decides ligado, mas as tabelas de contas não trazem as contas da DVA "
                          f"{sorted(set(accumulated_rule['dva_decides'].values()))}: nenhum par é desempatado pela DVA", file=sys.stderr)
                if curated_rows is not None:
                    approved = [r for r in _curated_rules(run.root) if r.get("review_status") == "approved" and r["match"].get("statement_type") == "DVA"]
                    dva = accumulated.apply_curated(dva, accumulated.curated_rows(dva, documents, approved))
                first_quarter = accumulated.dva_decides(first_quarter, dva, documents, accumulated_rule)
                # the pairs of the accounts the DVA brings whose first-quarter document has no DVA row in the sources (a document of a vintage, today)
                dva_missing = first_quarter.filter(pl.col("account_code").is_in(list(accumulated_rule["dva_decides"]))
                                                   & ~pl.col("document_key").is_in(dva["document_key"].implode())).height
            first_quarter.write_csv(inputs / "primeiros_trimestres_contraditados.csv")
        accumulated_guard = accumulated.guard(contradicted, accumulated_rule, first_quarter)
    next_guard = None
    if next_rule is not None:
        # the witnesses of the route conflict (decision of 13/12/2026): every version of the next ITR, from the ITR rows the guard above reads, and the
        # rows of every document of the same windows that some of them contradict
        windows = next_document.witnesses(itr, documents, accumulated_rule)
        next_rows = next_document.candidate_rows(itr_tables, windows, accumulated_rule["statements"], curated_rows)
        next_guard = next_document.guard(next_rows, windows, next_rule, documents)
        if next_rule.get("only_original_annual"):
            next_guard["original_annual"] = next_document.original_annuals(itr_tables, next_rows, next_guard["rows"], documents,
                                                                           accumulated_rule["statements"])
    # the version follows the list, not the run: two runs with the same breaks write the same contracts
    exceptions = breaks.overrides(run.root)
    version = "quebras-receita-" + hashlib.sha256((found.select("company_id", "consolidated", "reference_date").write_csv()
                                                   + json.dumps(exceptions, sort_keys=True)).encode()).hexdigest()[:12]
    replaced_receipt = None if superseded_guard is None else {
        "documentos_com_versao_posterior": replaced.height, "na_trava": len(superseded_guard["superseded"]),
        "so_com_versoes_posteriores_iguais": replaced.filter(pl.col("later_versions_equal") == pl.col("later_versions")).height,
        "versao_posterior_sem_data_de_entrega": replaced.filter(pl.col("later_versions_without_date") > 0).height,
        **({"releitura": {"documentos": len(in_force["versions"]), "linhas_que_mudam": len(in_force["rows"]), "sem_data": len(in_force["undated"]),
                          "linhas_com_lista_de_prova": len(in_force["proofs"]["of"]), "listas_de_prova": len(in_force["proofs"]["lists"])}} if reread else {})}
    receipt = {"quebras": found.height, "companhias": found["company_id"].n_unique(), "consolidado": found.filter(pl.col("consolidated")).height,
               "excecoes": len(exceptions), "versoes_substituidas": replaced_receipt,
               "acumulados_contraditados": None if accumulated_guard is None else {
                   "linhas": contradicted.height, "documentos": contradicted["document_key"].n_unique(), "companhias": contradicted["company_id"].n_unique(),
                   "por_caso": dict(sorted(contradicted.group_by("caso").len().iter_rows())),
                   "linhas_repetidas": sum(len(json.loads(x)) for c in ("mesmo_acumulado", "mesmo_isolado") for x in contradicted[c]),
                   # the verdict of the last version of the next ITR; each cell follows the one filed on or before its own cutoff
                   "por_desempate": dict(sorted(Counter((json.loads(d) or [[None, "sem_itr_seguinte"]])[-1][1] for d in contradicted["desempates"]).items())),
                   # the rows a curated rule reaches: those it applies to (read as the controls leave them) and those whose evidence came after the filing
                   **({} if curated_rows is None else {"regras_curadas": {
                       "linhas": curated_rows["canonical_id"].n_unique(), "aplicadas": curated_rows.filter(pl.col("applies"))["canonical_id"].n_unique(),
                       "vazias": curated_rows.filter(pl.col("applies") & pl.col("after").is_null())["canonical_id"].n_unique(),
                       "prova_depois_da_entrega": curated_rows.filter(~pl.col("applies"))["canonical_id"].n_unique()}}),
                   # the pairs (first-quarter row, version of the next ITR), by the state all their verdicts give
                   **({} if first_quarter is None else {"primeiro_trimestre": {
                       "pares": first_quarter.height, "documentos": first_quarter["document_key"].n_unique(), "companhias": first_quarter["company_id"].n_unique(),
                       "por_caso": dict(sorted(first_quarter.group_by("caso").len().iter_rows())),
                       "linhas_repetidas": sum(len(json.loads(x)) for c in ("mesmo_primeiro", "mesmo_acumulado", "mesmo_isolado") for x in first_quarter[c]),
                       "por_desempate": dict(sorted(Counter(accumulated.first_quarter_state(json.loads(d)) for d in first_quarter["desempates"]).items())),
                       **({} if not accumulated_rule.get("dva_decides") else {"desempate_pela_dva": dict(sorted(Counter(
                           (json.loads(d) or [None, "sem_dva"])[1] for d in first_quarter["desempate_dva"]).items())),
                           # the account tables of the run may not bring the DVA accounts (rodada4: no 7.08, conference P6b of 11/12/2026): said, not silent
                           "linhas_da_dva": dva_count, "pares_sem_dva_na_fonte": dva_missing})}})},
               "desempate_documento_seguinte": None if next_guard is None else {
                   "janelas_com_testemunha": windows.height, "linhas_das_janelas": next_rows.height, "linhas_com_testemunha_que_discorda": len(next_guard["rows"]),
                   "listas": len(next_guard["lists"]), "documentos": len(next_guard["documents"]), "visoes": next_guard["views"],
                   "anuais_originais": None if "original_annual" not in next_guard else len(next_guard["original_annual"])},
               "contratos": {}}
    for name in CONTRACTS:
        for view, target in (("pit", inputs / name), ("reapresentado", inputs / _restated_name(name))):
            contract = run.anchor_json(name)
            declared = tuple(f["quarter"] for f in contract["accepted_quarters"]["flows"] if f["quarter"] in breaks.QUARTERS)
            contract["accepted_quarters"]["presentation_break_guard"] = breaks.guard(found, version + ("" if view == "pit" else "-" + view), declared,
                                                                                     breaks.for_view(exceptions, view))
            vehicle = _vehicle_settings(run.root)
            if vehicle is not None:
                contract["vehicle_prior_year_stock"] = vehicle
            identity = _profit_identity_settings(run.root)
            if identity is not None:
                contract["accepted_quarters"]["profit_identity_family"] = identity
            conflict = _route_conflict_settings(run.root)
            if conflict is not None:
                contract["accepted_quarters"]["route_conflict_accumulated"] = conflict
            dre = _dre_route_settings(run.root)
            if dre is not None:
                contract["accepted_quarters"]["dre_single_route"] = dre
            mixed = _mixed_basis_settings(run.root)
            if mixed is not None:
                contract["accepted_quarters"]["mixed_basis_guard"] = mixed
            if superseded_guard is not None:
                contract["accepted_quarters"]["superseded_version_guard"] = superseded_guard
            if accumulated_guard is not None:
                contract["accepted_quarters"]["accumulated_contradiction_guard"] = accumulated_guard
            following = next_guard if next_guard is not None and view in next_guard["views"] else None
            if following is not None:
                contract["accepted_quarters"]["route_conflict_next_document"] = following  # only the restated view (13/12/2026)
            target.write_text(json.dumps(contract, ensure_ascii=False, indent=1), encoding="utf8")
            receipt["contratos"][target.name] = {"variaveis": list(declared), "entradas": len(contract["accepted_quarters"]["presentation_break_guard"]["breaks"]),
                                                 "veiculo": (contract.get("vehicle_prior_year_stock") or {}).get("version"),
                                                 "identidade_lucro": (identity or {}).get("version"),
                                                 "conflito_rotas": (conflict or {}).get("version"), "rota_dre": (dre or {}).get("version"),
                                                 "bases_misturadas": (mixed or {}).get("version"),
                                                 "versao_substituida": (superseded_guard or {}).get("version"),
                                                 "acumulado_contraditado": (accumulated_guard or {}).get("version"),
                                                 "conflito_rotas_desempate": (following or {}).get("version"), "sha256": compute_file_sha256(target)}
        if register:
            table[str(run.anchor(name))] = str(inputs / name)
            cut.append(str(run.anchor(name)))
    return receipt


def _dictionary_rows(run: Run, table: dict, cut: list, inputs: Path, cut_inputs: bool, dictionary: Path) -> dict:
    """The candidates of the current stage with the released rows that the changed components of the new dictionary read. The v17 candidates were
    projected with the v10d dictionary, so a line it did not read is not there; old rows stay first and unchanged (ingest.append)."""
    from marketdata.live import ingest

    old, new = (json.loads(p.read_text("utf8")) for p in (run.root / CURRENT_DICTIONARY, dictionary))
    changed, lines = ingest.changed_components(old, new), ingest.changed_projection(old, new)
    receipt = {"componentes": sorted(changed), "linhas": {}} | ({"leituras_do_balanco": sorted({prefix for _, prefix in lines})} if lines else {})
    if not changed and not lines:
        return receipt
    paths = released_paths(run.root)
    if len(paths) != RELEASED_FILES:
        raise ValueError(f"accounting_released: {len(paths)} arquivos, esperados {RELEASED_FILES}")
    documents = ingest.reading_documents(paths, new) if lines else None
    rows = ingest.component_rows(paths, changed, lines, documents)
    receipt["liberadas"] = rows.height
    if documents:
        receipt["documentos_das_leituras"] = {prefix: len(ids) for prefix, ids in documents.items()}
    for variant, suffix in VARIANTS.items():
        name = f"current_candidate_accounts_v17{suffix}.parquet"
        source = inputs / name if cut_inputs else run.anchor(name)
        added = ingest.rows_for(pl.read_parquet(source), rows)
        new = ingest.append(source, added, f"current ({variant})")
        before = new.height - added.height
        atomic_write_parquet(inputs / name, new)
        table.setdefault(str(run.anchor(name)), str(inputs / name))
        if str(run.anchor(name)) not in cut:
            cut.append(str(run.anchor(name)))
        receipt["linhas"][variant] = {"anteriores": before, "anexadas": added.height, "linhas": new.height}
    return receipt


def _inputs(run: Run) -> dict:
    """The per-company inputs of a run, from its own configurations."""
    files = {}
    for name, label in (("run_pit", "pit"), ("run_restated", "restated")):
        config = json.loads(run.config(name).read_text("utf8"))
        files[f"documentos_{label}"] = config["documents"]
        for stage in config["stages"]:
            files[f"{label}_{stage['name']}"] = stage["accounts"]
    return files


def _controls(run: Run) -> Path:
    return Path(json.loads((run.configs / "basic_config_v17.json").read_text("utf8"))["account_controls"])


def curated_rules_guard(run: Run) -> dict:
    """Stops when a curated rule of versionado/live/regras_curadas.json reaches a document of the run and is not in its controls, or differs from what the controls were
    written with (vintage.unapplied). The controls are written by the preparation, so a rule added or changed after it would be left out in silence: before 11/12/2026
    an incremental vintage applied curated rules only to new documents (16 rules of the 004448, ITR 3T26). The way out is to prepare again: a vintage from this
    run (--safra, the same vintage is enough) does the controls of the reached documents again, with proof."""
    from marketdata.live import vintage

    rules = vintage.curated_rules(run.root)
    dates = vintage.evidence_dates(run.root)
    if not rules and not dates and vintage.ingest.control_policy() == vintage.POLICY_BEFORE_LEDGER:  # nothing a preparation could have left out
        return {"regras_curadas": 0}
    controls = _controls(run)
    policy = vintage.ledger_policy(controls)
    ledger = vintage.applied_ledger(controls)
    documents = [json.loads(run.config(name).read_text("utf8"))["documents"] for name in ("run_pit", "run_restated")]
    missing = vintage.unapplied(rules, ledger, controls, documents)
    if missing:
        raise RuntimeError(f"{len(missing)} regras curadas alcançam documentos da rodada {run.label} e não estão nos controles dela ({missing[:5]}): "
                           f"prepare de novo, com --safra --a-partir {run.label} (a mesma safra basta) ou pelo preparo completo, que refazem os controles desses documentos")
    redated = vintage.redated_documents(vintage.ledger_dates(controls), dates, vintage.known_documents(documents))
    if redated:
        raise RuntimeError(f"a data da prova mudou ({vintage.EVIDENCE_DATES}) em {len(redated)} documentos da rodada {run.label}, e os controles dela foram escritos "
                           f"com a anterior ({[f'{d} v{v}' for d, v in redated[:5]]}): prepare de novo com --safra --a-partir {run.label} ou pelo preparo completo")
    if policy != vintage.ingest.control_policy():
        open_ = vintage.policy_stale(run.root, vintage.release_catalog(run.root), policy, vintage.known_documents(documents))
        if open_:
            raise RuntimeError(f"a política dos controles mudou desde que os controles da rodada {run.label} foram escritos, e {len(open_)} documentos dela podem mudar "
                               f"sem prova do contrário ({[f'{d} v{v}' for d, v in open_[:5]]}): prepare de novo com --safra --a-partir {run.label}")
    return {**vintage.rules_in_run(rules, vintage.known_documents(documents)), "com_registro": ledger is not None,
            "politica_igual": policy == vintage.ingest.control_policy()}


def signatures(run: Run) -> dict:
    """What decides reuse, stored with the run: the signature of each company and the shared one."""
    from marketdata.live import incremental

    frame = incremental.company_signatures({**_inputs(run), "controles": _controls(run)})
    frame.write_parquet(run.work / incremental.COMPANY_SIGNATURES)
    shared = incremental.shared_signature([str(p) for p in sorted(run.configs.glob("*.json"))], run.root)
    (run.work / incremental.SHARED_SIGNATURE).write_text(json.dumps(shared, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf8")
    return {"assinaturas": frame, "compartilhada": shared}


def _guard_contracts(run: Run) -> dict:
    """The sha256 of the contracts a run wrote with --quebras-receita: they sit in the run folder, which the shared signature does not read."""
    path = run.work / "preparo.json"
    receipt = json.loads(path.read_text("utf8")) if path.exists() else {}
    return {k: v["sha256"] for k, v in (receipt.get("quebras_receita") or {}).get("contratos", {}).items()}


def _guard_entries(run: Run) -> Optional[dict]:
    """Per contract file, the guard of a run as {company: its breaks and exceptions}; None for a run without --quebras-receita."""
    names = sorted(_guard_contracts(run))
    if not names:
        return None
    out = {}
    for name in CONTRACTS:  # a run from before the restated copies read the point-in-time contracts in both views
        if name in names and _restated_name(name) not in names:
            names.append(_restated_name(name))
    for name in names:
        read = name if (run.work / "insumos" / name).exists() or name not in [_restated_name(n) for n in CONTRACTS] else name.replace(RESTATED_SUFFIX, "")
        guard = json.loads((run.work / "insumos" / read).read_text("utf8"))["accepted_quarters"]["presentation_break_guard"]
        companies = {}
        for entry in guard["breaks"] + guard.get("overrides", []):
            companies.setdefault(entry["company_id"], []).append(json.dumps(entry, sort_keys=True))
        out[name] = {"quarters": sorted(guard.get("quarters") or []), "version": guard.get("version"), "companies": {k: sorted(v) for k, v in companies.items()}}
    return out


def _guard_companies(run: Run, earlier: Run) -> set:
    """Refuses reuse when the revenue-break guard differs between two runs. The whole accepted_quarters block, guard and version included, is hashed
    into ttm_policy_sha256 on every row of every company (analytical_contract._series_settings), so a reused company would keep the earlier hash and the
    export refuses a file with two (rodada 2b, 01/12/2026). Rerunning only the companies the guard names is therefore not enough: only a full run is right."""
    now, before = _guard_entries(run), _guard_entries(earlier)
    if now != before:
        raise RuntimeError("os contratos das quebras da receita (--quebras-receita) diferem entre as rodadas: rode sem --a-partir")
    return set()


def _ttm_digests(run: Run) -> dict:
    """Per configuration of a run, the ttm_policy_sha256 its rows will carry: that of each contract it reads, by the engine's own sum
    (analytical_contract._series_settings). The contracts copied to a run folder are outside the shared signature, so this compares what they hold."""
    from marketdata.services.analytical_contract import _series_settings

    names = [*CONTRACTS, *(_restated_name(n) for n in CONTRACTS)]
    out = {}
    for path in sorted(run.configs.glob("*.json")):
        read = sorted({p for name in names for p in _paths_ending(json.loads(path.read_text("utf8")), name)})
        if read:
            out[path.name] = sorted({str(_series_settings(json.loads(Path(p).read_text("utf8")))[2]) for p in read})
    return out


def _ttm_guard(run: Run, earlier: Run) -> None:
    """Refuses reuse when a configuration would write another ttm_policy_sha256 than in the earlier run: a reused company keeps the earlier hash, and
    the file would hold two (rodada 2b, 01/12/2026). Wider than _guard_companies: any change in accepted_quarters counts, not only the guard."""
    now, before = _ttm_digests(run), _ttm_digests(earlier)
    different = sorted(k for k in set(now) | set(before) if now.get(k) != before.get(k))
    if different:
        raise RuntimeError(f"o ttm_policy_sha256 dos contratos muda entre as rodadas em {different}: rode inteira, sem --a-partir")


def single_ttm_policy(run: Run) -> dict:
    """After an incremental run, each view must carry one ttm_policy_sha256: two mean reused companies kept the earlier one. Reads one column.
    A null counts as a value, as in the analytical export (analytical_export.py): null next to a hash is two contracts."""
    report = {}
    for variant in VARIANTS:
        path = run.work / variant / "reintegrado/analytical_long.parquet"
        if "ttm_policy_sha256" not in pl.read_parquet_schema(path):
            report[variant] = []
            continue
        report[variant] = pl.scan_parquet(path).select("ttm_policy_sha256").unique().collect()["ttm_policy_sha256"].sort(nulls_last=True).to_list()
    mixed = {k: v for k, v in report.items() if len(v) > 1}
    if mixed:
        raise RuntimeError(f"mais de um ttm_policy_sha256 na mesma visão {mixed}: não publique; rode inteira, sem --a-partir")
    return report


def plan_reuse(run: Run, earlier: Run) -> dict:
    """The unchanged companies, or an error when something shared changed: then only a full run is right."""
    from marketdata.live import incremental

    forced = _guard_companies(run, earlier)
    _ttm_guard(run, earlier)
    now = signatures(run)
    before = json.loads((earlier.work / incremental.SHARED_SIGNATURE).read_text("utf8"))
    different = sorted(k for k in now["compartilhada"] if k != incremental.RESTATED_CUTOFF and now["compartilhada"][k] != before.get(k))
    if different:
        raise RuntimeError(f"mudança compartilhada entre as rodadas ({different}): rode sem --a-partir")
    changed = sorted(set(incremental.changed_companies(pl.read_parquet(earlier.work / incremental.COMPANY_SIGNATURES), now["assinaturas"])) | forced)
    selection = pl.read_parquet(json.loads(run.config("run_pit").read_text("utf8"))["selection"])["company_id"].to_list()
    unchanged = sorted(set(selection) - set(changed))
    (run.work / "sem_mudanca.json").write_text(json.dumps(unchanged, ensure_ascii=False), encoding="utf8")
    whole_restated = now["compartilhada"][incremental.RESTATED_CUTOFF] != before.get(incremental.RESTATED_CUTOFF)
    return {"companhias": len(selection), "mudaram": len(changed), "reaproveitadas": len(unchanged), "reapresentado_inteiro": whole_restated, "lista_mudaram": changed}


def _command(run: Run, kind: str, config: str, workers: int, log: Path, step: str, earlier: Optional[Run] = None) -> list:
    python = sys.executable
    if kind == "lacunas":
        output = run.work / {"pit_lacunas": "pit/lacunas", "restated_lacunas": "restated/lacunas", "pit_lacunas_final": "pit/lacunas_final"}[step]
        return [python, "-m", "marketdata", "audit-gaps", str(run.config(config)), str(output)]
    limited = [str(run.config(config)), "--workers", str(workers), "--piso", str(MEMORY_FLOORS[kind]), "--log", str(log)]
    if earlier is None or config == "run_icpc09":
        return [python, str(run.root / LIMITED), kind, *limited]
    return [python, "-m", "marketdata.live.incremental", str(run.root / LIMITED), str(earlier.work / step.split("_")[0]), str(run.work / "sem_mudanca.json"), kind, *limited]


# POLARS_MAX_THREADS: with one thread per core (20 here), the step that joins the 430 company files of the restated holds one large decompressed block per thread and
# went past 21 GB in the Block 7 (25/11/2026); with 4 it peaks at 6.7 GB, and the joined file of the PIT came out byte for byte the same as with 20.
RUN_ENV = {"PYTHONIOENCODING": "utf-8", "MKL_THREADING_LAYER": "sequential", "MKL_CBWR": "COMPATIBLE", "PYTHONHASHSEED": "0", "PYTHONUTF8": "1", "POLARS_MAX_THREADS": "4"}


def _environment() -> dict:
    env = {**os.environ, **RUN_ENV}
    env.pop("PYTHONPATH", None)
    return env


def launch(label: str, pilot: bool = False, root: Optional[Path] = None, after: Optional[str] = None) -> Path:
    """rodar as a detached job. Returns the job folder, with log.txt and job.json. job.json records only RUN_ENV: the supervisor adds the rest of the environment when it starts the
    command, so a key or token in an environment variable never goes to disk."""
    from marketdata.services import job_runner

    run = Run(label, Path(root or project_root()))
    if not run.work.exists():
        raise FileNotFoundError(f"a rodada não foi preparada: {run.work}")
    argv = [sys.executable, "-m", "marketdata", "atualizar", "rodar", label, *(["--piloto"] if pilot else []), *(["--a-partir", after] if after else [])]
    job = job_runner.start(f"atualizar_{label}", argv, cwd=run.root, env=RUN_ENV, root=run.work / "tarefas", min_free_gb=JOB_FREE_MEMORY_GB)
    (run.work / "job.txt").write_text(str(job), encoding="utf8")
    return job


def execute(label: str, pilot: bool = False, root: Optional[Path] = None, after: Optional[str] = None) -> None:
    """The steps in order. A step interrupted by the memory watchdog is run again and resumes from the checkpoints; any other failure stops the run. A full run stores its signatures for the next incremental.
    The run holds the heavy-work lock of the PC (marketdata/live/conferencia.py) from start to end: it does not start while a conference runs, and a conference does not start while it runs."""
    from marketdata.live import conferencia

    try:
        with conferencia.uma_por_vez(f"atualizar rodar {label}{' --piloto' if pilot else ''}"):
            _execute(label, pilot, root, after)
    except conferencia.Ocupado as e:
        raise RuntimeError(f"a rodada não começou: {e}") from None


def _execute(label: str, pilot: bool, root: Optional[Path], after: Optional[str]) -> None:
    run = Run(label, Path(root or project_root()))
    earlier = Run(after, run.root) if after else None
    if earlier and pilot:
        raise ValueError("o piloto não tem rodada anterior: use --a-partir só na rodada inteira")
    curated_rules_guard(run)
    whole_restated = False
    if earlier:
        plan = plan_reuse(run, earlier)
        whole_restated = plan["reapresentado_inteiro"]
        print(json.dumps({k: v for k, v in plan.items() if k != "lista_mudaram"}, ensure_ascii=False), flush=True)
    elif not pilot:
        signatures(run)
    log = run.work / "memoria.log"
    env = _environment()
    for step, kind, config, workers in (PILOT_STEPS if pilot else STEPS):
        for attempt in range(1, RETRIES + 1):
            print(f"== {step} tentativa {attempt}", flush=True)
            output = run.work / f"{step}.t{attempt}.log"
            source = None if whole_restated and step.startswith("restated") else earlier
            with output.open("w", encoding="utf8") as stream:
                code = subprocess.run(_command(run, kind, config, workers, log, step, source), cwd=run.root, env=env, stdout=stream, stderr=subprocess.STDOUT).returncode
            if code == 0:
                print(f"== {step} concluída", flush=True)
                break
            if "interrompendo" not in output.read_text("utf8", errors="replace"):
                raise RuntimeError(f"{step} falhou: veja {output}")
        else:
            raise RuntimeError(f"{step}: desisti depois de {RETRIES} tentativas")
    if earlier:
        print(json.dumps({"ttm_policy_sha256": single_ttm_policy(run)}, ensure_ascii=False), flush=True)


def _read_cells(path: Path, companies: list) -> pl.DataFrame:
    return pl.scan_parquet(path).select(COMPARED).filter(pl.col("company_id").is_in(companies)).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10), *[pl.col(c).cast(pl.String) for c in ORIGIN if c != "component_documents"]).collect()


def _compare_batch(old: pl.DataFrame, new: pl.DataFrame) -> dict:
    key = ["company_id", "reference_date", "variable"]
    joined = old.join(new, on=key, how="full", suffix="@novo", coalesce=True, nulls_equal=True, validate="1:1")
    only_new = old.join(new, on=key, how="anti", nulls_equal=True).height + new.join(old, on=key, how="anti", nulls_equal=True).height
    changed = joined.filter(~pl.col("value").eq_missing(pl.col("value@novo")))
    origin = joined.filter(pl.any_horizontal(~pl.col(c).eq_missing(pl.col(f"{c}@novo")) for c in ORIGIN))
    return {"v17": old.height, "rodada": new.height, "sem_par": only_new, "valores": changed.height, "situacoes": joined.filter(~pl.col("status").eq_missing(pl.col("status@novo"))).height, "origens": origin.height,
            "exemplos": changed.select(*key, "value", "value@novo").head(3).rows()}


def compare(label: str, pilot: bool = False, root: Optional[Path] = None) -> dict:
    """Final cells of the run against the v17 ones, cell by cell, by batches of companies: a comparison of the whole panel at once has reached 19 GB. The companies are those of both sides, so a
    company the run lost counts its cells as without pair; a pilot compares only its own companies."""
    run = Run(label, Path(root or project_root()))
    report = {}
    for variant in VARIANTS:
        path = (run.work / "piloto" if pilot else run.work) / variant / "reintegrado/analytical_long.parquet"
        companies_of = lambda p: set(pl.scan_parquet(p).select("company_id").unique().collect()["company_id"].to_list())
        ran = companies_of(path)
        before = ran if pilot else companies_of(run.anchor(variant, "reintegrado/analytical_long.parquet"))
        companies = sorted(ran | before)
        total = {"companhias": len(companies), "so_v17": sorted(before - ran), "so_rodada": sorted(ran - before), "celulas_v17": 0, "celulas_rodada": 0, "sem_par": 0, "valores_diferentes": 0,
                 "situacoes_diferentes": 0, "origens_diferentes": 0, "exemplos": []}
        for start in range(0, len(companies), COMPARE_BATCH):
            part = companies[start:start + COMPARE_BATCH]
            batch = _compare_batch(_read_cells(run.anchor(variant, "reintegrado/analytical_long.parquet"), part), _read_cells(path, part))
            total["celulas_v17"] += batch["v17"]
            total["celulas_rodada"] += batch["rodada"]
            total["sem_par"] += batch["sem_par"]
            total["valores_diferentes"] += batch["valores"]
            total["situacoes_diferentes"] += batch["situacoes"]
            total["origens_diferentes"] += batch["origens"]
            total["exemplos"] = (total["exemplos"] + batch["exemplos"])[:6]
        report[variant] = total
        print(variant, json.dumps({k: v for k, v in total.items() if k != "exemplos"}), flush=True)
    report["identicas"] = all(not (v["valores_diferentes"] or v["situacoes_diferentes"] or v["origens_diferentes"] or v["sem_par"] or v["so_v17"] or v["so_rodada"]) for k, v in report.items() if k in VARIANTS)
    (run.work / ("comparacao_piloto_v17.json" if pilot else "comparacao_v17.json")).write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    return report


VERSIONS_OUT = "versoes_fora"  # the receipt line of the cells a left-out version changed (versions.FILE)
FIRST_VERSIONS = "versao1"  # the receipt line of the cells that read a first version of the RAD the earlier run did not have (marketdata/live/versao1.py)


def rewrite_violations(old: pl.DataFrame, new: pl.DataFrame, last_known: str) -> pl.DataFrame:
    """Cells of the earlier run that had a value and changed, although the new one was already available when that run ended: only a change in history does this."""
    key = ["company_id", "reference_date", "variable"]
    joined = old.filter(pl.col("value").is_not_null()).join(new, on=key, suffix="@novo", how="left", nulls_equal=True)
    changed = joined.filter(~pl.col("value").eq_missing(pl.col("value@novo")))
    return changed.filter(pl.col("result_available_from@novo").is_null() | (pl.col("result_available_from@novo").cast(pl.String).str.slice(0, 10) <= last_known))


def no_rewrite(label: str, after: str, root: Optional[Path] = None) -> dict:
    """Gate pit_no_rewrite of a run against an earlier run, written to the run folder."""
    run, earlier = Run(label, Path(root or project_root())), Run(after, Path(root or project_root()))
    report = rewrite_gate(earlier.work / "pit/reintegrado/analytical_long.parquet", json.loads(earlier.config("run_pit").read_text("utf8"))["documents"],
                          run.work / "pit/reintegrado/analytical_long.parquet") | {"contra": f"rodada {after}"}
    (run.work / "gate_pit_no_rewrite.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    return report


TRACKED = ("value", "result_available_from", "accepted_series_source_scopes")  # what a summary column of the panel reads from a cell (panel_delivery)


REASONS = "reasons"  # with rules that have marks, an empty cell whose reasons changed is a changed cell too (its __gap_cause and __gap_operand columns move)
ROUTE = "calculation_route"  # with rules that have marks, a cell whose route changed with the same value is a changed cell too (its __route_class and __gap columns move)


def _changed_cells(old: pl.DataFrame, new: pl.DataFrame, variables: list) -> pl.DataFrame:
    """Cells of ``variables`` that differ between two lineages, a value gained or lost included, with ``mudou_valor``: the value changed (a derived variable's source), or only
    its availability, source scopes, route or reasons (ROUTE and REASONS, when both sides read them) did (what the summary and companion columns read). ``campo_unico`` names the field when only one of them moved."""
    key = ["company_id", "reference_date", "variable"]
    fields = [c for c in (*TRACKED, ROUTE, REASONS) if c in old.columns and c in new.columns]
    kind = {c: pl.List(pl.String) if c in ("accepted_series_source_scopes", REASONS) else pl.String for c in fields}
    pick = lambda frame: frame.filter(pl.col("variable").is_in(variables)).select(*key, *fields)
    joined = pick(old).join(pick(new), on=key, how="full", suffix="@novo", coalesce=True, nulls_equal=True)
    differs = {c: ~pl.col(c).cast(kind[c]).eq_missing(pl.col(f"{c}@novo").cast(kind[c])) for c in fields}
    return joined.filter(pl.any_horizontal(*differs.values())).select(
        *key, differs["value"].alias("mudou_valor"),
        pl.concat_list(pl.when(d).then(pl.lit(c)) for c, d in differs.items()).list.drop_nulls().alias("_campos")).with_columns(
        pl.when(pl.col("_campos").list.len() == 1).then(pl.col("_campos").list.first()).alias("campo_unico")).drop("_campos")


def _first_version_cells(wrong: pl.DataFrame, first_versions: list, old_path: Path, new_path: Path) -> set:
    """Rewritten cells (``wrong``) a first version of the RAD that entered explains, as (company_id, reference_date, variable): the cell reads it now and did not before
    (component_documents, by its document_key or its number alone); or its calculation weighs it now and did not before (calculation_json) and the check of the accounting basis,
    which compares the versions, fails now and did not before (rules.UNPROVEN_BASIS in the reasons: a cited version alone decides nothing, since the check lists every difference
    between versions, also when it passes); or the cell reads one of these by its own formula (rules.read_from)."""
    from marketdata.live import rules as rule_files

    key = ["company_id", "reference_date", "variable"]
    ids = sorted({*first_versions, *(k.rsplit("|", 1)[-1] for k in first_versions)})
    cites = lambda column: pl.col(column).fill_null(pl.lit([], dtype=pl.List(pl.String))).list.eval(pl.element().is_in(ids)).list.any()
    roots = set(wrong.filter(cites("component_documents@novo") & ~cites("component_documents")).select(key).rows())
    lineage = _formulas([old_path, new_path], wrong.select(key))
    unproven = [set(frame.filter(pl.col("_avisos").list.eval(pl.element().is_in(sorted(rule_files.UNPROVEN_BASIS))).list.any()).select(key).rows()) for frame in lineage]
    failed = wrong.select(key).filter(pl.Series([cell in unproven[1] and cell not in unproven[0] for cell in wrong.select(key).iter_rows()], dtype=pl.Boolean),
                                      pl.col("company_id").is_in(sorted({k.split("|", 1)[0] for k in first_versions})))
    if failed.height:
        weighed, whole = [], "(?:" + "|".join(re.escape(k) for k in sorted(first_versions)) + r")(?:\D|$)"  # number 72 is not number 725
        for path in (old_path, new_path):
            text = _read_marks_source(path, failed["company_id"].unique().to_list(), failed, ("calculation_json",))
            weighed.append(set() if text is None else set(text.filter(pl.col("_texto").str.contains(whole)).select(key).rows()))
        roots |= weighed[1] - weighed[0]
    return rule_files.read_from(roots, wrong, lineage) if roots else roots


def read_rewrites(root: Path) -> list:
    """The rewritten cells read one by one (READ_FILE), each with the two values it was read with and the name of its reading."""
    path = Path(root) / READ_FILE
    text = json.loads(path.read_text("utf8")) if path.exists() else {"reescritas": [], "leituras": {}}
    keys = [(e["company_id"], e["reference_date"], e["variable"]) for e in text["reescritas"]]
    if len(set(keys)) != len(keys) or any(e["leitura"] not in text["leituras"] or {"valor_antes", "valor_depois"} - e.keys() for e in text["reescritas"]):
        raise ValueError(f"{READ_FILE}: célula repetida, sem os dois valores ou sem leitura")
    return text["reescritas"]


def _read_cells_of(wrong: pl.DataFrame, read_one_by_one: list, old_path: Path, new_path: Path) -> set:
    """Rewritten cells of ``read_one_by_one`` with exactly the two values they were read with, and those that read one of them by their own formula."""
    from marketdata.live import rules as rule_files

    known = {(e["company_id"], e["reference_date"], e["variable"], e["valor_antes"], e["valor_depois"]) for e in read_one_by_one}
    roots = {row[:3] for row in wrong.select("company_id", "reference_date", "variable", "value", "value@novo").iter_rows() if row in known}
    return rule_files.read_from(roots, wrong, _formulas([old_path, new_path], wrong.select("company_id", "reference_date", "variable"))) if roots else roots


def _withdrawn_cells(wrong: pl.DataFrame, withdrawn: list) -> pl.Series:
    """Rewritten cells that read a version left out (versions.FILE) before, or read its restatement now and not before: the left-out version's own change, one rule for every company."""
    gone = {e["document_key"] for e in withdrawn} | {str(e["document_id"]) for e in withdrawn}
    replacing = {e["substituta"] for e in withdrawn} | {e["substituta"].rsplit("|", 1)[-1] for e in withdrawn}
    cites = lambda column, ids: pl.col(column).fill_null(pl.lit([], dtype=pl.List(pl.String))).list.eval(pl.element().is_in(sorted(ids))).list.any()
    # the cell read the left-out version, or reads its restatement now and did not before: a cell that read the restatement on both sides changed for another reason
    return wrong.select(cites("component_documents", gone) | (cites("component_documents@novo", replacing) & ~cites("component_documents", replacing))).to_series()


READ_FILE, READ = "versionado/live/reescritas_lidas.json", "lida"  # the rewritten cells no mechanism explains, read one by one, and their receipt line


LINEAGE_MARK_COLUMNS = ("calculation_json", "formula", "calculation_route", "calculation_warnings", "reasons", "hypotheses_json", "component_documents")  # where a rule's marks are (R5e, 12/12/2026)


MARK_BATCH = 4  # companies whose lineage text is read at once: the mark columns of 40 companies took a process to 23 GB (R5e, 12/12/2026)


def _as_text(frame: pl.DataFrame) -> pl.DataFrame:
    key = ["company_id", "reference_date", "variable"]
    parts = [pl.col(c).list.eval(pl.element().cast(pl.String)).list.join(" ") if frame.schema[c].is_nested() else pl.col(c).cast(pl.String) for c in frame.columns if c not in key]
    return frame.select(*key, pl.concat_str(parts, separator=" ", ignore_nulls=True).alias("_texto")) if parts else frame.select(*key).with_columns(pl.lit(None, pl.String).alias("_texto"))


def _read_marks_source(source: Path, companies: list, cells: pl.DataFrame, wanted=LINEAGE_MARK_COLUMNS) -> Optional[pl.DataFrame]:
    """The ``wanted`` columns (all but the key when None) of ``cells`` in a lineage file, or in a folder of one file per company (integration_partitions), as text."""
    key = ["company_id", "reference_date", "variable"]
    source = Path(source)
    files = [source / f"{c}.parquet" for c in companies] if source.is_dir() else [source]
    files = [f for f in files if f.exists()]
    if not files:
        return None
    texts = []
    for file in files:
        # one file at a time, each with its own schema: a company whose lists are all empty writes them as List(Null), and a scan of several files
        # takes the types of the first one (rehearsal of 25/12/2026: BR_CVM_000140 first in its batch stopped the assembly)
        schema = pl.read_parquet_schema(file)
        columns = [c for c in (wanted if wanted is not None else schema) if c in schema and c not in key]
        if not set(key) <= set(schema) or not columns:
            continue
        frame = (pl.scan_parquet(file).select(*key, *columns).filter(pl.col("company_id").is_in(companies))
                 .with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10)).collect())
        texts.append(_as_text(frame.join(cells, on=key, how="semi")))
    return pl.concat(texts) if texts else None


def _cell_marks(cells: pl.DataFrame, rules: list, new_path: Path, old: pl.DataFrame, extra: list) -> pl.DataFrame:
    """rules.lineage_marks of ``cells`` (the changed ones of a batch): the text of their lineage in the new run (LINEAGE_MARK_COLUMNS), their documents in the earlier one
    (``old``) and in each of ``extra`` (the run's integration receipt, whole rows, and its integration partitions, where a rule that emptied a cell left its reason before
    the accepted quarters filled it again), read MARK_BATCH companies at a time."""
    from marketdata.live import rules as rule_files

    key = ["company_id", "reference_date", "variable"]
    found = []
    companies = cells["company_id"].unique().sort().to_list()
    for start in range(0, len(companies), MARK_BATCH):
        group = companies[start:start + MARK_BATCH]
        mine = cells.filter(pl.col("company_id").is_in(group)).select(key).unique()
        parts = [_read_marks_source(new_path, group, mine)]
        if "component_documents" in old.columns:
            parts.append(_as_text(old.filter(pl.col("company_id").is_in(group)).select(*key, "component_documents").join(mine, on=key, how="semi")))
        for source, wanted in extra:
            parts.append(_read_marks_source(source, group, mine, wanted))
        parts = [p for p in parts if p is not None and p.height]
        if parts:
            text = pl.concat(parts).group_by(key).agg(pl.col("_texto").drop_nulls().str.join(" "))
            found.append(rule_files.lineage_marks(text, rules))
    return pl.concat(found) if found else rule_files.lineage_marks(pl.DataFrame(schema={k: pl.String for k in [*key, "_texto"]}), rules)


def _formulas(paths: list, cells: pl.DataFrame) -> list:
    """The formula, route and ``_avisos`` (reasons and warnings) of ``cells`` in each lineage file: what rules.cells_read reads."""
    key, words = ["company_id", "reference_date", "variable"], pl.List(pl.String)
    columns = {"formula": pl.String, ROUTE: pl.String, "reasons": words, "calculation_warnings": words}
    companies, frames = cells["company_id"].unique().to_list(), []
    for path in paths:
        has = pl.read_parquet_schema(path)
        frames.append(pl.scan_parquet(path).filter(pl.col("company_id").is_in(companies)).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
                      .select(*key, *[(pl.col(c) if c in has else pl.lit(None)).cast(t).alias(c) for c, t in columns.items()])
                      .join(cells.lazy(), on=key, how="semi")
                      .select(*key, "formula", ROUTE, pl.concat_list(pl.col(c).fill_null(pl.lit([], dtype=words)) for c in ("reasons", "calculation_warnings")).alias("_avisos")).collect())
    return frames


def _marks_of_changes(tracked: pl.DataFrame, rules: list, old_path: Path, new_path: Path, old: pl.DataFrame, extra: list) -> pl.DataFrame:
    """_cell_marks of the changed cells, and those a cell without any takes from the changed cells its formula reads (rules.inherited_marks). The marks of a rule that only
    moves dates (rules.DATE_ONLY) only count on a cell where nothing but the date moved."""
    from marketdata.live import rules as rule_files

    key = ["company_id", "reference_date", "variable"]
    marks = _cell_marks(tracked.select(key), rules, new_path, old, extra)
    moved = tracked.filter("mudou_valor").select(key)
    dates = [r["id"] for r in rules if r.get(rule_files.DATE_ONLY)]
    if dates:
        only_date = tracked.filter(pl.col("campo_unico") == "result_available_from").select(key)
        kept = marks.join(only_date, on=key, how="anti").with_columns(pl.col("_marcas").list.set_difference(pl.lit(dates, dtype=pl.List(pl.String)))).filter(pl.col("_marcas").list.len() > 0)
        marks = pl.concat([marks.join(only_date, on=key, how="semi"), kept])
    return rule_files.inherited_marks(marks, moved, _formulas([old_path, new_path], moved.join(marks, on=key, how="anti")), rules)


def marked_changes(old_path: Path, new_path: Path, rules: list, suffix: str = "", partitions: Optional[Path] = None) -> pl.DataFrame:
    """The cells of two lineages of one view that changed (_changed_cells, the route included) and carry the marks of a rule (rules.MARKS), as
    (company_id, reference_date, variable + ``suffix``, mudou_valor, campo_unico, _marcas): the restated view's for the panel's ``*_restated`` columns, which update.rewrite_gate (point in time)
    does not see. Empty without rules with marks or without the earlier lineage."""
    from marketdata.live import rules as rule_files

    schema = {"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "mudou_valor": pl.Boolean, "campo_unico": pl.String, "_marcas": pl.List(pl.String)}
    if not any(rule_files.marked(r) for r in rules or []) or old_path is None or not Path(old_path).exists() or not Path(new_path).exists():
        return pl.DataFrame(schema=schema)
    both = set(pl.read_parquet_schema(old_path)) & set(pl.read_parquet_schema(new_path))
    columns = ["company_id", "reference_date", "variable", *[c for c in (*TRACKED, ROUTE, REASONS, "component_documents") if c in both]]
    named = lambda names: sorted(n for n in names if rule_files.rule_of(n, rules, "variaveis", rule_files.ANY_MARK) or any(rule_files.derived_spec(n, r, "variaveis") for r in rules))
    extra = [(Path(partitions), ("reasons", "calculation_warnings", "hypotheses_json"))] if partitions is not None and Path(partitions).exists() else []
    companies = pl.scan_parquet(new_path).select("company_id").unique().collect()["company_id"].sort().to_list()
    found = []
    for start in range(0, len(companies), COMPARE_BATCH):
        part = companies[start:start + COMPARE_BATCH]
        read = lambda path: pl.scan_parquet(path).select(columns).filter(pl.col("company_id").is_in(part)).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10)).collect()
        old, new = read(old_path), read(new_path)
        tracked = _changed_cells(old, new, named(set(old["variable"].unique().to_list()) | set(new["variable"].unique().to_list())))
        if tracked.height:
            marks = _marks_of_changes(tracked, rules, old_path, new_path, old, extra)
            found.append(tracked.join(marks, on=["company_id", "reference_date", "variable"], how="inner"))
    if not found:
        return pl.DataFrame(schema=schema)
    return pl.concat(found).with_columns(pl.col("variable") + suffix).select(list(schema)).cast(schema)


def _apart(wrong: pl.DataFrame, cells: set, line: str) -> tuple:
    """(the ``cells`` of ``wrong``, under the receipt line ``line``, and the others)."""
    mask = pl.Series([cell in cells for cell in wrong.select("company_id", "reference_date", "variable").iter_rows()], dtype=pl.Boolean)
    return wrong.filter(mask).select("company_id", "reference_date", "variable", "value", "value@novo").with_columns(pl.lit(line).alias("regra")), wrong.filter(~mask)


def rewrite_gate(old_path: Path, old_documents: str, new_path: Path, rules: Optional[list] = None, allowed_out: Optional[Path] = None, withdrawn: Optional[list] = None,
                 sources_out: Optional[Path] = None, recipes: Optional[Path] = None, partitions: Optional[Path] = None, first_versions: Optional[list] = None,
                 read_one_by_one: Optional[list] = None) -> dict:
    """Gate pit_no_rewrite on the first-reported cells of two lineages, by batches of companies: the earlier one with the documents it knew, and the new one. A run folder or a release works
    as the earlier side, since a release keeps its lineage and documents. With ``rules`` (marketdata.live.rules), a rewritten cell a rule covers (rules.attach_cells: a direct variable, or a
    derived one whose source changed) is counted under that rule and written to ``allowed_out``; only the others fail the gate. ``sources_out`` gets the changed cells of every variable a
    rule names or reads (_changed_cells), for the gap lock and the summary columns; with rules that have marks (rules.MARKS), every changed cell and every rewritten one
    carries ``_marcas``, the rules whose marks its lineage holds (_cell_marks: the new run's LINEAGE_MARK_COLUMNS, the documents of both sides, ``recipes``, the run's
    integration receipt, and ``partitions``, its integration partitions), read only for the changed cells. ``withdrawn`` (versions.load): a rewritten cell that read a left-out version before, or reads its restatement now, is counted apart (VERSIONS_OUT), before the rules.
    ``first_versions`` (document_key): the first versions of the RAD the run added, known before the restatement the earlier run read in their place (decision of 08/12/2026). A cell no rule
    covers and one of them explains (_first_version_cells) is counted apart (FIRST_VERSIONS): the history changes because the document of the time entered, one rule for every company.
    ``read_one_by_one`` (read_rewrites): what is left and was read cell by cell, with these exact values, is counted apart too (READ)."""
    from marketdata.live import rules as rule_files

    old_schema, new_schema = set(pl.read_parquet_schema(old_path)), set(pl.read_parquet_schema(new_path))
    both_schemas = old_schema & new_schema
    with_marks = any(rule_files.marked(r) for r in rules or [])
    columns = ["company_id", "reference_date", "variable", "value", "result_available_from"] + (["component_documents"] if withdrawn or first_versions or (with_marks and "component_documents" in both_schemas) else []) + \
        (["accepted_series_source_scopes"] if rules and "accepted_series_source_scopes" in both_schemas else []) + [c for c in (ROUTE, REASONS) if with_marks and c in both_schemas]
    extra = [(Path(path), wanted) for path, wanted in ((recipes, None), (partitions, ("reasons", "calculation_warnings", "hypotheses_json")))
             if with_marks and path is not None and Path(path).exists()]
    sources = {s for r in rules or [] for spec in r.get("derivadas", {}).values() for s in spec["fontes"]}
    named = lambda names: sorted(sources | {n for n in names if rule_files.rule_of(n, rules, "variaveis", rule_files.ANY_MARK) or any(rule_files.derived_spec(n, r, "variaveis") for r in rules)})
    last_known = pl.read_parquet(old_documents, columns=["filing_date"])["filing_date"].cast(pl.String).str.slice(0, 10).max()
    companies = pl.scan_parquet(old_path).select("company_id").unique().collect()["company_id"].sort().to_list()
    checked, changed, examples, by_rule, allowed, moved, out, first, read_cells = 0, 0, [], {}, [], [], 0, 0, 0
    for start in range(0, len(companies), COMPARE_BATCH):
        part = companies[start:start + COMPARE_BATCH]
        read = lambda path, wanted: pl.scan_parquet(path).select(wanted).filter(pl.col("company_id").is_in(part)).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10)).collect()
        old, new = read(old_path, columns), read(new_path, columns)
        wrong = rewrite_violations(old, new, last_known)
        if withdrawn and wrong.height:
            mask = _withdrawn_cells(wrong, withdrawn)
            if mask.any():
                out += int(mask.sum())
                allowed.append(wrong.filter(mask).select("company_id", "reference_date", "variable", "value", "value@novo").with_columns(pl.lit(VERSIONS_OUT).alias("regra")))
            wrong = wrong.filter(~mask)
        rewritten = wrong
        if rules:
            tracked = _changed_cells(old, new, named(set(old["variable"].unique().to_list()) | set(new["variable"].unique().to_list())))
            if with_marks:
                marks = _marks_of_changes(tracked, rules, old_path, new_path, old, extra)
                tracked = tracked.join(marks, on=["company_id", "reference_date", "variable"], how="left").with_columns(pl.col("_marcas").fill_null(pl.lit([], dtype=pl.List(pl.String))))
                wrong = wrong.join(marks, on=["company_id", "reference_date", "variable"], how="left").with_columns(pl.col("_marcas").fill_null(pl.lit([], dtype=pl.List(pl.String))))
            moved.append(tracked)
            changed_sources = tracked.filter("mudou_valor")
        if rules and wrong.height:
            wrong = rule_files.attach_cells(wrong, rules, changed_sources)
            covered = wrong.filter(pl.col("regra").is_not_null())
            for (rule,), group in covered.group_by("regra"):
                by_rule[rule] = by_rule.get(rule, 0) + group.height
            allowed.append(covered.select("company_id", "reference_date", "variable", "value", "value@novo", "regra"))
            wrong = wrong.filter(pl.col("regra").is_null()).drop("_marcas", strict=False)
        if first_versions and wrong.height:
            # among every rewritten cell: what a rule covers may be the source of what it does not
            taken, wrong = _apart(wrong, _first_version_cells(rewritten, first_versions, old_path, new_path), FIRST_VERSIONS)
            first += taken.height
            allowed.append(taken)
        if read_one_by_one and wrong.height:
            taken, wrong = _apart(wrong, _read_cells_of(wrong, read_one_by_one, old_path, new_path), READ)
            read_cells += taken.height
            allowed.append(taken)
        checked += old.height
        changed += wrong.height
        examples = (examples + wrong.select("company_id", "reference_date", "variable", "value", "value@novo").head(3).rows())[:9]
    report = {"ultimo_documento_anterior": last_known, "celulas_conferidas": checked, "reescritas": changed, "exemplos": examples, "ok": changed == 0}
    if withdrawn:
        report["reescritas_versoes_fora"] = out
    if first_versions:
        report["reescritas_versao1"] = first
    if read_one_by_one:
        report["reescritas_lidas"] = read_cells
    if rules:
        report["reescritas_por_regra"] = dict(sorted(by_rule.items()))
        if sources_out is not None:
            (pl.concat(moved) if moved else pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "mudou_valor": pl.Boolean, "campo_unico": pl.String})).write_parquet(sources_out)
    if (rules or withdrawn or first_versions or read_one_by_one) and allowed_out is not None:
        frame = pl.concat(allowed) if allowed else pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "value": pl.Float64,
                                                                         "value@novo": pl.Float64, "regra": pl.String})
        frame.sort("regra", "company_id", "reference_date", "variable").write_parquet(allowed_out)
    return report


CAPITALIZATION_FLAGS = {"base_capitalizacao": "--base-capitalizacao", "regras": "--regras", "esperado": "--esperado", "saida": "--saida", "revisao": "--revisao",
                        "fre": "--fre", "eventos": "--eventos", "extremos": "--extremos", "log_auditoria": "--log-auditoria", "log_anterior": "--log-anterior",
                        "mes_cobertura": "--mes-cobertura", "ultimo_mes_congelado": "--ultimo-mes-congelado", "fre_capital": "--fre-capital",
                        "patrimonio": "--patrimonio", "sem_teste_c": "--sem-teste-c", "base_inteira": "--base-inteira", "comparar": "--comparar",
                        "cotahist": "--cotahist", "sem_liquidez_classe": "--sem-liquidez-classe"}
# sem padrão o mês da cobertura: o último mês da própria tabela sempre tem linha; --esperado só na reprodução (sem --anterior)
CAPITALIZATION_REQUIRED = ("base_capitalizacao", "regras", "saida", "mes_cobertura")


def capitalization(args) -> dict:
    """atualizar capitalizacao (marketdata/live/capitalizacao.py): sem --anterior, a reprodução de A, B e C da capitalização única com as regras de
    --regras e a conferência de --esperado; com --anterior (a tabela vigente), o mês novo: a linha-base nova emendada depois do mês congelado."""
    from marketdata.live import capitalizacao

    anterior = None if args.anterior == "latest" else args.anterior
    if getattr(args, "base_inteira", None):
        sobra = [f for k, f in CAPITALIZATION_FLAGS.items() if k in ("esperado", "revisao", "extremos", "log_auditoria", "log_anterior", "ultimo_mes_congelado")
                 and getattr(args, k, None) is not None] + (["--anterior"] if anterior is not None else [])
        if sobra:
            raise SystemExit(f"--base-inteira não aceita {', '.join(sobra)}: nada fica congelado, e os insumos da reprodução de 03/12/2026 não se aplicam")
        missing = [CAPITALIZATION_FLAGS[k] for k in CAPITALIZATION_REQUIRED if getattr(args, k, None) is None]
        if missing:
            raise SystemExit(f"capitalizacao pede {', '.join(missing)}")
        return capitalizacao.executar_base_inteira(args.rotulo, args.base_capitalizacao, args.regras, args.saida, meses_cobertura=args.mes_cobertura,
                                                   fre=args.fre, eventos=args.eventos, fre_capital=getattr(args, "fre_capital", None),
                                                   patrimonio=getattr(args, "patrimonio", None), sem_teste_c=bool(getattr(args, "sem_teste_c", None)),
                                                   comparar=getattr(args, "comparar", None), cotahist=getattr(args, "cotahist", None),
                                                   sem_liquidez_classe=bool(getattr(args, "sem_liquidez_classe", None)))
    if getattr(args, "comparar", None) is not None:
        raise SystemExit("--comparar só vale com --base-inteira")
    if getattr(args, "cotahist", None) is not None or getattr(args, "sem_liquidez_classe", None):
        raise SystemExit("--cotahist e --sem-liquidez-classe só valem com --base-inteira")
    required = CAPITALIZATION_REQUIRED + (() if anterior is not None else ("esperado",))
    missing = [CAPITALIZATION_FLAGS[k] for k in required if getattr(args, k, None) is None]
    if missing:
        raise SystemExit(f"capitalizacao pede {', '.join(missing)}")
    return capitalizacao.executar(args.rotulo, args.base_capitalizacao, args.regras, args.esperado, args.saida, revisao=args.revisao, fre=args.fre,
                                  eventos=args.eventos, extremos=args.extremos, log_auditoria=args.log_auditoria, logs_anteriores=args.log_anterior,
                                  anterior=anterior, meses_cobertura=args.mes_cobertura,
                                  ultimo_mes_congelado=getattr(args, "ultimo_mes_congelado", None), fre_capital=getattr(args, "fre_capital", None),
                                  patrimonio=getattr(args, "patrimonio", None), sem_teste_c=bool(getattr(args, "sem_teste_c", None)))


def fre_capital(args) -> dict:
    """atualizar fre-capital: baixa o FRE dos dados abertos da CVM, de 2010 ao ano corrente, para a pasta nova --saida (capitalizacao.baixar_fre),
    a fonte do capital da parte C nos meses novos. Os pacotes são dados não confiáveis: a pasta fica fora do projeto e nada dela é executado."""
    from marketdata.live import capitalizacao

    if getattr(args, "saida", None) is None:
        raise SystemExit("fre-capital pede --saida (uma pasta nova, fora do projeto)")
    outras = [flag for name, flag in CAPITALIZATION_FLAGS.items() if name != "saida" and getattr(args, name, None) is not None]
    if outras:
        raise SystemExit(f"{', '.join(outras)} não vale em fre-capital")
    hoje = date.today()
    registro = capitalizacao.baixar_fre(range(capitalizacao.FRE_ANO_INICIAL, hoje.year + 1), args.saida, hoje=hoje)
    return {"rotulo": args.rotulo, "saida": str(args.saida)} | registro


EBITDA_FLAGS = {"coleta": "--coleta", "documentos": "--documentos", "pdfs": "--pdfs", "revisado_em": "--revisado-em",
                "exercicio_nao_civil": "--exercicio-nao-civil"}
EBITDA_REQUIRED = ("coleta", "documentos", "pdfs", "revisado_em", "saida")


def disclosed_ebitda(args) -> dict:
    """atualizar ebitda-divulgado (marketdata/live/ebitda_divulgado.py): o catálogo do EBITDA divulgado sem ajuste que o juiz do motor lê, a partir
    de uma coleta no contrato da 6a; as linhas que ficam fora vão para linhas_fora.csv, com a causa. Nenhum valor do painel muda aqui."""
    from marketdata.live import ebitda_divulgado

    missing = [EBITDA_FLAGS.get(k, "--" + k) for k in EBITDA_REQUIRED if getattr(args, k, None) is None]
    if missing:
        raise SystemExit(f"ebitda-divulgado pede {', '.join(missing)}")
    outras = [flag for name, flag in CAPITALIZATION_FLAGS.items() if name != "saida" and getattr(args, name, None) is not None]
    if outras:
        raise SystemExit(f"{', '.join(outras)} não vale em ebitda-divulgado")
    date.fromisoformat(args.revisado_em)
    return ebitda_divulgado.executar(args.rotulo, args.coleta, args.documentos, args.pdfs, args.saida, args.revisado_em,
                                     nao_civil=args.exercicio_nao_civil)


def attribute(args) -> dict:
    """atualizar atribuir (marketdata/live/atribuicao.py), under the heavy-work lock: the cells that changed between two runs, each with its cause."""
    from marketdata.live import atribuicao, conferencia

    if not args.a_partir:
        raise SystemExit("atribuir pede --a-partir (a rodada anterior)")
    outras = [flag for name, flag in CAPITALIZATION_FLAGS.items() if name != "saida" and getattr(args, name, None) is not None]
    if outras:
        raise SystemExit(f"{', '.join(outras)} não vale em atribuir")
    if conferencia.trava_minha():
        return atribuicao.executar(args.rotulo, args.a_partir, args.regra or (), args.saida)
    with conferencia.uma_por_vez(f"atualizar atribuir {args.rotulo}"):
        return atribuicao.executar(args.rotulo, args.a_partir, args.regra or (), args.saida)


def _live_code() -> str:
    """The identity of the code that prepares and publishes (marketdata/live), recorded at preparation: the version compares it with the code at publication
    (marketdata/live/versao.py)."""
    from marketdata.live import versao

    return versao.live_code()


def _live_rules(root: Path) -> dict:
    """The sha256 of the contract rule files as the preparation read them (marketdata/live/versao.py, RULE_FILES)."""
    from marketdata.live import versao

    return versao.live_rules(root)


def version(args) -> dict:
    """atualizar versao: a versão Base X.Y de uma release do catálogo (marketdata/live/versao.py). Com --reclassificar (rótulo todas), as releases
    anteriores ao esquema recebem as versões do registro curado; com --marcar, a tag git da versão no commit registrado."""
    from marketdata.live import release, versao

    root = release.project_root()
    path = root / release.LIVE_CATALOG
    catalog = json.loads(path.read_text("utf8")) if path.exists() else {"releases": {}}
    if args.reclassificar:
        if args.rotulo != "todas":
            raise SystemExit("--reclassificar vale para o catálogo inteiro: use o rótulo todas")
        return reclassify_versions(root, catalog)
    versions = versao.catalog_versions(catalog)
    label = versao.find(versions, args.rotulo) or (catalog.get("latest") if args.rotulo == "latest" else args.rotulo)
    if label not in versions:
        raise SystemExit(f"{args.rotulo}: sem versão no catálogo")
    if args.marcar:
        if label == versao.ANCHOR:
            raise SystemExit("a v17 já tem a tag v17-final")
        return {"rotulo": label, **versao.tag(versions[label], label)}
    return {"rotulo": label, **versions[label]}


def reclassify_versions(root: Path, catalog: dict) -> dict:
    """As versões do registro curado no catálogo, com o método lido agora onde ainda se lê (pasta da rodada, base); o código da época não se
    conhece e fica desconhecido. O catálogo anterior fica copiado ao lado, como em cada registro."""
    from marketdata.live import release, versao
    from marketdata.utils.files import atomic_write_bytes
    from marketdata.utils.paths import localizar

    entries = json.loads(localizar(versao.REGISTRY, root).read_text("utf8"))["releases"]
    methods = {}
    for label in catalog.get("releases", {}):
        receipt = json.loads((root / release.LIVE / label / release.RELEASE_FILE).read_text("utf8"))
        work = Run(receipt["rodada"], root).work if receipt.get("rodada") and not Path(str(receipt["rodada"])).is_absolute() else Path(str(receipt.get("rodada") or ""))
        method = versao.panel_method(work, root, code={}) if work.is_dir() else {p: None for p in versao.PANEL_PARTS}
        method |= {"codigo_do_motor_vivo": None, "regras_de_contrato": None}  # the code and the contract rules of that time are not known now
        if receipt.get("base"):
            method |= versao.base_method(root / receipt["base"]["pasta"]) | {"codigo_da_base": None, "cadeia": None}
        methods[label] = method
    versions = versao.reclassify(catalog, entries, methods)
    path = root / release.LIVE_CATALOG
    backup = path.with_name(f"catalogo_live_antes_versoes_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}.json")
    backup.write_bytes(path.read_bytes())
    atomic_write_bytes(path, json.dumps({**catalog, "versoes": versions}, ensure_ascii=False, indent=1).encode("utf8"))
    return {"catalogo": str(path), "copia_anterior": str(backup), "versoes": {k: {f: v[f] for f in ("numero", "completa", "tag", "commit")} for k, v in versions.items()},
            "metodo_conhecido": {k: sorted(p for p, d in v["metodo"].items() if d) for k, v in versions.items()}}


def run(args) -> None:
    if args.acao == "versao":
        print(json.dumps(version(args), ensure_ascii=False, indent=1, default=str))
        return
    if (getattr(args, "reclassificar", False) or getattr(args, "marcar", False)) and args.acao != "versao":
        raise SystemExit("--reclassificar e --marcar só valem em versao")
    if getattr(args, "cadeia", None) is not None and args.acao != "base":
        raise SystemExit("--cadeia só vale em base")
    if getattr(args, "regra", None) and args.acao not in ("publicar", "atribuir"):
        raise SystemExit("--regra só vale em publicar e atribuir")
    if getattr(args, "textos", None) is not None and args.acao != "publicar":
        raise SystemExit("--textos só vale em publicar")
    misplaced = [flag for name, flag in EBITDA_FLAGS.items() if getattr(args, name, None) is not None and args.acao != "ebitda-divulgado"]
    if misplaced:
        raise SystemExit(f"{', '.join(misplaced)} só vale em ebitda-divulgado")
    if args.acao == "ebitda-divulgado":
        print(json.dumps(disclosed_ebitda(args), ensure_ascii=False, indent=1, default=str))
        return
    if args.acao == "fre-capital":
        print(json.dumps(fre_capital(args), ensure_ascii=False, indent=1, default=str))
        return
    if args.acao == "atribuir":
        print(json.dumps(receipt := attribute(args), ensure_ascii=False, indent=1, default=str))
        if not receipt["ok"]:
            raise SystemExit(1)
        return
    misplaced = [flag for name, flag in CAPITALIZATION_FLAGS.items() if getattr(args, name, None) is not None and args.acao != "capitalizacao"]
    if misplaced:
        raise SystemExit(f"{', '.join(misplaced)} só vale em capitalizacao")
    if args.acao == "capitalizacao":
        print(json.dumps(capitalization(args), ensure_ascii=False, indent=1, default=str))
        return
    if getattr(args, "juiz_ebitda", None) is not None and (args.acao != "preparar" or args.safra):
        raise SystemExit("--juiz-ebitda só vale em preparar sem --safra (a rodada é inteira; a safra herda as configurações da rodada anterior)")
    if getattr(args, "contratos_v17", False) and (args.acao != "preparar" or args.safra):
        raise SystemExit("--contratos-v17 só vale em preparar sem --safra")
    if args.acao == "preparar" and getattr(args, "versao1", False):
        if args.safra or args.ate or not args.a_partir or args.dicionario:
            raise SystemExit("--versao1 pede --a-partir e não aceita --safra, --ate nem --dicionario (soma as versões do RAD às entradas da rodada anterior)")
        print(json.dumps(prepare_first_versions(args.rotulo, args.a_partir, revenue_breaks=getattr(args, "quebras_receita", False),
                                                vintages=tuple(getattr(args, "safra_guardada", None) or ())), ensure_ascii=False, indent=1, default=str))
    elif args.acao == "preparar" and args.safra:
        if args.ate or not args.a_partir or args.dicionario:
            raise SystemExit("--safra pede --a-partir e não aceita --ate nem --dicionario (a safra herda o dicionário da rodada anterior)")
        print(json.dumps(prepare_vintage(args.rotulo, args.safra, args.a_partir, versions_out=getattr(args, "versoes_fora", False),
                                         revenue_breaks=getattr(args, "quebras_receita", False)), ensure_ascii=False, indent=1))
    elif args.acao == "preparar":
        print(json.dumps(prepare(args.rotulo, args.ate, minimum_gb=MIN_FREE_INCREMENTAL_GB if args.a_partir else MIN_FREE_GB, dictionary=args.dicionario,
                                 versions_out=getattr(args, "versoes_fora", False), revenue_breaks=getattr(args, "quebras_receita", False),
                                 disclosed_judge=getattr(args, "juiz_ebitda", None), v17_contracts=getattr(args, "contratos_v17", False)),
                         ensure_ascii=False, indent=1))
    elif args.acao == "rodar" and args.destacado:
        print(launch(args.rotulo, args.piloto, after=args.a_partir))
    elif args.acao == "rodar":
        execute(args.rotulo, args.piloto, after=args.a_partir)
    elif args.acao == "publicar":
        from marketdata.live import release

        receipt = release.publish(args.rotulo, args.anterior, only_build=args.so_montar, rules=getattr(args, "regra", None), texts=getattr(args, "textos", None))
        print(json.dumps({k: v for k, v in receipt.items() if k not in ("companhias_com_entrada_nova", "sha256")}, ensure_ascii=False, indent=1, default=str))
    elif args.acao == "mercado":
        from marketdata.live import release

        if not args.mercado:
            raise SystemExit("mercado pede --mercado <pasta com mercado.json>")
        receipt = release.with_market(args.rotulo, Path(args.mercado), args.anterior, only_build=args.so_montar)
        print(json.dumps({k: v for k, v in receipt.items() if k not in ("companhias_com_entrada_nova", "sha256")}, ensure_ascii=False, indent=1, default=str))
    elif args.acao == "base":
        from marketdata.live import release

        if not args.base:
            raise SystemExit("base pede --base <pasta da base viva>")
        receipt = release.with_base(args.rotulo, Path(args.base), args.anterior, only_build=args.so_montar, chain=getattr(args, "cadeia", None))
        print(json.dumps({k: v for k, v in receipt.items() if k not in ("companhias_com_entrada_nova", "sha256")}, ensure_ascii=False, indent=1, default=str))
    elif args.acao == "reescrita":
        report = no_rewrite(args.rotulo, args.a_partir)
        print(json.dumps(report, ensure_ascii=False, indent=1, default=str))
        if not report["ok"]:
            raise SystemExit(1)
    else:
        print(json.dumps(compare(args.rotulo, args.piloto), ensure_ascii=False, indent=1, default=str))
