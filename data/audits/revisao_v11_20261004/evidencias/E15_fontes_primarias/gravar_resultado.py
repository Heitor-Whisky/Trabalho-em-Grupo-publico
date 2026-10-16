"""Monta resultado.json da E15 a partir das tabelas geradas por baixar_conferir.py.

Rodar da raiz do projeto, depois de baixar_conferir.py:
    python data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias/gravar_resultado.py
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
REL = "data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias"


def pct(x: str, casas: int = 2) -> str:
    return f"{float(x) * 100:.{casas}f}".replace(".", ",") + "%"


def main() -> None:
    conf = pl.read_csv(PASTA / "conferencia_valores.csv")
    arit = pl.read_csv(PASTA / "verificacoes_aritmeticas.csv")
    mk = pl.read_csv(PASTA / "verificacoes_b3_cotahist.csv", infer_schema_length=0)
    datas = pl.read_csv(PASTA / "datas_evento.csv", infer_schema_length=0)
    rec = pl.read_csv(PASTA / "reconciliacao_retorno.csv", infer_schema_length=0)
    fontes = json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))

    assert conf["encontrado"].all(), "há verificação de texto sem acerto"
    assert arit["confere"].all(), "há verificação aritmética que não confere"
    for col in ("b3_confere_valor", "b3_confere_data_com", "cache_confere", "cotahist_confere_marca_ex"):
        assert (mk[col] == "true").all(), col
    assert (rec["reconcilia_1e-6"] == "true").all()

    def r(df, tk):
        return df.filter(pl.col("ticker") == tk).row(0, named=True)

    def pags(tk, arq):
        d = conf.filter((pl.col("ticker") == tk) & (pl.col("arquivo") == f"fontes/{arq}"))
        return sorted(set(d["pagina_pdf_1based"].to_list()))

    def ev(tk):
        fs = [f["arquivo"] for f in fontes if f.get("ticker") == tk]
        tr = sorted({x for x in conf.filter(pl.col("ticker") == tk)["trecho_texto"].to_list()}
                    | {x for x in conf.filter(pl.col("ticker") == tk)["trecho_pdf"].to_list() if x})
        urls = [f["url"] for f in fontes if f.get("ticker") == tk]
        return [f"{REL}/{x}" for x in fs + tr] + [f"{REL}/{x}" for x in (
            "conferencia_valores.csv", "verificacoes_aritmeticas.csv", "verificacoes_b3_cotahist.csv",
            "datas_evento.csv", "reconciliacao_retorno.csv", "ipe_anuncios.csv", "fontes.json")] + urls

    itens = []
    # ---------------- CPFE3 ----------------
    d, m, q = r(datas, "CPFE3"), r(mk, "CPFE3"), r(rec, "CPFE3")
    itens.append({
        "id": "E15-CPFE3-2025-03-31",
        "empresa": "CPFL Energia S.A.", "ticker": "CPFE3", "company_id": d["company_id"],
        "data_formacao": d["data_formacao"],
        "achado": (
            "Dividendo de R$ 2,794176750 por ação ON (total R$ 3.219.602.566,81) aprovado na AGO de 29/04/2025; "
            "data com 29/04/2025, ex 30/04/2025, pagamento até 31/12/2025. Consta do aviso do RI (URL da auditoria "
            "de 04/10, PDF p. 1) e do mesmo aviso no RAD/CVM (IPE, protocolo 018660IPE290420250143511397-27, "
            "entregue em 29/04/2025). Cache B3: DIVIDENDO 2,79417675, último dia com 29/04/2025. COTAHIST: marca "
            f"ED em 30/04/2025 (distribuição {m['cotahist_dist_data_com']}→{m['cotahist_dist_data_ex']}). "
            "Conta: 3.219.602.566,81 / 1.152.254.440 ações = 2,79417675041 → 2,794176750. A data ex está dentro "
            f"da janela {d['entrada_janela']} a {d['saida_janela_retorno_conhecido']}; a base v9 usa o Yahoo "
            f"({pct(q['retorno_base_v9'])}), que omite o provento; Yahoo + provento com o fator B3 "
            f"(1 − 2,794176750/39,09) = {pct(q['retorno_yahoo_mais_provento'], 4)}, igual à série B3 "
            f"({pct(q['retorno_serie_b3_auditoria_0410'], 4)}; diferença {q['diferenca_para_b3_pp'].replace('.', ',')} p.p.)."),
        "decisao": "corrigir",
        "valor_original": f"retorno 3m na base v9 = {pct(q['retorno_base_v9'], 4)} (Yahoo Adjusted Close, provento omitido)",
        "valor_proposto": ("incluir no retorno total o DIVIDENDO de R$ 2,794176750/ON com ex 30/04/2025; referência "
                           f"mecânica {pct(q['retorno_yahoo_mais_provento'], 4)} (= série B3); recálculo final pela etapa de retornos"),
        "data_disponibilidade_evidencia": "2025-04-29",
        "evidencias": ev("CPFE3"),
        "criterio_fechamento_atendido": True,
        "observacao": (
            "Retorno conhecido em 2025-06-30 (saída da janela). Anúncio (29/04/2025) posterior à formação "
            "(31/03/2025) e anterior à saída: não entra na formação, só no retorno. As cópias do RI (1 página, PT) e "
            "do RAD (2 páginas, PT+EN) têm sha256 diferentes e o mesmo texto em português. A contagem de ações "
            "(1.152.254.440, sem tesouraria) vem do ITR de 31/03/2026 já no projeto e só serve para a conta."),
    })
    # ---------------- MEAL3 ----------------
    d, m, q = r(datas, "MEAL3"), r(mk, "MEAL3"), r(rec, "MEAL3")
    p_dfp = pags("MEAL3", "MEAL3_IMC_DFP_2018.pdf")
    itens.append({
        "id": "E15-MEAL3-2018-12-31",
        "empresa": "International Meal Company Alimentação S.A. (IMC)", "ticker": "MEAL3",
        "company_id": d["company_id"], "data_formacao": d["data_formacao"],
        "achado": (
            "Restituição de capital (redução de R$ 100.000.000 sem cancelamento de ações, ratificada pelo CA em "
            "22/01/2019) de R$ 0,6313917 por ação, paga em 08/02/2019. DFP 2018 do RI, nota 35 (PDF p. 89 = índice "
            "0-based 88, impressa 88 de 98), confirma valor e pagamento. Os comunicados no RAD/CVM fecham as datas: "
            "22/01/2019 (valor inicial R$ 0,6328581, data de referência 28/01/2019, ex 29/01/2019, pagamento "
            "08/02/2019) e 28/01/2019 (valor atualizado R$ 0,6313917 pela redução das ações em tesouraria; prazos "
            "inalterados). Cache B3: REST CAP DIN 0,6313917, último dia com 28/01/2019. COTAHIST: marca ER em "
            f"29/01/2019 (distribuição {m['cotahist_dist_data_com']}→{m['cotahist_dist_data_ex']}). A data ex está "
            f"dentro da janela {d['entrada_janela']} a {d['saida_janela_retorno_conhecido']}; base v9 (Yahoo) "
            f"{pct(q['retorno_base_v9'])} omite a restituição; Yahoo + provento com o fator B3 (1 − 0,6313917/7,10) "
            f"= {pct(q['retorno_yahoo_mais_provento'], 4)}, igual à série B3 "
            f"({pct(q['retorno_serie_b3_auditoria_0410'], 4)}; diferença {q['diferenca_para_b3_pp'].replace('.', ',')} p.p.)."),
        "decisao": "corrigir",
        "valor_original": f"retorno 3m na base v9 = {pct(q['retorno_base_v9'], 4)} (Yahoo Adjusted Close, restituição omitida)",
        "valor_proposto": ("incluir no retorno total a restituição de capital de R$ 0,6313917/ação com ex 29/01/2019; "
                           f"referência mecânica {pct(q['retorno_yahoo_mais_provento'], 4)} (= série B3); recálculo final pela etapa de retornos"),
        "data_disponibilidade_evidencia": "2019-01-28",
        "evidencias": ev("MEAL3"),
        "criterio_fechamento_atendido": True,
        "observacao": (
            "Retorno conhecido em 2019-04-01. Datas de disponibilidade: comunicado com a data ex em 2019-01-22 "
            "(valor inicial 0,6328581), valor final 0,6313917 em 2019-01-28 (data registrada; ambos IPE/CVM, Data_Entrega), DFP 2018 recebida pela CVM em 2019-03-29 "
            "(documento 81735; auditores 28/03/2019), antes da saída. A data ex de 29/01/2019, que a auditoria "
            "de 04/10 só tinha pelo cache B3, agora consta de documento da companhia. Valor bruto por ação "
            f"(tributos descontados na fonte conforme o investidor), como na B3. DFP páginas com acerto: {p_dfp}."),
    })
    # ---------------- TAEE11 ----------------
    d, m, q = r(datas, "TAEE11"), r(mk, "TAEE11"), r(rec, "TAEE11")
    itens.append({
        "id": "E15-TAEE11-2014-06-30",
        "empresa": "Transmissora Aliança de Energia Elétrica S.A. (Taesa)", "ticker": "TAEE11",
        "company_id": d["company_id"], "data_formacao": d["data_formacao"],
        "achado": (
            "Dividendos intercalares de R$ 400.000.000 aprovados pelo CA em 26/09/2014: R$ 0,38703557725 por ação "
            "ON/PN e R$ 1,16110673175 por Unit TAEE11 (aviso RAD/CVM de 26/09/2014); data com 26/09/2014, ex "
            "29/09/2014, pagamento 06/10/2014. DF 2014 do RI: PDF p. 109 (índice 0-based 108, impressa 109) e p. 110 "
            "trazem R$ 0,38703 por ação ON e PN (truncado a 5 casas) e o pagamento em 06/10/2014; p. 105 dá "
            "1.033.496.721 ações (640.714.069 ON + 392.782.652 PN) e p. 106 a Unit = 1 ON + 2 PN, de onde "
            "400.000.000 / 1.033.496.721 × 3 = 1,16110673175 por Unit, igual ao cache B3 (UNT). COTAHIST: marca ED "
            f"em 29/09/2014 (distribuição {m['cotahist_dist_data_com']}→{m['cotahist_dist_data_ex']}). A data ex está "
            f"dentro da janela {d['entrada_janela']} a {d['saida_janela_retorno_conhecido']}; base v9 (Yahoo) "
            f"{pct(q['retorno_base_v9'])} omite o provento; Yahoo + provento com o fator B3 (1 − 1,16110673175/20,84) "
            f"= {pct(q['retorno_yahoo_mais_provento'], 4)}, igual à série B3 "
            f"({pct(q['retorno_serie_b3_auditoria_0410'], 4)}; diferença {q['diferenca_para_b3_pp'].replace('.', ',')} p.p.)."),
        "decisao": "corrigir",
        "valor_original": f"retorno 3m na base v9 = {pct(q['retorno_base_v9'], 4)} (Yahoo Adjusted Close, provento omitido)",
        "valor_proposto": ("incluir no retorno total o dividendo de R$ 1,16110673175 por Unit (3 × 0,38703557725) com "
                           f"ex 29/09/2014; referência mecânica {pct(q['retorno_yahoo_mais_provento'], 4)} (= série B3); "
                           "recálculo final pela etapa de retornos"),
        "data_disponibilidade_evidencia": "2014-09-26",
        "evidencias": ev("TAEE11"),
        "criterio_fechamento_atendido": True,
        "observacao": (
            "Retorno conhecido em 2014-09-30. O aviso de 26/09/2014 é contemporâneo (IPE/CVM, Data_Entrega "
            "2014-09-26). A DF 2014 da auditoria de 04/10 só existiu a partir de 2015-03-12 (DFP recebida pela CVM, "
            "documento 44926; auditores 10/03/2015) e a cópia do RI tem Last-Modified 2019-03-14: é confirmação "
            "ex post, não fonte contemporânea. O pagamento (06/10/2014) é posterior à saída, mas o direito fica fixado "
            "na data com e o retorno total acumula na data ex (29/09/2014). A divergência da barra Yahoo de 26/09 "
            "(fechamento abaixo da mínima) não é objeto deste item."),
    })

    resultado = {
        "tema": "E15_fontes_primarias",
        "resumo": (
            "As três fontes primárias da auditoria de 04/10 foram baixadas das URLs de "
            "data/audits/revisao_periodos_v9_20261004/mercado/fontes_primarias.json (todas responderam 200) e "
            "registradas com sha256; os valores constam dos documentos: CPFE3 R$ 2,794176750 por ON (aviso de "
            "29/04/2025, p. 1), MEAL3 R$ 0,6313917 por ação pagos em 08/02/2019 (DFP 2018, nota 35, PDF p. 89 / "
            "impressa 88) e TAEE11 R$ 0,38703 por ON/PN pagos em 06/10/2014 (DF 2014, p. 109). Para datar cada "
            "evento pelo anúncio contemporâneo, os metadados IPE da CVM (2014, 2019, 2025) localizaram e o RAD "
            "forneceu quatro anúncios (Taesa 26/09/2014; IMC 22/01 e 28/01/2019; CPFL 29/04/2025), que confirmam "
            "valor, data com e data ex, incluindo a data ex de MEAL3 que antes vinha só do cache B3 e o valor exato "
            "por Unit da TAEE11 (R$ 1,16110673175). 40 de 40 conferências de texto, 8 de 8 contas, cache B3 e "
            "marcas ex do COTAHIST conferem; nas três janelas, Yahoo + provento documentado reproduz a série B3 "
            "(diferença máxima 0,00003 p.p.). Decisão: corrigir as três janelas (incluir o provento), com o "
            "recálculo a cargo da etapa de retornos."),
        "itens": itens,
        "regra_proposta": (
            "Provento em dinheiro com data ex dentro da janela [primeiro pregão após a formação, primeiro pregão em "
            "ou após a formação seguinte] entra no retorno total quando (a) valor por ação/Unit, data com e data ex "
            "constam de documento da companhia arquivado na CVM (IPE: aviso aos acionistas, comunicado ou fato "
            "relevante; ou DFP/ITR), salvo com sha256 e data de entrega; (b) o valor coincide com o evento da B3 e "
            "a marca ex do COTAHIST; e (c) para Unit, a composição (ações por Unit) também é documentada. A data de "
            "disponibilidade registrada é a Data_Entrega do anúncio contemporâneo; o retorno se torna conhecido "
            "na saída da janela. Documento ex post (DF publicada depois da saída) só confirma e não substitui o "
            "anúncio contemporâneo quando este existir; o provento nunca é usado na formação."),
        "arquivos_gravados": sorted(
            f"{REL}/{p.relative_to(PASTA).as_posix()}" for p in PASTA.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts) + [f"{REL}/resultado.json"],
        "pendencias": [
            "Recalcular o retorno 3m das três janelas (CPFE3 2025-03-31, MEAL3 2018-12-31, TAEE11 2014-06-30) na "
            "etapa de retornos, incorporando o provento documentado; esta evidência só registra a reconciliação "
            "mecânica com a série B3 e não altera a base.",
            "CPFE3: a data efetiva de pagamento não consta do aviso ('até 31/12/2025'); não afeta o retorno total "
            "acumulado na data ex.",
        ],
        "usou_rede": True,
    }
    resultado["arquivos_gravados"] = sorted(set(resultado["arquivos_gravados"]))
    (PASTA / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
