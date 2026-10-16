"""E12: grava resultado.json (mesmo conteúdo do retorno estruturado). Uso (da raiz):
python data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/gravar_resultado.py"""
from pathlib import Path
import json

P = 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom'
PASTA = Path('data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom')
CP = {"company_id": "BR_CVM_015423", "start": "2020-06-30", "end": "2024-12-10",
      "reason": "Atom Empreendimentos e Participações (ATOM3), exercícios não financeiros de 2019 a 2024 (educação e publicações financeiras, receita de venda >= 88,9% da receita total por exercício): start na primeira formação com demonstração PIT de 2019 em diante (DFP 2019 v2 e ITR 1T20 entregues em 22 e 25/05/2020); end no último pregão antes da cisão da Atom Educação e da alienação de controle à Fictor (11/12/2024). Exercícios 2017-2018 (mesa proprietária) são financeiros e ficam fora (E12, revisão v11)."}

itens = [
  dict(id="E12-01", empresa="Inepar Telecomunicações / Atom Participações (CVM 015423)", company_id="BR_CVM_015423", ticker="INET3, ATOM3",
       achado="Regime Inepar Telecom até 30/03/2017: holding de telecomunicações com atividades paralisadas desde 2000, incluída na RJ do grupo Inepar (excluída em 07/02/2017); pregões em BDI 08 de 02/09/2014 a 22/03/2017; DFP 2016 sem receita de venda (só 206 mil de receitas financeiras) e prejuízo de 146 mil.",
       decisao="excluir", data_formacao="até 2017-03-31", data_disponibilidade_evidencia="2017-02-07 (DFP 2016); 2020-05-22 (DFP 2018 v3, nota 1)",
       valor_original="manter_excluida (round14)", valor_proposto="fora do company_periods (antes de start = 2020-06-30)",
       evidencias=[f"{P}/textos/dfp_2018_doc93376.txt (nota 1: histórico, RJ do grupo Inepar, exclusão em 07/02/2017)", f"{P}/tabelas/fca_geral.csv (FCA 2016 v2: setor Telecomunicações, em RJ)", f"{P}/tabelas/pregoes_tickers_cotahist.csv (INET3/ATOM3 BDI 08)", f"{P}/tabelas/composicao_resultado_anual.csv (DFP 2016)"],
       criterio_fechamento_atendido=True, observacao="Sem operação; não é o mesmo negócio do regime seguinte."),
  dict(id="E12-02", empresa="Atom Empreendimentos e Participações (CVM 015423), exercícios 2017-2018", company_id="BR_CVM_015423", ticker="ATOM3",
       achado="Atividade preponderante financeira: a AGE de 31/03/2017 transferiu ao emissor a mesa proprietária do controlador; FRE 2018 item 7.2 declara 'principal foco operações de daytrade e arbitragem no mercado financeiro de renda fixa e futuros' e estima 80% das receitas vindas de daytrade, títulos públicos e arbitragem; DFP 2018 nota 12 lista receitas de mesa de trading, renda fixa/crédito e debêntures. DRE consolidada: 2017 receita de venda 0 contra receitas financeiras de 11.993 mil (100% financeira); 2018 (DFP v3) 7.974 contra 8.351 mil (51,1%); ITRs acumulados 1T18 100%, 2T18 99,6%, 3T18 64,1%.",
       decisao="excluir", data_formacao="2017-06-30 a 2020-03-31", data_disponibilidade_evidencia="2019-03-27 (FRE 2018 v5); 2019-09-16 (DFP 2017 v2); 2020-05-22 (DFP 2018 v3)",
       valor_original="manter_excluida (round14, sem data de corte)", valor_proposto="financeira; fora do company_periods",
       evidencias=[f"{P}/textos/fre_2018_v5_doc81590.txt (quadros 829 = item 7.1, 830 = item 7.2, 851 = item 10.2)", f"{P}/textos/dfp_2018_doc93376.txt (notas 1, 12 e 14)", f"{P}/textos/fre_2019_v6_doc92982.txt (item 7.2: mesa com cerca de 245 traders em dez/2018, renda fixa, crédito privado)", f"{P}/tabelas/composicao_resultado_anual.csv", f"{P}/tabelas/composicao_resultado_itr_acumulado.csv"],
       criterio_fechamento_atendido=True,
       observacao="Pela disponibilidade PIT não muda linhas na regra principal: as versões sobreviventes dos ITR 2T17 a 3T19 e das DFP 2017-2018 foram entregues entre 26/04/2019 e 22/05/2020, então nenhuma formação de 31/12/2017 a 31/03/2020 tem demonstração com até 200 dias. Mas, com start em 2018-06-30, o cenário sem limite de idade usaria os ITR de 2018 (21 linhas contra 13) e, com start em 2017-03-31, o ITR 1T17 contaria na maturidade (16 linhas); por isso o start proposto é 2020-06-30."),
  dict(id="E12-03", empresa="Atom Empreendimentos e Participações (CVM 015423), exercícios 2019 a 10/12/2024", company_id="BR_CVM_015423", ticker="ATOM3",
       achado="Atividade preponderante não financeira (educação e publicações do segmento financeiro, com mesa proprietária residual): receita de venda (3.01) = 94,4% (2019), 88,9% (2020), 95,7% (2021), 94,1% (2022), 89,7% (2023) e 97,0% (9M2024) da receita total (3.01 + receitas financeiras + ganhos de capital líquidos positivos); em todos os 18 ITRs acumulados de 1T19 a 3T24 a parcela financeira fica entre 1,2% e 32,2% (máximo no 1T20). FRE 2020-2023 descrevem a área educacional como principal fonte de receita e a tesouraria como volátil e residual. FCA de 2017 a 2024: 'Emp. Adm. Part. - Sem Setor Principal', 'Holding de instituições não financeiras'.",
       decisao="incluir", data_formacao="2021-06-30 a 2024-06-30 (13 datas estimadas)",
       data_disponibilidade_evidencia="2020-05-22 (DFP 2019 v2 e ITRs 2019 v2); 2020-05-25 (ITR 1T20); classificação de cada exercício conhecida na entrega da respectiva DFP/ITR",
       valor_original="manter_excluida (round14: 'mudanças de atividade sem data de corte verificável'); 0 linhas",
       valor_proposto="company_periods " + json.dumps(CP, ensure_ascii=False) + "; estimativa 13 linhas brutas (2021-06-30 a 2024-06-30), 12,2 calibradas pelo fator 0,938 da round14",
       evidencias=[f"{P}/tabelas/composicao_resultado_anual.csv", f"{P}/tabelas/composicao_resultado_itr_acumulado.csv", f"{P}/textos/dfp_2019_doc93381.txt", f"{P}/textos/dfp_2020_doc101025.txt (nota 15 receita líquida; resultado financeiro com ganho de capital de 3.474 mil)", f"{P}/textos/dfp_2021_doc112448.txt", f"{P}/textos/dfp_2022_doc123524.txt", f"{P}/textos/dfp_2023_doc134239.txt", f"{P}/textos/fre_2022_v5_doc125676.txt (item 7.2)", f"{P}/textos/fre_2023_v3_doc134771.txt (itens 1.2 e 1.3: 'a principal fonte de receita da Companhia é a área de educacional')", f"{P}/tabelas/estimativa_linhas_por_data.csv", f"{P}/tabelas/estimativa_linhas_resumo.csv"],
       criterio_fechamento_atendido=True,
       observacao="Depende de o pesquisador adotar a regra de predominância (> 50% da receita total); pela leitura estrita (qualquer operação com capital próprio em bolsa = financeira) o regime inteiro sai e a 015423 rende 0 linhas. A 015423 não está no painel v10g nem nas 335: as linhas exigem a rodada contábil v11 (fase 5) e a coleta de mercado de ATOM3 (fase 4). Presença de ATOM3 de 100% no ano anterior em todas as 17 datas do período. As datas de 2020-06-30 a 2021-03-31 só contam para a maturidade; nelas o crescimento da receita TTM alcança trimestres de 2018 (exercício financeiro), mas nenhuma linha final usa 2018 (a primeira, 2021-06-30, compara 2T20-1T21 com 2T19-1T20); se alguma dessas datas falhar nos filtros, a maturidade atrasa e 13 é teto. Alerta: o lucro do 1T24 (22.934 mil) inclui IR/CS diferido de 20.049 mil (crédito sobre prejuízo fiscal reconhecido em 30/03/2024 e revertido pela nova administração na DFP 2024); afeta a linha de 2024-06-30."),
  dict(id="E12-04", empresa="Cisão da Atom Educação e Editora (CVM 027677) e alienação de controle da 015423", company_id="BR_CVM_015423", ticker="ATOM3 -> FICT3; ATED3",
       achado="AGE de 17/10/2024 aprovou a cisão parcial proporcional com versão à Atom Educação, a alienação de controle e o novo objeto social (eficácia suspensa); registro CVM da Atom Educação em 18/10/2024; cisão efetiva e controle transferido em 11/12/2024 (FRE 015423 2024 v4 itens 1.1/1.12/1.14; FRE 027677 2024 v5 item 1.12). Na COTAHIST, 10/12/2024 é o último pregão de ATOM3 com direito (3,85; dist 106) e 11/12/2024 é o ex-cisão (2,85; dist 107) e o primeiro pregão de ATED3 (1,57); ATOM3 até 18/12/2024 e FICT3 (novo ISIN) desde 19/12/2024. A DFP 2024 (nota 1) fala em cisão 'efetivada em 30/11/2024', data contábil que diverge do FRE.",
       decisao="corrigir", data_formacao="2024-09-30 (primeira formação afetada)", data_disponibilidade_evidencia="2024-11-08 (ITR 3T24: AGE de 17/10); 2025-01-08 (FRE 027677 v5); 2025-05-12 (DFP 2024 v4); 2025-05-16 (FRE 015423 2024 v4)",
       valor_original="sem data de corte verificável (round14)", valor_proposto="data da cisão = 11/12/2024; end do company_periods = 2024-12-10",
       evidencias=[f"{P}/tabelas/datas_cisao_controle.csv", f"{P}/tabelas/pregoes_em_torno_da_cisao.csv", f"{P}/textos/fre_2024_v4_doc147979.txt (itens 1.1, 1.12, 1.14, 1.16)", f"{P}/textos/fre_atom_educacao_2024_v5_doc144182.txt (item 1.12)", f"{P}/textos/itr_2024T3_doc142822.txt (eventos subsequentes)", f"{P}/textos/dfp_2024_doc147424.txt (nota 1)"],
       criterio_fechamento_atendido=True,
       observacao="Qualquer end entre 2024-09-30 e 2025-01-01 dá as mesmas linhas, porque a janela da formação de 30/09/2024 sai em 02/01/2025; a escolha de 10/12/2024 também é robusta à data contábil de 30/11/2024."),
  dict(id="E12-05", empresa="Formação de 30/09/2024 da 015423 (janela do 4T24)", company_id="BR_CVM_015423", ticker="ATOM3/FICT3",
       achado="A janela de 01/10/2024 a 02/01/2025 contém a AGE de 17/10/2024 (ATOM3 de 2,48 para 4,05 em 18/10), a distribuição das ações ATED3 sem fator (ex em 11/12/2024), a troca de controle e de objeto social e a troca de código/ISIN (FICT3 em 19/12/2024).",
       decisao="excluir", data_formacao="2024-09-30", data_disponibilidade_evidencia="retorno conhecido em 2025-01-02 (saída da janela)",
       valor_original="(não existia linha)", valor_proposto="fora do company_periods (saída da janela depois de end = 2024-12-10)",
       evidencias=[f"{P}/tabelas/pregoes_em_torno_da_cisao.csv", f"{P}/tabelas/estimativa_linhas_por_data.csv", f"{P}/tabelas/datas_cisao_controle.csv"],
       criterio_fechamento_atendido=True, observacao="Fica fora pelo end, sem precisar de suspensão de retorno."),
  dict(id="E12-06", empresa="Fictor Alimentos / FASA S.A. - Em Recuperação Judicial (CVM 015423), desde 11/12/2024", company_id="BR_CVM_015423", ticker="FICT3, FASA3",
       achado="Novo controle (Fictor Holding e AQWA) e novo objeto social (proteína animal) desde 11/12/2024; FRE 2024 v4 item 1.2: holding pura sem operações próprias na data do formulário; FCA 2025 v5 e 2026 v9: 'Emp. Adm. Part. - Alimentos'; FICT3 em BDI 08 desde 27/02/2026 e situação 'Em Recuperação Judicial' desde 17/04/2026; FASA3 desde 31/08/2026.",
       decisao="excluir", data_formacao="2024-12-31 em diante", data_disponibilidade_evidencia="2025-05-12 (DFP 2024 v4); 2025-05-16 (FRE 2024 v4); 2026-09-03 (FCA 2026 v9)",
       valor_original="manter_excluida", valor_proposto="fora do company_periods (depois de end = 2024-12-10)",
       evidencias=[f"{P}/textos/fre_2024_v4_doc147979.txt (itens 1.2, 1.3, 1.12, 1.14, 1.16)", f"{P}/textos/dfp_2024_doc147424.txt (nota 1, relatório da administração)", f"{P}/tabelas/fca_geral.csv", f"{P}/tabelas/fca_indice_entregas.csv", f"{P}/tabelas/pregoes_tickers_cotahist.csv"],
       criterio_fechamento_atendido=True, observacao="Quebra de continuidade econômica; o novo negócio não tem 5 anos de ITR e DFP. Não se trata de exclusão por RJ (RJ continua admitida)."),
  dict(id="E12-07", empresa="Setor das linhas recuperadas da 015423", company_id="BR_CVM_015423", ticker="ATOM3",
       achado="O cadastro da referência traz o setor atual 'Emp. Adm. Part. - Alimentos' (macro 'Consumo'), anacrônico para 2021-2024. O FCA vigente no período (2017 v6, entregue em 14/07/2017, até 2024 v2, entregue em 20/12/2024) declara 'Emp. Adm. Part. - Sem Setor Principal'.",
       decisao="corrigir", data_formacao="2021-06-30 a 2024-06-30",
       data_disponibilidade_evidencia="FCA 2020 v1 (2020-04-03), 2021 v3 (2021-11-17), 2022 v2 (2022-04-22), 2023 v2 (2023-04-28), 2024 v2 (2024-12-20)",
       valor_original="sector = 'Emp. Adm. Part. - Alimentos'; macro_sector = 'Consumo'",
       valor_proposto="sector = 'Emp. Adm. Part. - Sem Setor Principal'; macro_sector = 'Holdings sem setor principal' (mapeamento já existente em sector_groups da configuração v9)",
       evidencias=[f"{P}/tabelas/fca_geral.csv", f"{P}/tabelas/fca_indice_entregas.csv", f"{P}/tabelas/setor_por_periodo.csv"],
       criterio_fechamento_atendido=True, observacao="Regra: setor CVM declarado no FCA vigente no período (como em UNIVERSO_277.md), separado da classificação financeira/não financeira, que vem da composição do resultado."),
  dict(id="E12-08", empresa="Atom Educação e Editora S.A. (CVM 027677)", company_id="BR_CVM_027677", ticker="ATED3",
       achado="Companhia aberta desde 18/10/2024 (FCA: setor 'Educação'; atividade inclui 'gestão de capital próprio'); ATED3 negociada desde 11/12/2024; menos de 5 anos com ITR e DFP. Recebeu o negócio educacional da 015423 na cisão.",
       decisao="manter", data_formacao="", data_disponibilidade_evidencia="2024-10-22 (FCA 2024 v2); 2025-01-08 (FRE 2024 v5)",
       valor_original="Excluída na referência inicial (menos de 5 anos com ITR e DFP)", valor_proposto="continua excluída; sem encadeamento com a 015423",
       evidencias=[f"{P}/tabelas/fca_geral.csv", f"{P}/textos/fre_atom_educacao_2024_v5_doc144182.txt", f"{P}/tabelas/pregoes_tickers_cotahist.csv"],
       criterio_fechamento_atendido=True, observacao="Ligar ATED3 ao histórico da ATOM3 seria uma sucessão nova fora da janela do universo (contraponto 5 do PLANO_V11); não proposto."),
]

