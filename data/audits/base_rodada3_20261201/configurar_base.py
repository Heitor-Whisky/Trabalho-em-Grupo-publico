"""Passo 6: a configuração da base viva sobre o painel da rodada3, copiada da que fez a viva_20261125_auditoria (C:/motor_execucoes/auditoria_20261128_base/base.json).

Executar da raiz, depois de data/research/base_viva_rodada3_20261201/montar.py: python data/audits/base_rodada3_20261201/configurar_base.py
O mecanismo: a preparação da base (prepare-estimation) lê os valores contábeis da formação (inputs.panel, e a demonstração anterior em fallback_panel), confere cada valor das
regressoras contra a linhagem (inputs.lineage, a 1e-12), lê os documentos para o período do crescimento da receita (inputs.documents), o catálogo da regra B3
(scope_equivalence), as marcas por linha (row_flags) e a pasta do release para o portão de qualidade (scale_panel). Tudo isso decorre do painel novo e troca:
- panel, returns, fallback_panel: os de C:/motor_execucoes/rodada3_formacao/B/resultado (aprovada por comparar_formacao.py);
- lineage, scope_equivalence, row_flags: as camadas de data/research/base_viva_rodada3_20261201 (aprovadas por montar.py);
- documents e scale_panel: os de data/live/rodada3 (antes os do bloco8_1, que têm o sha256 dos do bloco8_3);
- value_corrections, conforme CORRECOES_V17 (comum.py): em "so_sobre_valor_corrigido", um CSV novo sem as correções cuja célula do painel mudou entre o bloco8_3 e a rodada3
  (comum.split_corrections; toda retirada tem de ter mudado por uma regra do release), gravado na pasta da base (o que a configuração cita) e, para versionar, em base/,
  com base/correcoes_valor_retiradas.csv (o valor antigo, o novo e a regra de cada retirada); em "sempre", o arquivo da v17 fica;
- output: C:/motor_execucoes/rodada3_base/resultado.
O resto (universo, cadastro, alertas, retornos da v9, datas, cenários) fica, e cada insumo mantido tem de ter o sha256 que o manifest da viva_20261125_auditoria registrou. A
configuração de origem tem de ser a copiada com a viva_20261125_auditoria (base_rodada.json), cada insumo trocado tem de partir do caminho esperado e do arquivo que a base
da auditoria leu (o sha256 que o manifest dela registrou para esse caminho é o do arquivo antigo de agora), e nenhum texto da configuração nova pode citar a cadeia antiga
(comum.STALE). A pasta nova não pode existir: isso é conferido antes de qualquer saída apagada. configuracao.json grava o sha256 das correções (as duas cópias do CSV filtrado
e o das retiradas), que a trava confere (comum.approved_base_config).
Depois: python -m marketdata prepare-estimation C:/motor_execucoes/rodada3_base/base.json
Saída: base/configuracao.json.
"""
import json
from pathlib import Path

import polars as pl

from comum import (CORRECOES_V17, CORRECTIONS_NAME, DOCUMENTS, FORMATION, LAYERS, O, OLD_BASE, OLD_DOCUMENTS, OLD_FORMATION, OLD_LAYERS, OLD_LAYERS_B8, OLD_PANEL_SHA, OLD_RUN,
                   PANEL, REMOVED_CORRECTIONS, RUN_BASE, V17_CORRECTIONS, approved_formation, approved_layers, decisions, guard_published, norm, plain, receipt, sha,
                   split_corrections, stale, write_json)

FORMATION_FILES = {"panel": "painel_formacao.parquet", "returns": "retornos_formacao.parquet", "fallback_panel": "demonstracoes_anteriores.parquet"}
LAYER_FILES = {"lineage": ("metadados.parquet", OLD_LAYERS_B8), "scope_equivalence": ("equivalencia_escopo_b3.csv", OLD_LAYERS_B8), "row_flags": ("marcas.csv", OLD_LAYERS)}
RELEASE_FILES = {"documents": "documentos.parquet", "scale_panel": "painel_fundamentos.parquet"}


