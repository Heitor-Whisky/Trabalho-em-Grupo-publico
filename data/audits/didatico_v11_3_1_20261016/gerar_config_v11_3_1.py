"""Gera a configuração da base didática v11.3.1 a partir da v11.3: só o dicionário corrigido (dictionary_fixes = true).

Executar da raiz: python data/audits/didatico_v11_3_1_20261016/gerar_config_v11_3_1.py
Saída: examples/prepare_didactic_panel_v11_3_1.json. Muda só: method_version, output, inputs.previous_sample (base v11.3) e
dictionary_fixes. Com a chave, as cópias winsorizadas ficam com a unidade da variável original (o giro do ativo em "vezes", não
"pontos percentuais") e as marcas por companhia (company_flags, como new_v11) ficam com a própria explicação, não com o texto de
alerta de janela. Nenhuma outra tabela pode mudar (trava_v11_3_1.py).
"""
import json
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "examples/prepare_didactic_panel_v11_3.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v11_3_1.json"


def main():
    old = json.loads(SRC.read_text("utf8"))
    v = json.loads(SRC.read_text("utf8"))
    v["method_version"] = "didactic-panel-11.3.1-dicionario"
    v["output"] = "../data/exports/mestrado_didatico_v11_3_1_20261016"
    v["inputs"]["previous_sample"] = "../data/exports/mestrado_didatico_v11_3_20261006/base_principal.parquet"
    v["dictionary_fixes"] = True
    TARGET.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf8")
    print("ok", TARGET.relative_to(ROOT), "chaves alteradas:", sorted(k for k in v if v[k] != old.get(k)))


if __name__ == "__main__":
    main()
