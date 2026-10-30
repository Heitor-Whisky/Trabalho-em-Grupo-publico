"""Curadoria D2: classifica as linhas da ponte do FCO e fixa a curva de tolerância. Não muda dado. Escreve decisoes.csv, curva_tolerancia.csv e receita_negativa.csv."""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[6]
HERE = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/research/round3/raw"
x = pd.read_parquet(HERE / "ponte_operandos.parquet")
x = x[x.dif_media.abs() > .05].copy()
src = pd.read_parquet(HERE / "fonte_cvm_triagem.parquet")
av = pd.read_parquet(ROOT / "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet", columns=["company_id", "formation_date", "cfo_assets_pct_available_from"])
x = x.merge(av, on=["company_id", "formation_date"], how="left")
x["ym"] = x._ref.dt.strftime("%y%m")
x["k"] = x.ticker + ":" + x.ym
src["k"] = src.ticker + ":" + pd.to_datetime(src.ref).dt.strftime("%y%m")
x = x.merge(src.drop(columns=["company_id", "ticker", "ref"]), on="k", how="left")


def sha_zip(names, cache={}):
    out = []
    for n in names:
        p = RAW / n
        if p.exists():
            cache.setdefault(n, hashlib.sha256(p.read_bytes()).hexdigest())
            out.append(cache[n])
    return ";".join(out)


FP = {"DASA3:1209", "OGXP3:1503", "OGXP3:1506", "OGXP3:1509", "TAEE11:1209", "JBSS3:1609", "YDUQ3:1406", "PRML3:1409", "RNEW11:1306", "JSLG3:1706", "JSLG3:1709", "AZUL3:1909",
      "ATOM3:2003", "ATOM3:2006", "ATOM3:2009", "BOBR4:1803", "BOBR4:1806", "BOBR4:1809", "RCSL3:2209", "LAME3:1206"}
ERR = {"OSXB3:2003": ("alta", "ITR 1T19 traz 6.01 = 1.451.456 mil e 6.02 = -1.451 mi, contra 0,5 mi no comparativo do ITR 1T20 e 0,3 mi no ano: escala ou lançamento errado no documento antigo. O TTM de -1,45 bi é artefato; a ponte (0,3 mi) está certa."),
       "IGBR3:2106": ("media", "YTD original de 2T20 no painel (0,1 mi) contra comparativo de -30,3 mi: mesma família da correção de escala da IGB prevista na Fase 3. ITR 2020 não está na pasta local.")}
SP = {"DMMO3:1903": "código 27740 sem DFC nos ZIPs locais; comparativo difere do original no painel, sem leitura de linha.",
      "DMMO3:1906": "código 27740 sem DFC nos ZIPs locais; comparativo difere do original no painel, sem leitura de linha.",
      "UNIP6:1303": "rota de continuidade e TTM fora da identidade; 2013 tem combinação de negócios (Carbocloro), parece perímetro, não apresentação. Linha fora do ampliado.",
      "UNIP6:1309": "rota de continuidade e TTM fora da identidade; 2013 tem combinação de negócios (Carbocloro), parece perímetro, não apresentação. Linha fora do ampliado.",
      "BEEF3:1303": "TTM fora da identidade (resíduo de -10,2 pp) e YTD original do painel (-72,2 mi) diferente do arquivo CVM (-7 mi). Não explicado.",
      "DOTZ3:2506": "o resultado também muda no comparativo (caixa líquido difere 42 mi): reapresentação, não só reclassificação. Sem leitura do documento."}
MED = {"EALT4:2403": "ITR 2023 não está na pasta local; comparativo 52,0 mi contra 17,0 mi do original no painel, exercício igual.", "MYPK3:2309": "ITR 2023 não está na pasta local; 1.269 mi contra 501 mi, exercício igual.",
       "AZEV3:2106": "ITR 2020 não está na pasta local; -0,0 mi contra 3,5 mi, exercício igual.", "BOBR4:2103": "ITR 2020 não está na pasta local; 5,3 mi contra 67,3 mi, exercício igual.",
       "CMIG3:1709": "O arquivo CVM guarda só a versão sobrevivente do ITR 3T16 (229 mi); o painel tem a primeira (2.521 mi). Revisão entre versões, sem comparação de linha.",
       "GRND3:1209": "O arquivo CVM guarda só a versão sobrevivente do ITR 3T11 (131 mi); o painel tem a primeira (253 mi). Revisão entre versões, sem comparação de linha."}
