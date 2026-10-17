"""Pendência Fictor/Atom (BR_CVM_015423) 30/06/2024 (formação v12): IR/CS diferido reconhecido no ITR 1T24 e revertido na DFP 2024.

Origem: E12 da revisão v11 (data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/LEIA_ME.md, "Limitações e pendências"):
"Lucro do 1T24: inclui IR/CS diferido de 20.049 mil, revertido na DFP 2024. A linha de 30/06/2024 precisa de alerta ou de
sensibilidade." O script mede o efeito em cada linha do painel cujo lucro TTM soma o reconhecimento (ITR 1T24, 2T24 e 3T24) ou a
reversão (trimestre 4T24 derivado da DFP 2024 e os TTM de 2025 que o contêm), diz quais delas estão na base v11.4 e grava a
tabela de marcas.

Executar da raiz do projeto:
  python data/audits/formacao_v12_20261017/pendencias/fictor_20240630/analisar.py
Entradas (só leitura):
  data/exports/v11_2_20261005/painel_fundamentos.parquet               (painel de fundamentos v11.2: lucro TTM, ativo médio, ROA)
  data/research/round5/canonical/itr_2024.parquet                      (DRE e BPA consolidados do 1T24 ao 3T24: 3.07, 3.08, 3.08.01,
                                                                        3.08.02, 3.11, 1, 1.02.01.07)
  data/exports/mestrado_didatico_v11_4_20261016/observacoes_auditadas.parquet (inclusão na base v11.4)
  data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/{fontes.json,textos/} (ITR 3T24 doc 142822 e DFP 2024 doc 147424)
Saídas nesta pasta:
  marca_fictor.csv               chave da marca (company_id, formation_date, motivo, evidencia) para a fase 5;
  marca_fictor_row_flags.csv     a mesma chave com a coluna booleana ir_diferido_revertido, no formato de inputs.row_flags;
  quantificacao.csv              lucro TTM e ROA com e sem o efeito do diferido, por linha do painel;
  resultado.json                 números, trechos dos documentos e sha256 das entradas.
"""
import hashlib
import json
import re
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
ROOT = O.parents[4]
CID = "BR_CVM_015423"
PANEL = ROOT / "data/exports/v11_2_20261005/painel_fundamentos.parquet"
CANON = ROOT / "data/research/round5/canonical/itr_2024.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v11_4_20261016/observacoes_auditadas.parquet"
E12 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom"
ITR3 = E12 / "textos/itr_2024T3_doc142822.txt"
DFP24 = E12 / "textos/dfp_2024_doc147424.txt"
DIFERIDO = 20049.0  # mil reais, conta 3.08.02 do ITR 1T24 (consolidado)
FLAG = "ir_diferido_revertido"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rel(p):
    return Path(p).relative_to(ROOT).as_posix()


def mil(x):
    return f"{x / 1e3:,.0f}".replace(",", ".")


def dec(x):
    return f"{x:.4f}".replace(".", ",")


def trecho(path, pattern):
    t = re.sub(r"\s+", " ", Path(path).read_text("utf8"))
    m = re.search(pattern, t)
    if not m:
        raise SystemExit(f"trecho não encontrado em {path.name}: {pattern}")
    return m.group(0)


