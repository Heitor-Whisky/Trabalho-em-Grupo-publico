"""Conferência E2 (fase E, 13/12/2026), passo 1: extrai da trilha da rodada5 as células que M1 e M2 medem.

Lê ``<trilha>/<visao>/reintegrado/analytical_long.parquet`` um grupo de linhas por vez, só as colunas usadas, e grava em ``<saida>``:
- ``m1_conflito_<visao>.parquet``: células com formula = accumulated_route_preferred_over_disagreeing_quarter_sum (M1);
- ``m2_divulgado_<visao>.parquet``: células cujo calculation_json cita disclosed_ebitda_judge ou ebitda_last_resort (M2).

Só leitura. Uso: python -m marketdata conferir --esperar --teto 4 extrair_celulas.py <trilha> <visao> <saida>
"""
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

CONFLITO = "accumulated_route_preferred_over_disagreeing_quarter_sum"
DIVULGADO = ("disclosed_ebitda_judge", "ebitda_last_resort")
COLUNAS = ["company_id", "reference_date", "knowledge_date", "observation_document", "document_type", "filing_version", "variable", "value",
           "status", "formula", "calculation_route", "canonical_components", "component_documents", "hypotheses_json", "calculation_json"]


pa.set_memory_pool(pa.system_memory_pool())  # devolve a memória ao sistema a cada grupo


def main(trilha: str, visao: str, saida: str) -> None:
    origem = Path(trilha) / visao / "reintegrado" / "analytical_long.parquet"
    destino = Path(saida)
    destino.mkdir(parents=True, exist_ok=True)
    # um grupo de linhas por vez, sem leitura antecipada nem threads (a primeira versão, com iter_batches, passou de 4 GB em segundos);
    # primeiro só formula e calculation_json, e as demais colunas apenas dos grupos que têm alguma célula
    arquivo = pq.ParquetFile(origem, pre_buffer=False, memory_map=False)
    m1, m2, lidas = [], [], 0
    for g in range(arquivo.metadata.num_row_groups):
        chave = arquivo.read_row_group(g, columns=["formula", "calculation_json"], use_threads=False)
        lidas += chave.num_rows
        f1 = pc.fill_null(pc.equal(chave.column("formula"), CONFLITO), False)
        calc = chave.column("calculation_json")
        f2 = pc.fill_null(pc.or_(pc.match_substring(calc, DIVULGADO[0]), pc.match_substring(calc, DIVULGADO[1])), False)
        del calc, chave
        tem1, tem2 = pc.any(f1).as_py(), pc.any(f2).as_py()
        if tem1 or tem2:
            grupo = arquivo.read_row_group(g, columns=COLUNAS, use_threads=False)
            if tem1:
                m1.append(grupo.filter(f1).combine_chunks())
            if tem2:
                m2.append(grupo.filter(f2).combine_chunks())
            del grupo
        if g % 2000 == 0:
            print(f"{visao}: grupo {g}, {lidas} linhas, m1 {sum(t.num_rows for t in m1)}, m2 {sum(t.num_rows for t in m2)}, "
                  f"pool {pa.total_allocated_bytes() / 1e9:.2f} GB", flush=True)
    esquema = pa.schema([arquivo.schema_arrow.field(c) for c in COLUNAS])
    for nome, partes in (("m1_conflito", m1), ("m2_divulgado", m2)):
        tabela = pa.concat_tables(partes).cast(esquema) if partes else esquema.empty_table()
        pq.write_table(tabela, destino / f"{nome}_{visao}.parquet")
        print(f"{visao} {nome}: {tabela.num_rows} células")
    print(f"{visao}: {lidas} linhas lidas de {origem}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
