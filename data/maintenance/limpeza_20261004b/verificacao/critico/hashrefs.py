"""Read-only: are the sha256 of files proposed for editing recorded anywhere (manifests, inventories)?"""
import hashlib, os, re
from pathlib import Path

ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
EDIT = """data/audits/v10g_20261003/comparar_filtrado.py
data/audits/v10f_20261002/LEIA_ME.md
data/audits/README.md
data/exports/v10f_20261002/LEIA_ME_V10F.md
data/exports/mestrado_didatico_v8_20261002/LEIA_ME_BASE_DIDATICA_V8.md
data/audits/v10g_20261003/LEIA_ME.md
data/audits/desempenho_20261003/LEIA_ME.md
data/maintenance/limpeza_20261003/LEIA_ME.md
ENTREGA_FINAL/catalogo.json
data/maintenance/README.md
COMECE_AQUI.md
docs/operacao/ORGANIZACAO.md
docs/operacao/DEPENDENCIAS_P314.md
docs/extrator/LEIA_ME.md
docs/INCOME_ATTRIBUTION_CONTROLS.md
docs/pesquisa/consistencia_das_series.md
docs/pesquisa/heranca_de_escopo.md
data/exports/ttm_integrado_20260926/LEIA_ME_TTM.md
data/research/round14/LEIA_ME.md
data/research/cotahist_b3_recuperadas_20261003/LEIA_ME.md
data/research/round14/reavaliar_60.py
data/research/cotahist_b3_recuperadas_20261003/extrair.py
data/exports/v10f_20261002/entregar.py
data/audits/didatico_v8_20261002/preparar_metadados.py
data/audits/didatico_v9_20261003/travas/rodar_travas.py
data/exports/mestrado_didatico_v9_20261003/LEIA_ME_BASE_DIDATICA_V9.md
data/audits/didatico_v9_20261003/LEIA_ME.md
data/exports/v10g_20261003/LEIA_ME_V10G.md
docs/operacao/RETENCAO.md
docs/DOCUMENTED_DELIVERY.md""".split()
hashes = {}
for rel in EDIT:
    p = ROOT / rel
    if p.exists():
        hashes[hashlib.sha256(p.read_bytes()).hexdigest()] = rel
    else:
        print("MISSING", rel)
rx = re.compile("|".join(hashes))
SKIP = {".git", "node_modules", "round11_env", "round11_installed_pkg", "__pycache__", "partitions", "integration_partitions"}
for dp, dns, fns in os.walk(ROOT):
    dns[:] = [d for d in dns if d not in SKIP]
    for f in fns:
        fp = Path(dp) / f
        if fp.suffix.lower() not in {".json", ".csv", ".md", ".txt", ".log", ".py"}:
            continue
        try:
            if fp.stat().st_size > 60 * 1024 * 1024:
                continue
            t = fp.read_text("utf-8", errors="replace")
        except OSError:
            continue
        for m in set(rx.findall(t)):
            print(hashes[m], "<-", str(fp.relative_to(ROOT)))
