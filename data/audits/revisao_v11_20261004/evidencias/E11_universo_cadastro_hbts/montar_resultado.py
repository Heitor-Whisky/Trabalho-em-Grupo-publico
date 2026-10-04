"""Monta resultado.json da E11 a partir de _calculos.json e das tabelas (rode depois de analisar.py, da raiz, PYTHONUTF8=1):
    python data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts/montar_resultado.py
Sem rede; grava só resultado.json nesta pasta.
"""
from pathlib import Path
import json
import pandas as pd

PASTA = Path(__file__).resolve().parent
ROOT = PASTA.parents[4]
C = json.loads((PASTA / '_calculos.json').read_text(encoding='utf8'))


def ab(nome):
    return (PASTA / nome).as_posix()


def pct(x):
    return f'{100 * x:.1f}%'.replace('.', ',')


a, b, h, hf, dl = C['a_cadastro'], C['b_quase_aprovadas'], C['c_habitasul'], C['c_habitasul_fracionario'], C['d_linhagens']
qa = pd.read_csv(PASTA / 'quase_aprovadas.csv', dtype=str, encoding='utf-8-sig', keep_default_na=False).set_index('empresa')
lin = pd.read_csv(PASTA / 'linhagens_32.csv', dtype=str, encoding='utf-8-sig', keep_default_na=False)
jun = {r['cadeia']: r for r in dl['juncoes']}
sit = a['situacao_registro']
mot = {k: v for k, v in a['motivo_cancelamento'].items() if k not in ('NaN', 'nan', 'None')}
cat = a['categoria_registro']
dif = a['diferencas_contra_20260912']
br, nd, vt = qa.loc['Brisanet'], qa.loc['Notre Dame Intermédica'], qa.loc['Vitru']
anual = {r['ano']: r for r in h['presenca_anual_HBTS5']}

