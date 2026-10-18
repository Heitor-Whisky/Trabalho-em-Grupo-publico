"""Script do Gretl da v12.4: o da v12.3, com as contagens e o filtro das marcas novas (preço bruto, pontas pela B3, meses do antecessor).

Executar da raiz: python data/audits/didatico_v12_4_20261018/gerar_abrir_no_gretl_v12_4.py
Saída: abrir_no_gretl_v12_4.inp nesta pasta e a cópia abrir_no_gretl.inp na entrega v12.4.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v12_3_20261018/abrir_no_gretl_v12_3.inp"
DST = ROOT / "data/audits/didatico_v12_4_20261018/abrir_no_gretl_v12_4.inp"
OUT = ROOT / "data/exports/mestrado_didatico_v12_4_20261018/abrir_no_gretl.inp"


def swap(text, old, new):
    if text.count(old) != 1:
        raise ValueError("trecho não encontrado uma vez: " + old[:70])
    return text.replace(old, new, 1)


def main():
    text = SRC.read_text("utf8")
    text = swap(text, "# Executar a partir da pasta desta entrega (base v12.3: a v12.2 com a capitalização corrigida do FF3, o B/M nulo com patrimônio\n"
                      "# <= 0 e o setor por predominância dos emissores sem setor principal); não estima regressão.",
                "# Executar a partir da pasta desta entrega (base v12.4: a v12.3 com as pontas comprovadas pela B3, os sinais só com janelas já\n"
                "# encerradas, as sucessões no beta, as units na capitalização e a marca de preço bruto); não estima regressão.")
    anchor = r'printf "CAP_RESTRICTED_ROWS=%.0f\nEVENT_NO_ALERT_ROWS=%.0f\n", cap_restricted_rows, event_no_alert_rows'
    block = [anchor, "# v12.4: preço bruto abaixo de R$ 1 pela COTAHIST, pontas comprovadas pela B3 e meses do antecessor no beta.",
             "scalar raw_price_rows = sum(raw_price_lt_1)", "scalar b3_endpoint_rows = sum(entry_b3_trade || exit_b3_trade)",
             "scalar pred_beta_rows = sum(beta_months_pred > 0)",
             r'printf "RAW_PRICE_BELOW_1_ROWS=%.0f\nB3_PROVEN_ENDPOINT_ROWS=%.0f\nPREDECESSOR_BETA_ROWS=%.0f\n", raw_price_rows, b3_endpoint_rows, pred_beta_rows']
    text = swap(text, anchor, "\n".join(block))
    anchor = "# v12.3: sem as linhas com o valor das ON pela razão de direitos econômicos (cenário sem_direitos_economicos)."
    filters = ["# v12.4: sem papéis de centavos pelo fechamento bruto da COTAHIST (cenário sem_preco_bruto_abaixo_1).",
               "smpl raw_price_lt_1 == 0 --restrict", "summary ret3m_w roa_w --simple", "smpl full", anchor]
    text = swap(text, anchor, "\n".join(filters))
    DST.write_text(text, encoding="utf8")
    OUT.write_text(text, encoding="utf8")
    print("ok", DST.relative_to(ROOT), OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
