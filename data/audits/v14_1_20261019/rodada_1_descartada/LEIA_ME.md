# Primeira rodada da v14.1 (descartada)

A primeira rodada (15:37 a 16:38 de 19/10/2026) usou a chave `same_reference_documents` na forma do commit 872d1b7. Ela também
admitia, para contas ausentes do documento fixado, refilings de referências **anteriores**. O comparador ([diferencas_v14_1_v14_pit.csv](diferencas_v14_1_v14_pit.csv)) mostrou 50 células em 12 companhias.
- Só as da Sinqia e da BR_CVM_008427 (03/2011) vinham de um documento posterior da mesma referência.
- As demais (capex intangível, EBITDA da BR_CVM_004170, capital investido da BR_CVM_025070) vinham de documentos de referências anteriores. Isso fica fora da regra aprovada.

O motor foi restrito (passo próprio, só nas datas de documentos da mesma referência e só com operando desses documentos), e a rodada foi refeita. Esta pasta guarda o registro.
