"""Conferência E2 (fase E, 13/12/2026), M2: divulgado na visão reapresentada (achado 8).

A extração (extrair_celulas.py) achou 0 célula com disclosed_ebitda_judge ou ebitda_last_resort no calculation_json, nas duas visões da rodada5: a
rodada não rodou o juiz nem o último recurso (o preparo não tem juiz_ebitda, os configs não têm as chaves disclosed_ebitda_judge e
disclosed_ebitda_last_resort, e os insumos não têm catalogo_ebitda_divulgado.json). Este script conta, então, os registros do catálogo de
divulgados que a rodada leu (chave disclosed_values dos configs, o mesmo sha256 no regeneration_manifest) por período, e as células
ebitda_disclosed_* preenchidas nos painéis largos das duas visões.

Só leitura. Uso: python -m marketdata conferir --esperar --teto 4 m2_divulgado.py <trilha> <projeto> <saida_pequena>
"""
import hashlib
import json
import sys
from pathlib import Path

import polars as pl


def main(trilha: str, projeto: str, saida: str) -> None:
    trilha, projeto, saida = Path(trilha), Path(projeto), Path(saida)
    relato = {}
    caminhos = set()
    for cfg in sorted((trilha / "configs").glob("*config*.json")):
        c = json.loads(cfg.read_text("utf8"))
        relato.setdefault("configs", {})[cfg.name] = {k: c.get(k) is not None for k in ("disclosed_values", "disclosed_ebitda_judge", "disclosed_ebitda_last_resort")}
        if c.get("disclosed_values"):
            caminhos.add(c["disclosed_values"])
    preparo = json.loads((trilha / "preparo.json").read_text("utf8"))
    relato["preparo_tem_juiz_ebitda"] = "juiz_ebitda" in preparo
    relato["insumos_tem_catalogo_ebitda_divulgado"] = (trilha / "insumos" / "catalogo_ebitda_divulgado.json").exists()
    linhas = []
    for c in sorted(caminhos):
        # o arquivo saiu de data/ (C1, 13/12/2026) para versionado/insumos/motor; o sha256 confere com o do regeneration_manifest
        p = next(x for x in (projeto / c, projeto / "versionado/insumos/motor" / Path(c.replace("\\", "/")).name) if x.exists())
        dados = p.read_bytes()
        relato.setdefault("caminho_lido", {})[c] = str(p)
        cat = json.loads(dados)
        relato.setdefault("catalogos", {})[c] = {"sha256": hashlib.sha256(dados).hexdigest(), "version": cat.get("version"), "registros": len(cat["records"])}
        for r in cat["records"]:
            linhas.append({"catalogo": c, "company_id": r["company_id"], "measure": r["measure"], "consolidated": r["consolidated"],
                           "period_start": r["period_start"], "period_end": r["period_end"], "document_key": r["document_key"],
                           "filing_date": r["filing_date"], "available_date": r["available_date"], "status": r["status"], "proof": r.get("proof")})
    t = pl.DataFrame(linhas) if linhas else pl.DataFrame()
    saida.mkdir(parents=True, exist_ok=True)
    if t.height:
        t.write_csv(saida / "m2_registros_catalogo.csv")
        por = t.group_by("company_id", "measure", "consolidated", "period_start", "period_end").agg(pl.len().alias("registros"),
                                                                                                    pl.col("document_key").n_unique().alias("documentos"))
        relato["periodos"] = por.height
        relato["periodos_com_mais_de_um_registro"] = por.filter(pl.col("registros") > 1).height
        relato["registros_por_periodo"] = por.group_by("registros").len().sort("registros").to_dicts()
        relato["por_medida"] = t.group_by("measure").len().to_dicts()
        por.filter(pl.col("registros") > 1).write_csv(saida / "m2_periodos_mais_de_um_registro.csv")
    for visao in ("pit", "restated"):
        w = pl.read_parquet(trilha / visao / "reintegrado" / "analytical_wide.parquet")
        cols = [c for c in w.columns if "disclosed" in c]
        relato.setdefault("celulas_divulgado_no_painel", {})[visao] = {c: int(w[c].is_not_null().sum()) for c in cols}
    (saida / "m2_resumo.json").write_text(json.dumps(relato, ensure_ascii=False, indent=1), "utf8")
    print(json.dumps(relato, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
