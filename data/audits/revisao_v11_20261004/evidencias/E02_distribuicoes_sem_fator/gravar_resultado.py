# -*- coding: utf-8 -*-
"""Monta resultado.json (o mesmo conteúdo do retorno estruturado da tarefa E02) a partir de
reconstrucoes.csv e das varreduras desta pasta. Somente leitura fora da pasta. Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator/gravar_resultado.py
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
REL = "data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator"
OUT = ROOT / REL
rc = pl.read_csv(OUT / "reconstrucoes.csv", infer_schema_length=None)
nomes = dict(pl.scan_parquet(ROOT / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet")
             .select("company_id", "name").unique().collect().iter_rows())


def pct(x):
    return "" if x is None else f"{x:+.2f}%".replace(".", ",").replace("-", "−")


def num(x, k=4):
    return "" if x is None else f"{x:.{k}f}".replace(".", ",")


itens = []
for i, r in enumerate(rc.iter_rows(named=True), 1):
    t = r["ticker"]
    docs = [f"{REL}/fontes/{d.strip()}" for d in r["documentos"].split("|")]
    ano_s = r["exit_date"][:4]
    ev = docs + [f"data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{r['entry_date'][:4]}.parquet (entrada {r['entry_date']})",
                 f"data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{ano_s}.parquet (saída {r['exit_date']})",
                 f"{REL}/reconstrucoes.csv", f"{REL}/precos_usados.csv", f"{REL}/eventos_na_janela.csv"]
    if t == "PCAR3":
        ev += [f"{REL}/exito_ipe_2023.csv", f"{REL}/exito_exco32_janela.csv", f"{REL}/fontes/EXCO32_AV_20231215_1174433.pdf"]
    if t in ("VAMO3", "AZEV3", "VIVR3", "PCAR3"):
        cod = {"VAMO3": "AMOB", "AZEV3": "AZTE", "VIVR3": "CCTY", "PCAR3": "EXCO"}[t]
        ev += [f"{REL}/fontes/b3_supplement_{cod}.json", f"{REL}/fontes/b3_cash_{cod}_1.json"]
    lista = "lista da tarefa" if r["na_lista_da_tarefa"] else "achado pela varredura"
    if r["decisao"] == "corrigir":
        achado = (f"Janela {r['entry_date']} a {r['exit_date']} ({lista}) atravessada por {r['tipo_evento']} "
                  f"({r['proporcao_texto']}; data com {r['data_com']}, ex {r['data_ex']}, entrega {r['data_entrega']}). "
                  f"{r['natureza_correcao']}: v9 {pct(r['return_v9_pct'])}; reconstruído com o preço observado de "
                  f"{r['ativo_distribuido']} na saída ({num(r['ativo_fech_saida'], 2)}) = {pct(r['ret_reconstruido_pct'])}.")
        prop = (f"{pct(r['ret_reconstruido_pct'])} (entrada ajustada {num(r['entrada_ajustada'])}; saída ajustada "
                f"{num(r['saida_ajustada'])} = {num(r['saida_fechamento_bruto'], 2)} + {num(r['valor_distribuido_por_acao'])} do ativo "
                f"+ {num(r['proventos_dinheiro_janela'])} em dinheiro)")
    elif r["decisao"] == "suspender":
        lim = (f"limite inferior {pct(r['ret_limite_inferior_pct'])} (só a parcela à vista)" if r.get("ret_limite_inferior_pct") is not None
               else f"com o valor do ativo no 1º pregão ({r['ativo_primeiro_pregao']}) seria {pct(r['ret_valor_primeiro_pregao_pct'])}; "
                    f"sem preço utilizável na saída, nenhum limite é publicado")
        achado = (f"Janela {r['entry_date']} a {r['exit_date']} ({lista}) atravessada por {r['tipo_evento']} "
                  f"({r['proporcao_texto']}; data com {r['data_com']}, ex {r['data_ex']}). Proporção documentada, mas sem preço "
                  f"observado do ativo distribuído na saída: {r['observacao_preco']}. v9 {pct(r['return_v9_pct'])}; {lim}.")
        prop = ""
    else:
        achado = (f"Janela {r['entry_date']} a {r['exit_date']} ({lista}): {r['tipo_evento']}; sem ativo distribuído. "
                  f"Reconstrução com o grupamento aplicado à entrada = {pct(r['ret_reconstruido_pct'])}, igual à v9 {pct(r['return_v9_pct'])}.")
        prop = pct(r["return_v9_pct"])
    obs = (f"Retorno conhecido em {r['return_known_date']} (saída). Volume B3: entrada R$ {r['volume_b3_entrada']:,.0f}".replace(",", ".") + ", "
           f"saída R$ " + f"{r['volume_b3_saida']:,.0f}".replace(",", ".") + f". Conferência: {r['proporcao_conferencia']}. {r['observacao']}")
    if r.get("ret_reinvestido_data_ex_pct") is not None and r["decisao"] == "corrigir":
        obs += (f" Sensibilidades: valor no 1º pregão {pct(r['ret_valor_primeiro_pregao_pct'])}; reinvestido na data ex "
                f"{pct(r['ret_reinvestido_data_ex_pct'])}.")
    if r["decisao"] == "corrigir":
        obs += f" Ativo distribuído sem evento de proventos entre a data ex e a saída (número de distribuição {r['ativo_dist_number_primeiro']}→{r['ativo_dist_number_saida']})."
    itens.append(dict(
        id=f"E02-{i:02d}", empresa=nomes.get(r["company_id"], ""), company_id=r["company_id"], ticker=t,
        data_formacao=r["formation_date"], achado=achado, decisao=r["decisao"], evidencias=ev,
        criterio_fechamento_atendido=r["decisao"] in ("corrigir", "manter"),
        data_disponibilidade_evidencia=r["documento_data"], valor_original=pct(r["return_v9_pct"]), valor_proposto=prop,
        observacao=obs))

n = {k: sum(1 for x in itens if x["decisao"] == k) for k in ("corrigir", "suspender", "manter")}
seis = rc.filter(pl.col("na_lista_da_tarefa"))
resumo = (f"As seis janelas da lista foram confirmadas em fonte primária (ENET/CVM): proporção, data com, data ex e entrega. "
          f"Cinco têm preço observado do ativo distribuído na COTAHIST na data de saída e passam a 'corrigir' "
          f"(PCAR3 2023T2 −81,85% → −6,65%; VAMO3 2024T3 −25,35% → −18,58%; AZEV3 2024T4 −5,10% → +105,10%; "
          f"AXIA3 2025T3 −2,39% → +22,12%; CYRE3 2025T3 −15,47% → +1,81%). OPCT3 2026T2 fica 'suspender': o ativo distribuído "
          f"(PN resgatável da Holding UP) nunca foi negociado; só a parcela à vista de R$ 0,01 é observável (limite inferior −11,68%). "
          f"A varredura das 8.679 observações incluídas (rótulos de distribuição da B3, quebras da série B3 e ISINs novos da mesma raiz) "
          f"achou mais 7 janelas: RENT3 2025T3 (Yahoo ignorou a bonificação em RENT4: +9,95% → +13,85%), GFSA3 2017T1 "
          f"(Yahoo ajustou errado: −39,89% → −5,48%), CSAN3 2014T3, MRVE3 2018T3 e BRAP3 2021T3 (Yahoo aplicou fator; "
          f"diferença de convenção de até 1,5 pp), VIVR3 2025T1 ('suspender': CCTY3 sem negócio na saída) e VSTE3 2022T4 "
          f"('manter': grupamento, sem ativo distribuído). Total: {n['corrigir']} corrigir, {n['suspender']} suspender, {n['manter']} manter.")
regra = ("Janela incluída atravessada por distribuição de outro ativo (cisão, restituição/redução de capital em ações, dividendo in natura, "
         "bonificação em outra classe) que a B3 registra sem fator utilizável: retorno = (fechamento bruto de saída + proporção x "
         "fechamento OBSERVADO do ativo distribuído na data de saída + proventos em dinheiro do papel com data com em [entrada, saída) "
         "+ proventos do ativo distribuído com data com em [data ex, saída) x proporção) / fechamento bruto de entrada − 1, tudo da "
         "COTAHIST à vista (close_per_unit), sem reinvestimento (manter até a saída). Só se propõe valor com proporção publicada em "
         "fonte primária até a data de saída e negócio do ativo distribuído na própria data de saída; sem isso, 'suspender' (nunca "
         "imputar). O retorno é conhecido no fechamento da data de saída. A regra é uniforme: vale também quando o Yahoo já aplicou um "
         "fator (CSAN3, MRVE3, BRAP3), caso em que a mudança é só de convenção (até 1,5 pp) e o usuário pode preferir manter a v9 "
         "nesse grupo. Sensibilidades registradas: valor no 1º pregão do ativo e reinvestimento na data ex (convenção de fator).")
arquivos = sorted(str(p).replace("\\", "/") for p in OUT.iterdir() if p.is_file())
arquivos += [f"{str(OUT).replace(chr(92), '/')}/fontes/",
             f"{str(OUT).replace(chr(92), '/')}/textos/"]
pend = [
    "OPCT3 2026T2: valor da parcela contingente do resgate (ações judiciais da UP Offshore contra a Petrobras) sem preço; reavaliar só se houver pagamento conhecido dentro do corte de dados.",
    "VIVR3 2025T1: CCTY3 sem negócio na saída (o último negócio, isolado, de 100 ações a 19,00 em 26/06/2025, não é preço utilizável); com o valor do 1º pregão o retorno seria −11,87%, próximo da v9 (−11,94%), mas nada é proposto.",
    "Decidir se o grupo 'harmonização de convenção' (CSAN3 2014T3, MRVE3 2018T3, BRAP3 2021T3) recebe a correção ou mantém a v9; a diferença é de 1,27 a 1,47 pp e não é erro do Yahoo.",
    "Aplicar as correções no fluxo da v11 (correções de retorno da formação) fica fora desta tarefa; esta pasta só propõe valores.",
    "GFSA3 2022T4: linha GFSA11 (ISIN BRGFSAA01OR4, 09-10/01/2023) é de ações novas do aumento de capital homologado, não distribuição; referência cruzada para E10.",
    "Leilões de frações (AXIA, CYRE, RENT, VAMO, VIVR) e o direito de preferência na Tenda (GFSA3 2017) não entram na reconstrução: são valores pequenos ou exigem pagamento.",
]
res = dict(tema="E02_distribuicoes_sem_fator", resumo=resumo, itens=itens, regra_proposta=regra,
           arquivos_gravados=arquivos, pendencias=pend, usou_rede=True)
(OUT / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in res.items() if k != "itens"}, ensure_ascii=False, indent=1)[:3000])
for x in itens:
    print(x["id"], x["ticker"], x["data_formacao"], x["decisao"], x["valor_original"], "->", x["valor_proposto"][:40])
