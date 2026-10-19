# Sinqia (BR_CVM_022799), FCO de 03/2022: conferência do documento original (18/10/2026)

**Pergunta.** O FCO TTM da formação de 03/2022 pode ser recuperado pelo ITR de 31/12/2021, versão 1 (protocolo 112664, recebido em 2022-03-17)? É o documento da observação no corte.

**Fonte.** O pacote oficial do RAD da CVM, baixado por [baixar.py](baixar.py):
- arquivo [fontes/112664.zip](fontes/112664.zip);
- sha256 `5562f13fc4ae80cd33858105f917050a263ea2d240bed159fdb96deb31afdd99`;
- registro em `fontes.json`.

Lida a planilha `DadosDocumento.xlsx` do pacote, aba "DF Cons Fluxo de Caixa". É a mesma informação do XML do documento.

**Achado:**
- o DFC consolidado do ITR 112664 não traz as linhas totais 6.01, 6.02 e 6.03. Começa em 6.01.01.01, e das contas de primeiro nível só aparecem 6.04 e 6.05. Os dados abertos da CVM mostram o mesmo;
- o total de 50.115 mil (exercício de 2021) só aparece no DFP 112710, recebido em 2022-03-18. Esse documento é posterior ao documento fixado da observação e é excluído para essa referência pela regra do primeiro recebimento;
- a soma das sublinhas 6.01.01.x e 6.01.02.x do ITR, pela leitura da planilha, não reproduz os 50.115 mil.

**Decisão.** Nada é recuperado. O FCO dessa formação é informação inexistente no documento conhecido no corte. Calcular o total pelas sublinhas seria uma derivação fora do contrato do motor, que só aceita o total reportado. Usar o DFP do dia seguinte mudaria a data de conhecimento da observação. A ausência fica justificada pela falta de evidência no documento.