regra = ("Setor por período (regra geral, não casuística): (1) o setor da linha é o setor CVM declarado no FCA vigente no período (última versão entregue até a data), não o do cadastro atual. "
         "(2) Quando esse setor é genérico ('Emp. Adm. Part. - Sem Setor Principal' ou equivalente) e o FRE declara um segmento de operação com capital próprio em bolsa (mesa proprietária, tesouraria, day trade, arbitragem), intermediação, crédito ou seguros, cada exercício é classificado pela DRE consolidada: financeiro se (receitas financeiras 3.06.01 + ganhos de capital líquidos positivos fora de 3.06.01) > 50% de (receita de venda 3.01 + essas receitas); não financeiro caso contrário. Sem receita de venda e com receitas financeiras positivas, financeiro. "
         "(3) Companhia com exercícios financeiros e não financeiros entra só pelos não financeiros, num único company_periods: start = primeira data de formação em que o documento usado (até 200 dias) é de exercício não financeiro e já foi entregue à CVM, de modo que, depois da maturidade de 4 datas, as linhas finais só usem insumos de exercícios não financeiros (inclusive os de crescimento, que alcançam até 8 trimestres); end = último pregão antes do evento que encerra o regime (cisão, troca de objeto social ou de controle). "
         "(4) A leitura estrita (qualquer operação com capital próprio = financeira) fica como cenário de sensibilidade. "
         "Para a 015423: 2017-2018 financeiros, 2019-2024 não financeiros, company_periods " + json.dumps(CP, ensure_ascii=False) + ".")