itens = []
itens.append({
    'id': 'E11-01', 'empresa': '486 companhias da referência (situacao_486_empresas.csv)', 'company_id': 'todas',
    'achado': (f"Cadastro de companhias abertas da CVM consultado em {a['consultado_em']} (arquivo de {a['http_last_modified']}, sha256 "
               f"{a['sha256'][:12]}...): {a['encontradas_no_cadastro']} das {a['empresas_486']} encontradas ({a['origem_cadastro'].get('cad_cia_aberta', 0)} no "
               f"cadastro de companhias abertas e {a['origem_cadastro'].get('cad_cia_estrang', 0)}, PPLA 080152, no de estrangeiras). Situação: "
               + ', '.join(f'{k} {v}' for k, v in sit.items()) + '. Motivos de cancelamento: ' + ', '.join(f'{k} {v}' for k, v in mot.items())
               + '. Categoria: ' + ', '.join(f'{k} {v}' for k, v in cat.items())
               + f". Nenhuma data de situação, cancelamento, categoria ou situação do emissor depois do corte de 01/10/2026; situação no corte = "
               f"situação vigente para as 486. {a['das_486_com_duas_linhas_TP_MERC']} das 486 têm duas linhas no cadastro, iguais salvo TP_MERC "
               f"(agregado em tipo_mercado). Diferenças contra o retrato de 12/09/2026: {len(dif)} ("
               + '; '.join(f"{d['codigo_cvm']} {d['campo']}: {d['valor_20260912']} -> {d['valor_20261004']}" for d in dif) + ')'),
    'decisao': 'registrar: cadastro_486.csv é o cadastro datado das 486 para o round15',
    'evidencias': [ab('cadastro_486.csv'), ab('fontes/cad_cia_aberta_20261004.csv'), ab('fontes/cad_cia_estrang_20261004.csv'),
                   ab('cadastro_486_diferencas_20260912.csv'), ab('cadastro_codigos_com_linhas_multiplas.csv'), ab('fontes.json')],
    'criterio_fechamento_atendido': True,
    'observacao': ('O arquivo da CVM traz só a situação vigente e a data de início dela (não o histórico). As 6 suspensões '
                   '(decisão administrativa) começaram entre 04/2026 e 06/2026, antes do corte. O company_id da PPLA está vazio na fonte e foi '
                   'mantido assim.'),
})
itens.append({
    'id': 'E11-02', 'empresa': 'Brisanet Participações (BRIT3) / Brisanet Serviços de Telecomunicações (BRST3)', 'company_id': 'BR_CVM_026085',
    'achado': (f"Pela regra (DRE original, mesmo código e CNPJ, 2011-2025): ITR {br['itr_anos_regra_2011_2025']} ({br['n_itr_regra']}) e DFP "
               f"{br['dfp_anos_regra_2011_2025']} ({br['n_dfp_regra']}). O CNPJ {br['cnpj']} só aparece no código 026085 nos 30 arquivos ITR/DFP, e "
               f"não há vínculo em historical_identifiers_v1.json. Sucessão documentada: {br['evento_documentado']} A sucessora 027693 tem outro "
               f"CNPJ ({br['cnpj_contraparte']}). Com ela os anos seriam ITR {br['itr_anos_com_contraparte_hipotetico']} e DFP "
               f"{br['dfp_anos_com_contraparte_hipotetico']}. A receita líquida consolidada dos dois códigos nos períodos em comum "
               f"({', '.join(b['brisanet_periodos_comparados'])}) é igual (diferença relativa máxima {b['brisanet_receita_max_dif_rel']:.1e}). O lucro difere em até "
               f"{pct(b['brisanet_lucro_max_dif_rel'])}, o que é compatível com a diferença de perímetro entre a holding e a subsidiária. A regra não depende disso."),
    'decisao': 'manter_excluida (não aprovada): a sucessão é documentada, mas liga CNPJs diferentes, o que a regra do round5 não aceita',
    'evidencias': [ab('quase_aprovadas.csv'), ab('quase_aprovadas_documentos_cvm.csv'), ab('brisanet_comparacao_dre_consolidado.csv'),
                   ab('ipe_eventos_relevantes.csv')] + [ab(d) for d in br['documentos'].split('; ')]
                  + [(ROOT / 'marketdata/services/historical_identity.py').as_posix(), (ROOT / 'data/research/round5/historical_identifiers_v1.json').as_posix()],
    'criterio_fechamento_atendido': True,
    'observacao': ('historical_identity.attach recusa vínculo para outro CNPJ ("Vínculo histórico não pode transferir dados para outro CNPJ"); '
                   'a fase 4 recusou SMLE3 -> SMLS3 pelo mesmo motivo. A Brisanet só passaria com mudança de critério: com o vínculo '
                   f"026085 -> 027693 entre CNPJs diferentes, teria {len(br['itr_anos_com_contraparte_hipotetico'].split(','))} anos de ITR e "
                   f"{len(br['dfp_anos_com_contraparte_hipotetico'].split(','))} de DFP. Essa mudança teria de ser uma regra geral para incorporações entre CNPJs, e não "
                   'uma exceção. ITR 2026 e DFP 2010 não foram usados; o 026085 não tem nenhum dos dois.'),
})
itens.append({
    'id': 'E11-03', 'empresa': 'Notre Dame Intermédica (GNDI3)', 'company_id': 'BR_CVM_024384',
    'achado': (f"Pela regra: ITR {nd['itr_anos_regra_2011_2025']} ({nd['n_itr_regra']}) e DFP {nd['dfp_anos_regra_2011_2025']} ({nd['n_dfp_regra']}). "
               f"CNPJ {nd['cnpj']} só no código 024384; sem vínculo no round5. Evento documentado: {nd['evento_documentado']} "
               f"A Hapvida tem ITR {','.join(map(str, b['hapvida_itr_anos']))} e DFP {','.join(map(str, b['hapvida_dfp_anos']))} próprios e já é selecionada."),
    'decisao': 'manter_excluida: não há sucessão de registro nem sucessora de mesmo CNPJ dentro de 2011-2025',
    'evidencias': [ab('quase_aprovadas.csv'), ab('quase_aprovadas_documentos_cvm.csv'), ab('ipe_eventos_relevantes.csv')]
                  + [ab(d) for d in nd['documentos'].split('; ')],
    'criterio_fechamento_atendido': True,
    'observacao': (f"{nd['mudanca_de_criterio_necessaria']}. Encadear a NDI na Hapvida misturaria dois emissores e duplicaria o negócio a partir "
                   'de 2022. ITR 2026 e DFP 2010: nenhum.'),
})
itens.append({
    'id': 'E11-04', 'empresa': 'Vitru Educação / Vitru Brasil (VTRU3)', 'company_id': 'BR_CVM_027057',
    'achado': (f"Pela regra: ITR {vt['itr_anos_regra_2011_2025']} ({vt['n_itr_regra']}) e DFP {vt['dfp_anos_regra_2011_2025']} ({vt['n_dfp_regra']}). "
               f"CNPJ {vt['cnpj']} só no código 027057; sem vínculo no round5. Evento documentado: {vt['evento_documentado']}"),
    'decisao': 'manter_excluida: falta 1 ano de ITR em 2011-2025; não há antecessora com histórico na CVM',
    'evidencias': [ab('quase_aprovadas.csv'), ab('quase_aprovadas_documentos_cvm.csv'), ab('ipe_eventos_relevantes.csv')]
                  + [ab(d) for d in vt['documentos'].split('; ')],
    'criterio_fechamento_atendido': True,
    'observacao': (f"Informativo, fora da contagem: {vt['anos_fora_da_janela_informativo']}. Só passaria estendendo a janela ao ITR 2026 "
                   '(5 anos de ITR e 5 de DFP), o que o contraponto 5 do plano veda.'),
})
fr_max = hf['max_presenca_lote_ou_fracionario']
itens.append({
    'id': 'E11-05', 'empresa': 'Companhia Habitasul de Participações (HBTS5)', 'company_id': 'BR_CVM_003298',
    'achado': ('Na COTAHIST à vista local a companhia só tem o HBTS5 (ISIN BRHBTSACNPA3, PNA, BDI 02; também como "PNA ED"). Não há outra '
               'classe. Calendário: datas com negócio em pelo menos 20 papéis, que são todas as datas da COTAHIST. Presença anual do HBTS5: '
               + ', '.join(f"{y}: {pct(anual[y]['presenca'])}" for y in sorted(anual))
               + f". Máximo de {pct(h['max_anual']['presenca'])} em {h['max_anual']['ano']}; média de {pct(h['media_2011_2025'])} em 2011-2025 e de "
               f"{pct(h['media_2012_2022'])} em 2012-2022. Nenhum ano chega a 95%. Na janela do filtro real (do ano anterior até a véspera da "
               f"formação), o máximo é {pct(h['janela_formacao_max']['presenca'])} em {h['janela_formacao_max']['data_formacao']}, com "
               f"{h['janelas_que_passam_95']} de {h['janelas']} janelas acima de 95%. Somando o fracionário (HBTS5F, lido das ZIPs oficiais), o máximo "
               f"anual é {pct(fr_max['presenca'])} em {fr_max['ano']} (anos acima de 95%: {hf['anos_que_passam_95'] or 'nenhum'}). Na janela de formação, "
               f"o máximo é {pct(hf['janela_max_lote_ou_fracionario']['presenca'])} em {hf['janela_max_lote_ou_fracionario']['data_formacao']}, com "
               f"{hf['janelas_que_passam_95_lote_ou_fracionario']} janelas acima de 95%."),
    'decisao': 'registrar: não passaria no filtro de presença de 95% em nenhum ano; mesmo reclassificada, rende 0 linhas',
    'evidencias': [ab('habitasul_presenca.csv'), ab('habitasul_presenca_janela_formacao.csv'), ab('habitasul_presenca_com_fracionario.csv'),
                   ab('habitasul_presenca_janela_com_fracionario.csv'), ab('habitasul_negocios_cotahist_zip.csv'), ab('habitasul_classes_cotahist.csv'),
                   (ROOT / 'data/research/cotahist_vista_v11_20261004/manifest.json').as_posix()],
    'criterio_fechamento_atendido': True,
    'observacao': ('A exclusão vigente é por setor financeiro (crédito imobiliário). A medida não decide o setor; ela só mostra que a '
                   'reclassificação não muda o resultado. A contagem do lote padrão nas ZIPs confere com o cache: '
                   f"{hf['confere_com_cache_010']}. O termo ({', '.join(hf['termo_030_ignorado'])}, TPMERC 030) não entra, porque não é negócio à vista."),
})


