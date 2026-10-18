"""Configuração da formação v12.4 (18/10/2026): a formação v12.3 com as correções da investigação das ausências da v12.3.

Executar da raiz: python data/audits/formacao_v12_4_20261018/preparar_formacao_v12_4.py
Origem: data/audits/ausencias_v12_3_20261018 (RELATORIO_AUSENCIAS_V12_3.md e PENDENCIAS_CASO_A_CASO.csv) e a reavaliação independente da
v12.3 (data/audits/reavaliacao_independente_v12_3_20261018, seção 3). Muda em relação à v12.3, cada item atrás de uma chave nova:
- endpoint_b3_trades = true: uma ponta da janela conta como negociada quando o volume do Yahoo é positivo ou a B3 registra negócio do mesmo
  papel no pregão (inputs.liquidity_volumes, a COTAHIST da linhagem do candidato). O Yahoo divide os volumes antigos pelos fatores de
  grupamentos posteriores e arredonda a zero (PDGR3: fechamento de R$ 3,9 bilhões e volume 0 em 2013, depois dos grupamentos de 2025);
- market_signals.event_corrections.known_at_formation = true: cada formação usa só as janelas corrigidas ou suspensas já encerradas na data
  (achado da reavaliação: 91 linhas usavam o diagnóstico de uma janela ainda aberta);
- market_signals.signal_successions = true: os meses do antecessor de uma sucessão documentada (sucessões de liquidez) entram no beta do
  sucessor antes da sucessão;
- capitalização (inputs.market_capitalization): data/research/ff3_capitalizacao_v12_4_20261018, a da v12.3 com as classes das companhias de
  units avaliadas pela unit nos meses sem preço próprio (Santos Brasil, Taesa, Alupar e Somos).
- fatores (inputs.market_factors): a safra do NEFIN de 18/10/2026 (data/research/nefin_20261018), por decisão do pesquisador de 18/10/2026.
  Ela vai até 08/09/2026 (a de 16/10 ia até 03/07/2026) e revisa toda a história do SMB e do HML e o Rm−Rf desde 11/2021: mudam todos os
  betas e retornos ajustados; as janelas de 30/06/2026 (saída em 30/09/2026) continuam sem fator.
Com o argumento limiar (3 ou 10), grava a variante de sensibilidade da reconstrução pela B3 em variantes/limiar_<n>pp/, como na v12.3.
Saídas: formacao_v12_4.json (ou variantes/limiar_<n>pp/formacao.json) e preparar_formacao_v12_4.json.
"""
import json
import os
import sys
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F123 = ROOT / "data/audits/formacao_v12_3_20261018"
CAPITALIZATION = ROOT / "data/research/ff3_capitalizacao_v12_4_20261018/capitalizacao_documental_contemporanea.parquet"
FACTORS = ROOT / "data/research/nefin_20261018/nefin_factors.csv"


def main():
    pp = int(sys.argv[1]) if len(sys.argv) > 1 else None  # sensitivity of the B3 reconstruction threshold (3 or 10 pp), as in v12.3
    target = O if pp is None else O / "variantes" / f"limiar_{pp}pp"
    target.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((F123 / "formacao_v12_3.json").read_text("utf8"))
    rel = lambda p: Path(os.path.relpath(p, target)).as_posix()
    resolve = lambda v: rel((F123 / v).resolve())
    inputs = {k: ([resolve(x) for x in v] if isinstance(v, list) else resolve(v)) for k, v in cfg["inputs"].items()}
    inputs["market_capitalization"] = rel(CAPITALIZATION)
    inputs["market_factors"] = rel(FACTORS)
    signals = dict(cfg["market_signals"])
    signals["event_corrections"] = {**signals["event_corrections"], "known_at_formation": True, **({"divergence": pp / 100} if pp else {})}
    signals["signal_successions"] = True
    out = {**cfg, "inputs": inputs, "output": "resultado", "endpoint_b3_trades": True, "market_signals": signals}
    name = "formacao_v12_4.json" if pp is None else "formacao.json"
    (target / name).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    summary = {"chaves_novas": {"endpoint_b3_trades": True, "known_at_formation": True, "signal_successions": True},
               "capitalization": {rel(CAPITALIZATION): compute_file_sha256(CAPITALIZATION)}, "factors": {rel(FACTORS): compute_file_sha256(FACTORS)},
               "base": {rel(F123 / "formacao_v12_3.json"): compute_file_sha256(F123 / "formacao_v12_3.json")},
               "code_sha256": compute_file_sha256(Path(__file__)), "saida": compute_file_sha256(target / name)}
    (target / "preparar_formacao_v12_4.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