def main():
    guard_published()
    decisions()
    approved_formation()
    approved_layers()
    if RUN_BASE.exists():  # antes de apagar qualquer saída: uma configuração já usada nunca perde o resumo dela
        raise SystemExit(f"{RUN_BASE} já existe")
    old_path = OLD_RUN / "base.json"
    if sha(old_path) != sha(OLD_BASE / "base_rodada.json"):
        raise SystemExit("a configuração da auditoria difere da copiada com a viva_20261125_auditoria (base_rodada.json)")
    cfg = json.loads(old_path.read_text("utf8"))
    recorded = {norm(k): v for k, v in json.loads((OLD_BASE / "manifest.json").read_text("utf8"))["inputs"].items()}
    inputs, new = cfg["inputs"], json.loads(json.dumps(cfg))
    wrong = []
    for name, file in FORMATION_FILES.items():
        old_file = OLD_FORMATION / "B/resultado" / file
        if norm(inputs[name]) != norm(old_file) or recorded.get(norm(inputs[name])) != sha(old_file):
            wrong.append(f"{name}: {inputs[name]} (tem de ser {old_file}, com o sha256 que a base da auditoria leu)")
        new["inputs"][name] = str(FORMATION / "B/resultado" / file)
    for name, (file, folder) in LAYER_FILES.items():
        old_file = plain(folder / file)
        if norm(inputs[name]) != norm(old_file) or recorded.get(norm(inputs[name])) != sha(old_file):
            wrong.append(f"{name}: {inputs[name]} (tem de ser {old_file}, com o sha256 que a base da auditoria leu)")
        new["inputs"][name] = plain(LAYERS / file)
    old_release = {"documents": sha(OLD_DOCUMENTS), "scale_panel": OLD_PANEL_SHA}
    for name, file in RELEASE_FILES.items():
        if not norm(inputs[name]).endswith("data/live/bloco8_1/" + file) or recorded.get(norm(inputs[name])) != old_release[name]:
            wrong.append(f"{name}: {inputs[name]} (tem de ser o do bloco8_1, com o sha256 do bloco8_3)")
        new["inputs"][name] = plain((PANEL if name == "scale_panel" else DOCUMENTS))
    if norm(inputs.get("value_corrections", "")) != norm(plain(V17_CORRECTIONS)) or recorded.get(norm(inputs["value_corrections"])) != sha(V17_CORRECTIONS):
        wrong.append(f"value_corrections: {inputs.get('value_corrections')} (tem de ser {V17_CORRECTIONS})")
    if wrong:
        raise SystemExit(f"insumos da configuração da auditoria fora do esperado: {wrong}")
    release = receipt()["sha256"]
    if sha(PANEL) != release["painel_fundamentos.parquet"] or sha(DOCUMENTS) != release["documentos.parquet"]:
        raise SystemExit("painel ou documentos da rodada3 diferentes do recibo")
    out = O / "base"
    out.mkdir(exist_ok=True)
    for name in ("configuracao.json", CORRECTIONS_NAME, REMOVED_CORRECTIONS):  # um resultado anterior nunca sobrevive a esta execução
        (out / name).unlink(missing_ok=True)
    corrections = {"modo": CORRECOES_V17}
    replaced = [*FORMATION_FILES, *LAYER_FILES, *RELEASE_FILES]
    kept_text = None
    if CORRECOES_V17 == "so_sobre_valor_corrigido":
        original = pl.read_csv(V17_CORRECTIONS, infer_schema_length=0)
        cells = pl.read_csv(O / "formacao/celulas_painel.csv", infer_schema_length=0)
        kept, removed = split_corrections(original, cells)
        kept_text = kept.write_csv()
        (out / CORRECTIONS_NAME).write_text(kept_text, encoding="utf8", newline="")
        removed.write_csv(out / REMOVED_CORRECTIONS)
        new["inputs"]["value_corrections"] = str(RUN_BASE / CORRECTIONS_NAME)
        replaced.append("value_corrections")
        corrections |= {"origem": str(V17_CORRECTIONS), "origem_sha256": sha(V17_CORRECTIONS), "linhas": original.height, "mantidas": kept.height, "retiradas": removed.height,
                        "retiradas_por_regra": dict(sorted(removed.group_by("regra").len().iter_rows())), "arquivo": new["inputs"]["value_corrections"],
                        "copia_versionada": str(out / CORRECTIONS_NAME), "sha256": sha(out / CORRECTIONS_NAME), "retiradas_arquivo": str(out / REMOVED_CORRECTIONS),
                        "retiradas_sha256": sha(out / REMOVED_CORRECTIONS)}
    new["output"] = str(RUN_BASE / "resultado")
    changed = sorted(k for k in set(cfg) | set(new) if cfg.get(k) != new.get(k))
    changed_inputs = sorted(k for k in set(inputs) | set(new["inputs"]) if inputs.get(k) != new["inputs"].get(k))
    if changed != ["inputs", "output"] or changed_inputs != sorted(replaced):
        raise SystemExit(f"a configuração mudou além dos insumos do painel novo e da saída: {changed} {changed_inputs}")
    old_text = stale(new)
    if old_text:
        raise SystemExit(f"a configuração nova ainda cita a cadeia antiga: {old_text}")
    bad, checked = [], 0
    for name, value in new["inputs"].items():
        if name in replaced:
            continue
        for p in (value if isinstance(value, list) else [value]):
            checked += 1
            if recorded.get(norm(p)) != (sha(Path(p)) if Path(p).exists() else None):
                bad.append(f"{name}: {p}")
    if bad:
        raise SystemExit(f"insumos mantidos diferentes do manifest da viva_20261125_auditoria: {bad}")
    RUN_BASE.mkdir(parents=True)
    if kept_text is not None:
        (RUN_BASE / CORRECTIONS_NAME).write_text(kept_text, encoding="utf8", newline="")
        if sha(RUN_BASE / CORRECTIONS_NAME) != corrections["sha256"]:
            raise SystemExit("a cópia das correções na pasta da base difere da versionada")
    (RUN_BASE / "base.json").write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    trocados = {k: {"antes": inputs[k], "depois": new["inputs"][k], "sha256": sha(Path(new["inputs"][k]))} for k in replaced}
    summary = {"origem": str(old_path).replace("\\", "/"), "origem_sha256": sha(old_path), "configuracao": str(RUN_BASE / "base.json").replace("\\", "/"),
               "configuracao_sha256": sha(RUN_BASE / "base.json"), "decisoes": decisions(), "trocados": trocados, "correcoes_v17": corrections, "insumos_conferidos": checked}
    write_json(out / "configuracao.json", summary)
    print(json.dumps({"configuracao": summary["configuracao"], "trocados": sorted(trocados), "insumos_conferidos": checked,
                      "correcoes_retiradas": corrections.get("retiradas")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
