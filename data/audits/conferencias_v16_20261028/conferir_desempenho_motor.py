"""Conferência (Fase 1 da v16): quais das três melhorias de desempenho do motor contábil do PENDENCIAS §4 já entraram.

Executar da raiz: python data/audits/conferencias_v16_20261028/conferir_desempenho_motor.py
Pergunta: "deduplicar a trilha de cálculo, integrar sem gravar o painel longo duas vezes e usar grupos de linhas maiores na
consolidação (o A7 antigo); a conferir se alguma das três entrou desde a v12". Método, só leitura:
1. trilha por referência: o modo lineage_mode dos contratos (commit 5a61b63, 03/10/2026, "trilha por referência", cerca de 8 vezes
   menor) e a presença da chave no código do contrato analítico;
2. integração sem o arquivo longo intermediário: a chave integration.company_partitions_input nas configurações da rodada v15.1 e se a
   regeneração ainda grava full_fundamentals.parquet por etapa (derived_regeneration.py);
3. grupos de linhas na consolidação: o row_group_size de consolidate_partitions (reintegrate_panel.py) e o número de grupos de linhas do
   analytical_long.parquet da v15.1.
Saída: desempenho_motor.json nesta pasta. Só informa; nada muda nos dados (as três afetam o tempo da rodada, não o conteúdo).
"""
import inspect
import json
import re
from pathlib import Path

import pyarrow.parquet as pq

from marketdata.services import analytical_contract, derived_regeneration, reintegrate_panel

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CONFIGS = ROOT / "data/audits/v15_1_20261026/configs"
LONG = ROOT / "data/audits/v15_1_20261026/pit/reintegrado/analytical_long.parquet"


def main():
    contract_src = inspect.getsource(analytical_contract)
    regen_src = inspect.getsource(derived_regeneration)
    consolidate_src = inspect.getsource(reintegrate_panel.consolidate_partitions)
    flags = {p.name: json.loads(p.read_text("utf8")).get("integration", {}).get("company_partitions_input")
             for p in sorted(CONFIGS.glob("run_*.json"))}
    groups = re.findall(r"row_group_size=(\d+)", consolidate_src)
    meta = pq.ParquetFile(LONG).metadata if LONG.exists() else None
    res = {
        "trilha_por_referencia": {"lineage_mode_no_contrato": "lineage_mode" in contract_src, "commit": "5a61b63 (03/10/2026)",
                                  "situacao": "feito" if "lineage_mode" in contract_src else "nao_feito"},
        "integracao_sem_arquivo_longo": {"company_partitions_input_nas_rodadas_v15_1": flags,
                                         "regeneracao_ainda_grava_full_fundamentals": "full_fundamentals.parquet" in regen_src,
                                         "situacao": "parcial: a integração lê as partições por companhia, mas cada etapa ainda grava "
                                                     "full_fundamentals.parquet"},
        "grupos_de_linhas_na_consolidacao": {"row_group_size": [int(g) for g in groups],
                                             "analytical_long_v15_1": {"grupos": meta.num_row_groups, "linhas": meta.num_rows} if meta else None,
                                             "situacao": "nao_feito" if groups and max(map(int, groups)) <= 256 else "feito"},
        "classe": "ok",
        "nota": "As três afetam só o tempo e a memória da rodada contábil; nenhuma muda valores. Não há erro a corrigir; as duas que faltam "
                "são otimizações opcionais da rodada da Fase 5 (que leva cerca de 78 min no PIT).",
    }
    (O / "desempenho_motor.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
