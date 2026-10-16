"""Fecho de dependências das entregas atuais (v10b, base didática v3) e da v10c.

Executar da raiz: python data/maintenance/limpeza_20261001/fecho_dependencias.py

Parte de arquivos-raiz e segue, recursivamente, todo texto que seja um caminho
existente (relativo à raiz do projeto ou ao arquivo que o cita) em JSON, .py,
.sh e .md. Também inclui as fontes declaradas por catálogos carregados pelo
código (``source_paths``) e por dicionários (``mapping_source_paths``). Saída:
manter.txt (arquivos e pastas a preservar) e resumo.json.
"""
import json
import re
from pathlib import Path

ROOT = Path.cwd().resolve()
OUT = Path(__file__).resolve().parent
ROOTS = [
    "data/audits/v10b_20260930/run_completo2.json", "data/audits/v10b_20260930/reintegrar_completo2.json",
    "data/audits/v10b_20260930/lacunas_completo2_final.json", "data/audits/v10b_20260930/finalizar_completo2.sh",
    "data/audits/v10b_20260930/preparar_2010.py", "data/audits/v10b_20260930/gerar_catalogo_datas.py",
    "data/audits/v10b_20260930/gerar_reclassificacoes.py", "data/audits/v10b_20260930/comparar.py",
    "data/exports/v10b_20260930/entregar.py", "data/exports/v10b_20260930/exportacao_documentada.json",
    "examples/prepare_didactic_panel_v3_on_v10b.json", "data/research/round5/research_policy_v1.json",
    "data/audits/v10a_20260929/policy_B_v10a.json", "data/audits/v10a_20260929/dependency_contract_v10a.json",
    "config.yaml", "pyproject.toml",
    # Caminhos montados em Python (não aparecem como texto literal).
    "data/exports/ttm_integrado_20260926/painel_fundamentos.parquet", "data/exports/ttm_integrado_20260926/cobertura_variavel.parquet",
    "data/exports/ttm_integrado_20260926/dicionario.parquet", "data/exports/ttm_integrado_20260926/orientacoes.json",
    "data/exports/ttm_integrado_20260926/exportacao_documentada.json", "data/exports/ttm_integrado_20260926/LEIA_ME_TTM.md",
    "data/exports/v10a_20260930/cobertura_variavel.parquet", "data/audits/v10a_20260929/completo/lacunas_final",
    "data/audits/lacunas_v9_20260929", "data/audits/v10b_20260930/completo2/reintegrado", "data/audits/v10b_20260930/completo2/lacunas_final",
    "data/exports/v10b_20260930", "data/exports/mestrado_didatico_v3_sobre_v10b_20261001",
    # Política: fontes brutas, camada canônica e metadados documentais (reprocessamento, v10c/v10d).
    "data/research/round3/raw", "data/research/round3/manifest.json", "data/raw", "data/research/round5/accounting_released",
    "data/research/round5/canonical", "data/research/round5/included_companies.parquet", "data/research/round5/delivery_manifest.json",
    "data/research/round5/selection.parquet", "data/research/round5/companies_reference.parquet", "data/research/round6/documents.parquet",
    "data/research/round6/accounting_breaks_v1.json", "data/research/round12", "data/current.json", "data/README.md",
    "data/research/README.md", "data/exports/README.md", "data/maintenance",
    "data/audits/v10a_20260929/policy_B_experimento_A2.json", "data/audits/v10a_20260929/reclassificacoes.csv",
]
TEXT = {".json", ".py", ".sh", ".yaml", ".yml", ".toml"}
# Records of outputs (not inputs) are kept when cited but never followed.
NOT_FOLLOWED = re.compile(r"(manifest|checkpoint|receipt|identity|summary|resumo|cobertura|coverage|validation|verificacao|acceptance|comparacao|preservacao|catalogo\.json$)", re.I)
CANDIDATE = re.compile(r'[A-Za-zÀ-ÿ0-9_.:\\/\- ]+?\.(?:parquet|json|csv|py|sh|pdf|zip|xlsx|md|yaml|txt|inp|html|htm|xml)\b', re.I)