NOTE = {"ALLD3": "Fornecedores passam ao operacional, saindo do financiamento. A ponte também mistura bases, porque o exercício de 2021 só foi reapresentado na DFP 2022 (124 mi para 2.130 mi): na mesma base, o TTM de 3T22 seria 2.451 mi, 62% do ativo.",
        "MGLU3": "Fornecedores passam ao operacional; o exercício já vem na base nova desde a DFP 2024.", "BHIA3": "Fornecedores passam ao operacional; o exercício já vem na base nova desde a DFP 2024.",
        "VAMO3": "Compra de ativo operacional entra no FCO na DFP 2024 (-2.703 mi) e sai de novo na DFP 2025 (-725 mi). O TTM soma o 1S24 antigo ao ano novo."}


def row(r):
    k = r.k
    has = r.cfo_comp == r.cfo_comp and r.cfo_orig == r.cfo_orig
    tot = f"Totais CVM, comparativo contra original: FCO {r.cfo_orig:,.0f} > {r.cfo_comp:,.0f}; FCI {r.cfi_orig:,.0f} > {r.cfi_comp:,.0f}; FCF {r.cff_orig:,.0f} > {r.cff_comp:,.0f} mi." if has else ""
    lin = (r.maiores_linhas or "") if isinstance(r.maiores_linhas, str) else ""
    if k in FP:
        c, conf, dec = "falso_positivo_ponte", "alta" if abs(r.dif_nova) < .015 else "media", "dispensar_marca"
        mec = f"Na mesma base o TTM confere: com o exercício reapresentado ({r.fy_novo/1e6:,.1f} mi, contra {r.cfo_exercicio_anterior/1e6:,.1f} mi na ponte) a diferença cai a {r.dif_nova*100:.1f} pp. O operando velho é o exercício da ponte, não o TTM."
    elif k in ERR:
        c, conf, dec, mec = "ttm_errado", ERR[k][0], "corrigir_valor_fase3", ERR[k][1]
    elif k in SP:
        c, conf, dec, mec = "sem_prova", "baixa", "marcar", SP[k]
    else:
        c, dec = "reclassificacao_real", "marcar"
        conf = "media" if k in MED else "alta"
        mec = MED.get(k) or NOTE.get(r.ticker) or "Comparativo reapresentado no próprio documento; o TTM soma o YTD novo ao trimestre derivado da base antiga."
    ev = " ".join(s for s in (mec, tot, ("Maiores linhas: " + lin) if lin and c != "falso_positivo_ponte" else "") if s)
    y = r.ref_d.year
    zips = [f"itr_cia_aberta_{y}.zip", f"itr_cia_aberta_{y-1}.zip", f"dfp_cia_aberta_{y-1}.zip", f"dfp_cia_aberta_{y}.zip"]
    return dict(company_id=r.company_id, ticker=r.ticker, name=r.name, formation_date=str(r.formation_date)[:10], reference_date=str(r.reference_date)[:10], observation_document=r.observation_document, na_regra_ponte=True,
                cfo_ttm=r.cfo_ttm, ponte=r.ponte, ytd_corrente=r.cfo_ytd_same_doc, exercicio_anterior=r.cfo_exercicio_anterior, ytd_comparativo=r.cfo_ytd_same_doc_prior_year, ytd_original=r.ytd_orig, exercicio_reapresentado=r.fy_comp_next,
                ativo_medio=r.assets_average, dif_pp=r.dif_media * 100, dif_mesma_base_pp=r.dif_nova * 100, cfo_assets_pct=r.cfo_assets_pct, rota=r.cfo_ttm__route_class, complete_basico=r.complete_basico, complete_ampliado=r.complete_ampliado,
                complete_mercado=r.complete_mercado, classe=c, decisao=dec, evidencia=ev, sha256=sha_zip(zips), disponibilidade=str(r.cfo_assets_pct_available_from)[:10], confianca=conf)


rows = [row(r) for r in x.rename(columns={"_ref": "ref_d"}).sort_values(["company_id", "ref_d"]).itertuples()]
n = pd.read_parquet(HERE / "ponte_nao_dezembro.parquet")
n = n[(n.dif.abs() > .05) & ~n.ticker.eq("ESTR4")]
for r in n.itertuples():
    pt = r.ticker == "PTNT4"
    ev = ("Exercício em junho, fora da regra ttm_bridge. O ITR 12/2024 trazia FCO de -203,0 mi no semestre (FCI -27,0 mi); o comparativo do ITR 12/2025 traz +29,3 mi (FCI -259,3 mi). O TTM soma -(-203,0): 69,5 + 78,0 + 203,0 = 350,6 mi. O ITR de 03/2025 já acumula +46,6 mi em nove meses, então a correção é pontual, não mudança de apresentação."
          if pt else "Exercício em junho, fora da regra ttm_bridge. O comparativo confere com o original no arquivo CVM, mas o TTM não fecha com o exercício da DFP. Não explicado.")
    y = int(r.reference_date[:4])
    rows.append(dict(company_id=r.company_id, ticker=r.ticker, name=r.name, formation_date=r.formation_date, reference_date=r.reference_date, observation_document=None, na_regra_ponte=False, cfo_ttm=r.ttm, ponte=r.ponte, ytd_corrente=r.ytd,
                     exercicio_anterior=r.fy, ytd_comparativo=r.comp, ytd_original=None, exercicio_reapresentado=None, ativo_medio=r.ativo, dif_pp=r.dif * 100, dif_mesma_base_pp=None, cfo_assets_pct=None, rota=None, complete_basico=True,
                     complete_ampliado=r.ampl, complete_mercado=r.merc, classe="comparativo_reapresentado" if pt else "sem_prova", decisao="marcar_fora_da_regra" if pt else "manter_sem_prova", evidencia=ev,
                     sha256=sha_zip([f"itr_cia_aberta_{y}.zip", f"itr_cia_aberta_{y-1}.zip", f"dfp_cia_aberta_{y}.zip"]), disponibilidade=r.reference_date, confianca="alta" if pt else "baixa"))
