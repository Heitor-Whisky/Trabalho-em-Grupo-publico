"""Gera a configuração da base v15.2: examples/prepare_didactic_panel_v15_2.json (herda da v15.1).

Executar da raiz, depois de revisoes_conhecidas_v15_2.py e montar_marcas_v15_2.py:
    python data/audits/didatico_v15_2_20261026/gerar_config_v15_2.py
A v15.2 é uma entrega da base sobre o painel e a formação v15.1, sem mudança de regra, de linha ou de valor. Muda:
- marcas novas (não excluem linha), na tabela marcas_v15_2.csv: formacao_2011, para o recorte contínuo desde 2012 na estimação
  (desde_2012) e no Gretl (o cenário de sensibilidade já existe desde a v14.1: sem_formacoes_2011, com a referência a partir de
  01/10/2011, as mesmas 11.756 linhas; não se cria outro), e revisao_conhecida_nao_usada, com o cenário novo sem_revisao_conhecida_nao_usada;
- dicionário harmonizado (dictionary_overrides): a data de formação, o lucro TTM e a versão do documento descrevem a convenção do primeiro
  divulgado; o índice do trimestre descreve o calendário civil e a lacuna de 2011T4 no Gretl.
"""
import json
from pathlib import Path

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "examples/prepare_didactic_panel_v15_1.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v15_2.json"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
CONVENTION = ("Cada trimestre do TTM é o valor aceito no documento em que ele foi a observação (convenção do primeiro divulgado). Uma "
              "versão posterior entregue antes da formação não substitui esse valor (marca revisao_conhecida_nao_usada, 347 linhas da base; "
              "cenário sem_revisao_conhecida_nao_usada). A alternativa, a última versão disponível em cada formação, também só usa "
              "informação conhecida na data: é uma escolha metodológica, não a correção de uma antecipação. Erros comprovados (versão "
              "substituída antes da primeira formação, trimestre que não fecha com o próprio acumulado, escala trocada) saem do painel.")
FLAGS = [["sem_revisao_conhecida_nao_usada", "revisao_conhecida_nao_usada",
          "Sem as linhas em que alguma regressora contábil usa um trimestre de versão já revisada antes da formação (convenção do primeiro divulgado; v15.2)"]]
NEW_DICTIONARY = {
    "formacao_2011": ("Formação em 2011 (30/06 e 30/09/2011; 31/12/2011 não tem linha)", "booleano",
                      "Não exclui. O recorte contínuo desde 2012, proposto como período principal, é o cenário sem_formacoes_2011 "
                      "(sensibilidade.csv), a amostra desde_2012 da estimação e, no Gretl, smpl ano_2011 == 0 --restrict. O "
                      "Fama-MacBeth já não usa as datas de 2011, com menos observações que o mínimo do corte transversal."),
    "revisao_conhecida_nao_usada": ("Alguma regressora contábil usa um trimestre de versão que já tinha versão posterior entregue até a formação",
                                    "booleano", "Não exclui. " + CONVENTION + " Detalhe por linha em "
                                    "data/audits/didatico_v15_2_20261026/revisoes_conhecidas_por_linha_v15_2.csv."),
}
GRETL = {"formacao_2011": "ano_2011", "revisao_conhecida_nao_usada": "rev_conhecida"}
OVERRIDES = {
    "formation_date": {"limitation": "O documento da observação é a versão mais recente recebida pela CVM até esta data; os trimestres "
                                     "anteriores do TTM seguem a convenção do primeiro divulgado (ver net_income_total_ttm e "
                                     "revisao_conhecida_nao_usada). Nenhum dado entregue depois desta data entra."},
    "net_income_total_ttm": {"limitation": "Não é apenas lucro atribuível aos controladores; obrigatório, sem log ou winsorização. " + CONVENTION},
    "filing_version": {"limitation": "Versão do documento da observação, a mais recente entregue até a formação (v15: versões anteriores "
                                     "recuperadas do RAD; v15.1: sem as substituídas antes da primeira formação). Os trimestres anteriores "
                                     "do TTM podem vir de outra versão (convenção do primeiro divulgado)."},
    "signal_period_id": {"limitation": "Sinais em dias diferentes do mesmo trimestre não têm janelas idênticas. Código civil contínuo "
                                       "(2011T2 = 8045, 2012T1 = 8048): 2011T4 (8047) não tem observação. No Gretl, abrir_no_gretl.inp "
                                       "acrescenta calendario_gretl.csv antes de setobs, para que 2011T4 exista como período vazio e "
                                       "defasagens e diferenças respeitem a distância civil; posições vazias ficam NA, nunca zero."},
}


def main():
    base = load_config_file(BASE)
    if set(NEW_DICTIONARY) & {e["variable"] for e in base["dictionary"]}:
        raise SystemExit(f"entradas do dicionário já existentes: {set(NEW_DICTIONARY)}")
    entries = list(base["dictionary"]) + [dict(variable=v, definition=d, formula="", unit=u, limitation=l)
                                          for v, (d, u, l) in NEW_DICTIONARY.items()]
    cfg = {
        "extends": "prepare_didactic_panel_v15_1.json",
        "method_version": "didactic-panel-15.2",
        "output": "../data/exports/mestrado_didatico_v15_2_20261026",
        "inputs": {
            "previous_sample": "../data/exports/mestrado_didatico_v15_1_20261026/base_principal.parquet",
            "row_flags": rel(O / "marcas_v15_2.csv"),
        },
        "scenario_flags": base["scenario_flags"] + FLAGS,
        "export_columns": list(dict.fromkeys(base["export_columns"] + list(NEW_DICTIONARY))),
        "gretl_export": {"columns": {**base["gretl_export"]["columns"], **GRETL}},
        "dictionary": entries,
        "dictionary_overrides": OVERRIDES,
    }
    for k, p in cfg["inputs"].items():
        if not (ROOT / p[3:]).exists():
            raise SystemExit(f"insumo ausente: {k} = {p}")
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"principal": str(TARGET.relative_to(ROOT)), "cenarios_novos": [f[0] for f in FLAGS],
                      "dicionario_harmonizado": sorted(OVERRIDES)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
