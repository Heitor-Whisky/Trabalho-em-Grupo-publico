"""Passo 3: as marcas da base viva com a capitalização da auditoria de 28/11/2026, por marketdata/live/base.py, sobre as formações refeitas no passo 1.

Executar da raiz, depois de comparar_formacao.py: python data/research/base_viva_auditoria_20261128/montar.py
É o montar.py do Bloco 8 (data/research/base_viva_bloco8_20261126) com uma fonte a mais: o log correcoes_capitalizacao_auditoria.csv entra em live_capitalization, e a
marca capitalizacao_viva_corrigida passa a cobrir as 22 linhas. As outras camadas (linhagem, catálogo da regra B3) não leem a formação e ficam as do Bloco 8, que a
configuração da base continua a citar. Conferências:
- a trilha e as contas da rodada contábil (C:/motor_execucoes/vivo_bloco7_1), o release, a configuração e as fontes curadas têm o sha256 que o manifest do Bloco 8 registrou;
- as revisões conhecidas refeitas sobre a formação nova são iguais às do Bloco 8 (a formação mantém as linhas e as datas de referência);
- as marcas refeitas sobre a formação A são iguais às da B, como no Bloco 8;
- contra o marcas.csv do Bloco 8: mesmas linhas e colunas, e célula diferente só em capitalizacao_viva_corrigida, de false para true, exatamente nas 22 linhas do log;
- as chaves curadas sem linha (relatorio.json) iguais às do Bloco 8.
Saídas nesta pasta: marcas.csv, relatorio.json e manifest.json. Uma saída existente diferente do recalculado para a execução.
"""
import importlib.util
import io
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "data/audits/auditoria_20261128/base_viva"))
from comum import FORMATION, KEY, LOG, MARK, OLD_FORMATION, OLD_LAYERS, approved_formation, corrections, norm  # noqa: E402

from marketdata.live import base  # noqa: E402
from marketdata.utils.files import compute_file_sha256  # noqa: E402


