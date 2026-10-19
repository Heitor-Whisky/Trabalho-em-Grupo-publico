"""Gera gerar_excel_estudo_v14.py a partir do gerador da planilha da v13, por substituições conferidas (cada trecho uma vez).

Executar da raiz: python data/audits/didatico_v14_20261019/montar_gerador_excel_v14.py
O desenho, as abas e a conferência final da aba Base são os da v13 (data/audits/didatico_v13_20261018/gerar_excel_estudo_v13.py). Muda:
- entradas: entrega v14, estimação v14 (grade principal) e trava_v14.json (contra a v13);
- textos da trava: contra a v13, com as causas da v14 (maturação, liquidez, candidatos, JSL, escopo do ativo anterior);
- colunas novas na aba Base: as quatro marcas da v14;
- critérios: liquidez em dois níveis e base principal sem regra de maturação;
- cenários e limitações: os da avaliação dos gaps (painel contábil v14, liquidez, maturação e pendências que permanecem).
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v13_20261018/gerar_excel_estudo_v13.py"
DST = ROOT / "data/audits/didatico_v14_20261019/gerar_excel_estudo_v14.py"

EDITS = [
    ('"""Planilha didática da base v13 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\n'
     'Gerado por data/audits/didatico_v13_20261018/montar_gerador_excel_v13.py a partir do gerador da v12.3; não editar à mão. Entradas:\n'
     'data/exports/mestrado_didatico_v13_20261018, data/audits/estimacao_v13_20261018/v13* (grade principal), trava_v13.json; saída\n'
     'BASE_ESTUDO_MESTRADO_v13.xlsx. Texto do gerador da v12.3: Gerado a partir do gerador da v12.2.\n',
     '"""Planilha didática da base v14 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\n'
     'Gerado por data/audits/didatico_v14_20261019/montar_gerador_excel_v14.py a partir do gerador da v13; não editar à mão. Entradas:\n'
     'data/exports/mestrado_didatico_v14_20261019, data/audits/estimacao_v14_20261019/v14* (grade principal), trava_v14.json; saída\n'
     'BASE_ESTUDO_MESTRADO_v14.xlsx. Texto do gerador da v13: Gerado a partir do gerador da v12.3.\n'),
    ('BASE = ROOT / "data/exports/mestrado_didatico_v13_20261018"', 'BASE = ROOT / "data/exports/mestrado_didatico_v14_20261019"'),
    ('EST = ROOT / "data/audits/estimacao_v13_20261018"', 'EST = ROOT / "data/audits/estimacao_v14_20261019"'),
    ('AUD = ROOT / "data/audits/didatico_v13_20261018"', 'AUD = ROOT / "data/audits/didatico_v14_20261019"'),
    ('OUT = ROOT / "BASE_ESTUDO_MESTRADO_v13.xlsx"', 'OUT = ROOT / "BASE_ESTUDO_MESTRADO_v14.xlsx"'),
    ('    ("exit_traded_b3_3m", "v12.4: saída comprovada pela B3", "@"), ("beta_months_predecessor", "v12.4: meses do antecessor no beta", "0"),\n]',
     '    ("exit_traded_b3_3m", "v12.4: saída comprovada pela B3", "@"), ("beta_months_predecessor", "v12.4: meses do antecessor no beta", "0"),\n'
     '    # v14: marcas da avaliação dos gaps (não excluem; cada uma tem o seu cenário)\n'
     '    ("liquidez_flexivel", "v14: papel pelo nível flexível da liquidez", "@"), ("historico_menor_que_um_ano", "v14: menos de um ano de listagem", "@"),\n'
     '    ("ativo_anterior_individual", "v14: ativo anterior no escopo individual", "@"), ("contexto_restrito_superado", "v14: rota antes bloqueada por linha restrita", "@"),\n]'),
    ('    "sem_maturacao": "Sem exigir quatro observações anteriores utilizáveis (maturação)",\n',
     '    "com_maturacao_4": "Com a regra de maturação da v13 (4 formações anteriores elegíveis); a principal da v14 não a exige",\n'
     '    "com_maturacao_4_sem_antecessora": "Com a maturação da v13, sem contar as formações da antecessora do D1",\n'
     '    "liquidez_v13": "Regra de liquidez da v13 (presença de 95% e um ano): sem as linhas do nível flexível",\n'
     '    "sem_historico_curto": "Sem os papéis com menos de um ano de listagem (entram pelo nível flexível de 6 meses)",\n'
     '    "sem_ativo_anterior_individual": "Sem o ativo médio com o saldo individual do ano anterior (hipótese da v14)",\n'
     '    "sem_contexto_restrito_superado": "Sem as rotas antes bloqueadas por linha restrita do mesmo período (hipótese da v14)",\n'),
    ('    "teste_provento_v12": "Teste de provento das janelas que a v11.4 não testara", "outra": "Sem causa classificada",\n}',
     '    "teste_provento_v12": "Teste de provento das janelas que a v11.4 não testara", "outra": "Sem causa classificada",\n'
     '    # v14\n'
     '    "maturacao": "Maturação fora da base principal (a regra da v13 é o cenário com_maturacao_4)",\n'
     '    "formacao:liquidez_v14": "Liquidez pelo nível flexível (presença de 90% ou 6 meses de listagem)",\n'
     '    "formacao:candidato_corrigido": "Candidato corrigido (censura de 2011 ou fim de cobertura de 2026)",\n'
     '    "formacao:jsl_serie_b3": "JSL 2011-2020 pela série B3 (sem cobertura do Yahoo)",\n'
     '    "painel:escopo_ano_anterior": "Ativo médio com o saldo individual do ano anterior (hipótese)",\n'
     '    "formacao:liquidez_v14+painel:escopo_ano_anterior": "Liquidez pelo nível flexível e ativo anterior individual",\n'
     '    "painel_contabil_ou_formacao_v14": "Mudança documentada no painel contábil v14 ou na formação v14",\n'
     '    "proveniencia_formacao_v14": "Identificação dos arquivos da formação v14 (retorno igual)", "sinais_de_mercado": "Sinais de mercado das linhas alteradas",\n}'),
    ('    inside = main_grid(pd.read_csv(EST / "v13/dentro_da_amostra.csv"))\n'
     '    outside = main_grid(pd.read_csv(EST / "v13/fora_da_amostra.csv"))\n'
     '    same = pd.read_csv(EST / "v13_mesma_amostra/comparacao_mesma_amostra.csv")\n'
     '    raw2 = json.loads((AUD / "trava_v13.json").read_text("utf8"))\n'
     '    cells13 = pd.read_csv(AUD / "trava_v13_diferencas.csv").groupby("causa")["celulas"].sum().to_dict()\n',
     '    inside = main_grid(pd.read_csv(EST / "v14/dentro_da_amostra.csv"))\n'
     '    outside = main_grid(pd.read_csv(EST / "v14/fora_da_amostra.csv"))\n'
     '    same = pd.read_csv(EST / "v14_mesma_amostra/comparacao_mesma_amostra.csv")\n'
     '    raw2 = json.loads((AUD / "trava_v14.json").read_text("utf8"))\n'
     '    cells13 = pd.read_csv(AUD / "trava_v14_diferencas.csv").groupby("causa")["celulas"].sum().to_dict()\n'),
    ('    lock = {"linhas_v11_4": raw2["linhas"]["v12_4"], "linhas_v12": raw2["linhas"]["v13"], "companhias_v11_4": raw2["companhias"]["v12_4"],\n'
     '            "companhias_v12": raw2["companhias"]["v13"],',
     '    # v14: a trava v13 -> v14 no mesmo formato (linhas_v11_4 = versão anterior, aqui a v13)\n'
     '    lock = {"linhas_v11_4": raw2["linhas"]["v13"], "linhas_v12": raw2["linhas"]["v14"], "companhias_v11_4": raw2["companhias"]["v13"],\n'
     '            "companhias_v12": raw2["companhias"]["v14"],'),
    ('              f"Base didática v13 · {DELIVERY} · a v12.3 com as perdas evitáveis corrigidas: pontas e barras mensais comprovadas pela B3 (v12.4) e "\n'
     '              "FCO, lucro, ROA e crescimento recuperados por evidência documental no painel contábil v13 · painel contábil v13 e formação v13")',
     '              f"Base didática v14 · {DELIVERY} · a v13 depois da avaliação dos gaps: sem regra de maturação, liquidez em dois níveis, JSL pela "\n'
     '              "série B3, candidatos corrigidos e as hipóteses marcadas do painel contábil v14 · painel contábil v14 e formação v14")'),
    ('        ("Linhas na v12.4 → v13", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),',
     '        ("Linhas na v13 → v14", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),'),
    ('        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v12.4), cenários com linhas adicionais e trava contra a v12.4"),',
     '        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v14), cenários com linhas adicionais e trava contra a v13"),'),
    ('    r = para(ws, r, "data/exports/mestrado_didatico_v13_20261018: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n'
     '                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V13.md. Estimação: "\n'
     '                    "data/audits/estimacao_v13_20261018 (v13, com as dimensões winsorizacao e variante, e v13_mesma_amostra). Trava e análises: "\n'
     '                    "data/audits/didatico_v13_20261018 (trava_v13.json, mudancas_de_linhas_v13.csv, mudancas_de_conjunto_v13.csv). Painel contábil: "\n'
     '                    "data/audits/v13_20261018. Esta planilha é gerada por data/audits/didatico_v13_20261018/gerar_excel_estudo_v13.py.", ncols=2, height=60)',
     '    r = para(ws, r, "data/exports/mestrado_didatico_v14_20261019: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n'
     '                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V14.md. Estimação: "\n'
     '                    "data/audits/estimacao_v14_20261019 (v14, com as dimensões winsorizacao e variante, e v14_mesma_amostra). Trava e análises: "\n'
     '                    "data/audits/didatico_v14_20261019 (trava_v14.json, mudancas_de_linhas_v14.csv, mudancas_de_conjunto_v14.csv). Painel contábil: "\n'
     '                    "data/audits/v14_20261019; avaliação dos gaps: data/audits/avaliacao_gaps_v13_20261019. Esta planilha é gerada por "\n'
     '                    "data/audits/didatico_v14_20261019/gerar_excel_estudo_v14.py.", ncols=2, height=60)'),
    ('    r = section(ws, r, "Mudança em relação à v12.4 (trava)")\n'
     '    chg = pd.DataFrame([("Linhas na v12.4", lock["linhas_v11_4"]),',
     '    r = section(ws, r, "Mudança em relação à v13 (trava)")\n'
     '    chg = pd.DataFrame([("Linhas na v13", lock["linhas_v11_4"]),'),
    ('                        ("Linhas que saem", len(lock_out)), ("Linhas na v13", lock["linhas_v12"]),\n'
     '                        ("Companhias na v12.4", lock["companhias_v11_4"]), ("Companhias na v13", lock["companhias_v12"]),',
     '                        ("Linhas que saem", len(lock_out)), ("Linhas na v14", lock["linhas_v12"]),\n'
     '                        ("Companhias na v13", lock["companhias_v11_4"]), ("Companhias na v14", lock["companhias_v12"]),'),
    ('                                       f"{br(new_rows.company_id.nunique())} têm linhas na base ({br(len(new_rows))} linhas). A maturação continua a exigir "\n'
     '                                       "histórico anterior à formação."),',
     '                                       f"{br(new_rows.company_id.nunique())} têm linhas na base ({br(len(new_rows))} linhas). Na v14 a base principal "\n'
     '                                       "não tem regra de maturação (cenário com_maturacao_4)."),'),
    ('f"Tietê SA): {br(len(via_rows))} linhas de {br(via_rows.company_id.nunique())} companhias entram só por isso (cenário "\n'
     '                                  f"sem_maturacao_antecessora).',
     'f"Tietê SA); na v14, sem regra de maturação na principal, isso só vale nos cenários com_maturacao_4 (cenário "\n'
     '                                  f"com_maturacao_4_sem_antecessora: {br(len(via_rows))} linhas na principal entram só por isso).'),
    ('        ("Papel e liquidez", f"Uma ação por companhia e data: ON > PN > Unit, com presença de ao menos {config[\'minimum_presence\']:.0%} dos pregões medida nos negócios da B3."),',
     '        ("Papel e liquidez", "Uma ação por companhia e data: ON > PN > Unit, com presença de ao menos 95% dos pregões (negócios da B3) e um ano de "\n'
     '                             "listagem. Só quando nenhum papel da companhia passa nessa regra vale o nível flexível (v14): presença de 90% ou 6 "\n'
     '                             f"meses de listagem, medida na janela que o papel tem ({br(int(b.liquidez_flexivel.sum()))} linhas, marca "\n'
     '                             "liquidez_flexivel; cenário liquidez_v13). O nível flexível nunca troca o papel de uma linha da regra principal."),'),
    ('        ("Maturação", f"A companhia precisa de {config[\'minimum_prior_usable_quarters\']} observações anteriores utilizáveis antes de entrar na principal."),',
     '        ("Maturação (v14)", "Sem regra na principal (decisão do pesquisador de 19/10/2026): TTM e ativo médio já carregam o histórico que os "\n'
     '                            "indicadores pedem. A regra da v13 (4 formações anteriores elegíveis) é o cenário com_maturacao_4; a avaliação fora da "\n'
     '                            "amostra conta o histórico ex ante (prior_eligible_formations)."),'),
    ('    r = title(ws, "Qualidade dos dados", f"Portão de qualidade da entrega: {gate[\'situacao\']} · marcas por linha, sem exclusão da amostra principal · trava contra a v12.4")',
     '    r = title(ws, "Qualidade dos dados", f"Portão de qualidade da entrega: {gate[\'situacao\']} · marcas por linha, sem exclusão da amostra principal · trava contra a v13")'),
    ('    r = section(ws, r, "Trava contra a v12.4 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v12.4: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v13: {br(lock[\'linhas_v12\'])} linhas de "',
     '    r = section(ws, r, "Trava contra a v13 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v13: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v14: {br(lock[\'linhas_v12\'])} linhas de "'),
    ('    r = para(ws, r, "Nenhuma linha sai. As linhas novas têm causa contábil provada no comparador do painel v13 × v12 ou entram por maturação "\n'
     '                    "(formações anteriores recuperadas completam o histórico mínimo); a disponibilidade de cada regressora recuperada é conferida "\n'
     '                    "(mudancas_de_conjunto_v13.csv). Nas linhas comuns, os retornos são idênticos e os fundamentos só mudam nas companhias documentadas.", ncols=6, height=44)',
     '    r = para(ws, r, "Nenhuma linha sai. Cada linha nova tem todos os motivos de exclusão da v13 explicados: a maturação (fora da principal), a "\n'
     '                    "liquidez do nível flexível, os candidatos corrigidos, a JSL pela série B3 ou a hipótese do ativo anterior individual "\n'
     '                    "(mudancas_de_linhas_v14.csv); a disponibilidade de cada regressora é conferida (mudancas_de_conjunto_v14.csv). Nas linhas "\n'
     '                    "comuns, os fundamentos só mudam nas companhias documentadas e os sinais só nas linhas alteradas na formação.", ncols=6, height=44)'),
    ('        ("Painel contábil v13", "Totais do DFC comparáveis entre os métodos direto e indireto (salvo 13 escopos com totais divergentes); "\n'
     '                                "operando reapresentado aceito quando todos os operandos são posteriores (decisão do pesquisador; algumas células "\n'
     '                                "passam a NA por rotas divergentes, nenhuma regressora da base); datas e valores corrigidos por evidência "\n'
     '                                "documental (Camil, Jalles, BrasilAgro, PetroRecôncavo) e controles do balanço pelo código vigente (Fleury, Vittia)."),\n'
     '        ("Pendências (v13)", "Ficam fora, com a causa documentada: Sinqia 03/2022 (sem total do FCO no ITR), ROA tardios cuja primeira "\n'
     '                             "versão só existe nos metadados da CVM, casos com reapresentação sem ponte ou escopo misto e as janelas com saída "\n'
     '                             "depois do fim do NEFIN (LEIA_ME da base v13)."),',
     '        ("Painel contábil v13", "Totais do DFC comparáveis entre os métodos direto e indireto (salvo 13 escopos com totais divergentes); "\n'
     '                                "operando reapresentado aceito quando todos os operandos são posteriores (decisão do pesquisador; algumas células "\n'
     '                                "passam a NA por rotas divergentes, nenhuma regressora da base); datas e valores corrigidos por evidência "\n'
     '                                "documental (Camil, Jalles, BrasilAgro, PetroRecôncavo) e controles do balanço pelo código vigente (Fleury, Vittia)."),\n'
     '        ("Painel contábil v14", "Uma linha restrita do mesmo período deixa de bloquear a rota quando os operandos são válidos e do mesmo documento "\n'
     '                                "ou de um posterior (marca contexto_restrito_superado); na passagem do individual ao consolidado, o ativo médio usa o "\n'
     '                                "saldo individual do ano anterior quando o consolidado falta ou veio como zero no comparativo (decisão do pesquisador; "\n'
     '                                "marca ativo_anterior_individual). Cada uma tem o seu cenário."),\n'
     '        ("Liquidez e maturação (v14)", "Decisões do pesquisador de 19/10/2026: sem regra de maturação na principal (cenário com_maturacao_4) e "\n'
     '                                       "liquidez afrouxada só como nível flexível (cenário liquidez_v13). Linhas de pouco histórico entram na "\n'
     '                                       "principal: use os cenários e o mínimo ex ante na avaliação fora da amostra."),\n'
     '        ("Pendências (v14)", "Ficam fora, com a causa documentada: os eventos não registrados na série B3 (os proventos da JBS de 2020 a 2025 "\n'
     '                             "não estão na API da B3), as pontas sem negócio (definição do retorno), Sinqia 03/2022, ROA tardios cuja primeira "\n'
     '                             "versão só existe nos metadados da CVM, casos com reapresentação sem ponte ou escopo misto e as janelas com saída "\n'
     '                             "depois do fim do NEFIN (LEIA_ME da base v14 e relatório da avaliação dos gaps)."),'),
    ('        ("Robustez (v12.3 a v13)", "Tabelas de robustez em data/audits/estimacao_v13_20261018/v13:',
     '        ("Robustez (v12.3 a v14)", "Tabelas de robustez em data/audits/estimacao_v14_20261019/v14:'),
    ('        ("Históricos curtos", f"A regra exige 4 formações anteriores elegíveis (conhecidas na formação), não um número de observações finais: "',
     '        ("Históricos curtos", f"Na v14 não há regra de maturação na principal (a da v13 exigia 4 formações anteriores elegíveis): "'),
]


def main():
    text = SRC.read_text("utf8").replace("\r\n", "\n")
    for old, new in EDITS:
        if text.count(old) != 1:
            raise ValueError(f"trecho encontrado {text.count(old)} vezes: {old[:90]!r}")
        text = text.replace(old, new, 1)
    DST.write_text(text, encoding="utf8", newline="\n")
    print(DST)


if __name__ == "__main__":
    main()
