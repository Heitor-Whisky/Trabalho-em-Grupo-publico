"""Bloco 8, etapa 8.6: as camadas da trilha da base viva, por marketdata/live/base.py (o controle em data/audits/bloco8_20261126/base/controle_camadas.py
prova que as mesmas funções, sobre as entradas da v17, dão as saídas da v17).

Executar da raiz: python data/research/base_viva_bloco8_20261126/montar.py
Entradas:
- a trilha PIT do release bloco8_1. A linhagem lê o arquivo publicado (data/live/bloco8_1/linhagem_pit.parquet). As rotas de TTM e a regra B3 precisam
  do calculation_json, que o release não publica: leem a trilha completa da rodada (C:/motor_execucoes/vivo_bloco7_1/pit/reintegrado), provada igual à
  publicada nas colunas comuns, e as contas candidatas da mesma rodada;
- os documentos do release (data/live/bloco8_1/documentos.parquet);
- a formação viva (FORMACAO, a B de 8.5) e as sucessões de data/research/formacao_viva_bloco8_20261126 (a Brisanet pela regra D1 entra como sucessora);
- as tabelas curadas da v17 (as mesmas do controle) e o log da curadoria viva da capitalização (ff3_capitalizacao_bloco8_20261126).
Saídas nesta pasta: metadados.parquet, revisoes_conhecidas_por_linha.csv, equivalencia_escopo_b3.csv, equivalencia_escopo_b3_teste.csv, marcas.csv,
relatorio.json (as chaves curadas sem linha na formação viva e as marcas por coluna) e manifest.json (sha256 das entradas e das saídas). As marcas
refeitas sobre a formação A dão o mesmo arquivo (conferido aqui). Uma saída existente diferente do recalculado para a execução.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.live import base
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
RUN = Path("C:/motor_execucoes/vivo_bloco7_1")
TRAIL = RUN / "pit/reintegrado/analytical_long.parquet"
PUBLISHED = ROOT / "data/live/bloco8_1/linhagem_pit.parquet"
DOCUMENTS = ROOT / "data/live/bloco8_1/documentos.parquet"
ACCOUNTS = [RUN / f"insumos/{s}_candidate_accounts_v17.parquet" for s in ("basic", "legacy", "current")]
FORMACAO = Path("C:/motor_execucoes/bloco8_formacao_2")
FORMATION, FORMATION_A = FORMACAO / "B/resultado/painel_formacao.parquet", FORMACAO / "A/resultado/painel_formacao.parquet"
CONFIG = ROOT / "examples/prepare_didactic_panel_v17.json"
sys.path.insert(0, str(ROOT / "data/audits/bloco8_20261126/base"))
from controle_camadas import FORMATION as FORMATION_V17, SOURCES as V17_SOURCES  # noqa: E402

SOURCES = base.FlagSources(**{**V17_SOURCES.__dict__, "successions": ROOT / "data/research/formacao_viva_bloco8_20261126/sucessoes_liquidez.csv",
                              "live_capitalization": (ROOT / "data/research/ff3_capitalizacao_bloco8_20261126/correcoes_capitalizacao_bloco8.csv",),
                              "anchor": FORMATION_V17})
COMMON = ["company_id", "reference_date", "variable", "value", "knowledge_date", "observation_document", "calculation_route", "component_documents",
          "calculation_warnings", "accepted_series_source_scopes", "status", "unit"]


def same_trail():
    """The run's full trail is the published one in every common column the layers read."""
    k = ["company_id", "reference_date", "variable"]
    a = pl.scan_parquet(PUBLISHED).select(COMMON).collect(engine="streaming").sort(k)
    b = pl.scan_parquet(TRAIL).select(COMMON).collect(engine="streaming").sort(k)
    if not a.equals(b):
        raise SystemExit("a trilha da rodada difere da publicada no bloco8_1")
    return a.height


def write(frame: pl.DataFrame, name: str) -> None:
    path = O / name
    if path.suffix == ".parquet":
        if path.exists() and not pl.read_parquet(path).equals(frame):
            raise SystemExit(f"{name} existente difere do recalculado")
        if not path.exists():
            frame.write_parquet(path, compression="zstd")
        return
    text = frame.write_csv()
    if path.exists() and path.read_text("utf8") != text:
        raise SystemExit(f"{name} existente difere do recalculado")
    path.write_text(text, encoding="utf8", newline="")


def main():
    cfg = json.loads(CONFIG.read_text("utf8"))
    if "--sem-arrendamento" in sys.argv:  # rodada inteira nova (decisão B2 de 08/12/2026): a linhagem lê a dívida sem arrendamento
        cfg = base.debt_without_leases(cfg)
    cells = same_trail()
    lineage = base.lineage(PUBLISHED, base.lineage_variables(cfg))
    revisions = base.known_revisions(FORMATION, lineage, DOCUMENTS)
    catalog, tested = base.scope_equivalence(TRAIL, lineage, ACCOUNTS, DOCUMENTS)
    conflicts = base.ttm_conflicts(TRAIL)
    marks, report = base.row_flags(FORMATION, TRAIL, revisions, SOURCES, conflicts)
    marks_a, _ = base.row_flags(FORMATION_A, TRAIL, base.known_revisions(FORMATION_A, lineage, DOCUMENTS), SOURCES, conflicts)
    if not marks.equals(marks_a):
        raise SystemExit("as marcas da formação A diferem das da B")
    outputs = {"metadados.parquet": lineage, "revisoes_conhecidas_por_linha.csv": revisions, "equivalencia_escopo_b3.csv": catalog,
               "equivalencia_escopo_b3_teste.csv": tested, "marcas.csv": marks}
    for name, frame in outputs.items():
        write(frame, name)
    flags = [c for c in marks.columns if c not in base.FK]
    rel = {"trilha_igual_a_publicada": {"celulas": cells}, "chaves_curadas_sem_linha": report,
           "marcas_verdadeiras": {c: int((marks[c] == "true").sum()) for c in flags},
           "curadoria_pendente_por_data": dict(sorted(marks.filter(pl.col("curadoria_pendente") == "true").group_by("formation_date").len().iter_rows())),
           "curadoria_pendente_antes_de_30_09": marks.filter((pl.col("curadoria_pendente") == "true") & (pl.col("formation_date") < "2026-09-30")).select(base.FK).rows(),
           "celulas_ttm_divergentes": conflicts.height}
    (O / "relatorio.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    sources = [CONFIG, PUBLISHED, DOCUMENTS, FORMATION, FORMATION_A, *[v for v in SOURCES.__dict__.values() if isinstance(v, Path)], *SOURCES.live_capitalization]
    manifest = {"fontes": {(str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)).replace("\\", "/"): compute_file_sha256(p) for p in sources},
                "rodada": {str(p).replace("\\", "/"): compute_file_sha256(p) for p in [TRAIL, *ACCOUNTS]},
                "saidas": {name: {"linhas": frame.height, "sha256": compute_file_sha256(O / name)} for name, frame in outputs.items()}}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({"saidas": {k: v["linhas"] for k, v in manifest["saidas"].items()}, **{k: rel[k] for k in ("marcas_verdadeiras", "curadoria_pendente_por_data")},
                      "sem_linha": {k: v for k, v in report.items() if v}}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