def resolve(text, base):
    text = text.strip().strip('"\'').replace("\\\\", "\\")
    for candidate in [Path(text), base / text, ROOT / text]:
        try:
            path = candidate.resolve()
        except (OSError, ValueError):
            continue
        if path.exists() and ROOT in path.parents:
            return path
    return None


def code_sources(path):
    """Paths that services load indirectly from a catalog or dictionary."""
    extra = []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return extra
    try:
        from marketdata.services.quarterly_research import mapping_source_paths
        if isinstance(data, dict) and ("accounts" in data or "components" in data):
            extra += [Path(p) for p in mapping_source_paths(data)]
    except Exception:
        pass
    return extra


def regenerate_inputs():
    """Exactly the frozen inputs the v10b regeneration verifies (same logic as derived_regeneration)."""
    from marketdata.services.quarterly_research import mapping_source_paths
    from marketdata.services.documentary_metadata import DocumentaryMetadata
    from marketdata.services.documentary_accounts import DocumentaryAccounts
    from marketdata.analytics.disclosed_values import DisclosedValues
    cfg = json.loads((ROOT / "data/audits/v10b_20260930/run_completo2.json").read_text(encoding="utf8"))
    inputs = [Path(cfg["selection"]), Path(cfg["documents"]), Path(cfg["comparability_policy"]), Path(cfg["scope_policy"]),
              Path(cfg["integration"]["dependency_contract"])]
    for stage in cfg["stages"]:
        inputs += [Path(stage["config"]), Path(stage["accounts"])]
        s = json.loads(Path(stage["config"]).read_text(encoding="utf8"))
        if s.get("dictionary"):
            inputs += [Path(x) for x in mapping_source_paths(json.loads(Path(s["dictionary"]).read_text(encoding="utf8")))]
        inputs += [Path(s[k]) for k in ["dictionary", "accounting_breaks", "account_controls", "documentary_evidence", "comparability_policy",
                   "scope_policy", "disclosed_values", "documentary_accounts", "documentary_metadata_catalog"] if s.get(k)]
        if s.get("documentary_metadata_catalog"):
            inputs += list(DocumentaryMetadata(s["documentary_metadata_catalog"]).source_paths)
        if s.get("documentary_accounts"):
            inputs += list(DocumentaryAccounts(s["documentary_accounts"]).source_paths)
        if s.get("disclosed_values"):
            inputs += list(DisclosedValues.load(s["disclosed_values"]).source_paths)
    return {(p if p.is_absolute() else ROOT / p).resolve() for p in inputs}


def main():
    keep, queue = set(), [ROOT / r for r in ROOTS]
    while queue:
        path = queue.pop().resolve()
        if path in keep or not path.exists():
            continue
        keep.add(path)
        if (path.is_file() and path.suffix.lower() in TEXT and path.stat().st_size < 50_000_000
                and not NOT_FOLLOWED.search(path.name)):
            text = path.read_text(encoding="utf-8", errors="ignore")
            for match in set(CANDIDATE.findall(text)):
                for piece in re.split(r'[,;\n]', match):
                    found = resolve(piece, path.parent)
                    if found and found not in keep:
                        queue.append(found)
            queue += [p for p in code_sources(path) if p.exists()]
    required = regenerate_inputs()
    missing = sorted(str(p) for p in required if p not in keep and not any(k in p.parents for k in keep if k.is_dir()))
    keep |= required
    files = sorted(str(p.relative_to(ROOT)) for p in keep)
    print("insumos do regenerate fora do fecho textual (adicionados):", len(missing))
    (OUT / "manter.txt").write_text("\n".join(files), encoding="utf-8")
    top = {}
    for f in files:
        parts = Path(f).parts
        key = "/".join(parts[:3]) if parts[0] == "data" else parts[0]
        top[key] = top.get(key, 0) + 1
    (OUT / "resumo.json").write_text(json.dumps({"arquivos": len(files), "por_pasta": dict(sorted(top.items()))}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(len(files)); print(json.dumps(dict(sorted(top.items())), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