pend = [
  "Pesquisador: adotar a regra de predominância (> 50% da receita total) ou a leitura estrita (0 linhas da 015423).",
  "Aplicar a mesma verificação documental aos 11 emissores selecionados na referência com setor 'Emp. Adm. Part. - Sem Setor Principal' (BR Properties, Cemepe, Aliança da Bahia, CSU Digital, Dexxos, Embpar, Monteiro Aranha, OSX, São Carlos, Trevisa, Ybyrá Capital), para que a regra não valha só para a 015423.",
  "Fases 2, 4 e 5: registrar a 015423 no universo v11 (round15) como recuperada por período; extrair as DFs de 2019 a 2024 na rodada contábil v11 (a companhia não está no painel v10g); coletar o mercado de ATOM3 (Yahoo e séries B3 na fase 4). O número final (estimativa de 13 brutas, 12,2 calibradas) depende dos filtros de indicadores e de retorno.",
  "Alerta de lucro na linha de 2024-06-30: IR/CS diferido de 20.049 mil no 1T24 (crédito sobre prejuízo fiscal), revertido pela nova administração na DFP 2024; decidir sinalização ou sensibilidade.",
  "Divergência de data registrada: DFP 2024 (nota 1) diz cisão efetivada em 30/11/2024; FRE da 015423 e da 027677 e COTAHIST dão 11/12/2024. O end 2024-12-10 é robusto às duas.",
]

