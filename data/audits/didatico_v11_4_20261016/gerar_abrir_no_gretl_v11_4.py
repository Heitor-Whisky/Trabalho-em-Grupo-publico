"""Script do Gretl da v11.4: o da v11.3.1 (as linhas são as mesmas), com as contagens e os filtros das marcas de qualidade.

Executar da raiz: python data/audits/didatico_v11_4_20261016/gerar_abrir_no_gretl_v11_4.py
Saída: abrir_no_gretl_v11_4.inp nesta pasta e a cópia abrir_no_gretl.inp na entrega v11.4. Mudanças em relação ao da v11.3.1:
- cabeçalho;
- depois das contagens antigas (mesma linha INPUT_ROWS ... PANEL_ROWS), um segundo bloco com as linhas de cada marca nova;
- um filtro de sensibilidade por marca, antes das notas finais, e as notas de macro_fca e das linhas adicionais.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v11_3_1_20261016/abrir_no_gretl_v11_3_1.inp"
DST = ROOT / "data/audits/didatico_v11_4_20261016/abrir_no_gretl_v11_4.inp"
OUT = ROOT / "data/exports/mestrado_didatico_v11_4_20261016/abrir_no_gretl.inp"
FLAGS = [("scale_alert", "SCALE_ALERT_ROWS", "ativo mais de 200 vezes acima ou abaixo da mediana da companhia (sempre 0 nesta base: fica como trava)"),
         ("price_lt_1", "PRICE_BELOW_1_ROWS", "papel de centavos (fechamento bruto de entrada abaixo de R$ 1)"),
         ("low_volume", "LOW_VOLUME_ROWS", "volume médio diário abaixo de R$ 100 mil"),
         ("neg_equity", "NEGATIVE_EQUITY_ROWS", "patrimônio líquido negativo"),
         ("asset_jump", "ASSET_JUMP_ROWS", "ativo mais de 3 vezes maior ou menor que o do ano anterior sem evento societário documentado"),
         ("late_filing", "LATE_FILING_ROWS", "demonstração nova com mais de 180 dias entre a referência e a formação"),
         ("neg_revenue", "NEGATIVE_REVENUE_ROWS", "receita dos últimos 12 meses negativa"),
         ("first_missing", "FIRST_VERSION_MISSING_ROWS", "primeira versão do documento ausente nos dados abertos")]


def swap(text, old, new):
    if text.count(old) != 1:
        raise ValueError("trecho não encontrado uma vez: " + old[:70])
    return text.replace(old, new, 1)


def main():
    t = SRC.read_text("utf8")
    t = swap(t, "(base didática v11.3.1: dados da v11.3, dicionário corrigido)",
             "(base didática v11.4: as linhas da v11.3.1, com marcas de qualidade e cenários novos)")
    counts = ["# v11.4: marcas de qualidade. Não excluem linhas; cada uma tem o cenário sem_<marca> em sensibilidade.csv e em restricoes_gretl.inp."]
    counts += [f"scalar {alias}_rows = sum({alias})" for alias, _, _ in FLAGS]
    counts.append('printf "' + "".join(f"{label}=%.0f\\n" for _, label, _ in FLAGS) + '", ' + ", ".join(f"{alias}_rows" for alias, _, _ in FLAGS))
    marker = "# Modelo básico e ampliado; a amostra comum aos dois é complete_expanded == 1.\n"
    t = swap(t, marker, "\n".join(counts) + "\n" + marker)
    blocks = ["# v11.4: sem cada marca de qualidade (como acima, o smpl não refaz a maturação; os cenários de sensibilidade.csv refazem)."]
    for alias, _, text in FLAGS[1:]:
        blocks += [f"# Sem: {text}.", f"smpl {alias} == 0 --restrict", "summary ret3m_w roa_w --simple", "smpl full"]
    blocks += ["# v11.4: macro_fca é o macrossetor do FCA vigente na data de formação (macro_sector é o do cadastro atual). Para efeitos de",
               "# setor só com a informação da data, use macro_fca no lugar de macro_sector.",
               "# v11.4: os cenários que acrescentam linhas (deslistagem a -30% e -100%; limites inferior e superior das subscrições suspensas do",
               "# E10) estão em cenarios_linhas_adicionais.csv, fora de base_gretl.csv, com os nomes de base_principal (o nome no Gretl de cada",
               "# coluna está em dicionario.csv, gretl_name). O retorno dessas linhas é a hipótese do cenário, sem winsorização; as regressoras",
               "# estão winsorizadas com os limites desta base. Para estimar um cenário, renomeie as colunas e junte as linhas às desta base."]
    tail = "# Estimação por janela expansiva: na data t, use só linhas com ret_known_date <= data de formação de t\n"
    t = swap(t, tail, "\n".join(blocks) + "\n" + tail)
    DST.write_text(t, "utf8")
    if OUT.parent.exists():
        OUT.write_text(t, "utf8")
    print("ok", DST.relative_to(ROOT), OUT.relative_to(ROOT) if OUT.parent.exists() else "(entrega ainda não existe)")


if __name__ == "__main__":
    main()
