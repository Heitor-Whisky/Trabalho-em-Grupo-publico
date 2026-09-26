"""Synthetic occurrence contracts; no real research workbook in test fixtures."""
import json
import openpyxl
import polars as pl
import pytest

from marketdata.services.reference_service import ReferenceService
from marketdata.services.export_service import ExportService
from test_reference_service import workbook


def occurrence(ticker="OLD3", start="2020-01-01", end="2020-06-30", **extra):
    return dict(company_id="external-A", ticker=ticker, isin="BRTESTACNOR0",
                primeiro_pregao=start, ultimo_pregao=end, incluir_amostra_principal=True, **extra)


def link(row, event="E", role="predecessor", rule="encerra", **extra):
    return {**{k:row[k] for k in ("company_id", "ticker", "isin", "primeiro_pregao", "ultimo_pregao")},
            "event_id":event, "papel":role, "regra_no_evento":rule,
            "fator_acoes":None, "fonte_id":"SOURCE1; SOURCE2", **extra}


def event(identifier="E", before="OLD3", after="", effect="2020-07-01"):
    return dict(event_id=identifier, company_ids_predecessores="external-A" if before else "",
                company_ids_sucessores="external-A" if after else "", tickers_predecessores=before,
                tickers_sucessores=after, data_referencia_b3=effect, quebra_contabil=True)


@pytest.mark.parametrize("role,rule,start,end", [
    ("predecessor","encerra","2020-01-01","2020-06-30"),
    ("sucessor","inicia","2020-07-01","2020-12-31"),
    ("sucessor","retoma","2020-07-01","2020-12-31"),
    ("sucessor","continua","2020-01-01","2020-12-31"),
    ("predecessor","continua","2020-01-01","2020-12-31"),
])
def test_temporal_rules_allow_existing_receiver_and_partial_spin(md,tmp_path,role,rule,start,end):
    row=occurrence(start=start,end=end)
    ev=event(before="OLD3" if role=="predecessor" else "",after="OLD3" if role=="sucessor" else "")
    r=ReferenceService(md).load(workbook(tmp_path,instruments=[row],events=[ev],links=[link(row,role=role,rule=rule)]))
    assert r["Vinculos_Eventos"][0]["reconciliation_status"] == "confirmed"
    assert r["Eventos"][0]["link_coverage"] == "complete"
    assert r["Tickers"][0]["reconciliation_status"] != "conflict"


@pytest.mark.parametrize("ticker,first_end,second_start,event_start,event_end", [
    ("NATU3","2019-12-17","2025-07-02","2019-12-18","2025-07-02"),
    ("JSLG3","2020-09-17","2020-11-11","2020-09-18","2020-11-11"),
])
def test_exact_repeated_occurrences_and_nulls(md,tmp_path,ticker,first_end,second_start,event_start,event_end):
    fields=dict(metodo_mapeamento="curated_event_interval",dias_negociados_janela=None,
                negocios_janela=None,volume_total_janela_brl=None)
    old=occurrence(ticker,"2011-01-03",first_end,**fields)
    new=occurrence(ticker,second_start,"2025-12-30",**fields)
    events=[event("first",ticker,"",event_start),event("second","",ticker,event_end)]
    s=ReferenceService(md)
    r=s.load(workbook(tmp_path,instruments=[old,new],events=events,
        links=[link(old,event="first"),link(new,event="second",role="sucessor",rule="retoma")]))
    a,b=r["Tickers"]
    assert r["Eventos"][0]["instrument_reference_ids"] == [a["reference_row_id"]]
    assert r["Eventos"][1]["instrument_reference_ids"] == [b["reference_row_id"]]
    out=s.export(r,"2023-01-01","2023-12-31")
    for field in ("dias_negociados_janela","negocios_janela","volume_total_janela_brl"):
        assert out["Instrumentos"][field].to_list() == [None,None]
    assert out["Estatisticas_Intervalos"]["observed_volume_brl"].to_list() == [None,None]
    assert out["Estatisticas_Intervalos"]["verification_status"][0] == "not_applicable"
    assert out["Estatisticas_Intervalos"]["missing_raw_years"][0].to_list() == []
    assert out["Vinculos_Eventos"]["source_ids"].to_list() == [["SOURCE1","SOURCE2"]]*2


