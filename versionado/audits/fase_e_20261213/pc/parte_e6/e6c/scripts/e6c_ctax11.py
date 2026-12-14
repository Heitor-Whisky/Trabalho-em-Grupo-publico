"""E6c: a entrada da CTAX11 (019100, Atma) em composicao_units.json, pela decisão do pesquisador de 14/12/2026 (cartão "Aceitar pelo estatuto"):
a composição provada pelo documento vale também quando a conferência pelos preços passa da tolerância; o desvio de 2015-16 fica anotado como de
mercado. Só leitura: nada grava em versionado/live.

1. Monta a entrada (o estatuto de 02/04/2013, IPE 373542, o mais antigo, e o de 12/05/2015, IPE 471204; fim na ata da AGE de 20/04/2016, IPE
   511603, a mesma da conferência Q1), confere a frase no texto, recalcula os sha256 e valida o arquivo inteiro com validar_units (CTAX11 sai
   dos pendentes).
2. Roda conferir_units do master com o arquivo novo: mostra que o controle de hoje para (SystemExit) e com que desvio.
3. Mede o efeito: medir + decisoes do master nas duas tabelas (v15.3 e 2.24 bruta), só da 019100, com o registro de hoje e com o novo; para medir
   com o novo, conferir_units é trocado em memória por uma versão que registra o desvio da CTAX11 e não para (é a regra nova; o código fica para o
   PR). As outras units seguem o controle de hoje.
Uso: python e6c_ctax11.py <provas> <cotahist_2009_2026.parquet> <saida>  (da raiz do worktree)"""
import copy, hashlib, json, re, sys
from pathlib import Path
import polars as pl
from marketdata.live import liquidez_classe as lc
c = pl.col
PROVAS, COT, SAIDA = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
R = Path("versionado/live/capitalizacao")
CID, UNIT = "BR_CVM_019100", "CTAX11"
FRASE = "Cada Unit representará 1 (uma) ação ordinária e 4 (quatro) ações preferenciais de emissão da Companhia"
norm = lambda s: re.sub(r"\s+", " ", s)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
docs = {n: PROVAS / CID / f"{n}.bin" for n in ("estatuto_20130402", "estatuto_20150512")}
for n in docs:
    assert norm(FRASE) in norm((PROVAS / CID / f"{n}.txt").read_text("utf8")), n
FIM = Path("C:/motor_execucoes/pendencias_quantidade_20261211/baixados_ipe/511603.pdf")
FIM_FRASE = "extinção dos certificados de depósitos de ações de emissão da Companhia (units)"
assert norm(FIM_FRASE) in norm(Path("C:/motor_execucoes/pendencias_quantidade_20261211/saida/textos_ipe/511603.txt").read_text("utf8"))
entrada = {
    "company_id": CID, "unit": UNIT, "composicao": {"ON": 1, "PN": 4}, "entrega": "2013-04-02", "fim": "2016-04-20",
    "documento": ("Estatuto Social de 02/04/2013 (IPE, protocolo 373542, entregue 2013-04-02), baixado do RAD em 13/12/2026 "
                  f"(C:/motor_execucoes/provas_e678_20261213/{CID}/estatuto_20130402.bin) | Estatuto Social de 12/05/2015 (IPE 471204, entregue "
                  "2015-05-12), baixado do RAD em 13/12/2026 | fim: ata da AGE de 20/04/2016 (IPE 511603, entregue 2016-04-20), baixada do RAD em "
                  "11/12/2026 (C:/motor_execucoes/pendencias_quantidade_20261211/baixados_ipe/511603.pdf)"),
    "sha256": " | ".join([sha(docs["estatuto_20130402"]), sha(docs["estatuto_20150512"]), sha(FIM)]),
    "motivo": (f'§ 2º do estatuto: "{FRASE}". O estatuto de 12/05/2015 repete a frase; os FRE de 2013 a 2016 (RAD 28811, 52443, 54043, conferência '
               'Q1) também. CTAX11 negociou de 13/05/2013 a 20/04/2016. Fim: a AGE de 20/04/2016 aprova a conversão das PN em ON e a "'
               f'{FIM_FRASE}"; fim é a entrega desse documento. Decisão do pesquisador de 14/12/2026 (cartão "Aceitar pelo estatuto"): a conferência '
               "pelos preços não barra uma unit cuja composição o documento prova; o desvio de 2015-2016 (mediana +4,3% em 2015 e +5,0% em 2016, "
               "-1,1% em 2013 e -0,5% em 2014; 2,5% no período, conferência E6 item 3) fica anotado como de mercado. Os meses antes da entrega do "
               "documento ficam como estão.")}
