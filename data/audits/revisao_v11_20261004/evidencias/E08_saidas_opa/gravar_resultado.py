"""E08 - passo 6: monta resultado.json (mesmo conteúdo do retorno estruturado) a partir de classificacao_saidas.csv e
opa_detalhe.csv. Rodar da raiz do projeto, depois de calcular_opa.py."""
import json
from pathlib import Path
import polars as pl

OUT = Path('data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa')
cls = pl.read_csv(OUT / 'classificacao_saidas.csv', infer_schema_length=0)
det = pl.read_csv(OUT / 'opa_detalhe.csv', infer_schema_length=0)
dmap = {(r['company_id'], r['formation_date']): r for r in det.iter_rows(named=True)}


def br(x, nd=2):
    return f"{float(x):,.{nd}f}".replace(',', 'X').replace('.', ',').replace('X', '.')


def pct(x):
    return f"{100 * float(x):+.2f}%".replace('.', ',')


ROTULO = {'opa_dinheiro': 'OPA em dinheiro', 'opa_mista_com_alternativa_em_dinheiro': 'OPA mista (dinheiro + ações) '
          'com alternativa em dinheiro', 'incorporacao_fusao_troca_acoes': 'incorporação/fusão com troca de ações',
          'incorporacao_fusao_mista_ou_com_opcao': 'incorporação/fusão mista (ações + dinheiro) ou com opção',
          'outra_sucessao_de_codigo': 'outra: sucessão de código (não é saída)',
          'outra_falencia_liquidacao': 'outra: falência/liquidação/suspensão', 'fora_do_escopo': 'fora do escopo'}

itens = []
for r in cls.iter_rows(named=True):
    k = (r['company_id'], r['formation_date'])
    ev = [r['documento_chave']] if r['documento_chave'] else []
    it = dict(id=f"E08-{r['company_id'][-6:]}-{r['formation_date']}", empresa=r['empresa'], company_id=r['company_id'],
              ticker=r['ticker'], data_formacao=r['formation_date'], decisao=r['decisao'],
              valor_original=('v9: return_status_3m=adjusted_close_missing_at_endpoint (retorno nulo; janela perdida '
                              'por saída)' if r['em_losses_delisting'] == 'true' else
                              'v9: sem instrumento (GOLL54 fora do catálogo)'))
    if k in dmap and dmap[k]['ticker'] == r['ticker']:
        d = dmap[k]
        ev += [d['edital'], d['resultado_leilao']] + ([s for s in d['resgate_fonte'].split(';')] if d['resgate_fonte'] else [])
        ev += ['data/research/cotahist_vista_v11_20261004 (entrada e marcas ex)', 'proventos_janela.csv']
        preco_txt = (f"R$ {br(d['preco_opa'], 5 if r['ticker'] == 'GOLL54' else 2)}" if r['ticker'] != 'MAGG3' else
                     'R$ 19,85 + 0,1998 ação RHI Magnesita (oferta principal) ou R$ 35,56 (alternativa em dinheiro)')
        base = (f"{ROTULO[r['forma_saida']]}: {d['tipo_opa']}; leilão {d['leilao']} a {preco_txt}, "
                f"liquidação {d['liquidacao_leilao']}; ramo {d['ramo']} (entrada {d['entry']} a R$ "
                f"{br(d['entry_adjusted'], 5 if r['ticker'] == 'GOLL54' else 2)}); saída da janela {d['exit']}")
        if d['decisao'] == 'incluir':
            saida = 'venda no leilão' if d['ramo'] == 'R1' else f"resgate compulsório a R$ {br(d['resgate_preco'])} pago em {d['resgate_pagamento']}"
            it.update(achado=base + f"; {saida}; proventos na janela R$ {br(d['proventos_janela'], 4)}",
                      valor_proposto=(f"retorno {pct(d['retorno_proposto'])} = {br(d['exit_adjusted'], 5 if r['ticker'] == 'GOLL54' else 4)}"
                                      f"/{br(d['entry_adjusted'], 5 if r['ticker'] == 'GOLL54' else 2)} - 1; conhecido em {d['exit']}"),
                      data_disponibilidade_evidencia=d['exit'], criterio_fechamento_atendido=True,
                      observacao=d['nota'])
        else:
            lim = (f"; limite inferior só com dinheiro {pct(d['retorno_limite_inferior'])}" if d['retorno_limite_inferior'] else '')
            it.update(achado=base, valor_proposto='janela suspensa' + lim, data_disponibilidade_evidencia=d['exit'],
                      criterio_fechamento_atendido=False, observacao=d['motivo'])
    else:
        it.update(achado=f"{ROTULO[r['forma_saida']]}: {r['subtipo']}; último pregão {r['ultimo_pregao']}",
                  valor_proposto='sem mudança (janela continua fora)', criterio_fechamento_atendido=True,
                  data_disponibilidade_evidencia=None, observacao=r['observacao'])
    it['evidencias'] = list(dict.fromkeys(e for e in ev if e))
    itens.append({a: b for a, b in it.items() if b is not None})

