"""Gera a configuração da base v15.3: examples/prepare_didactic_panel_v15_3.json (herda da v15.2).

Executar da raiz, depois de formacao_v15_3.py e montar_marcas_v15_3.py:
    python data/audits/didatico_v15_3_20261027/gerar_config_v15_3.py
A v15.3 corrige a escala do valor de mercado achada pela auditoria da base v15.2 (27/10/2026): a quantidade de ações de 11 companhias,
lida em unidades quando o documento estava em milhares (ou 100 vezes fora), na capitalização v15.3. Na base, mudam o valor de mercado, o
ln_me e o bm de 8 linhas e, pelos limites de winsorização por data, o bm_winsor das datas com linha da formação alterada. Muda:
- o painel da formação: o da formação v15.3 (o da v15.1 com o valor de mercado da capitalização v15.3); os retornos e as demonstrações
  anteriores continuam os da v15.1;
- as marcas: marcas_v15_3.csv (capitalizacao_corrigida também nas linhas dos meses corrigidos; cenário sem_capitalizacao_corrigida);
- o dicionário (dictionary_overrides) de market_value, ln_me, bm e capitalizacao_corrigida, e o texto do cenário sem_capitalizacao_corrigida.
Nenhuma regra, filtro, coluna ou linha muda.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "examples/prepare_didactic_panel_v15_2.json"
DICTIONARY_V15_2 = ROOT / "data/exports/mestrado_didatico_v15_2_20261026/dicionario.csv"  # entradas do programa (regressoras) e da configuração
TARGET = ROOT / "examples/prepare_didactic_panel_v15_3.json"
FORMATION = ROOT / "data/audits/formacao_v15_3_20261027/resultado/painel_formacao.parquet"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
CAP = "data/research/ff3_capitalizacao_v15_3_20261027"
SOURCE = (f"Capitalização documental do FF3 v2.23, variante contemporânea (ações em circulação do documento disponível na data), com as "
          f"correções de escala da v12.3, da v15 e da v15.3 ({CAP}: quantidade lida em unidades quando o documento estava em milhares, "
          f"antes do primeiro FRE da companhia, ou 100 vezes fora; 11 companhias, 8 linhas da base v15.2). Conferida contra a composição "
          f"do capital da CVM desde 2020 (data/audits/formacao_v12_20261017/sinais).")
OVERRIDES = {
    "ln_me": {"limitation": SOURCE},
    "market_value": {"limitation": "Soma das classes; ver ln_me. O portão de qualidade alerta formações vizinhas da companhia cujo valor "
                                   "muda cerca de 100 ou 1000 vezes além do retorno da janela (qualidade/, escala_valor_mercado; v15.3)."},
    "bm": {"limitation": "Patrimônio da linhagem contábil (conhecido na formação) e valor de mercado do FF3 (capitalização corrigida da v12.3 "
                         "e da v15.3); nulo com patrimônio menor ou igual a zero (convenção de Fama-French, v12.3); o cenário "
                         "bm_com_pl_negativo mantém o patrimônio negativo, como na v12.2."},
    "capitalizacao_corrigida": {
        "definition": "A capitalização do FF3 no mês da formação foi corrigida: quantidade por potência de 10 ou PN pela unit (v12.3; v15.3)",
        "limitation": f"Erro com evidência (fator exato e documento vizinho; composição da unit IGTI11): data/research/ff3_capitalizacao_v12_3_20261018 "
                      f"e {CAP} (correcoes_capitalizacao_v15_3.csv); cenário sem_capitalizacao_corrigida."},
}
SCENARIO = ("sem_capitalizacao_corrigida", "Sem as linhas cuja quantidade de ações do FF3 foi corrigida por potência de 10 ou cuja PN foi "
                                          "avaliada pela unit (erros com evidência, v12.3 e v15.3)")


def main():
    base = load_config_file(BASE)
    known = set(pl.read_csv(DICTIONARY_V15_2, infer_schema_length=0)["variable"])
    if set(OVERRIDES) - known:
        raise SystemExit(f"entradas do dicionário ausentes: {set(OVERRIDES) - known}")
    flags = [[label, column, SCENARIO[1] if label == SCENARIO[0] else text] for label, column, text in base["scenario_flags"]]
    if sum(f[0] == SCENARIO[0] for f in flags) != 1:
        raise SystemExit(f"cenário {SCENARIO[0]} ausente ou repetido na configuração da v15.2")
    cfg = {
        "extends": "prepare_didactic_panel_v15_2.json",
        "method_version": "didactic-panel-15.3",
        "output": "../data/exports/mestrado_didatico_v15_3_20261027",
        "inputs": {
            "panel": rel(FORMATION),
            "previous_sample": "../data/exports/mestrado_didatico_v15_2_20261026/base_principal.parquet",
            "row_flags": rel(O / "marcas_v15_3.csv"),
        },
        "scenario_flags": flags,
        "dictionary_overrides": {**base.get("dictionary_overrides", {}), **OVERRIDES},
    }
    for k, p in cfg["inputs"].items():
        if not (ROOT / p[3:]).exists():
            raise SystemExit(f"insumo ausente: {k} = {p}")
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"principal": str(TARGET.relative_to(ROOT).as_posix()), "dicionario_alterado": sorted(OVERRIDES),
                      "cenario_com_texto_novo": SCENARIO[0]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