d = pd.DataFrame(rows)
d.to_csv(HERE / "decisoes.csv", index=False, encoding="utf-8")
print(d.groupby(["na_regra_ponte", "classe", "decisao"]).agg(linhas=("ticker", "size"), cias=("company_id", "nunique"), ampl=("complete_ampliado", "sum"), merc=("complete_mercado", "sum")).to_string())
# curva
a = pd.read_parquet(HERE / "ponte_linhas.parquet")
fp = set(zip(d[d.decisao == "dispensar_marca"].company_id, d[d.decisao == "dispensar_marca"].formation_date))
curva = []
for t in [3, 5, 8, 10]:
    s = a[a.dif_media.abs() > t / 100]
    keys = list(zip(s.company_id, s.formation_date.astype(str).str[:10]))
    known = sum(k in fp for k in keys)
    curva.append(dict(tolerancia_pp=t, linhas=len(s), companhias=s.company_id.nunique(), complete_ampliado=int(s.complete_ampliado.sum()), complete_mercado=int(s.complete_mercado.sum()), falso_positivo_conhecido=known,
                      linhas_sem_dispensa=len(s) - known, pct_das_linhas_com_ponte=round(100 * len(s) / a.dif_media.notna().sum(), 2)))
c = pd.DataFrame(curva)
c.to_csv(HERE / "curva_tolerancia.csv", index=False, encoding="utf-8")
print(c.to_string(index=False))
# receita
g = pd.read_parquet(HERE / "receita_negativa.parquet")
Art = {("TIET11", "2016-09-30"): ("artefato", "O ITR 06/2015 traz receita de 7.290 mi e o comparativo do ITR 06/2016 traz 1.357 mi (ZIPs CVM). O TTM soma o primeiro; a ponte (2.064 mi) está na base do documento. Ligo a diferença à reorganização societária da época (saída da Eletropaulo), sem ter lido o documento."),
       ("GFSA3", "2017-12-31"): ("artefato", "ITR 09/2016 com 1.418 mi contra comparativo de 652 mi no ITR 09/2017 (ZIPs CVM). O TTM soma o primeiro; a ponte (708 mi) está na base do documento. Ligo a diferença à Tenda como operação descontinuada, sem ter lido o documento.")}
out = []
for r in g.itertuples():
    fd = str(r.formation_date)[:10]
    cl, ev = Art.get((r.ticker, fd), ("real", "Receita negativa no próprio documento (distratos); ponte igual ao TTM ou DFP com o valor."))
    out.append(dict(company_id=r.company_id, ticker=r.ticker, formation_date=fd, reference_date=str(r.reference_date)[:10], document_type=r.document_type, revenue_ttm=r.revenue_ttm, ponte=r.rev_ponte, classe=cl, decisao="asset_turnover_na" if cl == "artefato" else "manter", evidencia=ev,
                    sha256=sha_zip([f"itr_cia_aberta_{str(r.reference_date)[:4]}.zip"] if cl == "artefato" else []), complete_ampliado=r.complete_ampliado, complete_mercado=r.complete_mercado))
pd.DataFrame(out).to_csv(HERE / "receita_negativa.csv", index=False, encoding="utf-8")
print(pd.DataFrame(out).groupby(["classe", "decisao"]).size().to_string())
b = pd.read_parquet(ROOT / "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet", columns=["ticker", "formation_date", "cfo_assets_pct"])
for t in ["MGLU3", "BHIA3", "ALLD3", "VAMO3"]:
    s = b[(b.ticker == t)].sort_values("formation_date").tail(30)
    print(t, " ".join(f"{str(f)[2:7]}:{v:.0f}" for f, v in zip(s.formation_date, s.cfo_assets_pct)))
