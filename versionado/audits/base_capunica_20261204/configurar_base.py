"""Passo 5: a configuração da base viva com a capitalização única, copiada da que fez a viva_20261125_rodada3 (data/live/bases/viva_20261125_rodada3/base_rodada.json).

Executar da raiz, depois de comparar_formacao.py: python data/audits/base_capunica_20261204/configurar_base.py
Adaptado de data/audits/auditoria_20261128/base_viva/configurar_base.py. O mecanismo: a preparação (prepare-estimation) lê o valor de mercado só da formação (inputs.panel).
Por isso mudam só os três arquivos da formação B (panel, returns, fallback_panel: os de C:/motor_execucoes/vivo_capunica/formacao/B/resultado, aprovada por
comparar_formacao.py; retornos e demonstrações anteriores saíram iguais byte a byte, só o caminho muda) e a saída (C:/motor_execucoes/vivo_capunica/base/resultado).
As camadas (linhagem, catálogo B3, marcas), os documentos, o painel de escala, as correções da v17 e todo o resto ficam os da rodada3_base, cada um com o sha256 que o
manifest da viva_20261125_rodada3 registrou. As marcas por linha leem da formação a data do valor de mercado (market_value_date), que não muda; o valor em si não é lido
por nenhuma camada, e por isso as camadas da rodada3 valem para a formação nova.
Na regra b (comum.REGRA_MARCA = "b"), troca também inputs.row_flags: do marcas.csv da rodada3 para o da camada aprovada por marcas.py
(C:/motor_execucoes/vivo_capunica/marcas/marcas.csv, comum.approved_marks), que difere do da rodada3 só na marca capitalizacao_viva_corrigida. Na regra a, row_flags fica o da
rodada3, como os outros insumos.
A configuração de origem é a cópia que a rodada3_base guardou (base_rodada.json, com o sha256 da lista versionada); cada arquivo da formação trocado tem de partir do arquivo
que a rodada3_base leu. A pasta nova não pode existir.
Depois: python -m marketdata prepare-estimation C:/motor_execucoes/vivo_capunica/base/base.json
Saída: base/configuracao.json.
"""
import json
from pathlib import Path

from comum import (FORMATION, FORMATION_FILES, MARKS, O, OLD_BASE, OLD_BASE_SHA, OLD_FORMATION, REGRA_MARCA, RUN_BASE, approved_formation, approved_marks,
                   assert_writable, guard_published, norm, old_base_inputs, require_snapshot, sha, strings, write_json)


def main():
    guard_published()
    formation = approved_formation()
    marks = approved_marks()  # None na regra a
    require_snapshot()
    assert_writable(RUN_BASE, O / "base")
    if RUN_BASE.exists():  # antes de apagar qualquer saída: uma configuração já usada nunca perde o resumo dela
        raise SystemExit(f"{RUN_BASE} já existe")
    old_path = OLD_BASE / "base_rodada.json"
    if sha(old_path) != OLD_BASE_SHA["base_rodada.json"]:
        raise SystemExit("base_rodada.json da viva_20261125_rodada3 difere da lista versionada")
    cfg = json.loads(old_path.read_text("utf8"))
    recorded = old_base_inputs()
    inputs, new = cfg["inputs"], json.loads(json.dumps(cfg))
    wrong = []
    for name, file in FORMATION_FILES.items():
        old_file = OLD_FORMATION / "B/resultado" / file
        if norm(inputs[name]) != norm(old_file) or recorded.get(norm(inputs[name])) != sha(old_file):
            wrong.append(f"{name}: {inputs[name]} (tem de ser {old_file}, com o sha256 que a rodada3_base leu)")
        new["inputs"][name] = str(FORMATION / "B/resultado" / file)
    swapped = sorted(FORMATION_FILES)
    if marks is not None:
        old_flags = inputs.get("row_flags")
        source = marks["fontes"]["marcas_rodada3"]
        if not old_flags or norm(old_flags) != norm(source["lido"]) or recorded.get(norm(old_flags)) != source["sha256"]:
            wrong.append(f"row_flags: {old_flags} (tem de ser o marcas.csv da rodada3 de que marcas.py partiu, com o sha256 que a rodada3_base leu)")
        new["inputs"]["row_flags"] = str(MARKS / "marcas.csv")
        if sha(MARKS / "marcas.csv") != marks["sha256"]["marcas.csv"]:
            wrong.append("row_flags: a camada de marcas não é a aprovada por marcas.py")
        swapped = sorted([*FORMATION_FILES, "row_flags"])
    if wrong:
        raise SystemExit(f"insumos da configuração da rodada3 fora do esperado: {wrong}")
    if sha(FORMATION / "B/resultado" / FORMATION_FILES["panel"]) != formation["sha256"]["painel_B"]:
        raise SystemExit("o painel da formação B nova não é o aprovado por comparar_formacao.py")
    new["output"] = str(RUN_BASE / "resultado")
    changed = sorted(k for k in set(cfg) | set(new) if cfg.get(k) != new.get(k))
    changed_inputs = sorted(k for k in set(inputs) | set(new["inputs"]) if inputs.get(k) != new["inputs"].get(k))
    if changed != ["inputs", "output"] or changed_inputs != swapped:
        raise SystemExit(f"a configuração mudou além da formação e da saída: {changed} {changed_inputs}")
    old_text = sorted({s for s in strings(new) if "rodada3_formacao" in norm(s)})
    if old_text:
        raise SystemExit(f"a configuração nova ainda cita a formação da rodada3: {old_text}")
    bad, checked = [], 0
    for name, value in new["inputs"].items():
        if name in swapped:
            continue
        for p in (value if isinstance(value, list) else [value]):
            checked += 1
            if recorded.get(norm(p)) != (sha(Path(p)) if Path(p).exists() else None):
                bad.append(f"{name}: {p}")
    if bad:
        raise SystemExit(f"insumos mantidos diferentes do manifest da viva_20261125_rodada3: {bad}")
    out = O / "base"
    out.mkdir(exist_ok=True)
    (out / "configuracao.json").unlink(missing_ok=True)
    RUN_BASE.mkdir(parents=True)
    (RUN_BASE / "base.json").write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    trocados = {k: {"antes": inputs[k], "depois": new["inputs"][k], "sha256": sha(Path(new["inputs"][k])), "sha256_antes": recorded.get(norm(inputs[k]))}
                for k in swapped}
    summary = {"origem": str(old_path).replace("\\", "/"), "origem_sha256": sha(old_path), "configuracao": str(RUN_BASE / "base.json").replace("\\", "/"),
               "configuracao_sha256": sha(RUN_BASE / "base.json"), "trocados": trocados, "insumos_conferidos": checked,
               "capitalizacao_sha256": formation["capitalizacao_sha256"], "regra_marca": REGRA_MARCA,
               "marcas_sha256": marks["sha256"]["marcas.csv"] if marks is not None else None}
    write_json(out / "configuracao.json", summary)
    print(json.dumps({"configuracao": summary["configuracao"], "trocados": sorted(trocados), "insumos_conferidos": checked}, ensure_ascii=False))


if __name__ == "__main__":
    main()