def item_lin(i, cadeia, empresa, cid, extra):
    j = jun[cadeia]
    r = lin.loc[lin.cadeia.eq(cadeia)].iloc[0]
    return {'id': i, 'empresa': empresa, 'company_id': cid,
            'achado': (f"COTAHIST: último negócio de {cadeia.split(' ')[0]} em {j['antecessor_ultimo_negocio']} ({j['antecessor_isin']}, "
                       f"{j['antecessor_nome_ultimo']}) e primeiro do sucessor em {j['sucessor_primeiro_negocio']} ({j['sucessor_isin']}, "
                       f"{j['sucessor_nome_primeiro']}): {int(float(j['pregoes_entre']))} pregões entre eles e "
                       f"{int(float(j['negocios_do_antecessor_apos_inicio_do_sucessor']))} negócios do antigo depois do início do novo; ln do salto "
                       f"de fechamento {j['ln_salto_fechamento']}. Candidato aplicado: {r['ticker']} de {r['valid_from']} a {r['valid_to'] or 'aberto'} "
                       f"({r['price_source']}). Conferência: {r['conferencia_cotahist']}. {extra}"),
            'decisao': 'conferido pela COTAHIST; manter como aplicado pela fase 4',
            'evidencias': [ab('linhagens_32.csv'), ab('linhagens_32_vizinhanca.csv')] + ([ab(r['documento'])] if r['documento'] else []),
            'criterio_fechamento_atendido': True, 'observacao': r['nota'] or ''}


