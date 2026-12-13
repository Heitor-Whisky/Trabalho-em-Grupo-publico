"""Conferência E2 (fase E, 13/12/2026), M5 (tarefa E3): as regras do estresse A1 a A3 de 08/12/2026 estão ligadas na rodada5?

(a) A1 companhia-veículo: células do painel longo da rodada5 (as duas visões) com as causas prior_year_stock_of_vehicle_company,
    twelve_month_flow_of_vehicle_company e growth_base_of_vehicle_company (e as outras causas de marketdata/services/vehicle_stock.py), e a versão da
    regra (chave vehicle_prior_year_stock) nos contratos de integração e de reintegração da rodada.
(b) A2 versão 1 ausente: linhas do painel PIT publicado (painel_fundamentos.parquet do release) com first_version_missing_alert e knowledge_date mais
    de 15 dias depois do prazo legal (ITR: fim do trimestre + 45 dias; DFP: fim do ano + 90 dias); para cada uma, se a versão 1 do documento está entre
    os pacotes baixados do RAD em C:/motor_execucoes/itr_dfp_versao1_rad_20261208 (pelo registro das versões do RAD, rad_versoes_20261024).
(c) A3 identidade do lucro: as checagens identidade_lucro_ttm e identidade_lucro_trimestre do qualidade.json da rodada5 e, das linhas materiais
    do painel v17 (a mesma função, marketdata.validation.research_gate.profit_identity_rows, sobre versionado/exports/v17_20261030), quais
    continuam materiais na rodada5.

Só leitura. Uso: python -m marketdata conferir --esperar --teto 4 m5_regras_estresse.py <trilha> <repositorio> <saida_pequena>
"""
import gc
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import polars as pl
import pyarrow as pa
import pyarrow.parquet as pq

pa.set_memory_pool(pa.system_memory_pool())
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
from marketdata.services import vehicle_stock  # noqa: E402
from marketdata.validation.research_gate import profit_identity_rows  # noqa: E402

CAUSAS = list(vehicle_stock.REASONS)


def causas_veiculo(caminho: Path) -> pl.DataFrame:
    arquivo = pq.ParquetFile(caminho, pre_buffer=False)
    partes = []
    for g in range(arquivo.metadata.num_row_groups):
        t = pl.from_arrow(arquivo.read_row_group(g, columns=["company_id", "reference_date", "variable", "reasons"], use_threads=False))
        t = t.explode("reasons").filter(pl.col("reasons").is_in(CAUSAS))
        if t.height:
            partes.append(t)
    return pl.concat(partes) if partes else pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String,
                                                                    "reasons": pl.String})


def prazo(tipo: str, ref: str) -> str:
    d = date.fromisoformat(ref[:10])
    return (d + timedelta(days=90 if tipo == "DFP" else 45)).isoformat()


