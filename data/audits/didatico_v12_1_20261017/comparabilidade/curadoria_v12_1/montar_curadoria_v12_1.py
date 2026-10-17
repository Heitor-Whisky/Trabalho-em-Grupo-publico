"""Curadoria v12.1 (17/10/2026): os dois casos que a curadoria dos 56 saltos da v12 deixou abertos.

Executar da raiz, depois de baixar.py (as duas fontes em fontes.json) e extrair_textos.py:
    python data/audits/didatico_v12_1_20261017/comparabilidade/curadoria_v12_1/montar_curadoria_v12_1.py
Regras: as do E13/E13b e da curadoria da v12 (data/audits/didatico_v12_20261017/comparabilidade/curadoria_saltos/montar_curadoria.py),
importadas sem mudança: m13.caracterizar (materialidade: contraparte >= 10% do ativo ou, sem contraparte no painel, |Δln ativo| >= 0,10
no trimestre), m13.bandeiras (alcance no crescimento e no nível) e m13.meses_crescimento.
1. CUR09, OGPar (BR_CVM_020168), perda de controle da Parnaíba Gás Natural (ex-OGX Maranhão) em 19/02/2014: o Fato Relevante desta
   data (fontes/OGPAR_2014_FR_conclusao_PGN.bin) informa a conclusão do aumento de capital da E.ON e da Cambuhy, depois do qual a OGX
   Petróleo e Gás, controlada da companhia, passa a deter 36,36% da Parnaíba. É um evento societário que muda o perímetro consolidado;
   o salto do 1T14 (Δln −0,126) fica na faixa de 0,10 a 0,40, que a triagem do v10g não cobriu. Vira linhas de alerta como os CUR01 a
   CUR08, sobre a formação v12.1.
2. OSX 3T21 (salto S-sem_evidencia da v12): as notas das demonstrações intermediárias do 3T21 (fontes/OSXB_2021_ITR3T21_DF_parecer.bin,
   nota 9) mostram a valorização a valor justo da propriedade para investimento (UCN Açu) de R$ 897.004 mil, com laudo da Apsis. É
   reavaliação de um ativo já medido a valor justo, sem mudança de perímetro: crescimento_real_sem_quebra, variacao_economica. Não gera
   alerta.
Saídas nesta pasta: alertas_curadoria_v12_1.csv (os alertas da curadoria v12 mais as linhas do CUR09, mesmo esquema; numa chave que já tem
alerta do CUR01, os sinalizadores se juntam por "ou" e os textos ficam lado a lado, como em gerar_config_v12.py), curadoria_v12_1.csv
(as duas decisões, com a evidência) e resultado.json.
"""
import importlib.util
import json
from pathlib import Path

import pandas as pd
import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V12 = ROOT / "data/audits/didatico_v12_20261017/comparabilidade/curadoria_saltos"
spec = importlib.util.spec_from_file_location("curadoria_v12", V12 / "montar_curadoria.py")
C12 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C12)
FORMACAO = ROOT / "data/audits/formacao_v12_1_20261017/resultado/painel_formacao.parquet"
OBS = ROOT / "data/exports/mestrado_didatico_v12_20261017/observacoes_auditadas.parquet"
OGPAR = "BR_CVM_020168"
EVENT = dict(evento="CUR09", trat="desinvestimento", data="2014-02-19", conhec="2014-02-19", contra="",
             rot="OGPar: perda de controle da Parnaíba Gás Natural (ex-OGX Maranhão) no aumento de capital da E.ON e da Cambuhy (19/02/2014)",
             tipo="perda de controle de controlada (desconsolidação)", fontes=["OGPAR_2014_FR_conclusao_PGN"],
             nota="FR de 19/02/2014: concluído o aumento de capital de R$ 250 mi na Parnaíba Gás Natural; a OGX Petróleo e Gás passa a 36,36% "
                  "(Eneva 18,18%, E.ON 9,09%, Cambuhy 36,37%). A venda do restante à Cambuhy continua sujeita a condições.")
OSX = dict(company_id="BR_CVM_021342", reference_date="2021-09-30", decisao=C12.S, classe_causa=C12.VE,
           tipo_evento="reavaliação a valor justo da propriedade para investimento (CPC 28)", nivel_evidencia=C12.NOT,
           fontes=["OSXB_2021_ITR3T21_DF_parecer"],
           nota="Nota 9 das demonstrações intermediárias do 3T21: o valor justo da UCN Açu (área do Porto do Açu cedida à OSX Açu) passa de "
                "936.996 para 1.834.000 mil, valorização de 897.004 mil pelo laudo da Apsis (fluxo de caixa descontado e comparação de mercado); "
                "impostos diferidos de 304.981 mil sobre a avaliação. Sem mudança de perímetro.")