itens.append(item_lin('E11-06', 'LVTC3 -> WDCN3', 'Livetech da Bahia / WDC Networks', 'BR_CVM_025895',
                      'Fato relevante de 18/09/2025: troca de código a partir de 01/10/2025, mesma companhia (CNPJ 05.917.486/0001-40).'))
itens.append(item_lin('E11-07', 'MEGA3 -> SRNA3', 'Omega Energia / Serena Energia', 'BR_CVM_026441',
                      'Ata da AGE de 01/12/2023 (denominação Omega -> Serena, mesma companhia). O SRNA3 termina em 13/11/2025 '
                      '(conversão de registro após OPA; fatos relevantes de 05/11, 13/11 e 04/12/2025 em fontes/).'))
e8 = item_lin('E11-08', 'TRAD3 -> ECOM3', 'TC S.A. / Economatica S.A.', 'BR_CVM_026077',
              'Fato relevante de 29/06/2026: ECOM3 a partir de 07/07/2026, só reposicionamento de marca. A troca é posterior a 2025, dentro do corte.')
e8['decisao'] = 'conferido pela COTAHIST; manter como aplicado; registrar a diferença de ISIN do candidato (sem ação)'
itens.append(e8)
sm = lin.loc[lin.ticker.eq('SMLE3')].iloc[0]
itens.append({'id': 'E11-09', 'empresa': 'Smiles Fidelidade (SMLS3); SMLE3 da Smiles S.A.', 'company_id': 'BR_CVM_024252',
              'achado': (f"SMLE3 ({sm['isin_cotahist']}) negocia de {sm['primeiro_negocio_cotahist']} a {sm['ultimo_negocio_cotahist']}, e SMLS3 desde "
                         f"{jun[sm['cadeia']]['sucessor_primeiro_negocio']} ({int(float(jun[sm['cadeia']]['pregoes_entre']))} pregões entre eles; ln do salto "
                         f"{jun[sm['cadeia']]['ln_salto_fechamento']}). O cadastro mostra dois emissores: {sm['decisao_fase4'].split('cadastro: ')[-1]}."),
              'decisao': 'conferido: a exclusão do SMLE3 e a recusa da linhagem SMLE3 -> SMLS3 estão corretas; o candidato é só o SMLS3 desde 23/10/2017',
              'evidencias': [ab('linhagens_32.csv'), ab('linhagens_32_vizinhanca.csv'), ab('fontes/cad_cia_aberta_20261004.csv')],
              'criterio_fechamento_atendido': True,
              'observacao': sm['nota'] + ' A data de cancelamento da Smiles S.A. no cadastro (01/07/2017) é anterior ao último pregão do SMLE3 '
                                         '(20/10/2017). Essa diferença de datas não altera a conclusão (dois CNPJs).'})
outros = lin.loc[lin.predecessor_ticker.eq('') & lin.ticker.ne('SMLE3')]
notas = outros.loc[outros.nota.ne(''), ['ticker', 'nota']]
itens.append({'id': 'E11-10', 'empresa': f'Demais {outros.company_id.nunique()} companhias novas (candidatos sem antecessor)', 'company_id': 'várias',
              'achado': (f"{len(outros)} candidatos de {outros.company_id.nunique()} companhias: "
                         f"{(outros.conferencia_cotahist == 'conferido').sum()} conferidos (ISIN igual, valid_from igual ao 1º negócio desde 2011, valid_to "
                         'igual ao último negócio ou fim aberto com negócio até o corte, nenhum pregão da política de BDI fora da janela). '
                         f"Nenhuma outra classe de ação desses emissores negocia na COTAHIST à vista; aparecem só direitos, recibos e bônus "
                         f"(BDI 10 e 22, fora da política; {dl['outros_papeis_dos_emissores']} linhas em linhagens_32_outros_papeis_dos_emissores.csv)."),
              'decisao': 'conferido pela COTAHIST; nada a mudar',
              'evidencias': [ab('linhagens_32.csv'), ab('linhagens_32_outros_papeis_dos_emissores.csv')],
              'criterio_fechamento_atendido': True,
              'observacao': ' | '.join(f"{t}: {n}" for t, n in notas.itertuples(index=False)) or ''})