@pytest.mark.parametrize("mutation", ["missing", "isin", "participant", "role", "rule", "date", "event", "factor", "duplicate_occurrence", "duplicate_link"])
def test_reject_bad_or_ambiguous_links(md,tmp_path,mutation):
    row=occurrence(); ev=event(); binding=link(row); rows=[row]; bindings=[binding]
    if mutation=="missing": binding["ultimo_pregao"]="2020-06-29"
    if mutation=="isin": binding["isin"]="BRWRONG00000"
    if mutation=="participant": ev["company_ids_predecessores"]="excluded"
    if mutation=="role": binding["papel"]="sucessor"
    if mutation=="rule": binding["regra_no_evento"]="guess"
    if mutation=="date": binding["regra_no_evento"]="continua"
    if mutation=="event": binding["event_id"]="absent"
    if mutation=="factor": binding["fator_acoes"]=-1
    if mutation=="duplicate_occurrence": rows.append(dict(row))
    if mutation=="duplicate_link": bindings.append(dict(binding,regra_no_evento="continua"))
    r=ReferenceService(md).load(workbook(tmp_path,instruments=rows,events=[ev],links=bindings))
    assert all(x["reconciliation_status"] == "conflict" for x in r["Vinculos_Eventos"])
    issues=[x for x in r["reconciliation"] if x["source_sheet"]=="Vinculos_Eventos"]
    assert issues and all(x["source_row"]>=2 and x["reason"] for x in issues)
    assert r["Empresas"][0]["internal_company_id"] == "BR_CVM_009512"


def test_missing_binding_column_is_clear(md,tmp_path):
    row=occurrence(); binding=link(row);del binding["regra_no_evento"]
    with pytest.raises(ValueError,match="Vinculos_Eventos: colunas obrigatórias ausentes: regra_no_evento"):
        ReferenceService(md).load(workbook(tmp_path,instruments=[row],events=[event()],links=[binding]))


def test_unlinked_legacy_candidates_are_not_occurrence_associations(md,tmp_path):
    rows=[occurrence(end="2020-06-30"),occurrence(start="2023-01-01",end="2023-12-31")]
    r=ReferenceService(md).load(workbook(tmp_path,instruments=rows,events=[event()]))
    assert r["Vinculos_Eventos"] == []
    ev=r["Eventos"][0]
    assert ev["link_coverage"] == "not_provided" and not ev["instrument_reference_ids"]
    assert json.loads(ev["legacy_candidates_json"])[0]["candidate_rows"] == [2,3]
    assert all(x["reconciliation_status"] != "conflict" for x in r["Tickers"])


def test_auxiliary_sheets_and_binding_lineage_export(md,tmp_path):
    row=occurrence()
    extras={"Dicionario":[dict(aba="Vinculos_Eventos",campo="regra_no_evento",tipo="texto",descricao="continua cobre a data",uso_programa="validar")],
            "Revisao":[dict(registro="E",alteracao="data",valor_anterior="44000",valor_revisado="2020-07-01",fonte_id="SOURCE1")],
            "Fontes":[dict(fonte="SOURCE1",url="https://example.invalid/evidence")]}
    s=ReferenceService(md);r=s.load(workbook(tmp_path,instruments=[row],events=[event()],links=[link(row)],extras=extras))
    out=s.export(r,"2023-01-01","2023-12-31")
    assert out["Revisao"]["valor_anterior"][0]=="44000"
    assert out["Vinculos_Eventos"]["instrument_reference_id"][0]==r["Tickers"][0]["reference_row_id"]
    for name in extras:
        assert out[name]["original_json"][0] and out[name]["source_row"][0]==2
    for fmt in ("Parquet","CSV internacional"):
        assert ExportService.build_table_files(out,fmt)[0]
    payload=ExportService.build_multisheet_excel(out)
    import io
    wb=openpyxl.load_workbook(io.BytesIO(payload),read_only=True)
    assert "Vinculos_Eventos" in wb.sheetnames and "Revisao" in wb.sheetnames
    wb.close()


def test_local_statistics_are_partial_separate_and_do_not_fill_reference(md,tmp_path):
    rows=[dict(company_id="external-A",ticker="PETR4",isin="BRPETRACNPR6",primeiro_pregao="2020-01-01",ultimo_pregao="2025-12-31",
               incluir_amostra_principal=True,metodo_mapeamento="curated_event_interval",dias_negociados_janela=None)]
    s=ReferenceService(md);r=s.load(workbook(tmp_path,instruments=rows))
    out=s.export(r,"2023-01-01","2023-12-31")
    stats=out["Estatisticas_Intervalos"].row(0,named=True)
    assert stats["verification_status"]=="partial" and stats["observed_trading_days"]==1
    assert out["Instrumentos"]["dias_negociados_janela"][0] is None
    plan=s.plan(r,"2020-01-01","2025-12-31")
    assert plan["companies_with_requested_registry_instrument"]==1
    assert plan["unverified_missing_raw_years"]["B3"]


def test_registry_isin_conflict_remains_blocked(md,tmp_path):
    row=occurrence("PETR4","2023-01-01","2023-12-31")
    r=ReferenceService(md).load(workbook(tmp_path,instruments=[row]))
    assert r["Tickers"][0]["reconciliation_status"]=="conflict"
    assert "ISIN" in r["Tickers"][0]["reconciliation_note"]
