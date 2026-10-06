"""Gera a configuração da base didática v11.3 a partir da v11.2 (auditoria independente da v11.2, 06/10/2026).

Executar da raiz: python data/audits/didatico_v11_3_20261006/gerar_config_v11_3.py
Saída: examples/prepare_didactic_panel_v11_3.json. O painel contábil e a formação são os da v11.2; mudanças (o resto é idêntico):
- identidade estrita do emissor: company_periods ganha a Smiles S.A. original (BR_CVM_023140) com end = 2017-06-30. A Smiles S.A. foi
  incorporada pela Smiles Fidelidade em 01/07/2017 (fato relevante de 04/08/2017, protocolo 573899); a janela da formação de 30/06/2017
  começa em 03/07/2017 e sai da principal (motivo fora_do_periodo_confiavel_da_companhia), como os papéis de outro emissor da AES Tietê.
  O retorno dessa janela (+35,98%) continua no registro da formação v11.2 e na base v11.2;
- sensibilidade de continuidade econômica: cenário com_continuidade_economica_smiles, com company_periods sem a Smiles (a janela volta);
- o cenário sem_janela_apos_cancelamento sai (seria igual ao principal); a marca por linha continua, sempre 0 na principal;
- previous_sample passa a ser a base v11.2; nota das restrições do Gretl e dicionário atualizados.
"""
import json
from pathlib import Path

ROOT = Path.cwd()
V112 = ROOT / "examples/prepare_didactic_panel_v11_2.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v11_3.json"
SMILES_PERIOD = {
    "company_id": "BR_CVM_023140",
    "end": "2017-06-30",
    "reason": ("Smiles S.A. original (SMLE3, CNPJ 15.912.764/0001-20): incorporada pela Smiles Fidelidade S.A. (CVM 024252) com eficácia em "
               "01/07/2017 e extinta nessa data (fato relevante de 04/08/2017, protocolo 573899). Identidade estrita do emissor, a regra usada "
               "na AES Tietê: a janela que começa depois da incorporação (formação de 30/06/2017, entrada em 03/07/2017) fica fora da "
               "principal; o SMLE3 seguiu negociado até 20/10/2017 como ação da incorporadora. Sensibilidade com_continuidade_economica_smiles."),
}
NOTE = ["Os filtros abaixo (smpl ... --restrict) só retiram as linhas marcadas: não refazem a maturação (quatro observações anteriores).",
        "Os cenários de sensibilidade.csv refazem a maturação e por isso têm menos linhas (ex.: sem_quebra_comparabilidade, sem_individual_presumido).",
        "Mínimo de 20 na amostra comum: minimo_20_obs_principal_na_comum conta o mínimo na principal e recorta a comum; minimo_20_obs_comum conta dentro da comum.",
        "v11.3: a janela da Smiles S.A. de 30/06/2017 (posterior à incorporação) não está nesta base; a sensibilidade com_continuidade_economica_smiles",
        "está em sensibilidade.csv e a linha está na base v11.2."]


def main():
    v = json.loads(V112.read_text("utf8"))
    old = json.loads(V112.read_text("utf8"))
    v["method_version"] = "didactic-panel-11.3-identidade-smiles"
    v["output"] = "../data/exports/mestrado_didatico_v11_3_20261006"
    v["inputs"]["previous_sample"] = "../data/exports/mestrado_didatico_v11_2_20261005/base_principal.parquet"
    if any(p["company_id"] == SMILES_PERIOD["company_id"] for p in v["company_periods"]):
        raise ValueError("a Smiles já está em company_periods")
    others = [dict(p) for p in v["company_periods"]]
    v["company_periods"] = others + [SMILES_PERIOD]
    v["scenario_flags"] = [f for f in v["scenario_flags"] if f[0] != "sem_janela_apos_cancelamento"]
    if len(v["scenario_flags"]) != len(old["scenario_flags"]) - 1:
        raise ValueError("cenário sem_janela_apos_cancelamento não encontrado")
    labels = [label for label, _ in v["sensitivity_scenarios"]]
    if "com_continuidade_economica_smiles" in labels:
        raise ValueError("cenário já existe")
    v["sensitivity_scenarios"] = v["sensitivity_scenarios"] + [["com_continuidade_economica_smiles", {"company_periods": others}]]
    v["gretl_restrictions_note"] = NOTE
    for d in v["dictionary"]:
        if d["variable"] == "janela_apos_cancelamento_registro":
            d["limitation"] = ("Marca por linha (inputs.row_flags). Só a Smiles S.A. em 30/06/2017, que na v11.3 fica fora da principal pela identidade "
                               "do emissor (company_periods): na base é sempre 0. Sensibilidade com_continuidade_economica_smiles.")
    TARGET.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf8")
    print("ok", TARGET.relative_to(ROOT), "chaves alteradas:", sorted(k for k in v if v[k] != old.get(k)))


if __name__ == "__main__":
    main()
