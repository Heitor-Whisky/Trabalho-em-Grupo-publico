"""Formação v15.1: a da v15 (data/audits/formacao_v15_20261024/formacao_v15.json) sobre o painel v15.1, com o corte estrito dos sinais de
mercado (resposta à auditoria independente da v15, correção prioritária 2).

Executar da raiz, depois do release-panel v15.1: python data/audits/formacao_v15_1_20261026/preparar_formacao_v15_1.py
Muda:
- inputs.panel: data/exports/v15_1_20261026/painel_fundamentos.parquet;
- market_signals.event_corrections.known_at_rolled_exit: falso. Na v15, a janela de retorno formada no trimestre anterior, que fecha no
  primeiro pregão depois desta formação quando a data de formação não é pregão, contava como conhecida na formação; o diagnóstico dela
  depende do preço de saída, posterior à data da decisão. Com o corte estrito, só valem as janelas encerradas até a data de formação
  (w_exit <= formação): nessas janelas a correção não se aplica e o retorno do fornecedor fica, como em qualquer janela ainda aberta.
O resto (insumos, variantes de evento, B2, B6, B7) é o da v15. Saída: formacao_v15_1.json nesta pasta (saída da formação em resultado/).
"""
import json
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = ROOT / "data/audits/formacao_v15_20261024/formacao_v15.json"


def main():
    cfg = json.loads(SOURCE.read_text("utf8"))
    if cfg["inputs"]["panel"] != "../../exports/v15_20261024/painel_fundamentos.parquet":
        raise SystemExit("painel da formação v15 inesperado")
    if not cfg["market_signals"]["event_corrections"].get("known_at_rolled_exit"):
        raise SystemExit("a formação v15 não tinha known_at_rolled_exit")
    cfg["inputs"]["panel"] = "../../exports/v15_1_20261026/painel_fundamentos.parquet"
    cfg["market_signals"]["event_corrections"]["known_at_rolled_exit"] = False
    (O / "formacao_v15_1.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"painel": cfg["inputs"]["panel"], "known_at_rolled_exit": False, "saida": cfg.get("output")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
