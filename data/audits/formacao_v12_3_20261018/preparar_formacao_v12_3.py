"""Configuração da formação v12.3 (18/10/2026): a formação v12.2 com a capitalização corrigida da v12.3 e o k das janelas da série B3.

Executar da raiz: python data/audits/formacao_v12_3_20261018/preparar_formacao_v12_3.py [limiar]
Plano v12.3 (auditoria geral de 18/10/2026), itens 1.1 a 1.3:
- capitalização (inputs.market_capitalization): data/research/ff3_capitalizacao_v12_3_20261018, a cópia da v12.2 com os direitos econômicos
  das ON de Gol, Azul e Track & Field, os erros de escala por potência de 10 e as restrições com evidência (corrigir.py daquela pasta);
- market_signals.event_corrections.provider_return_from_series = true: as janelas corrigidas de papéis da série B3 suplementar (<ticker>.B3),
  que são o próprio provedor e não têm retorno original, tomam k da própria série entre as duas pontas da janela (mesmo segmento).
Todo o resto é o da formação v12.2 (limiares de 5 pp e 1%, séries de referência), sem mudança.
Com o argumento limiar (3 ou 10), grava a variante de sensibilidade da reconstrução pela B3 (divergence = 0,03 ou 0,10) em
variantes/limiar_<n>pp/ (item 2.5 do plano); a formação principal fica com 5 pp.
Saídas: formacao_v12_3.json (ou variantes/limiar_<n>pp/formacao.json) e preparar_formacao_v12_3.json.
"""
import json
import os
import sys
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F122 = ROOT / "data/audits/formacao_v12_2_20261017"
CAPITALIZATION = ROOT / "data/research/ff3_capitalizacao_v12_3_20261018/capitalizacao_documental_contemporanea.parquet"


def main():
    pp = int(sys.argv[1]) if len(sys.argv) > 1 else None
    target = O if pp is None else O / "variantes" / f"limiar_{pp}pp"
    target.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((F122 / "formacao_v12_2.json").read_text("utf8"))
    rel = lambda p: Path(os.path.relpath(p, target)).as_posix()
    resolve = lambda v: rel((F122 / v).resolve())
    inputs = {k: ([resolve(x) for x in v] if isinstance(v, list) else resolve(v)) for k, v in cfg["inputs"].items()}
    inputs["market_capitalization"] = rel(CAPITALIZATION)
    event = {**cfg["market_signals"]["event_corrections"], "provider_return_from_series": True}
    if pp is not None:
        event["divergence"] = pp / 100
    out = {**cfg, "inputs": inputs, "output": "resultado", "market_signals": {**cfg["market_signals"], "event_corrections": event}}
    name = "formacao_v12_3.json" if pp is None else "formacao.json"
    (target / name).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    summary = {"event_corrections": event, "capitalization": {rel(CAPITALIZATION): compute_file_sha256(CAPITALIZATION)},
               "base": {rel(F122 / "formacao_v12_2.json"): compute_file_sha256(F122 / "formacao_v12_2.json")},
               "code_sha256": compute_file_sha256(Path(__file__)), "saida": compute_file_sha256(target / name)}
    (target / "preparar_formacao_v12_3.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