conf = int(lin.conferencia_cotahist.str.startswith('conferido').sum())
resumo = (f"(a) Cadastro CVM de 04/10/2026: as 486 encontradas, com situação datada ({', '.join(f'{k} {v}' for k, v in sit.items())}) e nenhuma "
          f"mudança depois do corte. (b) Quase-aprovadas: nenhuma passa pela regra escrita em 2011-2025. Brisanet tem ITR {br['n_itr_regra']} e DFP "
          f"{br['n_dfp_regra']}; a sucessão para a Brisanet Serviços é documentada, mas liga CNPJs diferentes, o que a regra do round5 não aceita "
          f"(passaria só com mudança de critério). Notre Dame Intermédica tem ITR {nd['n_itr_regra']} e DFP {nd['n_dfp_regra']}, sem sucessora de "
          f"mesmo CNPJ (foi incorporada pela Hapvida, outro emissor). Vitru tem ITR {vt['n_itr_regra']} e DFP {vt['n_dfp_regra']}; passaria só com "
          f"o ITR 2026. (c) HBTS5: presença máxima de {pct(h['max_anual']['presenca'])} ({h['max_anual']['ano']}) e média de "
          f"{pct(h['media_2011_2025'])} em 2011-2025 (de {pct(h['media_2012_2022'])} em 2012-2022); não passa nos 95% em nenhum ano, nem somando o "
          f"fracionário ({pct(fr_max['presenca'])} no máximo). (d) Linhagens das 32 (34 candidatos e o SMLE3 excluído): {conf} de {len(lin)} "
          'conferidas pela COTAHIST, com LVTC3 -> WDCN3, MEGA3 -> SRNA3 e TRAD3 -> ECOM3 em pregões consecutivos e sem sobreposição. A única '
          'diferença é o ISIN do candidato ECOM3, que guarda o ISIN do TRAD3, como o SAUD3 da v9 (só registro).')
arquivos = sorted(p for p in PASTA.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
res = {
    'tema': 'E11_universo_cadastro_hbts',
    'resumo': resumo,
    'itens': itens,
    'regra_proposta': ('Nenhuma regra nova. Mantém-se a regra escrita: 5 anos de ITR e 5 de DFP com DRE original (ORDEM_EXERC = ÚLTIMO) e anos '
                       'de referência de 2011 a 2025. Cada ano conta com o mesmo código CVM e o mesmo CNPJ do cadastro, ou com outro código de '
                       'mesmo CNPJ por vínculo validado em historical_identifiers_v1.json (historical_identity.py). Uma sucessão entre CNPJs '
                       'diferentes não transfere histórico, mesmo documentada e com o mesmo negócio (Brisanet 026085 -> 027693; SMLE3 -> SMLS3 na '
                       'fase 4). ITR 2026 e DFP 2010 não contam. Habitasul: só registro. Linhagens das 32: manter como aplicadas.'),
    'arquivos_gravados': [p.as_posix() for p in arquivos if p.name != 'resultado.json'] + [ab('resultado.json')],
    'pendencias': [
        'Serena: o comunicado ao mercado de 01/12/2023 sobre a troca MEGA3 -> SRNA3 (protocolo 026441IPE011220230104526110-99) não foi '
        'obtido, porque o ENET devolveu HTML vazio (fontes/serena_cm_20231201_ticker_srna3_FALHA.html, status falha em fontes.json). A '
        'linhagem se apoia na ata da AGE de 01/12/2023 (denominação), no mesmo código CVM e na COTAHIST. Não bloqueia.',
        'ECOM3: o candidato em candidatos_v11.csv guarda o ISIN BRTRADACNOR3, mas o ECOM3 negocia como BRECOMACNOR9. Segue o precedente '
        'SAUD3/ODPV3 (renomeação yahoo_isin) e o preço vem do Yahoo (ECOM3.SA). Fica só o registro, para a fase de formação decidir se o '
        'ISIN é usado em outro passo.',
        'Brisanet: aceitar sucessões entre CNPJs diferentes, com mesmo negócio documentado, seria mudança de critério e decisão do '
        'pesquisador. Se aceita, teria de valer como regra geral para todas as incorporações entre CNPJs, com revisão de casos semelhantes.',
        'Cadastro: a CVM publica só a situação vigente. A situação no corte vem das datas de início (nenhuma posterior a 01/10/2026), não de '
        'um histórico de situações.',
    ],
    'usou_rede': True,
}
(PASTA / 'resultado.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf8')
print(resumo)
