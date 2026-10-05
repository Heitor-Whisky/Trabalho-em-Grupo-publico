"""Verificação adversarial do E01 (JFEN3): recalcula a winsorização da data 30/06/2026 só com a correção do E01
e grava verificacao.json na pasta de evidências. Rodar da raiz do projeto."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
import polars as pl

RAIZ = Path.cwd()
PASTA = RAIZ / "data/audits/revisao_v11_20261004/evidencias/E01_jfen3_grupamento"
BASE = RAIZ / "data/exports/mestrado_didatico_v9_20261003/base_principal.parquet"
COLS = ["return_future_pct", "excess_return_pct", "return_volume_first_pct", "excess_rf_pct"]
R = 2.15 * 0.2 / 0.69 - 1
IBOV = 8.533452929424712
CDI = 3.375909479917971
NOVO = {"return_future_pct": R * 100, "return_volume_first_pct": R * 100,
        "excess_return_pct": R * 100 - IBOV, "excess_rf_pct": R * 100 - CDI}


def br(x: float, n: int = 6) -> str:
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def winsor_e01_isolado() -> tuple[list[dict], list[dict], int, float]:
    b = (pl.scan_parquet(BASE).filter(pl.col("signal_date") == pl.datetime(2026, 6, 30))
         .select(["company_id", "ticker"] + COLS + [c + s for c in COLS for s in ("_winsor", "_winsor_w25")])
         .collect().to_pandas())
    m = b.company_id.eq("BR_CVM_007811")
    reprod = 0.0
    for c in COLS:
        for s, (lo, hi) in [("_winsor", (0.01, 0.99)), ("_winsor_w25", (0.025, 0.975))]:
            a, z = b[c].quantile([lo, hi])
            reprod = max(reprod, float((b[c].clip(a, z) - b[c + s]).abs().max()))
    n = b.copy()
    for c, v in NOVO.items():
        n.loc[m, c] = v
    limites, linhas = [], []
    for c in COLS:
        for s, (lo, hi) in [("_winsor", (0.01, 0.99)), ("_winsor_w25", (0.025, 0.975))]:
            a0, z0 = b[c].quantile([lo, hi])
            a, z = n[c].quantile([lo, hi])
            w = n[c].clip(a, z)
            ch = (w - b[c + s]).abs() > 1e-9
            limites.append({"coluna": c + s, "limite_inferior_v9": round(a0, 6), "limite_superior_v9": round(z0, 6),
                            "limite_inferior_e01": round(a, 6), "limite_superior_e01": round(z, 6),
                            "jfen3_v9": round(float(b.loc[m, c + s].iloc[0]), 6), "jfen3_e01": round(float(w[m].iloc[0]), 6),
                            "outras_linhas_alteradas": int((ch & ~m).sum())})
            for i in b.index[ch & ~m]:
                linhas.append({"coluna": c + s, "ticker": b.loc[i, "ticker"], "company_id": b.loc[i, "company_id"],
                               "v9": round(float(b.loc[i, c + s]), 6), "so_com_e01": round(float(w[i]), 6)})
    return limites, linhas, len(b), reprod


def main() -> None:
    limites, linhas, n_data, reprod = winsor_e01_isolado()
    itens = [
        {"id": "E01-1", "veredito": "confirmado", "decisao_final": "corrigir", "valor_final": "return_future_pct = -37,681159 %",
         "motivo": ("Fonte primária conferida: 16 arquivos com sha256 e tamanho iguais aos do fontes.json, todos PDF reais. A ata da AGE de "
                    "17/08/2026 (entrega IPE 17/08) e o Fato Relevante de 18/08/2026 (entrega IPE 18/08) dizem: grupamento 5:1; "
                    "12.802.745 -> 2.560.549 ações (divisão exata); prazo de ajuste até 17/09/2026; negociação grupada depois do prazo. "
                    "Mecânica: a B3 (eventos_acoes) traz GRUPAMENTO, fator 0,2, aprovado em 17/08/2026, data com 17/09/2026. Na COTAHIST, "
                    "em 18/09/2026, o dist_number passa de 61 para 62, a marca é 'ON  EG' e o quote_factor fica 1 nos 64 pregões. "
                    "Recálculo independente: 2,15 x 0,2 / 0,69 - 1 = -37,681159 %. A série B3 dá 2,15 / 3,45 - 1 = -37,681159 %, e "
                    "exp(soma dos 63 log-retornos diários) - 1 também. Não há provento em dinheiro na janela (o último é de 30/04/2014). "
                    "O resíduo do dia ex (2,35 -> 1,60) é coerente com o fator: sem ele, a alta seria de +581 % até 23/09 (0,47 -> 3,20); "
                    "com ele, de +36 %. Tempo: os documentos são anteriores à saída, e o retorno fica conhecido em 30/09/2026. Nada muda "
                    "na formação de 30/06/2026. O plano (PLANO_V11, item 3) prevê 'JFEN3 substituída depois da fonte primária'. "
                    "Ressalva: a ata deixa a data da negociação grupada para um fato relevante futuro, e esse documento não existe no "
                    "índice IPE. A data de 18/09 vem da B3 (data com 17/09) e da COTAHIST, evidência mecânica conclusiva. Rótulo: usar "
                    "o 'corrigido_para_b3' que já existe na v9 (19 linhas), com a evidência documental em return_correction_evidence, e "
                    "não criar o rótulo 'corrigido pela via documental'.")},
        {"id": "E01-2", "veredito": "confirmado", "decisao_final": "corrigir", "valor_final": "return_volume_first_pct = -37,681159 %",
         "motivo": ("Na v9, alt_ticker = JFEN3 e alt_differs = False: o instrumento por volume é o mesmo papel, com as mesmas pontas "
                    "(01/07 e 30/09/2026) e o mesmo fator. Valor idêntico ao do E01-1.")},
        {"id": "E01-3", "veredito": "confirmado", "decisao_final": "corrigir", "valor_final": "excess_return_pct = -46,214612 %",
         "motivo": ("A convenção v9 é a diferença simples, conferida: 211,594218 - 8,533453 = 203,060765. O Ibovespa da janela é "
                    "186340 / 171689 - 1 = 8,533453 % e não muda. Valor novo: -37,681159 - 8,533453 = -46,214612 %. Também mudam as "
                    "frações: excess_return = -0,462146 e alt_excess_return_3m = -0,462146.")},
        {"id": "E01-4", "veredito": "confirmado", "decisao_final": "corrigir", "valor_final": "excess_rf_pct = -41,057069 %",
         "motivo": ("Diferença simples, como na v9 (211,594218 - 3,375909 = 208,218308). O CDI da janela (3,375909 %) não muda. "
                    "Valor novo: -37,681159 - 3,375909 = -41,057069 %. A fração excess_rf_return passa a -0,410571.")},
        {"id": "E01-5", "veredito": "confirmado", "decisao_final": "pendente",
         "valor_final": ("recalcular por último na preparação v11. Referência só com a correção do E01: _winsor da JFEN3 = "
                         "-37,681159 / -46,214612 / -37,681159 / -41,057069 (ret / exc / vol / cdi); _w25 = -37,071022 / -45,604475 / "
                         "-37,071022 / -40,446931"),
         "motivo": ("O 'pendente' está correto. Reproduzi exatamente a winsorização v9 da data 30/06/2026: 188 linhas, quantis "
                    f"pandas 1/99 e 2,5/97,5 por signal_date, diferença máxima {reprod}. Com só a correção do E01, o limite superior "
                    "1/99 de return_future_pct cai de 108,484177 para 84,631726. No w25, até o sentido do corte da JFEN3 muda: ela sai "
                    "do teto (65,429121) e é cortada no novo piso (-37,071022 > -37,681159). Esses números dependem das demais correções "
                    "v11 na mesma data (p.ex. AZEV3, cuja suspensão está no plano, e LUPA3, no E04). O plano manda recalcular a "
                    "winsorização por último, então não dá para fechar aqui.")},
        {"id": "E01-6", "veredito": "corrigido", "decisao_final": "corrigir",
         "valor_final": ("return_raw = -0,376812 (era 2,115942); return_extreme_review = False (era True); entry_adjusted_close = "
                         "entry_adjusted_3m = 3,45 e exit_adjusted_close = exit_adjusted_3m = 2,15 (base B3); return_source = 'B3 COTAHIST "
                         "close with B3 cash and share events (total return)'; price_source = b3_cotahist_total_return; return_original = "
                         "2,115942, entry_adjusted_original = 0,69, exit_adjusted_original = 2,15 e return_correction = -2,492754; "
                         "return_cross_check = corrigido_para_b3"),
         "motivo": ("O coletor não listou estas colunas, e elas decorrem mecanicamente do E01-1. return_raw é a fração do retorno. "
                    "return_extreme_review = |return_raw| > extreme_return_abs_flag (1,0), conforme estimation_preparation.py:977. Os "
                    "preços ajustados, as fontes e o registro de correção seguem a convenção v9 de correcoes_retorno.csv (ex.: AXIA3 "
                    "2013-09-30): return_correction = novo - original = -0,376812 - 2,115942 = -2,492754, igual ao diff_pp -249,275 de "
                    "divergencias_yahoo_b3.csv. Mudam também as frações em retornos_formacao e observacoes_auditadas: return_yahoo_adj(_3m) "
                    "e alt_return_yahoo_adj_3m passam a -0,376812, excess_return(_3m) e alt_excess_return_3m a -0,462146, e "
                    "excess_rf_return(_3m) a -0,410571. situacao_especial_na_janela e janela_com_alerta continuam True (BDI 08 em 64 dias).")},
        {"id": "E01-7", "veredito": "corrigido", "decisao_final": "pendente",
         "valor_final": "recalcular na preparação v11; a tabela 'winsor_outras_linhas_so_e01' traz os valores de referência",
         "motivo": ("O coletor só fala em recalcular a winsorização 'da observação'. Mas a correção do E01 muda os limites da data "
                    "30/06/2026 e, com eles, os valores winsorizados de outras linhas. Só com o E01, por coluna de retorno, mudam 2 "
                    "linhas no 1/99 (AZEV3 e TOKY3; em return_volume_first, MGLU3 e TOKY3) e 10 linhas no 2,5/97,5 (INEP3, PMAM3, CRPG5, "
                    "AZEV3, RAPT3, GFSA3, LUPA3, MGLU3, HAPV3 e TOKY3; em return_volume_first, TASA3 e AMER3 no lugar de AZEV3 e RAPT3). "
                    f"No total são {len(linhas)} células em {len({l['ticker'] for l in linhas})} linhas. Fica 'pendente' porque o valor "
                    "final depende das demais correções v11 da mesma data.")},
    ]
    lacunas = [
        ("A ata delega a data da negociação grupada a um fato relevante futuro, que não aparece no índice IPE 2026 (consultado em "
         "04/10, entrega máxima 03/10). A data de 18/09 se apoia na B3 (lastDatePrior 17/09/2026) e na COTAHIST (dist_number 61 -> 62 "
         "em 18/09). É evidência mecânica conclusiva, não lacuna."),
        "O fontes.json registra content_type 'text/html' para os PDFs. É o cabeçalho do servidor do RAD; o conteúdo foi conferido (%PDF-).",
        ("Faltaram ao coletor as colunas derivadas do E01-6 e o efeito do E01-7 sobre a winsorização das outras linhas da mesma data. "
         "Ambos foram incluídos nesta verificação."),
        ("Não há outra formação da JFEN3 afetada. A última linha em observacoes_auditadas e em base_principal é a de 30/06/2026; a de "
         "30/09/2026 não existe (janela além do corte de 01/10/2026). Também não há evento no dinheiro na janela."),
        "O leilão das frações fica fora do retorno por ação, como diz o coletor; não há data de leilão nos documentos. Isso não afeta o valor.",
        "Yahoo não recoletado (fase 4). O fator 1,0 do Yahoo vem de divergencias_yahoo_b3.csv da v9.",
    ]
    parecer = ("E01 se sustenta. A fonte primária (ata da AGE de 17/08/2026 e Fato Relevante de 18/08/2026, ambos no RAD/CVM, com "
               "sha256 conferido) e a evidência mecânica (evento B3 com fator 0,2 e data com 17/09; COTAHIST com dist_number 61 -> 62 "
               "e marca EG em 18/09; quote_factor 1) fecham o grupamento 5:1. O retorno de 01/07 a 30/09/2026 recalculado "
               "independentemente é -37,681159 % por três vias (bruta com fator, série B3 e soma dos log-retornos). Ficam confirmados "
               "return_future_pct e return_volume_first_pct = -37,681159 %, excess_return_pct = -46,214612 % e excess_rf_pct = "
               "-41,057069 %, conhecidos em 30/09/2026, sem uso de informação posterior na formação. Acrescento duas lacunas do "
               "coletor: (E01-6) return_raw, return_extreme_review, preços ajustados, fontes e registro de correção, a corrigir junto, "
               f"com o rótulo existente 'corrigido_para_b3'; (E01-7) a winsorização de outras {len({l['ticker'] for l in linhas})} linhas da "
               f"mesma data ({len(linhas)} células), que também muda. "
               "As winsorizadas ficam 'pendente', a recalcular por último.")
    out = {
        "tema": "E01_jfen3_grupamento",
        "verificador": "verificação adversarial independente (04/10/2026)",
        "itens": itens,
        "lacunas": lacunas,
        "parecer": parecer,
        "conferencias": {
            "fontes_sha256_conferidas": 16, "fontes_sha256_divergentes": 0, "fontes_nao_pdf": 0,
            "ipe_entrega": {"ata_age_17_08": "2026-08-17", "fato_relevante": "2026-08-18", "termo_nao_instalacao": "2026-08-04",
                            "fato_relevante_intencao": "2026-04-14", "documentos_societarios_em_setembro": 0},
            "retorno_cotahist_bruta_com_fator": R, "retorno_serie_b3_ajustada": 2.15 / 3.4499999999999993 - 1,
            "retorno_soma_log_b3": "−0,37681159420289867 (63 pregões de 02/07 a 30/09)",
            "precos": {"entrada_2026_07_01": 0.69, "vespera_ex_2026_09_17": 0.47, "ex_2026_09_18": 1.6, "saida_2026_09_30": 2.15,
                       "b3_entrada_ajustado": 3.45},
            "ibovespa_janela": 186340 / 171689 - 1,
            "winsor_v9_reproduzido_maxdiff": reprod, "linhas_na_data_2026_06_30": n_data,
        },
        "winsor_limites_so_e01": limites,
        "winsor_outras_linhas_so_e01": linhas,
        "insumos": {
            "COTAHIST_VISTA_2026.parquet": "36e93556bd8133036bc0e47c75f9b499b34e7b3126003ee996b88fe2f6cb8d9a",
            "series_b3.parquet (recuperadas)": "2488527cb4c8b29664d064271ca8f23a2791977cb05d93cde75f3fe3c056860b",
            "eventos_acoes.parquet (recuperadas)": "67f3d0fdb16ff863c4763e19d38dd2c8a2a7f64be7b223bc780fbbab6b6da539",
            "eventos_dinheiro.parquet (recuperadas)": "48e8c34c158991f52bfa9fbe073a7c1685ade52dad5d5c9af5167b0e50b0f70f",
            "base_principal.parquet v9": "564fd5699cdf7a92f6fdc122d0ffb98bbf0e6c620c9de9723417bd4e86e82b9f",
            "retornos_formacao.parquet v9": "ef64e15c72a16731b428e3b4986240c624f0a03077ed7bae0dbd0321736f5b73",
            "observacoes_auditadas.parquet v9": "92f5b3dc26380e9fd129ac86b482eac021e07e72c44387bf12b1a844f505a1e8",
        },
    }
    (PASTA / "verificacao.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ok", len(linhas), reprod)


if __name__ == "__main__":
    main()