inc = det.filter(pl.col('decisao') == 'incluir')
sus = det.filter(pl.col('decisao') == 'suspender')
cont = cls.group_by('forma_saida').len().sort('forma_saida')
resumo = (f"Levantadas 67 janelas: as 62 da v9 com return_status_3m=adjusted_close_missing_at_endpoint (contagem "
          f"losses_delisting; a tarefa estimava cerca de 50) e as 5 janelas GOLL54 (2025-06-30 a 2026-06-30). Formas de "
          f"saída com fonte primária do RAD/CVM: " + '; '.join(f"{ROTULO[a]} {b}" for a, b in cont.iter_rows()) +
          f". Das {len(det)} janelas de OPA, {len(inc)} passam a ter retorno ({(inc['ramo'] == 'R1').sum()} vendas no "
          f"leilão, ramo R1, e {(inc['ramo'] == 'R2').sum()} resgates compulsórios pagos na janela, ramo R2) e "
          f"{len(sus)} ficam suspensas: IGBR3 e SEDU3 por "
          f"parcela contingente/retida não paga na janela, MAGG3, ZAMP3 e NGRD3 por entrada depois do leilão sem "
          f"resgate na janela. Retornos incluídos: " + ', '.join(f"{a} {pct(b)}" for a, b in
                                                                   inc.select('ticker', 'retorno_proposto').iter_rows()) +
          ". Incorporações, sucessões de código e falências continuam fora (decisão manter). Para as 19 OPAs, o "
          "primeiro documento público localizado sobre a oferta é anterior ou igual à data de formação (questão de "
          "universo, registrada em pendências).")

regra = ("Saída por OPA em dinheiro (cancelamento de registro, conversão A para B ou saída de segmento): entrada = "
         "fechamento bruto da COTAHIST (close_per_unit) no primeiro pregão após a formação; valor de saída = dinheiro "
         "efetivamente recebido por ação, mantido sem remuneração até a saída da janela, mais proventos em dinheiro com "
         "data ex em (entrada, data limite]; retorno = saída/entrada - 1, conhecido na data de saída da janela. Ramo R1 "
         "(entrada antes do pregão do leilão): saída = preço pago na liquidação do leilão (com SELIC e ajustes do "
         "edital, como no fato relevante do resultado); data limite = data do leilão; exige liquidação até a saída da "
         "janela. Ramo R2 (entrada no dia do leilão ou depois): só há saída se houve resgate compulsório com preço e "
         "data de pagamento divulgados e pago até a saída da janela (saída = preço do resgate; data limite = "
         "pagamento); sem resgate na janela, a janela fica suspensa (aquisições supervenientes dependem do titular). "
         "Parcelas contingentes ou retidas não pagas até a saída da janela (earn-out, escrow) suspendem a janela; o "
         "valor só com dinheiro fica registrado como limite inferior. Sem edital e resultado do leilão registrados, a "
         "janela continua fora. Incorporações e fusões (troca de ações, mistas ou com opção em dinheiro), sucessões de "
         "código e falências não usam esta regra.")

pend = [
    "Universo: para as 19 OPAs, o primeiro documento público localizado sobre a oferta é anterior ou igual à data de "
    "formação (12 com edital publicado até a formação; PTNT4 no próprio dia). Decidir se ação com OPA pendente entra no universo de formação: é questão de universo, não de retorno.",
    "GOLL54 (formação 2025-12-31, retorno +88,01%): só vale se o E09 adotar GOLL54 como instrumento da GOL; as "
    "janelas GOLL54 de 2025-06-30 e 2025-09-30 não têm saída na janela (E09) e as de 2026-03-31 e 2026-06-30 não têm entrada.",
    "BRPR3 (formação 2023-09-30, retorno -71,91%): entrada a R$ 410,01 com float de cerca de 17 mil ações, depois de "
    "edital público a R$ 115,16; o cálculo segue a regra, mas o caso pede decisão de liquidez/universo.",
    "IGBR3 (limite inferior +21,95%) e SEDU3 (limite inferior -1,38%) suspensas por parcela contingente/retida; "
    "reabrir só se o usuário aceitar o valor apenas em dinheiro (o pagamento posterior não é conhecido na saída da janela).",
    "MAGG3, ZAMP3 e NGRD3 (ramo R2 sem resgate na janela) suspensas; regra alternativa (aquisição superveniente "
    "pedida logo após a entrada, a preço corrigido) fica para decisão do usuário.",
    "13 sucessões de código não são saídas e ficam para a continuidade de instrumento (E09/E13), mais GETI3->TIET11 "
    "(reorganização AES Tietê classificada como incorporação, mas com sucessores sob o mesmo company_id): CLSC6->CLSC4, "
    "JPSA4->JPSA3, SUZB5->SUZB3, ELPL4->ELPL3, PCAR4->PCAR3, STBP11->STBP3, KROT11->KROT3, UGPA4->UGPA3, "
    "CTAX11->CTAX3, LIQO3->ATMP3, ABRE11->ABRE3, GOLL4->GOLL54, AZUL4->AZUL54/AZUL53.",
    "9 incorporações mistas ou com opção em dinheiro (FIBR3, HGTX3, BRML3, SQIA3, LINX3, PARD3, CRFB3, PETZ3, DMMO3) "
    "ficam fora por regra; estender a regra a elas exigiria valorar a parte em ações na data de fechamento.",
]

arqs = ['janelas_saida.csv', 'ipe_companhias_saida.csv', 'ipe_triagem.txt', 'documentos_baixados.csv',
        'documentos_complementares.csv', 'classificacao_saidas.csv', 'opa.csv', 'opa_detalhe.csv',
        'proventos_janela.csv', 'fontes.json', 'resultado.json', 'LEIA_ME.md', 'levantar_janelas.py', 'baixar_ipe.py',
        'baixar_documentos.py', 'rebaixar_falhas.py', 'baixar_complementos.py', 'calcular_opa.py',
        'gravar_resultado.py', 'fontes_util.py']
res = dict(tema='E08_saidas_opa: retorno de saída por OPA como regra geral', resumo=resumo, itens=itens,
           regra_proposta=regra, arquivos_gravados=[(OUT / a).resolve().as_posix() for a in arqs], pendencias=pend,
           usou_rede=True)
(OUT / 'resultado.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
print(len(itens), 'itens;', len(inc), 'incluir;', len(sus), 'suspender')
print(resumo)