def main():
    c = (pl.scan_parquet(CANON).filter((pl.col("company_id") == CID) & pl.col("consolidated") & (pl.col("exercise_order") == "ÚLTIMO")
                                       & pl.col("account_code").is_in(["1", "1.02.01.07", "3.07", "3.08", "3.08.01", "3.08.02", "3.11"]))
         .select("document_id", "reference_date", "account_code", "start_date", pl.col("value_original_canonical").cast(pl.Float64).alias("v"))
         .collect())
    ytd = c.filter(pl.col("start_date").is_null() | (pl.col("start_date") == pl.col("reference_date").str.slice(0, 4) + "-01-01"))
    dre = ytd.pivot(on="account_code", index=["document_id", "reference_date"], values="v").sort("reference_date")
    # o diferido do ano é o mesmo 20.049 nos três ITR (acumulado do ano), e o 2T24 e o 3T24 isolados não têm diferido
    assert dre["3.08.02"].to_list() == [DIFERIDO] * 3, dre
    q1 = dre.row(0, named=True)
    assert (q1["3.07"], q1["3.08"], q1["3.08.01"], q1["3.11"], q1["1.02.01.07"]) == (3495.0, 19439.0, -610.0, 22934.0, DIFERIDO), q1

    p = (pl.scan_parquet(PANEL).filter(pl.col("company_id") == CID)
         .select("reference_date", "knowledge_date", "observation_document", "net_income_total_quarter", "income_tax_quarter",
                 "net_income_total_ttm", "income_tax_ttm", "assets", "assets_prior_year_at_current_cutoff", "assets_average", "roa_ttm")
         .collect().sort("reference_date"))
    p = p.with_columns(pl.col("reference_date").str.to_date())
    # sinal do efeito no lucro TTM: +20.049 nos TTM que somam o 1T24 (referências 1T24 a 3T24); -20.049 nos que somam o 4T24 derivado
    # da DFP 2024 (lucro anual sem IR diferido menos o 9M24 com ele) sem o 1T24 (referências 1T25 a 3T25). A DFP 2024 (12 meses) já
    # não tem o diferido: efeito zero.
    def efeito(ref):
        r = str(ref)
        if "2024-03-31" <= r <= "2024-09-30":
            return DIFERIDO * 1000
        if "2025-03-31" <= r <= "2025-09-30":
            return -DIFERIDO * 1000
        return 0.0
    p = p.with_columns(pl.col("reference_date").map_elements(efeito, return_dtype=pl.Float64).alias("efeito_diferido_ttm"))
    # conferência do lado da reversão (regra de datas acima): nas referências 1T25 a 3T25 o IR/CS TTM do painel é exatamente -20.049
    # mil (o 4T24 derivado da DFP 2024 individual, rota continuity_hypothesis); o lado do reconhecimento é conferido no ITR acima
    rev = p.filter(pl.col("efeito_diferido_ttm") < 0)
    assert rev.height == 3 and (rev["income_tax_ttm"] == -DIFERIDO * 1000).all(), rev
    # ativo: o ativo fiscal diferido está no ativo de 31/03, 30/06 e 30/09/2024 (conta 1.02.01.07 no 1T24 e no 3T24; no 2T24 os dados
    # abertos não o separam, mas o realizável a longo prazo 1.02.01 é R$ 20.619 mil e a nota 9 do 3T24 mostra o saldo de 20.049);
    # o ativo médio é (atual + ano anterior) / 2, e o ativo do ano anterior (2023) não o tinha
    dta = {"2024-03-31": DIFERIDO * 1000, "2024-06-30": DIFERIDO * 1000, "2024-09-30": DIFERIDO * 1000}
    p = p.with_columns(pl.col("reference_date").cast(pl.String).replace_strict(dta, default=0.0, return_dtype=pl.Float64).alias("ativo_fiscal_diferido"))
    p = p.with_columns((pl.col("net_income_total_ttm") - pl.col("efeito_diferido_ttm")).alias("net_income_total_ttm_sem_diferido"),
                       (pl.col("assets_average") - pl.col("ativo_fiscal_diferido") / 2).alias("assets_average_sem_diferido"))
    p = p.with_columns((pl.col("net_income_total_ttm_sem_diferido") / pl.col("assets_average")).alias("roa_ttm_sem_diferido_ativo_igual"),
                       (pl.col("net_income_total_ttm_sem_diferido") / pl.col("assets_average_sem_diferido")).alias("roa_ttm_sem_diferido"))
    # conferência: o ROA do painel é o lucro TTM sobre o ativo médio
    assert (p["roa_ttm"] - p["net_income_total_ttm"] / p["assets_average"]).abs().max() < 1e-12

    b = (pl.scan_parquet(BASE).filter(pl.col("company_id") == CID)
         .select("formation_date", "reference_date", "included_main", "primary_exclusion", "roa_ttm", "return_status_3m").collect()
         .with_columns(pl.col("formation_date").cast(pl.Date), pl.col("reference_date").str.to_date()))
    q = b.join(p, on="reference_date", how="inner", suffix="_painel").filter(pl.col("efeito_diferido_ttm") != 0).sort("formation_date")
    assert (q["roa_ttm"] - q["roa_ttm_painel"]).abs().max() < 1e-12
    q.write_csv(O / "quantificacao.csv")

    t_itr = trecho(ITR3, r"O valor recuperável registrado no montante de R\$ 20\.049 refere-se às alíquotas efetivas[^.]*\.")
    t_mou = trecho(ITR3, r"Em 30 de março de 2024, conforme fato relevante, os acionistas controladores da Companhia Atom Participações, assinaram o memorando de entendimento para venda do veículo listado em bolsa, com isso os futuros compradores pretendem utilizar o saldo de prejuízo fiscal")
    t_dfp = trecho(DFP24, r"reconheceu, em 30 de março de 2024, um crédito tributário diferido resultante de prejuízo fiscal\. Com a recente transformação da Companhia em Fictor Alimentos S\.A\. e a alteração de seu objeto social, passando a atuar no segmento de produção de alimentos, diverso daquela atividade que originou o crédito tributário, a atual administração, em atendimento à legislação vigente, promoveu sua reversão\.")
    fontes = {Path(r["arquivo"]).stem: r for r in json.loads((E12 / "fontes.json").read_text("utf8"))}
    f_itr, f_dfp = fontes["itr_2024T3_doc142822"], fontes["dfp_2024_doc147424"]

    linhas = []
    for r in q.iter_rows(named=True):
        sinal = "inflado" if r["efeito_diferido_ttm"] > 0 else "reduzido"
        base_txt = ("na amostra principal da v11.4" if r["included_main"] else f"fora da principal na v11.4 ({r['primary_exclusion']})")
        motivo = (f"Lucro TTM {sinal} em R$ 20.049 mil por IR/CS diferido sobre prejuízo fiscal: reconhecido no ITR 1T24 (conta 3.08.02) "
                  f"e revertido na DFP 2024" if sinal == "inflado" else
                  f"Lucro TTM reduzido em R$ 20.049 mil pela reversão, no 4T24 derivado da DFP 2024, do IR/CS diferido reconhecido no "
                  f"1T24, que já não está nesta soma de quatro trimestres")
        ev = (f"Referência {r['reference_date']} ({r['observation_document']}); lucro TTM R$ {mil(r['net_income_total_ttm'])} mil, sem o "
              f"efeito R$ {mil(r['net_income_total_ttm_sem_diferido'])} mil; ROA {dec(r['roa_ttm'])}, sem o efeito "
              f"{dec(r['roa_ttm_sem_diferido_ativo_igual'])} (mesmo ativo médio) ou {dec(r['roa_ttm_sem_diferido'])} (ativo médio sem o "
              f"ativo fiscal diferido); {base_txt}. ITR 1T24 doc 137504 (dados abertos, itr_cia_aberta_2024.zip): 3.07 R$ 3.495 mil, "
              f"3.08 R$ 19.439 mil (3.08.01 corrente −610; 3.08.02 diferido 20.049), 3.11 R$ 22.934 mil. ITR 3T24 doc 142822, nota 29 "
              f"(E12 fontes/itr_2024T3_doc142822.zip, sha256 {f_itr['sha256'][:16]}…, entregue {f_itr['data_disponibilidade']}): "
              f"memorando de venda do veículo listado de 30/03/2024. DFP 2024 doc 147424 v4 (sha256 {f_dfp['sha256'][:16]}…, entregue "
              f"{f_dfp['data_disponibilidade']}; v1 de 24/03/2025): reversão pela mudança do objeto social.")
        linhas.append({"company_id": CID, "formation_date": str(r["formation_date"]), "motivo": motivo, "evidencia": ev})
    m = pl.DataFrame(linhas)
    m.write_csv(O / "marca_fictor.csv")
    m.select("company_id", "formation_date", pl.lit(True).alias(FLAG)).write_csv(O / "marca_fictor_row_flags.csv")

    res = {"company_id": CID, "origem": "E12 da revisão v11, Limitações e pendências (Lucro do 1T24)",
           "itr_1t24": q1, "itr_ytd": dre.to_dicts(),
           "trechos": {"itr_3t24_nota29_valor": t_itr, "itr_3t24_nota29_memorando": t_mou, "dfp_2024_relatorio_reversao": t_dfp},
           "linhas_marcadas": q.select("formation_date", "reference_date", "included_main", "primary_exclusion", "net_income_total_ttm",
                                       "net_income_total_ttm_sem_diferido", "roa_ttm", "roa_ttm_sem_diferido_ativo_igual",
                                       "roa_ttm_sem_diferido").to_dicts(),
           "na_principal_v11_4": q.filter(pl.col("included_main"))["formation_date"].cast(pl.String).to_list(),
           "entradas": {rel(x): sha(x) for x in [PANEL, CANON, BASE, ITR3, DFP24, E12 / "fontes.json"]}}
    (O / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    pl.Config.set_tbl_width_chars(250)
    print(q.select("formation_date", "reference_date", "included_main", "net_income_total_ttm", "net_income_total_ttm_sem_diferido",
                   "roa_ttm", "roa_ttm_sem_diferido_ativo_igual", "roa_ttm_sem_diferido"))


if __name__ == "__main__":
    main()
