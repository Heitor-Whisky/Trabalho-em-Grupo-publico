"""v15.5 (review of 28/10/2026): the tracked documentation has no broken relative link and points to the current delivery of the catalog.

Links are checked against the tracked files (git ls-files), as in a fresh clone. HISTORICAL lists the preserved v14 records whose
links point to scripts removed by the cleanup of 24/10/2026 (they stay in the git history; data/audits/README.md says so); LOCAL_ONLY
lists artifacts kept out of git on purpose (the panel workbook, gitignored, and a CVM source package); the evidence files of the
independent audits (EVIDENCE) stay on the machine, only their reports are tracked.
"""
import json
import posixpath
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HISTORICAL = ("data/exports/mestrado_didatico_v14_20261019/", "data/exports/mestrado_didatico_v14_1_20261019/", "data/audits/formacao_v14_20261019/",
              "data/audits/formacao_v14_1_20261019/", "data/audits/v14_1_20261019/")
LOCAL_ONLY = {"PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx", "data/audits/contabilidade_v13_20261018/sinqia/fontes/112664.zip"}
EVIDENCE = "data/audits/auditoria_independente_"  # the reports are tracked (v15.5); the evidence files of each audit stay on the machine
LINK = re.compile(r"\]\(([^)\s]+)\)")


@pytest.fixture(scope="module")
def tracked():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf8")
    if out.returncode:
        pytest.skip("sem git")
    files = set(out.stdout.splitlines())
    folders = set()
    for f in files:
        d = posixpath.dirname(f)
        while d:
            folders.add(d)
            d = posixpath.dirname(d)
    return files, folders


def test_no_broken_relative_link(tracked):
    files, folders = tracked
    broken = []
    for f in sorted(x for x in files if x.endswith(".md") and not x.startswith(HISTORICAL)):
        for m in LINK.finditer((ROOT / f).read_text("utf8", errors="replace")):
            target = m.group(1).split("#")[0]
            if not target or re.match(r"^[a-z]+:", target):
                continue
            path = posixpath.normpath(posixpath.join(posixpath.dirname(f), target))
            if path not in files and path not in folders and path not in LOCAL_ONLY and not path.startswith(EVIDENCE):
                broken.append(f"{f} -> {target}")
    assert not broken, broken


def test_entry_documents_point_to_the_current_delivery():
    c = json.loads((ROOT / "ENTREGA_FINAL/catalogo.json").read_text("utf8"))
    base = c["didactic_base"]
    for doc in ("COMECE_AQUI.md", "ENTREGA_FINAL/ATUAL/LEIA_ME.md", "ENTREGA_FINAL/INDICE.md", "data/exports/README.md"):
        text = (ROOT / doc).read_text("utf8")
        assert Path(base).name in text, f"{doc} não cita a base vigente {base}"
    for doc in ("COMECE_AQUI.md", "ENTREGA_FINAL/ATUAL/LEIA_ME.md", "ENTREGA_FINAL/ATUAL/ABRIR_EXCEL.cmd"):
        assert c["study_workbook"] in (ROOT / doc).read_text("utf8"), f"{doc} não cita a planilha vigente {c['study_workbook']}"
    vigente = [l for l in (ROOT / "data/exports/README.md").read_text("utf8").splitlines() if "**Base didática vigente**" in l]
    assert len(vigente) == 1 and Path(base).name in vigente[0]
