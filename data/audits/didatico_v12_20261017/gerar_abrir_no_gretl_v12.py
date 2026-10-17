"""Script do Gretl da v12: o da v11.4, com as contagens e os filtros das novidades da v12.

Executar da raiz: python data/audits/didatico_v12_20261017/gerar_abrir_no_gretl_v12.py
Saída: abrir_no_gretl_v12.inp nesta pasta e a cópia abrir_no_gretl.inp na entrega v12. Mudanças em relação ao da v11.4:
- cabeçalho;
- depois das contagens da v11.4, um bloco da v12: linhas das companhias novas, de cada marca de hipótese ou correção, da Fictor, da regra
  completa do E14, do direito no preço mínimo, das regressoras de mercado e da amostra do conjunto mercado;
- resumo das regressoras de mercado e das dependentes ajustadas por CAPM e Fama-French 3;
- um filtro de sensibilidade por marca da v12 e a nota da linha fixa da Azul, antes das notas finais.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v11_4_20261016/abrir_no_gretl_v11_4.inp"
DST = ROOT / "data/audits/didatico_v12_20261017/abrir_no_gretl_v12.inp"
OUT = ROOT / "data/exports/mestrado_didatico_v12_20261017/abrir_no_gretl.inp"
MARKS = [("v12_escopo_operando", "V12_OPERAND_SCOPE_ROWS", "escopo por operando (individual equivalente do mesmo documento)"),
         ("v12_mills", "V12_MILLS_ROWS", "Mills 2T11 pelo individual (consistência da série)"),
         ("v12_controladores", "V12_OWNERS_ROWS", "lucro dos controladores igual ao total, sem não controladores provado"),
         ("v12_tolerancia", "V12_TOLERANCE_ROWS", "rotas aceitas com diferença imaterial de até 0,5%"),
         ("v12_rota_fiscal", "V12_FISCAL_ROUTE_ROWS", "rota TTM de exercício que termina em março"),
         ("v12_escala", "V12_SCALE_ROWS", "correção de escala documental"),
         ("v12_cemig", "V12_CEMIG_ROWS", "regras documentais da Cemig de 2020"),
         ("v12_camil", "V12_CAMIL_ROWS", "data de referência da Camil corrigida"),
         ("v12_datacao_e2", "V12_E2_DATING_ROWS", "documentos redatados pelo recebimento correto"),
         ("deferred_tax_rev", "DEFERRED_TAX_REVERSED_ROWS", "lucro com IR/CS diferido revertido na DFP seguinte (Fictor)"),
         ("endpoint_no_trade_b3", "ENDPOINT_NO_TRADE_B3_ROWS", "ponta da janela sem negócio na COTAHIST (regra completa do E14)"),
         ("right_floor_1pp", "RIGHT_AT_FLOOR_1PP_ROWS", "subscrição com o direito no preço mínimo e banda até 1 pp")]


def swap(text, old, new):
    if text.count(old) != 1:
        raise ValueError("trecho não encontrado uma vez: " + old[:70])
    return text.replace(old, new, 1)


def main():
    text = SRC.read_text("utf8")
    text = swap(text, "# Executar a partir da pasta desta entrega (base didática v11.4: as linhas da v11.3.1, com marcas de qualidade e cenários novos); não estima regressão.",
                "# Executar a partir da pasta desta entrega (base v12: universo sem o requisito de 5 anos, correções contábeis da v12, regressoras de mercado e\n"
                "# retornos ajustados por fatores); não estima regressão.")
    block = ["# v12: companhias novas, marcas das hipóteses e correções da v12 (uma por nome; cenário sem_<marca> em sensibilidade.csv), da Fictor,",
             "# da regra completa do E14 e do direito no preço mínimo; regressoras de mercado (opcionais: não tiram linhas da amostra principal).",
             "scalar new_v12_rows = sum(new_v12)"]
    block += [f"scalar {alias}_rows = sum({alias})" for alias, _, _ in MARKS]
    block += ["scalar market_rows = sum(complete_market)", "scalar ln_me_rows = sum(!missing(ln_me))", "scalar mom_rows = sum(!missing(mom_w))",
              "scalar beta_rows = sum(!missing(beta_w))", "scalar ret_capm_rows = sum(!missing(ret_capm_w))", "scalar ret_ff3_rows = sum(!missing(ret_ff3_w))"]
    names = ["NEW_V12_ROWS"] + [count for _, count, _ in MARKS] + ["MARKET_SET_ROWS", "LN_ME_ROWS", "MOMENTUM_ROWS", "BETA_ROWS", "RET_CAPM_ROWS", "RET_FF3_ROWS"]
    values = ["new_v12_rows"] + [f"{alias}_rows" for alias, _, _ in MARKS] + ["market_rows", "ln_me_rows", "mom_rows", "beta_rows", "ret_capm_rows", "ret_ff3_rows"]
    block.append('printf "' + "".join(f"{n}=%.0f\\n" for n in names) + '", ' + ", ".join(values))
    anchor = "# Modelo básico e ampliado; a amostra comum aos dois é complete_expanded == 1."
    text = swap(text, anchor, "\n".join(block) + "\n" + anchor)
    text = swap(text, "# Alternativas: excesso ao Ibovespa e ao CDI, winsorização 2,5/97,5 e papel mais negociado.",
                "# v12: regressoras de mercado (conjunto mercado = ampliado + estas; amostra complete_market == 1) e retornos ajustados por CAPM e FF3\n"
                "# (nulos sem beta ou com a janela depois de 03/07/2026, fim dos fatores do NEFIN).\n"
                "summary ln_me bm_w mom_w beta_w --simple\nsummary ret_capm_w ret_ff3_w --simple\n"
                "# Alternativas: excesso ao Ibovespa e ao CDI, winsorização 2,5/97,5 e papel mais negociado.")
    filters = ["# v12: sem as companhias novas e sem cada marca da v12 (o smpl não refaz a maturação; os cenários de sensibilidade.csv refazem).",
               "smpl new_v12 == 0 --restrict", "summary ret3m_w roa_w --simple", "smpl full"]
    for alias, _, text_ in MARKS:
        filters += [f"# Sem: {text_}.", f"smpl {alias} == 0 --restrict", "summary ret3m_w roa_w --simple", "smpl full"]
    filters += ["# v12: a janela da Azul de 30/09/2025 (suspensa pelo E09) entra só no cenário incluir_azul_20250930, com o retorno só de preço de",
                "# -92,623%, em cenarios_linhas_adicionais.csv (como as outras linhas adicionais)."]
    anchor = "# v11.4: macro_fca é o macrossetor do FCA vigente na data de formação"
    text = swap(text, anchor, "\n".join(filters) + "\n" + anchor)
    DST.write_text(text, encoding="utf8")
    OUT.write_text(text, encoding="utf8")
    print("ok", DST.relative_to(ROOT), OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