def main():
    m = C12.m13()
    fontes = json.loads((O / "fontes.json").read_text(encoding="utf-8"))
    v = (pl.scan_parquet(C12.PAINEL_V12).filter(pl.col("company_id") == OGPAR)
         .select(["company_id", "reference_date", "assets", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"]).collect().to_pandas())
    v["reference_date"] = pd.to_datetime(v.reference_date)
    v["origem_contabil"] = "painel v12"
    v = v.sort_values(["company_id", "reference_date"]).reset_index(drop=True)
    ev = dict(cid=OGPAR, data=EVENT["data"], contra=EVENT["contra"], trat=C12.ROT.get(EVENT["trat"], EVENT["trat"]))
    r = m.caracterizar(ev, v)
    comp = r["comparativo_receita_pos_sobre_original"]
    if EVENT["trat"] == "desinvestimento" and pd.notna(comp) and abs(comp - 1) > 0.02:
        ev["trat"] = "reorganizacao_com_predecessora"  # mesma regra da curadoria v12 (IFRS 5, precedente Oi/GPA do E13b)
    if not r["quebra_contabil_material"]:
        raise SystemExit(f"CUR09 não material pelo critério do E13: {r}")
    f = pl.scan_parquet(FORMACAO).filter(pl.col("company_id") == OGPAR).select(["company_id", "formation_date", "reference_date"]).collect().to_pandas()
    f["formation_date"], f["reference_date"] = pd.to_datetime(f.formation_date), pd.to_datetime(f.reference_date)
    o = pl.scan_parquet(OBS).filter(pl.col("company_id") == OGPAR).select(["company_id", "formation_date", "revenue_growth_months"]).collect().to_pandas()
    o["formation_date"] = pd.to_datetime(o.formation_date)
    f = f.merge(o, on=["company_id", "formation_date"], how="left")
    d, k = pd.Timestamp(EVENT["data"]), pd.Timestamp(EVENT["conhec"])
    rows = []
    for row in f.itertuples():
        cr, nv, nota = m.bandeiras(row.reference_date, m.meses_crescimento(pd.Series(row._asdict())), d, ev, v)
        if nota and EVENT["trat"] == "desinvestimento":
            nota = "crescimento comparável: receita comparativa reapresentada sem o negócio desconsolidado (operação descontinuada, CPC 31)"
        if cr or nv:
            rows.append(dict(company_id=OGPAR, formation_date=row.formation_date.date().isoformat(), quebra_comparabilidade_crescimento=cr,
                             quebra_comparabilidade_nivel=nv, evento_conhecido_na_formacao=k <= row.formation_date, data_evento_economico=EVENT["data"],
                             evento_societario=EVENT["rot"], evento_ids=EVENT["evento"], datas_eventos_economicos=EVENT["data"],
                             data_conhecimento_evento=EVENT["conhec"], nota_crescimento=f"{EVENT['evento']}: {nota}" if nota else "", origem="curadoria_v12_1"))
    previous = pl.read_csv(V12 / "alertas_curadoria_v12.csv", infer_schema_length=0)
    new = pl.from_pandas(pd.DataFrame(rows)[previous.columns]).with_columns(
        [pl.col(c).cast(pl.String).str.to_lowercase() for c in ["quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "evento_conhecido_na_formacao"]]
    ).cast({c: pl.String for c in previous.columns})
    clash = new.join(previous, on=["company_id", "formation_date"], how="semi")
    # same key as a CUR01 line (OGPar, 30/09/2014): flags by "or" and texts side by side, the rule of gerar_config_v12.py for the curated file
    keys, flags = ["company_id", "formation_date"], ["quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "evento_conhecido_na_formacao"]
    texts = [c for c in previous.columns if c not in keys + flags]
    out = (pl.concat([previous, new]).group_by(keys, maintain_order=True).agg(
        *[(pl.col(c) == "true").any().cast(pl.String).str.to_lowercase().alias(c) for c in flags],
        *[pl.col(c).filter(pl.col(c).fill_null("") != "").unique(maintain_order=True).str.join(" | ").alias(c) for c in texts])
        .select(previous.columns).sort(keys))
    out.write_csv(O / "alertas_curadoria_v12_1.csv")
    evid = lambda names: " | ".join(C12.evid_fontes(names, fontes))
    table = pd.DataFrame([
        dict(caso="CUR09", company_id=OGPAR, reference_date="2014-03-31", decisao=C12.Q, classe_causa=C12.EV, tipo_evento=EVENT["tipo"],
             nivel_evidencia=C12.IPE + "; " + C12.DEM, evento_id=EVENT["evento"], tratamento=ev["trat"], data_evento_economico=EVENT["data"],
             dln_ativo_trimestre=round(float(r["dln_ativo_trimestre"]), 4), criterio_materialidade=r["criterio_materialidade"],
             formacoes_afetadas_v12_1="; ".join(new["formation_date"].to_list()), evidencia_documentos=evid(EVENT["fontes"]), nota=EVENT["nota"]),
        dict(caso="OSX_3T21", company_id=OSX["company_id"], reference_date=OSX["reference_date"], decisao=OSX["decisao"], classe_causa=OSX["classe_causa"],
             tipo_evento=OSX["tipo_evento"], nivel_evidencia=OSX["nivel_evidencia"], evento_id="", tratamento="", data_evento_economico="",
             dln_ativo_trimestre=None, criterio_materialidade="", formacoes_afetadas_v12_1="", evidencia_documentos=evid(OSX["fontes"]), nota=OSX["nota"])])
    table.to_csv(O / "curadoria_v12_1.csv", index=False, encoding="utf-8")
    result = {"cur09": {"linhas_de_alerta": new.height, "crescimento": int((new["quebra_comparabilidade_crescimento"] == "true").sum()),
                        "nivel": int((new["quebra_comparabilidade_nivel"] == "true").sum()), "formacoes": new["formation_date"].to_list(),
                        "tratamento": ev["trat"], "caracterizacao": {k: (str(x) if not isinstance(x, (int, float, bool)) or pd.isna(x) else x) for k, x in r.items()}},
              "osx_3t21": {"decisao": OSX["decisao"], "classe_causa": OSX["classe_causa"], "alerta": False},
              "alertas_curadoria": {"v12": previous.height, "v12_1": out.height, "cur09_juntas_a_linhas_existentes": clash["formation_date"].to_list()},
              "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [C12.PAINEL_V12, FORMACAO, OBS, V12 / "alertas_curadoria_v12.csv",
                                                                                   O / "fontes.json"]},
              "code_sha256": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [Path(__file__), V12 / "montar_curadoria.py"]}}
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ["cur09", "osx_3t21", "alertas_curadoria"]}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
