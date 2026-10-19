"""Script do Gretl da v14: o da v13 (mesmas variáveis e filtros), com o cabeçalho da v14 e as marcas novas.

Executar da raiz, depois da base v14: python data/audits/didatico_v14_20261019/gerar_abrir_no_gretl_v14.py
Muda em relação ao da v13:
- cabeçalho: o que a base v14 é;
- a nota sobre a maturação nos filtros smpl (a base principal da v14 não tem regra de maturação; o cenário com_maturacao_4 está em
  sensibilidade.csv);
- bloco v14 antes dos modelos: contagem e filtro sem cada marca nova (liq_fallback, short_listing, prior_assets_indiv, restricted_ctx).
Saída: abrir_no_gretl_v14.inp nesta pasta e a cópia abrir_no_gretl.inp na entrega v14.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v13_20261018/abrir_no_gretl_v13.inp"
DST = ROOT / "data/audits/didatico_v14_20261019/abrir_no_gretl_v14.inp"
OUT = ROOT / "data/exports/mestrado_didatico_v14_20261019/abrir_no_gretl.inp"
REPLACE = [
    ("# Executar a partir da pasta desta entrega (base v13: a v12.4 sobre o painel contábil v13, com FCO, lucro, ROA e crescimento\n"
     "# recuperados por evidência documental, e as barras mensais dos sinais comprovadas pela B3); não estima regressão.",
     "# Executar a partir da pasta desta entrega (base v14: a v13 sem a regra de maturação, com o nível flexível da liquidez quando nenhum\n"
     "# papel passa na regra da v13, JSL pela série B3 e as hipóteses marcadas de escopo do ativo anterior e de contexto restrito);\n"
     "# não estima regressão."),
    ("# Os filtros smpl ... --restrict só retiram as linhas marcadas e NÃO refazem a maturação (quatro observações anteriores utilizáveis);\n"
     "# os cenários de sensibilidade.csv refazem a maturação e por isso têm menos linhas. Para reproduzir um cenário use sensibilidade.csv.",
     "# Os filtros smpl ... --restrict só retiram as linhas marcadas. A base principal da v14 não tem regra de maturação (o cenário\n"
     "# com_maturacao_4 de sensibilidade.csv a refaz). Para reproduzir um cenário use sensibilidade.csv."),
]
ANCHOR = "# Modelo básico e ampliado; a amostra comum aos dois é complete_expanded == 1.\n"
V14 = """# v14: marcas da avaliação dos gaps (não excluem linhas; cada uma tem o cenário em sensibilidade.csv).
# liq_fallback: papel escolhido pelo nível flexível da liquidez (presença de 0,90 ou 6 meses de listagem; cenário liquidez_v13 sem elas);
# short_listing: parte das anteriores com menos de um ano de listagem (sem_historico_curto); prior_assets_indiv: ativo médio com o saldo
# individual do ano anterior (sem_ativo_anterior_individual); restricted_ctx: rota antes bloqueada por linha restrita do mesmo período
# (sem_contexto_restrito_superado).
scalar liq_fallback_rows = sum(liq_fallback)
scalar short_listing_rows = sum(short_listing)
scalar prior_assets_indiv_rows = sum(prior_assets_indiv)
scalar restricted_ctx_rows = sum(restricted_ctx)
printf "LIQUIDITY_FALLBACK_ROWS=%.0f\\nSHORT_LISTING_ROWS=%.0f\\nPRIOR_ASSETS_INDIVIDUAL_ROWS=%.0f\\nRESTRICTED_CONTEXT_ROWS=%.0f\\n", liq_fallback_rows, short_listing_rows, prior_assets_indiv_rows, restricted_ctx_rows
smpl liq_fallback == 0 --restrict
summary ret3m_w roa_w --simple
smpl full
smpl prior_assets_indiv == 0 --restrict
summary ret3m_w roa_w --simple
smpl full
smpl restricted_ctx == 0 --restrict
summary ret3m_w roa_w --simple
smpl full
"""


def main():
    text = SRC.read_text("utf8").replace("\r\n", "\n")
    for old, new in REPLACE:
        if text.count(old) != 1:
            raise ValueError("trecho do script da v13 não encontrado: " + old[:60])
        text = text.replace(old, new, 1)
    if text.count(ANCHOR) != 1:
        raise ValueError("bloco dos modelos não encontrado")
    text = text.replace(ANCHOR, V14 + ANCHOR, 1)
    for path in (DST, OUT):
        path.write_text(text, encoding="utf8", newline="\n")
    print(DST, OUT)


if __name__ == "__main__":
    main()
