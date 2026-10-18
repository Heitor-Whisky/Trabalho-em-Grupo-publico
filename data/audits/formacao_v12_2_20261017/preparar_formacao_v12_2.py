"""Configuração da formação v12.2 (17/10/2026): a formação v12.1 com as correções de eventos propagadas aos sinais de mercado.

Executar da raiz: python data/audits/formacao_v12_2_20261017/preparar_formacao_v12_2.py
Achado 3 da auditoria independente da v12.1 (data/audits/auditoria_independente_v12_1_20261017/RELATORIO_AUDITORIA_V12_1.md): as correções
de retorno valiam para a janela trimestral, mas o momento e os betas liam a série do provedor sem elas (GPA, março de 2021). A v12.2 liga
market_signals.event_corrections (marketdata/services/market_signals.py) com:
- divergence = 0,05: um mês do Yahoo com a série B3 do mesmo ticker nas mesmas duas datas e num só segmento usa o retorno da B3 quando os
  dois diferem mais de 5 pp, e também quando o mês está só em janelas corrigidas para a série B3 (b3_series);
- material_log = 0,01: os demais meses de janelas corrigidas ou suspensas com |ln k| > 1% (ou k desconhecido) saem do beta, qualquer que seja a
  B3; o momento recebe k quando a janela está inteira em [m-12, m-1], senão fica nulo.
Os dois limiares são escolhas metodológicas, documentadas no LEIA_ME.
Capitalização (inputs.market_capitalization): data/research/ff3_capitalizacao_v12_2_20261017, a cópia congelada do FF3 com a dupla contagem
das PN convertidas da Copel em 02 e 03/2026 corrigida (corrigir.py daquela pasta); nenhuma outra linha muda.
Séries de referência (inputs.signal_reference_series): todas as construções B3 do projeto, na ordem 277, recuperadas, v11, sucessões, Fictor,
Smiles, v12 e v12.1 (a primeira que tem o pregão vale), as mesmas dos alertas de janela. Todo o resto é o da formação v12.1, sem mudança.
Saídas: formacao_v12_2.json e preparar_formacao_v12_2.json.
"""
import json
import os
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F121 = ROOT / "data/audits/formacao_v12_1_20261017"
SERIES = [ROOT / f"data/research/{n}/series_b3.parquet" for n in ("serie_b3_20261002", "serie_b3_recuperadas_20261003", "serie_b3_v11_20261004",
                                                                    "serie_b3_sucessoes_v11_20261004", "serie_b3_fictor_v11_20261004",
                                                                    "serie_b3_smiles_v11_2_20261005", "serie_b3_v12_20261017", "serie_b3_v12_1_20261017")]
EVENT = {"divergence": 0.05, "material_log": 0.01}
CAPITALIZATION = ROOT / "data/research/ff3_capitalizacao_v12_2_20261017/capitalizacao_documental_contemporanea.parquet"


def main():
    cfg = json.loads((F121 / "formacao_v12_1.json").read_text("utf8"))
    rel = lambda p: Path(os.path.relpath(p, O)).as_posix()
    inputs = {k: rel((F121 / v).resolve()) for k, v in cfg["inputs"].items()}
    inputs["signal_reference_series"] = [rel(p) for p in SERIES]
    inputs["market_capitalization"] = rel(CAPITALIZATION)
    out = {**cfg, "inputs": inputs, "output": "resultado", "market_signals": {**cfg["market_signals"], "event_corrections": EVENT}}
    (O / "formacao_v12_2.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    summary = {"event_corrections": EVENT, "series": {rel(p): compute_file_sha256(p) for p in SERIES},
               "capitalization": {rel(CAPITALIZATION): compute_file_sha256(CAPITALIZATION)},
               "base": {rel(F121 / "formacao_v12_1.json"): compute_file_sha256(F121 / "formacao_v12_1.json")},
               "code_sha256": compute_file_sha256(Path(__file__)), "saida": compute_file_sha256(O / "formacao_v12_2.json")}
    (O / "preparar_formacao_v12_2.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
