"""Script do Gretl da v12.3: o da v12.2, com as contagens e os filtros das marcas novas da capitalização.

Executar da raiz: python data/audits/didatico_v12_3_20261018/gerar_abrir_no_gretl_v12_3.py
Saída: abrir_no_gretl_v12_3.inp nesta pasta e a cópia abrir_no_gretl.inp na entrega v12.3. Mudanças em relação ao da v12.2
(data/audits/didatico_v12_2_20261017/abrir_no_gretl_v12_2.inp):
- cabeçalho;
- depois das contagens da v12.2: linhas com o valor das ON pela razão de direitos econômicos (cap_econ_rights) e com quantidade corrigida
  por potência de 10 (cap_fixed), e linhas com B/M nulo por patrimônio <= 0 no conjunto ampliado;
- filtros de sensibilidade: sem direitos econômicos e sem capitalização corrigida (o smpl não refaz winsorização nem maturação).
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v12_2_20261017/abrir_no_gretl_v12_2.inp"
DST = ROOT / "data/audits/didatico_v12_3_20261018/abrir_no_gretl_v12_3.inp"
OUT = ROOT / "data/exports/mestrado_didatico_v12_3_20261018/abrir_no_gretl.inp"


def swap(text, old, new):
    if text.count(old) != 1:
        raise ValueError("trecho não encontrado uma vez: " + old[:70])
    return text.replace(old, new, 1)


def main():
    text = SRC.read_text("utf8")
    text = swap(text, "# Executar a partir da pasta desta entrega (base v12.2: a v12.1 com as correções de eventos propagadas ao momento e aos betas, a\n"
                      "# capitalização da Copel corrigida e a contagem ex ante de formações anteriores); não estima regressão.",
                "# Executar a partir da pasta desta entrega (base v12.3: a v12.2 com a capitalização corrigida do FF3, o B/M nulo com patrimônio\n"
                "# <= 0 e o setor por predominância dos emissores sem setor principal); não estima regressão.")
    anchor = r'printf "SIGNAL_ADJUSTED_ROWS=%.0f\nCAP_AFTER_DOCUMENT_ROWS=%.0f\nPRIOR_ELIGIBLE_BELOW_8_ROWS=%.0f\n", signal_adj_rows, cap_after_doc_rows, short_ex_ante_rows'
    block = [anchor,
             "# v12.3: valor das ON pela razão de direitos econômicos (Gol, Azul, Track & Field), quantidade corrigida por potência de 10 e",
             "# B/M nulo por patrimônio menor ou igual a zero (convenção de Fama-French).",
             "scalar cap_econ_rows = sum(cap_econ_rights)", "scalar cap_fixed_rows = sum(cap_fixed)",
             "scalar cap_restricted_rows = sum(cap_restricted)", "scalar event_no_alert_rows = sum(event_no_alert)",
             "scalar bm_missing_rows = sum(ok(ln_me) && missing(bm_w))  # valor de mercado sem B/M: patrimônio <= 0",
             r'printf "CAP_ECONOMIC_RIGHTS_ROWS=%.0f\nCAP_FIXED_ROWS=%.0f\nLN_ME_WITHOUT_BM_ROWS=%.0f\n", cap_econ_rows, cap_fixed_rows, bm_missing_rows',
             r'printf "CAP_RESTRICTED_ROWS=%.0f\nEVENT_NO_ALERT_ROWS=%.0f\n", cap_restricted_rows, event_no_alert_rows']
    text = swap(text, anchor, "\n".join(block))
    anchor = "# v12.2: sem as linhas com sinal de mercado ajustado (cenário sem_sinal_mercado_ajustado)."
    filters = ["# v12.3: sem as linhas com o valor das ON pela razão de direitos econômicos (cenário sem_direitos_economicos).",
               "smpl cap_econ_rights == 0 --restrict", "summary ret3m_w roa_w --simple", "smpl full",
               "# v12.3: sem as linhas com quantidade de ações corrigida (cenário sem_capitalizacao_corrigida).",
               "smpl cap_fixed == 0 --restrict", "summary ret3m_w roa_w --simple", "smpl full",
               "# v12.3: sem as linhas com evento societário sem alerta de comparabilidade (cenário sem_evento_societario_sem_alerta).",
               "smpl event_no_alert == 0 --restrict", "summary ret3m_w roa_w --simple", "smpl full", anchor]
    text = swap(text, anchor, "\n".join(filters))
    DST.write_text(text, encoding="utf8")
    OUT.write_text(text, encoding="utf8")
    print("ok", DST.relative_to(ROOT), OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
