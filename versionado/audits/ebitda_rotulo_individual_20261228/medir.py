"""O que a chave disclosed_ebitda_individual_label muda, com o código do motor sobre as contas de um painel publicado. Só leitura.

Uso: python medir.py --epoca <painel_fundamentos.parquet> --reapresentado <painel_reapresentado.parquet> --saida <celulas.csv>

Para cada exercício do catálogo (coletas 6a e 6b), chama o juiz e o último recurso com o EBIT e as duas D&A do painel, com a chave desligada
e ligada, e grava as células em que a chave muda alguma coisa. Só olha célula de EBITDA vazia no painel. Limite: o painel não diz a data das
linhas reapresentadas, e o descarte do divulgado mais velho que a reapresentação fica por conferir (coluna entrega).
"""
import argparse
import importlib.util
import json
import tempfile
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import polars as pl

from marketdata.analytics.advanced_indicators import unavailable
from marketdata.analytics.disclosed_values import DisclosedValues
from marketdata.analytics.knowledge_quarters import Cell
from marketdata.analytics.research_indicators import ResearchIndicators
from marketdata.live import ebitda_divulgado

RAIZ = Path(__file__).resolve().parents[3]
CHAVE = {"enabled": True, "version": "disclosed-ebitda-individual-label-20261228", "tolerance_relative": "0.01"}
CONTAS = {"ebit": "ebit_ttm", "dda_dva": "dda_dva_ttm", "dda_dfc_candidate": "dda_dfc_candidate_ttm"}


def catalogo():
    spec = importlib.util.spec_from_file_location("juntar", RAIZ / "versionado/audits/ebitda_6b_20261226/juntar_coletas.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    with tempfile.TemporaryDirectory() as t:
        m.main(Path(t) / "junta")
        c, _ = ebitda_divulgado.montar(Path(t) / "junta/coleta.csv", Path(t) / "junta/documentos_candidatos.csv", None, "2026-12-28", verificar=False)
    valores = DisclosedValues()
    valores.catalog = c  # sem os PDFs aqui: o sha256 de cada um é conferido no preparo da rodada
    return valores


def calcular(linha, valores, dicionario, chave, corte):
    motor = SimpleNamespace(rows=[], tolerance=Decimal(".01"), observation={"company_id": linha["company_id"]}, consolidated=linha["source_consolidated"],
                            scope_resolution={"reason": linha["scope_reason"]}, cutoff=corte, breaks=[], disclosed_judge=valores)
    a = ResearchIndicators(motor, {**dicionario, **({"disclosed_ebitda_individual_label": CHAVE} if chave else {})})
    conta = lambda nome: Cell(Decimal(str(round(linha[CONTAS[nome]], 2))), formula=nome) if linha.get(CONTAS.get(nome)) is not None else unavailable("ausente")
    a.component = lambda nome, fim, ttm=False: conta(nome) if ttm else unavailable("ausente")
    out = {f"{n}_{s}": unavailable("ausente") for n in ("ebitda", "ebitda_disclosed", "dda_income") for s in ("quarter", "ttm")}
    fim, lado = linha["fim"], None
    if linha["dda_dva_ttm"] is not None and linha["dda_dfc_candidate_ttm"] is not None:
        juiz = a._disclosed_ebitda_judge(conta("dda_dva"), conta("dda_dfc_candidate"), unavailable("ausente"), fim, True)
        lado = juiz and juiz[0]
    a._disclosed_ebitda_last_resort(out, fim, dicionario["disclosed_ebitda_last_resort"])
    c = out["ebitda_ttm"]
    return lado, c.value, sorted(out["ebitda_disclosed_ttm"].reasons), out["ebitda_disclosed_ttm"].calculation.get("disclosed_ebitda_individual_label")


def main():
    p = argparse.ArgumentParser()
    for x in ("--epoca", "--reapresentado", "--saida"):
        p.add_argument(x, required=True)
    p = p.parse_args()
    dicionario = {"components": {}, **{k: v for k, v in json.loads((RAIZ / "versionado/live/dicionario_rodada6.json").read_text("utf8")).items()
                                      if k in ("disclosed_ebitda_judge", "disclosed_ebitda_last_resort")}}
    valores = catalogo()
    exercicios = {(r["company_id"], r["period_end"]): r["available_date"] for r in valores.catalog["records"]}
    dia = lambda c: pl.col(c).cast(pl.String).str.slice(0, 10)
    escopo = pl.read_parquet(p.epoca, columns=["company_id", "reference_date", "knowledge_date", "source_consolidated", "scope_reason"]).with_columns(
        fim=dia("reference_date"), corte=dia("knowledge_date")).drop("reference_date", "knowledge_date")
    saida, vistas = [], {}
    for visao, caminho in (("epoca", p.epoca), ("reapresentado", p.reapresentado)):
        x = pl.read_parquet(caminho, columns=["company_id", "reference_date", "ebitda_ttm", *CONTAS.values()]).with_columns(fim=dia("reference_date"))
        for linha in x.join(escopo, on=["company_id", "fim"]).sort("company_id", "fim").to_dicts():
            chave = (linha["company_id"], linha["fim"])
            if chave not in exercicios or linha["ebitda_ttm"] is not None:
                continue
            vistas[visao] = vistas.get(visao, 0) + 1
            corte = linha["corte"] if visao == "epoca" else "2026-12-28"
            antes, depois = (calcular(linha, valores, dicionario, k, corte) for k in (False, True))
            if antes == depois:
                continue
            conta = depois[3] or {}
            saida.append({"visao": visao, "company_id": chave[0], "reference_date": chave[1], "corte": corte, "entrega": exercicios[chave],
                          "ebitda_antes": antes[1], "ebitda_depois": depois[1], "juiz": depois[0], "ebit": linha["ebit_ttm"],
                          "dda_implicita": conta.get("implied_dda"), "dda_dva": linha["dda_dva_ttm"], "dda_dfc": linha["dda_dfc_candidate_ttm"],
                          "prova": "+".join(conta.get("proven_by", [])), "causa": ";".join(depois[2])})
    pl.DataFrame(saida, infer_schema_length=None).write_csv(p.saida)
    print("células vazias com registro no catálogo:", vistas, "| mudam:", len(saida))
    for s in saida:
        print(*s.values())


if __name__ == "__main__":
    main()