resumo = ("Fictor/Atom (CVM 015423). O regime Atom não é homogêneo. Nos exercícios de 2017 e 2018 a atividade preponderante é financeira: mesa proprietária, renda fixa e crédito. A receita total é 100% financeira em 2017 e 51,1% em 2018 (DFP v3; 99,6% no ITR 2T18), e o FRE 2018 declara 80% das receitas vindas de day trade e arbitragem. "
          "De 2019 a 2024 a atividade preponderante é educação e publicações financeiras: a receita de venda responde por 88,9% a 97,0% da receita total por exercício, e a parcela financeira fica em no máximo 32,2% nos ITRs acumulados. "
          "Cisão da Atom Educação (027677): aprovada na AGE de 17/10/2024 e efetiva em 11/12/2024 (FRE e COTAHIST: ex-cisão de ATOM3 e primeiro pregão de ATED3). A DFP 2024 cita 30/11/2024 como data contábil. O controle passou à Fictor em 11/12/2024, e FICT3 negocia desde 19/12/2024. "
          "Conclusão: recuperar só a parte não financeira, com company_periods start 2020-06-30 e end 2024-12-10, e excluir 2017-2018 e o regime Fictor. "
          "Estimativa (regra da round14, 200 dias, maturidade de 4 datas): 13 linhas brutas, de 2021-06-30 a 2024-06-30, ou 12,2 calibradas. São menos que as 15 a 22 do plano porque as versões sobreviventes das demonstrações de 2017 a 2019 só foram entregues entre 2019 e 2020: nenhuma formação de 31/12/2017 a 31/03/2020 tem demonstração PIT. "
          "Setor das linhas: 'Emp. Adm. Part. - Sem Setor Principal' (FCA vigente), não 'Alimentos'. Pela leitura estrita (qualquer operação com capital próprio = financeira), a companhia rende 0 linhas.")

