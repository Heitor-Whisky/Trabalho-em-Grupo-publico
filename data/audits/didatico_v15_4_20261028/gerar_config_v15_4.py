"""Gera a configuração da base v15.4: examples/prepare_didactic_panel_v15_4.json (herda da v15.3).

Executar da raiz, depois de versoes_documento_observacao_v15_4.py:
    python data/audits/didatico_v15_4_20261028/gerar_config_v15_4.py
A v15.4 responde à validação independente da v15.3 (27/10/2026): o dicionário dizia que o documento da observação é sempre a versão mais
recente entregue até a formação, e há 4 linhas da base em que não é (a referência se repete de uma formação anterior e uma revisão foi
entregue entre as duas; documento_observacao_versao_anterior_v15_4.csv). Muda só texto:
- o dicionário (dictionary_overrides) de formation_date, filing_version, observation_document, net_income_total_ttm e
  revisao_conhecida_nao_usada;
- o texto do cenário sem_revisao_conhecida_nao_usada.
O painel da formação, as marcas, as regras, os filtros, as colunas e as linhas são os da v15.3.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "examples/prepare_didactic_panel_v15_3.json"
DICTIONARY_V15_3 = ROOT / "data/exports/mestrado_didatico_v15_3_20261027/dicionario.csv"
TARGET = ROOT / "examples/prepare_didactic_panel_v15_4.json"
CASES = "data/audits/didatico_v15_4_20261028/documento_observacao_versao_anterior_v15_4.csv"
FOUR = "Tecnosolo 2012-06-30, Blue Tech 2018-03-31, Marisa 2024-06-30 e Grupo Toky 2026-06-30"
CONVENTION = ("Convenção do primeiro divulgado, por referência: o painel tem uma observação por companhia e referência, com a versão "
              "entregue primeiro entre as que ficam depois da seleção de versões, e esse valor vale em todas as formações seguintes. Vale "
              "para os trimestres anteriores do TTM e também para o próprio documento da observação quando a companhia não entrega o período "
              f"seguinte a tempo e a mesma referência volta a ser a observação ({FOUR}). Uma versão posterior entregue antes da formação não "
              "substitui o valor (marca revisao_conhecida_nao_usada, 347 linhas da base; cenário sem_revisao_conhecida_nao_usada). A "
              "alternativa, a última versão disponível em cada formação, também só usa informação conhecida na data: é uma escolha "
              "metodológica, não a correção de uma antecipação. Erros comprovados (versão substituída antes da primeira formação, trimestre "
              "que não fecha com o próprio acumulado, escala trocada) saem do painel.")
OVERRIDES = {
    "formation_date": {"limitation": "Nenhum dado entregue depois desta data entra. Na formação em que a referência aparece pela primeira vez, "
                                     "o documento da observação é a versão mais recente recebida pela CVM até esta data. Quando a mesma "
                                     "referência se repete numa formação seguinte, porque o período seguinte ainda não foi entregue, a versão "
                                     "continua a da primeira formação, mesmo com uma revisão entregue entre as duas (4 linhas da base; ver "
                                     "filing_version). Os trimestres anteriores do TTM seguem a mesma convenção do primeiro divulgado (ver "
                                     "net_income_total_ttm e revisao_conhecida_nao_usada)."},
    "filing_version": {"limitation": "Versão do documento da observação: a entregue primeiro entre as que ficam (v15: versões anteriores "
                                     "recuperadas do RAD; v15.1: sem as substituídas antes da primeira formação). É a mais recente entregue até "
                                     "a formação, salvo quando a referência se repete de uma formação anterior e uma revisão foi entregue entre "
                                     f"as duas: 4 linhas da base ({FOUR}), todas com revisao_conhecida_nao_usada ({CASES}). Os trimestres "
                                     "anteriores do TTM podem vir de outra versão (convenção do primeiro divulgado)."},
    "observation_document": {"limitation": "A versão segue a convenção do primeiro divulgado por referência (ver filing_version e formation_date)."},
    "net_income_total_ttm": {"limitation": "Não é apenas lucro atribuível aos controladores; obrigatório, sem log ou winsorização. " + CONVENTION},
    "revisao_conhecida_nao_usada": {
        "definition": "Alguma regressora contábil usa uma versão que já tinha versão posterior entregue até a formação: num trimestre anterior "
                      "do TTM ou, quando a referência se repete de uma formação anterior, no próprio documento da observação",
        "limitation": "Não exclui. " + CONVENTION + " Detalhe por linha em data/audits/didatico_v15_2_20261026/revisoes_conhecidas_por_linha_v15_2.csv "
                      f"e, para o documento da observação, em {CASES}."},
}
SCENARIO = ("sem_revisao_conhecida_nao_usada", "Sem as linhas em que alguma regressora contábil usa uma versão já revisada antes da formação, "
                                              "num trimestre anterior do TTM ou no próprio documento da observação (convenção do primeiro "
                                              "divulgado; v15.2 e v15.4)")


def main():
    base = load_config_file(BASE)
    known = set(pl.read_csv(DICTIONARY_V15_3, infer_schema_length=0)["variable"])
    if set(OVERRIDES) - known:
        raise SystemExit(f"entradas do dicionário ausentes: {set(OVERRIDES) - known}")
    flags = [[label, column, SCENARIO[1] if label == SCENARIO[0] else text] for label, column, text in base["scenario_flags"]]
    if sum(f[0] == SCENARIO[0] for f in flags) != 1:
        raise SystemExit(f"cenário {SCENARIO[0]} ausente ou repetido na configuração da v15.3")
    if not (ROOT / CASES).exists():
        raise SystemExit(f"rode antes versoes_documento_observacao_v15_4.py ({CASES})")
    cfg = {
        "extends": "prepare_didactic_panel_v15_3.json",
        "method_version": "didactic-panel-15.4",
        "output": "../data/exports/mestrado_didatico_v15_4_20261028",
        "inputs": {"previous_sample": "../data/exports/mestrado_didatico_v15_3_20261027/base_principal.parquet"},
        "scenario_flags": flags,
        "dictionary_overrides": {**base.get("dictionary_overrides", {}), **OVERRIDES},
    }
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"principal": str(TARGET.relative_to(ROOT).as_posix()), "dicionario_alterado": sorted(OVERRIDES),
                      "cenario_com_texto_novo": SCENARIO[0]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