def bloco8():
    """montar.py do Bloco 8 como módulo, pelas suas fontes (SOURCES, TRAIL, ACCOUNTS, PUBLISHED, DOCUMENTS, CONFIG); o main dele não roda."""
    spec = importlib.util.spec_from_file_location("montar_bloco8", OLD_LAYERS / "montar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def text(frame: pl.DataFrame) -> pl.DataFrame:
    """O frame como o CSV gravado o devolve: tudo texto."""
    return pl.read_csv(io.StringIO(frame.write_csv()), infer_schema_length=0)


def check_sources(m, manifest: dict) -> dict:
    """Cada fonte do Bloco 8 que não muda tem o sha256 registrado; as formações do Bloco 8 também, porque a formação nova é comparada com elas."""
    recorded = {norm(k): v for k, v in {**manifest["fontes"], **manifest["rodada"]}.items()}
    wanted = [m.CONFIG, m.PUBLISHED, m.DOCUMENTS, m.TRAIL, *m.ACCOUNTS, *[v for v in m.SOURCES.__dict__.values() if isinstance(v, Path)], *m.SOURCES.live_capitalization,
              OLD_FORMATION / "A/resultado/painel_formacao.parquet", OLD_FORMATION / "B/resultado/painel_formacao.parquet"]
    bad = []
    for p in wanted:
        key = norm(p.relative_to(ROOT) if p.is_relative_to(ROOT) else p)
        if recorded.get(key) != compute_file_sha256(p):
            bad.append(str(p))
    if bad:
        raise SystemExit(f"fontes diferentes do manifest do Bloco 8: {bad}")
    return {"conferidas": len(wanted)}


def write(frame_text: str, name: str) -> None:
    path = O / name
    if path.exists() and path.read_text("utf8") != frame_text:
        raise SystemExit(f"{name} existente difere do recalculado")
    path.write_text(frame_text, encoding="utf8", newline="")


def main():
    approved_formation()
    m = bloco8()
    log = corrections()
    old_manifest = json.loads((OLD_LAYERS / "manifest.json").read_text("utf8"))
    checked = check_sources(m, old_manifest)
    lineage_path = OLD_LAYERS / "metadados.parquet"
    if compute_file_sha256(lineage_path) != old_manifest["saidas"]["metadados.parquet"]["sha256"]:
        raise SystemExit("metadados.parquet do Bloco 8 difere do manifest")
    lineage = pl.read_parquet(lineage_path)
    formation, formation_a = FORMATION / "B/resultado/painel_formacao.parquet", FORMATION / "A/resultado/painel_formacao.parquet"
    revisions = base.known_revisions(formation, lineage, m.DOCUMENTS)
    if revisions.write_csv() != (OLD_LAYERS / "revisoes_conhecidas_por_linha.csv").read_text("utf8"):
        raise SystemExit("as revisões conhecidas mudaram com a formação nova")
    conflicts = base.ttm_conflicts(m.TRAIL)
    sources = base.FlagSources(**{**m.SOURCES.__dict__, "live_capitalization": (*m.SOURCES.live_capitalization, LOG)})
    marks, report = base.row_flags(formation, m.TRAIL, revisions, sources, conflicts)
    marks_a, _ = base.row_flags(formation_a, m.TRAIL, base.known_revisions(formation_a, lineage, m.DOCUMENTS), sources, conflicts)
    if not marks.equals(marks_a):
        raise SystemExit("as marcas da formação A diferem das da B")
    new, old = text(marks), pl.read_csv(OLD_LAYERS / "marcas.csv", infer_schema_length=0)
    if new.columns != old.columns or new.height != old.height:
        raise SystemExit("marcas.csv mudou de colunas ou de linhas")
    j = old.join(new, on=KEY, how="full", suffix="__novo", coalesce=True)
    if j.height != old.height:
        raise SystemExit("marcas.csv mudou de chaves")
    changed = [(c, j.filter(pl.col(c).ne_missing(pl.col(f"{c}__novo")))) for c in old.columns if c not in KEY]
    changed = {c: f for c, f in changed if f.height}
    expected = log.select(KEY).sort(KEY)
    hits = changed.get(MARK, pl.DataFrame(schema={**{k: pl.String for k in KEY}, MARK: pl.String, f"{MARK}__novo": pl.String}))
    if set(changed) - {MARK} or not hits.select(KEY).sort(KEY).equals(expected) or not ((hits[MARK] == "false") & (hits[f"{MARK}__novo"] == "true")).all():
        raise SystemExit(f"marcas.csv difere do Bloco 8 além das 22 linhas de {MARK}: {sorted(changed)}")
    old_report = json.loads((OLD_LAYERS / "relatorio.json").read_text("utf8"))
    if json.loads(json.dumps(report, default=str)) != old_report["chaves_curadas_sem_linha"]:
        raise SystemExit("as chaves curadas sem linha mudaram")
    write(marks.write_csv(), "marcas.csv")
    flags = [c for c in marks.columns if c not in base.FK]
    rel = {"chaves_curadas_sem_linha": report, "marcas_verdadeiras": {c: int((marks[c] == "true").sum()) for c in flags},
           "contra_o_bloco8": {"celulas_mudadas": hits.height, "coluna": MARK, "linhas": expected.rows()}, "fontes_do_bloco8": checked,
           "camadas_do_bloco8_mantidas": ["metadados.parquet", "revisoes_conhecidas_por_linha.csv", "equivalencia_escopo_b3.csv", "equivalencia_escopo_b3_teste.csv"],
           "celulas_ttm_divergentes": conflicts.height}
    (O / "relatorio.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    paths = {"formacao_B": formation, "formacao_A": formation_a, "log_auditoria": LOG, "marcas_bloco8": OLD_LAYERS / "marcas.csv", "metadados_bloco8": lineage_path}
    manifest = {"fontes": {k: {"caminho": (str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)).replace("\\", "/"), "sha256": compute_file_sha256(p)}
                           for k, p in paths.items()},
                "fontes_do_bloco8": "as de data/research/base_viva_bloco8_20261126/manifest.json, conferidas pelo sha256",
                "saidas": {"marcas.csv": {"linhas": marks.height, "sha256": compute_file_sha256(O / "marcas.csv")}}}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({"marcas_verdadeiras": {MARK: rel["marcas_verdadeiras"][MARK]}, "celulas_mudadas": hits.height}, ensure_ascii=False))


if __name__ == "__main__":
    main()