arquivos = [f"{P}/{x}" for x in ["resultado.json", "LEIA_ME.md", "analisar.py", "setor_periodo.py", "extrair_fre_textos.py", "gravar_resultado.py",
    "tabelas/composicao_resultado_anual.csv", "tabelas/composicao_resultado_itr_acumulado.csv", "tabelas/dre_composicao_todos_escopos.csv",
    "tabelas/documentos_015423_entrega_cvm.csv", "tabelas/estimativa_linhas_por_data.csv", "tabelas/estimativa_linhas_resumo.csv",
    "tabelas/setor_por_periodo.csv", "tabelas/datas_cisao_controle.csv", "tabelas/fca_indice_entregas.csv", "tabelas/pregoes_tickers_cotahist.csv",
    "tabelas/pregoes_em_torno_da_cisao.csv", "tabelas/manifest_analise.json",
    "textos/fre_2018_v5_doc81590.txt", "textos/fre_2019_v6_doc92982.txt", "textos/fre_2020_v5_doc102800.txt", "textos/fre_2021_v4_doc113894.txt",
    "textos/fre_2022_v5_doc125676.txt", "textos/fre_2023_v3_doc134771.txt", "textos/fre_2024_v4_doc147979.txt", "textos/fre_atom_educacao_2024_v5_doc144182.txt"]]

out = dict(tema="E12_fictor_atom", resumo=resumo, itens=itens, regra_proposta=regra, arquivos_gravados=arquivos, pendencias=pend, usou_rede=True)
(PASTA / 'resultado.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf8')
print('ok', len(itens))
