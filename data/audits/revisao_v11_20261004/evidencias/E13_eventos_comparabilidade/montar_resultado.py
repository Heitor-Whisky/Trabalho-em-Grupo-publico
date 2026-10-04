"""Monta resultado.json (E13) a partir das tabelas geradas por montar_eventos.py.

Rodar da raiz do projeto, depois de montar_eventos.py:
    python data/audits/revisao_v11_20261004/evidencias/E13_eventos_comparabilidade/montar_resultado.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[4]
CASOS = RAIZ / "data/audits/revisao_periodos_v9_20261004/CASOS_PARA_REVISAO.csv"

ev = pd.read_csv(PASTA / "eventos_comparabilidade.csv", dtype=str).fillna("")
al = pd.read_csv(PASTA / "alertas_comparabilidade.csv", dtype=str).fillna("")
rel = pd.read_csv(PASTA / "relacao_formacao_evento.csv", dtype=str).fillna("")
tri = pd.read_csv(PASTA / "triagem_recomputada.csv", dtype=str).fillna("")
resumo = json.loads((PASTA / "resumo_montagem.json").read_text(encoding="utf-8"))
casos = pd.read_csv(CASOS, sep=";", dtype=str, encoding="utf-8-sig")
casos = casos[casos.categoria.str.contains("Evento societário|Allos", regex=True)]


def b(x: str) -> bool:
    return str(x).strip().lower() == "true"


def fontes_evento(evento: str, cid: str) -> list[str]:
    r = ev[(ev.evento_id == evento) & (ev.company_id == cid)]
    return [f.strip() for f in r.fontes.iloc[0].split(";")] if len(r) else []


itens = []
for _, c in casos.iterrows():
    cid, f = c.company_id, c.data_formacao
    a = al[(al.company_id == cid) & (al.formation_date == f)]
    alerta = (f"crescimento={b(a.quebra_comparabilidade_crescimento.iloc[0])}; nivel={b(a.quebra_comparabilidade_nivel.iloc[0])} "
              f"(evento {a.data_evento_economico.iloc[0]})") if len(a) else "sem alerta"
    if c.categoria.startswith("Allos"):
        r = rel[(rel.company_id == cid) & (rel.formation_date == f) & (rel.evento_id == "EVT026")]
        rel_txt = "; ".join(r.tipo_relacao) or "nenhuma"
        itens.append(dict(
            id=f"CASO-{cid[-6:]}-{f}", empresa=c.empresa, company_id=cid, data_formacao=f, ticker="ALOS3",
            achado="Cronologia de referência da Allos: a planilha usa 25/10/2023 (troca ALSO3→ALOS3) como data da combinação com a brMalls.",
            decisao="corrigir", valor_original="data_referencia_b3 = 2023-10-25 (EVT026)",
            valor_proposto=f"data_evento_economico = 2023-01-06; {rel_txt}; {alerta}",
            evidencias=fontes_evento("EVT026", "BR_CVM_022357")[:3],
            criterio_fechamento_atendido=True, data_disponibilidade_evidencia="2023-01-06",
            observacao=("FR 06/01/2023: operação consumada e eficaz; último pregão de BRML3 em 06/01/2023 (COTAHIST). "
                        "Comunicados de 17 e 25/10/2023: só denominação e ticker. data_referencia_b3 preservada; sem exclusão.")))
        continue
    t = tri[(tri.company_id == cid) & (tri.formation_date == f)]
    t = t.iloc[0]
    mudou = (b(t.cruza_janela_b3) != b(t.cruza_janela_economica)) or (b(t.sinal_pre_evento_b3) != b(t.sinal_pre_evento_economico))
    tem_alerta = len(a) > 0
    # corrigir = a linha recebe colunas de alerta de comparabilidade; manter = nada muda na linha (a data econômica
    # fica registrada em eventos_comparabilidade.csv e a relação com o evento em relacao_formacao_evento.csv)
    decisao = "corrigir" if tem_alerta else "manter"
    rel_l = []
    if b(t.cruza_janela_economica):
        rel_l.append("janela de retorno contém o evento")
    if b(t.sinal_pre_evento_economico):
        rel_l.append("sinal anterior ao evento")
    ev_r = ev[(ev.evento_id == t.event_id) & (ev.company_id == cid)].iloc[0]
    obs = f"{ev_r.tratamento_contabil}; Δln ativo {ev_r.dln_ativo_trimestre or 'NA'}"
    itens.append(dict(
        id=f"CASO-{cid[-6:]}-{f}", empresa=c.empresa, company_id=cid, data_formacao=f,
        achado=f"Triagem {t.event_id} pela data B3",
        decisao=decisao,
        valor_original=f"b3={t.data_referencia_b3}; janela={t.cruza_janela_b3}; sinal_pre={t.sinal_pre_evento_b3}",
        valor_proposto=(f"econ={t.data_evento_economico}; janela={t.cruza_janela_economica}; "
                        f"sinal_pre={t.sinal_pre_evento_economico}; {alerta}"),
        evidencias=fontes_evento(t.event_id, cid)[:1],
        criterio_fechamento_atendido=True, data_disponibilidade_evidencia=ev_r.data_conhecimento_evento,
        observacao=(("; ".join(rel_l) + "; ") if rel_l else "") + obs))

for _, r in ev.iterrows():
    material = b(r.quebra_contabil_material)
    dec = "incluir" if material else "manter"
    itens.append(dict(
        id=f"EVENTO-{r.evento_id}-{r.company_id[-6:]}", empresa=r.empresa or r.company_id, company_id=r.company_id,
        achado=f"{r.tratamento_contabil}: {r.papel}"[:110],
        decisao=dec,
        valor_original=(f"b3={r.data_referencia_b3}" if r.data_referencia_b3 else "fora da planilha"),
        valor_proposto=(f"econ={r.data_evento_economico}; Δln={r.dln_ativo_trimestre or 'NA'}; material={material}; "
                        f"v9={r.n_formacoes_afetadas_v9} (incl. {r.n_formacoes_afetadas_v9_incluidas}); "
                        f"v11={r.n_formacoes_afetadas_v11_projecao}"),
        evidencias=[f.strip() for f in r.fontes.split(";")][:2],
        criterio_fechamento_atendido=True, data_disponibilidade_evidencia=r.data_conhecimento_evento,
        data_formacao=r.primeira_formacao_afetada,
        observacao=r.criterio_materialidade.replace("ativo da contraparte / ativo antes do evento", "razão contraparte").replace(" (corte 0,10)", "")))

regra = (
    "Para cada evento societário curado (fonte primária CVM registrada), usar data_evento_economico (consumação, fechamento "
    "ou aquisição de controle) e manter data_referencia_b3 apenas como referência de negociação. Só eventos com quebra "
    "contábil material geram alerta: ativo da contraparte/ativo da adquirente antes do evento >= 10% quando ambos estão no "
    "painel; senão |Δln ativo| no trimestre >= 0,10; entidade criada no evento conta como material; contraparte já "
    "consolidada, troca de ticker e incorporação de ações de controlada não geram alerta. Por linha (company_id x "
    "formation_date), com a data de referência R do documento usado: quebra_comparabilidade_crescimento = início do "
    "comparativo do acumulado do ano < data_evento <= R (exceto quando o documento apresenta a predecessora ou o comparativo "
    "reapresentado, verificado contra o valor original); quebra_comparabilidade_nivel = R - 12 meses < data_evento <= R "
    "(os 4 documentos a partir do evento, porque ROA, giro e FCO/ativo usam fluxo TTM e ativo médio). Nenhuma exclusão "
    "automática: a base principal mantém as linhas e o cenário sem_quebra_comparabilidade retira as que têm alerta (a "
    "escolha entre retirar só as de nível, só as de crescimento ou ambas é do pesquisador; as colunas permitem as três). "
    "Evento dentro da janela de retorno futura não gera alerta nem exclusão (seria seleção pelo futuro). A formação posterior "
    "ao evento com sinal contábil anterior a ele fica registrada em relacao_formacao_evento.csv, sem alerta. Reaplicar o "
    "script montar_eventos.py sobre o painel da formação v11 (--painel/--observacoes) para substituir a projeção das "
    "companhias novas.")

pend = [
    f"Triagem mecânica: {resumo['saltos_ativo_nao_cobertos']} saltos trimestrais do ativo com |Δln| >= 0,40 no painel v10g não estão cobertos por evento curado ({resumo['saltos_ativo_nao_cobertos_com_linhas_incluidas']} em companhias com linhas na base v9); ver triagem_saltos_ativo.csv. Sem fonte primária não viram alerta.",
    "Projeção v11 (26 alertas de Grupo Soma, AES Brasil e Auren) feita com documents_v11 e a COTAHIST; recalcular com o painel da formação v11 quando existir (montar_eventos.py --painel ... --observacoes ... --sem-projecao).",
    "Rumo (CVM 17450): de 01/04/2015 a 10/03/2017 o papel RUMO3 era da Rumo Logística (CVM 23450), não da ALL/Rumo S.A.; linhas da CVM 17450 com instrumento nesse período (nenhuma incluída na v9) misturam emissores. Conferir na seleção de instrumentos da v11.",
    "Ambev S.A. (EVT019): o dia exato da contribuição das ações da Companhia de Bebidas não é legível no texto extraído; usada a data do comunicado (18/06/2013). As bandeiras não mudam dentro do 2T13.",
    "PRIO/Dommo: o corpo do fato relevante 'Aquisição Dommo' (01/09/2022) está em imagem; a data vem do índice IPE. Evento não material (Dommo ≈ 2% do ativo), sem alerta.",
    "Janelas de retorno que contêm o evento (42 em relacao_formacao_evento.csv) e as saídas por incorporação ficam com os itens de retorno (E08 e afins); aqui não há alteração de retorno.",
]

res = dict(
    tema="E13_eventos_comparabilidade",
    resumo=(f"{len(ev)} pares evento×companhia curados com fonte primária da CVM (fatos relevantes, comunicados, avisos e "
            f"notas de ITR), {resumo['eventos_materiais']} com quebra contábil material. Allos confirmada: consumação com a "
            "brMalls em 06/01/2023 e troca ALSO3→ALOS3 em 25/10/2023; Americanas: acervo de Lojas Americanas vertido à B2W "
            "em 10/06/2021 (2T21); Marfrig: controle da BRF em 01/04/2022 (2T22). alertas_comparabilidade.csv tem "
            f"{resumo['alertas']} linhas company_id×formation_date ({resumo['alertas_v9']} da formação v9, das quais "
            f"{resumo['alertas_v9_incluidas']} na base v9, e {resumo['alertas_v11_projecao']} projetadas para companhias novas "
            f"da v11): {resumo['crescimento']} com quebra no crescimento e {resumo['nivel']} no nível. Nenhuma exclusão automática."),
    itens=itens, regra_proposta=regra,
    arquivos_gravados=[str(PASTA / n) for n in [
        "eventos_comparabilidade.csv", "alertas_comparabilidade.csv", "alertas_por_evento.csv", "relacao_formacao_evento.csv",
        "triagem_recomputada.csv", "triagem_saltos_ativo.csv", "resumo_montagem.json", "fontes.json", "fontes_locais.json",
        "fontes_falhas.json", "baixar.py", "baixar_fontes.py", "extrair_textos.py", "montar_eventos.py", "montar_resultado.py",
        "resultado.json", "LEIA_ME.md"]] + [str(PASTA / "fontes"), str(PASTA / "textos")],
    pendencias=pend, usou_rede=True)
(PASTA / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
print(len(itens), "itens;", pd.Series([i["decisao"] for i in itens]).value_counts().to_dict())