hoje = json.loads((R / "composicao_units.json").read_text("utf8"))
novo = copy.deepcopy(hoje)
novo["version"] = "composicao_units_20261214_e6c"
novo["units"].append(entrada)
novo["pendentes"] = [p for p in novo["pendentes"] if p["unit"] != UNIT]
lc.validar_units(novo)
(SAIDA / "composicao_units_proposta_e6c.json").write_text(json.dumps(novo, ensure_ascii=False, indent=1), "utf8")
(SAIDA / "entrada_ctax11_e6c.json").write_text(json.dumps(entrada, ensure_ascii=False, indent=1), "utf8")
print("validar_units: passa,", len(novo["units"]), "units,", len(novo["pendentes"]), "pendentes")

cot = pl.read_parquet(COT)
TAB = {"v15_3": Path("C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/"
                     "capitalizacao_documental_contemporanea.parquet"),
       "v2_24_bruta": Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/"
                           "contemporanea/dados/capitalizacao_documental.parquet")}
res = {"entrada": {k: v for k, v in entrada.items() if k not in ("documento", "motivo")}, "validar_units": "passa"}
original = lc.conferir_units
anotado = {}


def conferir_sem_barrar(units, mapa, cot_):
    """A regra nova em memória: a CTAX11 (composição provada pelo documento) não barra; o desvio fica anotado. As outras units como hoje."""
    resto = dict(units, units=[e for e in units["units"] if e["unit"] != UNIT]) if units else units
    tab = original(resto, mapa, cot_)
    so = dict(units, units=[e for e in units["units"] if e["unit"] == UNIT], TOLERANCIA_PRECOS=0.999999) if units else None
    t = original(so, mapa, cot_)
    anotado.update({r["unit"]: r for r in t.to_dicts()})
    return pl.concat([tab, t])


regra, conf = lc.ler_regra(R), lc.ler_conferidas(R)
linhas = []
for nome, cam in TAB.items():
    tab = pl.read_parquet(cam).filter(c("company_id") == CID)
    try:
        lc.medir(tab, cot, regra, novo)
        res.setdefault("controle_de_hoje", {})[nome] = "não para (inesperado)"
    except SystemExit as e:
        res.setdefault("controle_de_hoje", {})[nome] = f"para: {e}"
    out = {}
    for rotulo, units in (("hoje", lc.ler_units(R)), ("novo", novo)):
        lc.conferir_units = conferir_sem_barrar if rotulo == "novo" else original
        try:
            classes, _ = lc.medir(tab, cot, regra, units)
        finally:
            lc.conferir_units = original
        fix, casos = lc.decisoes(classes, regra, conferidas=conf)
        out[rotulo] = (classes, fix, casos)
    (_, fh, ch), (cn, fn, cnv) = out["hoje"], out["novo"]
    cn.write_parquet(SAIDA / f"classes_novo_{nome}.parquet")
    k = ["company_id", "ano_mes", "finalidade"]
    junta = (fn.select(*k, c("@antes").alias("antes"), c("@depois").alias("depois_novo"), c("@documento").alias("documento_novo"))
             .join(fh.select(*k, c("@depois").alias("depois_hoje")), on=k, how="full", coalesce=True)
             .join(ch.select(*k, c("caso").alias("caso_hoje")).group_by(k).agg(c("caso_hoje").str.join(",")), on=k, how="left")
             .join(cnv.select(*k, c("caso").alias("caso_novo")).group_by(k).agg(c("caso_novo").str.join(",")), on=k, how="left")
             .with_columns(pl.lit(nome).alias("tabela")))
    muda = junta.filter(c("depois_novo").is_not_null() & ((c("depois_novo") - c("antes")).abs() > 0.005)
                        & (c("depois_hoje").is_null() | ((c("depois_novo") - c("depois_hoje")).abs() > 0.005)))
    ep = pl.read_csv(R / "erro_provado.csv", infer_schema_length=0).filter(c("company_id") == CID).select("company_id", "ano_mes")
    muda = muda.join(ep.with_columns(pl.lit(True).alias("no_erro_provado_do_master")), on=["company_id", "ano_mes"], how="left")
    linhas.append(muda)
    res[nome] = {"linhas_mensais_019100": tab.filter(c("finalidade") == "mensal").height, "fix_hoje": fh.height, "fix_novo": fn.height,
                 "linhas_que_mudam": muda.height, "das_quais_no_erro_provado": int(muda["no_erro_provado_do_master"].fill_null(False).sum()), "casos_hoje": dict(sorted(ch.group_by("caso").len().iter_rows())),
                 "casos_novo": dict(sorted(cnv.group_by("caso").len().iter_rows())),
                 "origens_novo": dict(sorted(cn.group_by("origem").len().iter_rows()))}
res["desvio_anotado_ctax11"] = {k: {kk: str(vv) for kk, vv in v.items()} for k, v in anotado.items()}
m = pl.concat(linhas, how="diagonal_relaxed").with_columns((c("depois_novo") / c("antes") - 1).alias("variacao")).sort("tabela", "ano_mes")
m.write_csv(SAIDA / "e6c_linhas_que_mudam.csv")
(SAIDA / "e6c_resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
print(m.select("tabela", "ano_mes", "finalidade", "antes", "depois_hoje", "depois_novo", "variacao", "caso_hoje", "caso_novo").rows())