def main(trilha: str, repositorio: str, saida: str) -> None:
    trilha, repo, saida = Path(trilha), Path(repositorio), Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    relato = {}
    # (a)
    contratos = {}
    for nome in sorted((trilha / "insumos").glob("dependency_contract_*.json")):
        c = json.loads(nome.read_text("utf8"))
        v = c.get(vehicle_stock.KEY) or {}
        contratos[nome.name] = {"vehicle_prior_year_stock": v.get("version"), "ratio": v.get("ratio"), "sucessoes": len(v.get("successions") or []),
                                "flows": v.get("flows"), "growth": v.get("growth")}
    relato["a_contratos"] = contratos
    a = {}
    for visao in ("pit", "restated"):
        celulas = causas_veiculo(trilha / visao / "reintegrado" / "analytical_long.parquet")
        celulas.write_csv(saida / f"m5a_celulas_veiculo_{visao}.csv")
        por_causa = celulas.group_by("reasons").agg(pl.len().alias("celulas"), pl.struct("company_id", "reference_date").n_unique().alias("linhas"),
                                                     pl.col("company_id").n_unique().alias("companhias")).sort("reasons")
        a[visao] = {"celulas": celulas.height, "linhas": celulas.select("company_id", "reference_date").n_unique(),
                    "companhias": celulas["company_id"].n_unique(), "por_causa": por_causa.to_dicts()}
        print(visao, por_causa, flush=True)
        del celulas
        gc.collect()  # o rodapé do parquet de uma visão passa de 1 GB: solto antes de abrir a outra
    relato["a_celulas"] = a
    # (b)
    painel = pl.read_parquet(trilha / "publicacao/release/painel_fundamentos.parquet",
                             columns=["company_id", "reference_date", "knowledge_date", "observation_document", "document_type", "filing_version",
                                      "first_version_missing_alert"])
    marcadas = painel.filter(pl.col("first_version_missing_alert").fill_null(False))
    marcadas = marcadas.with_columns(pl.struct("document_type", "reference_date").map_elements(lambda s: prazo(s["document_type"], s["reference_date"]),
                                                                                                return_dtype=pl.String).alias("prazo_legal"))
    marcadas = marcadas.with_columns((pl.col("knowledge_date").str.slice(0, 10).str.to_date() - pl.col("prazo_legal").str.to_date()).dt.total_days()
                                     .alias("dias_apos_prazo"))
    atrasadas = marcadas.filter(pl.col("dias_apos_prazo") > 15)
    reg = pl.read_parquet("C:/motor_execucoes/rad_versoes_20261024/registro.parquet", columns=["company_id", "document_type", "reference_date", "version",
                                                                                              "sequence", "delivered_at"])
    v1 = reg.filter(pl.col("version") == 1).select("company_id", "document_type", pl.col("reference_date").str.slice(0, 10),
                                                    pl.col("sequence").alias("v1_sequencia"), pl.col("delivered_at").str.slice(0, 10).alias("v1_entrega")
                                                    ).unique(["company_id", "document_type", "reference_date"], keep="first")
    baixados = pl.read_csv("C:/motor_execucoes/itr_dfp_versao1_rad_20261208/indice.csv", infer_schema_length=0).filter(pl.col("status") == "ok")
    ids = set(baixados["id_rad"].to_list())
    atrasadas = (atrasadas.with_columns(pl.col("reference_date").str.slice(0, 10)).join(v1, on=["company_id", "document_type", "reference_date"], how="left")
                 .with_columns(pl.col("v1_sequencia").is_in(list(ids)).fill_null(False).alias("v1_baixada"))
                 .sort("company_id", "reference_date"))
    atrasadas.write_csv(saida / "m5b_versao1_ausente_atrasada.csv")
    # teste direto: algum pacote baixado em 08/12 é documento de entrada da rodada5 (document_id dos documentos das duas visões)?
    entrada = pl.concat([pl.read_parquet(p, columns=["document_id", "filing_version"]) for p in sorted((trilha / "insumos").glob("documents_v16*.parquet"))])
    lidos = entrada.filter(pl.col("document_id").cast(pl.String).is_in(list(ids)))
    relato["b_pacotes_baixados_entre_os_documentos_da_rodada5"] = {"documentos": lidos["document_id"].n_unique(),
                                                                   "por_versao": lidos.group_by("filing_version").len().sort("filing_version").to_dicts()}
    relato["b"] = {"linhas_com_alerta": marcadas.height, "atrasadas_mais_de_15_dias": atrasadas.height, "companhias": atrasadas["company_id"].n_unique(),
                   "com_versao1_no_registro_rad": int(atrasadas["v1_sequencia"].is_not_null().sum()),
                   "com_versao1_baixada_20261208": int(atrasadas["v1_baixada"].sum()), "pacotes_baixados_ok": len(ids),
                   "exemplos": atrasadas.sort("dias_apos_prazo", descending=True).head(5).select("company_id", "reference_date", "document_type",
                                                                                                  "filing_version", "knowledge_date", "v1_entrega").to_dicts()}
    print(relato["b"])
    # (c)
    q = json.loads((trilha / "publicacao/release/qualidade/qualidade.json").read_text("utf8"))
    relato["c_qualidade"] = [c for c in q["checagens"]["painel"] if c["checagem"].startswith("identidade_lucro")]
    v17 = pl.read_parquet(repo / "versionado/exports/v17_20261030/painel_fundamentos.parquet")
    r5 = pl.read_parquet(trilha / "publicacao/release/painel_fundamentos.parquet")
    linhas = []
    for janela in ("ttm", "quarter"):
        antes = profit_identity_rows(v17, janela).filter(pl.col("classe") == "material")
        agora = profit_identity_rows(r5, janela)
        r5_chaves = r5.select("company_id", "reference_date", f"net_income_total_{janela}", f"profit_before_tax_{janela}", f"income_tax_{janela}")
        j = (antes.select("company_id", "reference_date", pl.col("diferenca").alias("diferenca_v17"))
             .join(agora.select("company_id", "reference_date", pl.col("diferenca").alias("diferenca_rodada5"), pl.col("classe").alias("classe_rodada5")),
                   on=["company_id", "reference_date"], how="left")
             .join(r5_chaves, on=["company_id", "reference_date"], how="left")
             .with_columns(pl.lit(janela).alias("janela"),
                           pl.when(pl.col("classe_rodada5") == "material").then(pl.lit("continua_material"))
                           .when(pl.col("classe_rodada5") == "arredondamento").then(pl.lit("so_arredondamento"))
                           .when(pl.col(f"net_income_total_{janela}").is_null() | pl.col(f"profit_before_tax_{janela}").is_null()
                                 | pl.col(f"income_tax_{janela}").is_null()).then(pl.lit("termo_na_na_rodada5"))
                           .otherwise(pl.lit("fecha_na_rodada5")).alias("situacao_rodada5")))
        linhas.append(j.select("janela", "company_id", "reference_date", "diferenca_v17", "diferenca_rodada5", "situacao_rodada5"))
        agora.filter(pl.col("classe") == "material").write_csv(saida / f"m5c_material_rodada5_{janela}.csv")
    tabela = pl.concat(linhas)
    tabela.write_csv(saida / "m5c_v17_material_na_rodada5.csv")
    relato["c_v17"] = tabela.group_by("janela", "situacao_rodada5").agg(pl.len().alias("linhas"), pl.col("company_id").n_unique().alias("companhias")
                                                                      ).sort("janela", "situacao_rodada5").to_dicts()
    relato["c_v17_total"] = tabela.group_by("janela").agg(pl.len().alias("linhas"), pl.col("company_id").n_unique().alias("companhias")).to_dicts()
    (saida / "m5_resumo.json").write_text(json.dumps(relato, ensure_ascii=False, indent=1, default=str), "utf8")
    pl.Config.set_tbl_rows(60)
    print(json.dumps({k: relato[k] for k in ("a_contratos", "c_qualidade", "c_v17", "c_v17_total")}, ensure_ascii=False, indent=1, default=str))
    print(tabela)


if __name__ == "__main__":
    main(*sys.argv[1:4])
