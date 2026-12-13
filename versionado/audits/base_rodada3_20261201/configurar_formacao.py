"""Passo 2: as configurações das formações A e B sobre o painel da rodada3, copiadas das da auditoria (C:/motor_execucoes/auditoria_20261128_formacao/<A|B>/formacao.json).

Executar da raiz, depois de preflight.py: python data/audits/base_rodada3_20261201/configurar_formacao.py
O mecanismo: a formação lê o painel contábil inteiro (inputs.panel) e, em cada fim de trimestre, escolhe para cada companhia a demonstração mais recente já entregue
(knowledge_date) e com até 200 dias (formation_panel.select_statements); o mercado (preços, candidatos, capitalização, sucessões) não vem do painel. Por isso mudam só
inputs.panel (de data/live/bloco8_1/painel_fundamentos.parquet, cópia byte a byte do painel do bloco8_3, para data/live/rodada3/painel_fundamentos.parquet) e output
(C:/motor_execucoes/rodada3_formacao/<A|B>/resultado). As configurações não são derivadas de novo: partem das usadas na auditoria, e cada insumo que não muda tem de ter o sha256
que o manifest.json da formação da auditoria registrou. O painel antigo tem de ter, nesse manifesto, o sha256 do painel do bloco8_3 (o protegido), e o novo o do recibo da
rodada3. Nenhum texto da configuração nova pode citar data/live/bloco8_1. A pasta nova não pode existir.
Depois: python -m marketdata formation C:/motor_execucoes/rodada3_formacao/A/formacao.json (e B), uma de cada vez.
Saída: formacao/configuracao.json (os insumos conferidos e o que mudou).
"""
import json
from pathlib import Path

from comum import FORMATION, O, OLD_FORMATION, OLD_PANEL_SHA, PANEL, approved_preflight, guard_published, norm, plain, receipt, sha, strings, write_json

PANEL_NAME = "painel_fundamentos.parquet"


def paths(value) -> list:
    """Os caminhos de um insumo; as configurações foram gravadas com caminhos absolutos, e só assim valem noutra pasta."""
    out = [Path(v) for v in value] if isinstance(value, list) else [Path(value)]
    if not all(p.is_absolute() for p in out):
        raise SystemExit(f"caminho relativo na configuração da auditoria: {value}")
    return out


def main():
    guard_published()
    approved_preflight()
    release_sha = receipt()["sha256"][PANEL_NAME]
    if sha(PANEL) != release_sha:
        raise SystemExit("o painel da rodada3 difere do sha256 do recibo")
    out, summary, writes = O / "formacao", {}, {}
    for run in ("A", "B"):  # valida as duas antes de criar qualquer pasta: uma falha não deixa staging pela metade
        old = OLD_FORMATION / run
        cfg = json.loads((old / "formacao.json").read_text("utf8"))
        manifest = json.loads((old / "resultado/manifest.json").read_text("utf8"))
        recorded = {norm(k): v for k, v in manifest["inputs"].items()}
        old_panel = cfg["inputs"]["panel"]
        if not norm(old_panel).endswith("data/live/bloco8_1/" + PANEL_NAME) or recorded.get(norm(old_panel)) != OLD_PANEL_SHA:
            raise SystemExit(f"{run}: o painel da formação da auditoria não é o do bloco8_1 com o sha256 do painel do bloco8_3: {old_panel}")
        checked, bad = 0, []
        for name, value in cfg["inputs"].items():
            if name == "panel":
                continue
            for p in paths(value):
                digest = recorded.get(norm(p))
                if digest is None or not p.exists() or sha(p) != digest:
                    bad.append(f"{name}: {p}")
                checked += 1
        if bad:
            raise SystemExit(f"{run}: insumos ausentes ou diferentes do manifest da formação da auditoria: {bad}")
        folder = FORMATION / run
        if folder.exists():
            raise SystemExit(f"{folder} já existe")
        new = json.loads(json.dumps(cfg))
        new["inputs"]["panel"] = plain(PANEL)
        new["output"] = str(folder / "resultado")
        changed = sorted(k for k in set(cfg) | set(new) if cfg.get(k) != new.get(k))
        changed_inputs = sorted(k for k in set(cfg["inputs"]) | set(new["inputs"]) if cfg["inputs"].get(k) != new["inputs"].get(k))
        if changed != ["inputs", "output"] or changed_inputs != ["panel"]:
            raise SystemExit(f"{run}: a configuração mudou além do painel e da saída: {changed} {changed_inputs}")
        if any("data/live/bloco8_1" in norm(s) for s in strings(new)):
            raise SystemExit(f"{run}: a configuração nova ainda cita data/live/bloco8_1")
        writes[folder] = new
        summary[run] = {"origem": str(old / "formacao.json").replace("\\", "/"), "origem_sha256": sha(old / "formacao.json"),
                        "configuracao": str(folder / "formacao.json").replace("\\", "/"), "insumos_conferidos": checked,
                        "painel": {"antes": old_panel, "antes_sha256": OLD_PANEL_SHA, "depois": new["inputs"]["panel"], "depois_sha256": release_sha},
                        "idade_maxima_da_demonstracao": cfg.get("maximum_statement_age_days"), "codigo_identidade_auditoria": manifest.get("code_identity")}
    for folder, new in writes.items():
        folder.mkdir(parents=True)
        (folder / "formacao.json").write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    out.mkdir(exist_ok=True)
    write_json(out / "configuracao.json", summary)
    print(json.dumps({k: v["configuracao"] for k, v in summary.items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
