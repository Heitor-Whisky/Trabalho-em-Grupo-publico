# -*- coding: utf-8 -*-
"""E10 - resultado.json a partir de reconstrucoes.csv, das tabelas de eventos e dos casos citados pelo E09 (Azul).

Executar da raiz do projeto, depois de decidir.py:
    python data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/gerar_resultado.py
"""
import datetime as dt
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
PASTA = Path(__file__).resolve().parent
TAB = PASTA / "tabelas"
REL = str(PASTA.relative_to(ROOT)).replace("\\", "/")
E09 = "data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul"


def pct(x, k=2):
    return "NA" if x is None else f"{100 * x:.{k}f}%".replace(".", ",")


def br(x, k=6):
    return f"{x:.{k}g}".replace(".", ",")


def main():
    R = pl.read_csv(PASTA / "reconstrucoes.csv", try_parse_dates=True, infer_schema_length=None)
    E = pl.read_parquet(TAB / "eventos_reconstrucao.parquet")
    P = pl.read_csv(TAB / "proporcoes_avisos.csv", infer_schema_length=0)
    pmap = {(r["company_id"], r["data_ex"]): r for r in P.iter_rows(named=True)}
    fontes = {r["arquivo"]: r for r in json.loads((PASTA / "fontes.json").read_text("utf8"))}
    itens = []
    for r in R.iter_rows(named=True):
        ev = E.filter((pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == r["formation_date"]))
        partes = []
        evid = []
        flags = []
        for e in ev.iter_rows(named=True):
            p = pmap.get((e["company_id"], str(e["data_ex"])))
            s = f"dia ex {e['data_ex']} (marca {e['ex_marks'] or '-'}, {e['break_reason'] or 'sem quebra'})"
            if e["direito_ticker"]:
                s += (f"; direito {e['direito_ticker']} ({e['direito_spec']}) negociou de {e['direito_d0']} a {e['direito_d1']}"
                      + (f", último fechamento até a saída R$ {br(e['direito_preco_unit'], 6)} em {e['direito_data_preco']}" if e["direito_preco_unit"] is not None else ", sem negócio até a saída"))
            else:
                s += "; nenhum direito negociou na COTAHIST"
            if e["proporcao_conhecida"]:
                s += f"; {br(e['percentual_usado'] / 100, 10)} direito(s) por ação ({'registro B3' if e['proporcao_fonte'] == 'registro_b3' else 'aviso'})"
            if e["tick_x_prop_sobre_vespera"] is not None:
                s += f"; um tique x proporção = {pct(e['tick_x_prop_sobre_vespera'])} da véspera (ruído p95 {pct(e['ruido_p95'])})"
            if e["yahoo_tratamento"]:
                s += f"; Yahoo no dia ex: {e['yahoo_tratamento'].replace('yahoo_', '').replace('_', ' ')}"
                if e["yahoo_tratamento"] == "yahoo_fator_teorico":
                    s += f" (log {br(e['yahoo_log_fator_ex'], 4)})"
            partes.append(s)
            if e["direito_fonte"]:
                evid.append(f"data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{e['data_ex'].year}.parquet: {e['direito_ticker']} {e['direito_isin']} ({e['direito_fonte']})")
            if e["proporcao_fonte"] == "registro_b3" and e["b3_arquivo"]:
                evid.append(f"{e['b3_arquivo']} (sha256 {e['b3_arquivo_sha256'][:16]}…): SUBSCRICAO {br(e['percentual_usado'], 10)}% a R$ {e['b3_preco_subscricao']}, data com {e['b3_data_com']}")
            if p and p.get("documento") and p["status"] == "confirmado":
                doc = p["documento"]
                rel = doc.replace(REL + "/", "")
                f = fontes.get(rel)
                evid.append(f"{doc} (sha256 {(p.get('sha256') or '')[:16]}…, entregue {p.get('data_entrega') or (f or {}).get('data_disponibilidade')}"
                            + (f", {f['url'][:110]}…" if f else "") + f"): \"{(p.get('trecho') or '')[:240]}\"")
            if e["direito_em_preco_minimo"]:
                flags.append(f"{e['direito_ticker']} no preço mínimo (um tique) na data usada")
            if e["objeto_nao_acionario"]:
                flags.append("direito a título não acionário")
            if p and p.get("metodo") and "manual" in p["metodo"] and ";" in p["metodo"]:
                flags.append(p["metodo"].split(";", 1)[1].strip())
        evid.append(f"série B3 {r['provider_symbol'].replace('.SA', '.B3')}: data/research/serie_b3_{'recuperadas_20261003' if 'recuperadas' in r['evidencia'] else '20261002'}/series_b3.parquet")
        if (r["entry_volume"] or 0) == 0 or (r["exit_volume"] or 0) == 0:
            flags.append("sem negócio do papel numa ponta (volume B3 zero): a regra de ponta observada da formação continua valendo")
        if r["banda_um_tick_pp"] is not None and r["banda_um_tick_pp"] > 1 and r["decisao"] == "corrigir":
            flags.append(f"banda de um tique do direito = {br(r['banda_um_tick_pp'], 3)} pp no retorno da janela")
        v9 = r["return_v9"]
        if r["decisao"] == "corrigir":
            vp = f"{pct(r['retorno_reconstruido'], 4)} (entrada {br(r['entry_adjusted'], 8)}, saída ajustada {br(r['exit_adjusted'], 8)}; conhecido em {r['exit']})"
        elif r["decisao"] == "manter":
            vp = (f"{pct(v9, 4)} (mantido com alerta: direito no piso; limite superior com o direito a um tique: {pct(r['retorno_reconstruido'], 4)})" if r["direito_no_piso"] and r["retorno_reconstruido"] is not None
                  else f"{pct(v9, 4)} (mantido; reconstruído pelo preço observado: {pct(r['retorno_reconstruido'], 4)})" if r["retorno_reconstruido"] is not None
                  else f"{pct(v9, 4)} (mantido com alerta: o Yahoo não ajusta e não há preço observado utilizável; equivale a tratar o direito como sem valor)")
        elif r["direito_no_piso"] and r["retorno_reconstruido"] is not None:
            vp = (f"NA: janela suspensa como quebra de ajuste; com o direito no preço mínimo o retorno fica entre {pct(r['retorno_sem_direito'], 4)} "
                  f"(direito sem valor) e {pct(r['retorno_reconstruido'], 4)} (direito a um tique, limite superior; sensibilidade)")
        else:
            vp = "NA: janela suspensa como quebra de ajuste (subscrição sem preço observado utilizável do direito ou sem proporção documentada)"
        achado = (f"Janela {r['entry']} a {r['exit']} ({r['provider_symbol']}, fonte v9 {r['fonte_v9']}, status {r['return_status_v9']}). "
                  + " | ".join(partes)
                  + f". Retorno só com preço e proventos: {pct(r['retorno_sem_direito'], 4)}; com o direito pelo preço observado: {pct(r['retorno_reconstruido'], 4)}."
                  + (f" Outras quebras na janela: {r['outras_quebras']}." if r["outras_quebras"] else ""))
        obs = r["motivo"] + (" || " + "; ".join(dict.fromkeys(flags)) if flags else "") + f" || ramo: {r['ramo']}; efeito na base v9: {'sim' if r['efeito_na_base'] else 'não (excluída por outro motivo)'}"
        crit = r["ramo"] in ("b3_quebra_reconstruida", "yahoo_reconstruida_corrigir", "yahoo_reconstruida_manter")
        if r["ramo"] == "yahoo_reconstruida_so_b3_confirma_v9":
            flags.append("confirma a v9 pela proporção do registro B3; aviso não localizado (critério documental não atendido)")
        if r["direito_no_piso"] and r["decisao"] == "manter" and r["retorno_reconstruido"] is not None:
            flags.append(f"sensibilidade (limite superior, direito a um tique): {pct(r['retorno_reconstruido'], 4)}")
        itens.append({"id": f"E10-{r['ticker']}-{r['formation_date']}", "empresa": r["name"], "company_id": r["company_id"], "ticker": r["ticker"],
                      "data_formacao": str(r["formation_date"]), "achado": achado, "decisao": r["decisao"],
                      "valor_original": (pct(v9, 4) if v9 is not None else f"NA ({r['return_status_v9']})") + f"; fora/dentro da base v9: {'incluída' if r['included_main_v9'] else 'excluída'}",
                      "valor_proposto": vp, "data_disponibilidade_evidencia": str(r["data_disponibilidade_evidencia"]) if r["data_disponibilidade_evidencia"] else None,
                      "evidencias": list(dict.fromkeys(evid)), "criterio_fechamento_atendido": crit, "observacao": obs})

    # Casos citados pelo E09 que não são janelas com instrumento na v9 (dependem da sucessão proposta pelo E09)
    azul_ret = (23.2 / 150000 + 9.0 * 0.0189286535145 / 150000) / 0.000231 - 1
    itens.append({
        "id": "E10-AZUL-2026-03-31", "empresa": "AZUL S.A.", "company_id": "BR_CVM_024112", "ticker": "AZUL53->AZUL3", "data_formacao": "2026-03-31",
        "achado": ("Janela 01/04 a 30/06/2026, sem instrumento na v9 (no_instrument); entra só pela cadeia AZUL53->AZUL3 proposta pelo E09 (grupamento "
                   "150.000:1 coberto pela B3). Subscrição: direito de preferência aos Bônus de Subscrição Adicionais (série 4), ex em 27/05/2026 "
                   "(AZUL3 'ON ES N2', dist_number 101->102). O fato relevante de 21/05/2026 dá 1,89286535145% do capital em bônus, a R$ 0,000001, "
                   "proporcionalmente às participações dos acionistas não sujeitos ao Plano do Chapter 11. AZUL18 (DIR, fator 1) negociou 14 pregões, de 27/05 "
                   "a 23/06/2026; último fechamento R$ 9,00 (1 negócio). Valor por ação AZUL3: 9,00 x 0,0189286535145 = R$ 0,1704 (0,77% da véspera, "
                   "R$ 22,20); um tique x proporção = 0,0009% da véspera. Entrada AZUL53 R$ 0,000231 (01/04/2026); saída AZUL3 R$ 23,20 / 150.000 por ação "
                   f"original; retorno só de preço -33,0447% (E09); com o direito pelo preço observado {pct(azul_ret, 4)}."),
        "decisao": "corrigir", "valor_original": "NA (no_instrument na v9; E09 propôs suspender até o E10)",
        "valor_proposto": f"{pct(azul_ret, 4)}, condicionado à adoção da cadeia AZUL53->AZUL3 do E09 (diferença de +0,49 pp sobre o retorno só de preço)",
        "data_disponibilidade_evidencia": "2026-06-23",
        "evidencias": [f"{E09}/fontes/CVM_AZUL_2026-05-21_FR_entrega_bonus.pdf (sha256 922f837615df9a5f…, 21/05/2026): 'Percentual em relação ao capital social ... 1,89286535145%'; preferência de 27/05 a 26/06/2026",
                       "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2026.parquet: AZUL18 BRAZULD05M14 23/06/2026 (COTAHIST_A2026.ZIP:211669); AZUL3 30/06/2026 (linha 220281); AZUL53 01/04/2026 (linha 111681)",
                       f"{E09}/retornos_cadeias.csv; {E09}/direitos_e_bonus_cotahist.csv"],
        "criterio_fechamento_atendido": True,
        "observacao": ("O direito é a bônus (não a ações), e os acionistas sujeitos ao Plano do Chapter 11 não o receberam; a reconstrução vale para o "
                       "acionista elegível. O último negócio do AZUL18 foi de 100 direitos. A decisão de instrumento é do E09.")})
    itens.append({
        "id": "E10-AZUL-2025-12-31", "empresa": "AZUL S.A.", "company_id": "BR_CVM_024112", "ticker": "AZUL54->AZUL53", "data_formacao": "2025-12-31",
        "achado": ("Janela 02/01 a 31/03/2026, sem instrumento na v9; entraria pela cadeia AZUL54->AZUL53 do E09 (conversão 75 ON por PN e grupamento 75:1). "
                   "Direitos de preferência aos três bônus de subscrição (ex 23/02/2026): AZUL12, AZUL14 e AZUL16 (DIR, fator de cotação 1.000.000) negociaram 20 "
                   "pregões, de 23/02 a 20/03/2026, a preços de R$ 0,00000011 a R$ 0,00028 por direito. O fato relevante de 19/02/2026 dá só as quantidades "
                   "máximas de ações de cada série (4.862.260.835.197; 1.231.164.424.677; 1.215.565.208.799) e a preferência 'na proporção da participação', sem "
                   "direitos por ação, sem o total de ações na data de corte (20/02/2026) e sem ligar cada código AZUL12/14/16 a uma série."),
        "decisao": "suspender", "valor_original": "NA (no_instrument na v9; E09 propôs suspender até o E10)",
        "valor_proposto": "NA: continua suspensa (proporção por ação não documentada; retorno só de preço -99,7457% como sensibilidade, E09)",
        "data_disponibilidade_evidencia": "2026-02-19",
        "evidencias": [f"{E09}/fontes/CVM_AZUL_2026-02-19_FR_bonus_subscricao.pdf (sha256 ac923a5f44d0ccf9…)", f"{E09}/direitos_e_bonus_cotahist.csv"],
        "criterio_fechamento_atendido": False,
        "observacao": "Fecharia com a ata do conselho de 19/02/2026 (quantidade de bônus por ação de cada série) e o aviso da B3 com os códigos; não baixados nesta tarefa."})

    n = lambda f: R.filter(f).height  # noqa: E731
    gol = R.filter((pl.col("company_id") == "BR_CVM_019569") & (pl.col("formation_date") == dt.date(2025, 3, 31))).row(0, named=True)
    lupa = R.filter((pl.col("company_id") == "BR_CVM_020060") & (pl.col("formation_date") == dt.date(2014, 6, 30))).row(0, named=True)
    top = (R.filter((pl.col("decisao") == "corrigir") & pl.col("dif_pp").is_not_null()).with_columns(pl.col("dif_pp").abs().alias("_a"))
           .sort("_a", descending=True).head(3).iter_rows(named=True))
    # eventos com direito negociado em janelas que importam e proporção sem documento
    J = R.select("company_id", "formation_date", "efeito_na_base")
    sem_doc = (E.join(J, on=["company_id", "formation_date"]).filter(pl.col("efeito_na_base") & pl.col("direito_observado"))
               .join(P.select("company_id", pl.col("data_ex").str.to_date(), "status"), on=["company_id", "data_ex"], how="left")
               .filter(pl.col("status").is_null() | (pl.col("status") != "confirmado")))
    sem_doc_txt = "; ".join(f"{x['source_ticker']} {x['data_ex']} ({x['status'] or 'sem candidato no IPE'})" for x in sem_doc.sort("source_ticker", "data_ex").iter_rows(named=True))
    inc = pl.col("included_main_v9")
    so = pl.col("excluida_so_por_retorno")
    resumo = (
        f"Universo: {R.height} janelas da formação v9 com subscrição em (entrada, saída] ({E.height} eventos: quebras da série B3 com marca S, "
        f"registros SUBSCRICAO/PRIORIDADE do suplemento B3 e a GOL 31/03/2025; 2 marcas S sem mudança do número de distribuição descartadas). "
        f"Em {n(pl.col('fonte_v9') == 'b3')} a v9 usava a série B3 (janela fora por quebra de ajuste ou sem fechamento na ponta) e em {n(pl.col('fonte_v9') == 'yahoo')} o Yahoo. "
        f"Achado central: no dia ex o Yahoo aplica fator teórico em {E.filter(pl.col('yahoo_tratamento') == 'yahoo_fator_teorico').height} eventos e nenhum ajuste em "
        f"{E.filter(pl.col('yahoo_tratamento') == 'yahoo_sem_ajuste').height}. Um direito equivale a uma ação nova (preço do direito / (ação - subscrição) ~ 1 nos casos no dinheiro). "
        f"Proporções: {P.filter(pl.col('status') == 'confirmado').height} confirmadas em avisos/atas/fatos relevantes do RAD-CVM ({len([1 for f in fontes if 'aviso_' in f])} documentos baixados, "
        f"sha256 em fontes.json). Decisões: corrigir {n(pl.col('decisao') == 'corrigir')} (das quais {n((pl.col('decisao') == 'corrigir') & inc)} incluídas na v9 mudam de valor e "
        f"{n((pl.col('decisao') == 'corrigir') & ~inc & so & (pl.col('entry_volume') > 0) & (pl.col('exit_volume') > 0))} hoje fora só por retorno passam a ter retorno, "
        f"mais {n((pl.col('decisao') == 'corrigir') & ~inc & so & ((pl.col('entry_volume') == 0) | (pl.col('exit_volume') == 0)))} pendente de ponta sem negócio), manter {n(pl.col('decisao') == 'manter')} "
        f"({n((pl.col('decisao') == 'manter') & pl.col('ramo').str.contains('reconstruida'))} confirmadas pela reconstrução e {n(pl.col('ramo').str.contains('alerta'))} com alerta), suspender {n(pl.col('decisao') == 'suspender')} "
        f"(das quais {n((pl.col('decisao') == 'suspender') & inc)} saem da base v9: Yahoo com fator teórico e sem preço observado utilizável). "
        f"Direito no piso (preço mínimo e banda de um tique > 1 pp) conta como sem preço observado: {n(pl.col('direito_no_piso'))} janelas. "
        f"Nenhum registro PRIORIDADE SUBS do suplemento B3 cai numa janela. "
        f"GOL 31/03/2025: {gol['decisao']}; o GOLL2 fechou no preço mínimo (um tique, R$ 0,01 por lote de 1.000) em 30/06/2025, com 2.861,32 direitos por PN, e o retorno "
        f"fica entre {pct(gol['retorno_sem_direito'], 2)} (direito sem valor) e {pct(gol['retorno_reconstruido'], 2)} (direito a um tique): banda de {br(gol['banda_um_tick_pp'], 3)} pp, cotação censurada. "
        f"LUPA3 30/06/2014: {lupa['decisao']} (um tique do LUPA1 x 33,50 = 56,8% da véspera), como no E04. "
        "Maiores correções: " + "; ".join(f"{x['ticker']} {x['formation_date']} ({pct(x['return_v9'], 2)} -> {pct(x['retorno_reconstruido'], 2)})" for x in top) + ".")
    regra = ("(1) Subscrição na janela = quebra da série B3 com marca ex S (ou registro de subscrição do suplemento B3) no primeiro pregão depois da data com, "
             "em (entrada, saída]. (2) O acionista vende os direitos: valor = direitos por ação antiga (percentual do aviso / 100; 1 direito = 1 título novo) x "
             "fechamento OBSERVADO do direito na COTAHIST no último pregão do direito até a saída da janela (se o direito ainda negocia na saída, usa-se o "
             "fechamento da saída; nunca o preço teórico nem um preço posterior à saída). Retorno = (fechamento bruto de saída x ações acumuladas + proventos B3 "
             "da janela + valor dos direitos) / fechamento bruto de entrada - 1. (3) Só se reconstrói se: o direito negociou até a saída e o preço usado não está no piso (preço mínimo de negociação, com um tique x proporção pesando mais de 1 pp na janela: cotação censurada); a proporção está no aviso, "
             "fato relevante ou ata do RAD-CVM (o registro B3 sozinho não basta para corrigir); um tique do direito x proporção / fechamento da véspera <= p95 do "
             "|retorno anormal| diário do papel nos 250 pregões anteriores (regra iii do E04); e não há outra quebra sem valor na janela. (4) Série B3 (janela fora): "
             "reconstruível -> corrigir; senão continua suspensa. Yahoo: reconstruível -> manter se |dif| <= 1 pp, senão corrigir; não reconstruível -> suspender se "
             "o Yahoo embute fator teórico no dia ex (valor teórico vedado), manter com alerta se o Yahoo não ajusta (direito tratado como sem valor). Direitos a "
             "debêntures e bônus só entram com proporção por ação explícita; direitos a ações de outra companhia (Extrafarma, Tenda) entram pela mesma conta.")
    pend = [
        "Aplicar na formação v11: substituir entry_adjusted/exit_adjusted das janelas 'corrigir' (reconstrucoes.csv) e marcar as 'suspender' como adjustment_break_in_window; não editado aqui.",
        f"Janelas 'corrigir' com banda de um tique > 1 pp sem o direito no piso ({n((pl.col('decisao') == 'corrigir') & (pl.col('banda_um_tick_pp') > 1))}): passam pelas regras, mas convém um cenário sem elas. Nas {n(pl.col('direito_no_piso'))} com direito no piso, o limite superior (direito a um tique) está em observacao como sensibilidade.",
        "E09: a GOL 31/03/2025 continua suspensa (o E10 confirma a suspensão do E09; faixa " + pct(gol['retorno_sem_direito'], 2) + " a " + pct(gol['retorno_reconstruido'], 2) + " com o GOLL2 no piso); a Azul 31/03/2026 pode entrar com o retorno do item E10-AZUL-2026-03-31 se a cadeia do E09 for adotada.",
        f"Direito negociado mas proporção sem documento confirmado ({sem_doc.height} eventos em janelas com efeito na base; status em tabelas/proporcoes_avisos.csv): {sem_doc_txt}. Ficam suspensas ou mantidas com alerta pela regra; fecham com o aviso de cada uma.",
        "Azul 31/12/2025 (AZUL12/14/16): fecharia com a ata do conselho de 19/02/2026 e o aviso B3 dos códigos; Azul 31/03/2026 depende da cadeia do E09.",
        "Janelas com outra quebra no mesmo pregão (provento J/D sem registro, grupamento sem registro: CSMG3 2016, GFSA3 2017, TIET3 2019, PFRM3 2014, SEQL3 2024, ALUP11 2016) ficam com o E02/E03/E13.",
        "COCE5 31/12/2024: só a parte PNA do direito (COCE11) entra; a parte em ON (0,398%, a R$ 64,17, acima do mercado) foi omitida.",
    ]
    arquivos = sorted(str(p.relative_to(ROOT)).replace("\\", "/") for p in PASTA.rglob("*") if p.is_file() and "__pycache__" not in p.parts
                      and not p.parent.name in ("fontes", "textos"))
    arquivos += [f"{REL}/fontes/ ({len(list((PASTA / 'fontes').iterdir()))} arquivos)", f"{REL}/textos/ ({len(list((PASTA / 'textos').iterdir()))} arquivos)"]
    out = {"tema": "E10 - subscrições pelo preço observado dos direitos (contraponto 4 do PLANO_V11)", "resumo": resumo, "itens": itens,
           "regra_proposta": regra, "arquivos_gravados": arquivos, "pendencias": pend, "usou_rede": True}
    (PASTA / "resultado.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(resumo)


if __name__ == "__main__":
    main()
