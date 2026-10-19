"""Configuração da formação v13 (18/10/2026): a formação v12.4 sobre o painel contábil v13, com os negócios da B3 nas barras mensais.

Executar da raiz, depois do release-panel v13: python data/audits/formacao_v13_20261018/preparar_formacao_v13.py
Muda em relação à v12.4:
- inputs.panel: data/exports/v13_20261018/painel_fundamentos.parquet (painel contábil v13: invariância dos totais do DFC entre métodos,
  waiver do operando reapresentado, datas da Camil e da Jalles, valores da BrasilAgro e da PetroRecôncavo, controles do balanço);
- market_signals.signal_b3_trades = true: a barra mensal do momento e dos betas conta como negociada também com negócio da B3 no pregão
  (inputs.liquidity_volumes), como as pontas do retorno desde a v12.4. O volume do Yahoo, ajustado por grupamentos posteriores, arredonda a
  zero em anos inteiros de alguns papéis (PDG Realty 2011-2016), e a série mensal ficava vazia; o preço continua o ajustado do Yahoo.
Com o argumento limiar (3 ou 10), grava a variante de sensibilidade da reconstrução pela B3 em variantes/limiar_<n>pp/, a partir da
variante da v12.4 (data/audits/formacao_v12_4_20261018/variantes/limiar_<n>pp/formacao.json), com as mesmas duas mudanças.
Saídas: formacao_v13.json (ou variantes/limiar_<n>pp/formacao.json) e preparar_formacao_v13.json.
"""
import json
import os
import sys
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F124 = ROOT / "data/audits/formacao_v12_4_20261018"
PANEL = ROOT / "data/exports/v13_20261018/painel_fundamentos.parquet"


def main():
    pp = int(sys.argv[1]) if len(sys.argv) > 1 else None
    source = F124 / "formacao_v12_4.json" if pp is None else F124 / "variantes" / f"limiar_{pp}pp" / "formacao.json"
    target = O if pp is None else O / "variantes" / f"limiar_{pp}pp"
    target.mkdir(parents=True, exist_ok=True)
    name = "formacao_v13.json" if pp is None else "formacao.json"
    cfg = json.loads(source.read_text("utf8"))
    rel = lambda p: Path(os.path.relpath(p, target)).as_posix()
    resolve = lambda v: rel((source.parent / v).resolve())
    inputs = {k: ([resolve(x) for x in v] if isinstance(v, list) else resolve(v)) for k, v in cfg["inputs"].items()}
    inputs["panel"] = rel(PANEL)
    out = {**cfg, "inputs": inputs, "output": "resultado", "market_signals": {**cfg["market_signals"], "signal_b3_trades": True}}
    (target / name).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    summary = {"chaves_novas": {"market_signals.signal_b3_trades": True}, "painel": {rel(PANEL): compute_file_sha256(PANEL)},
               "base": {rel(source): compute_file_sha256(source)},
               "code_sha256": compute_file_sha256(Path(__file__)), "saida": compute_file_sha256(target / name)}
    (target / "preparar_formacao_v13.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
