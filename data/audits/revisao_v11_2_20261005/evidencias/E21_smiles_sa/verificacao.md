# E21 (Smiles S.A. original, CVM 023140): verificação independente (05/10/2026)

**Resultado: os 8 itens (E21-01 a E21-08) foram confirmados; 0 divergências, 0 correções.** Por isso não há arquivos `_verificado`. O detalhe de cada item está em [verificacao.json](verificacao.json). Tentei refutar cada ponto; os que sobraram são ressalvas, não erros.

## Recomendações

1. **Janela de 2017-06-30: incluir com alerta explícito.**
   - **O retorno é válido.** É a mesma posição econômica: troca 1 por 1 do SMLE3 pelo SMLS3, sem diluição e com a Webjet valorada em zero. O aviso de 29/09/2017 diz que as ações negociadas como SMLE3 são da Smiles Fidelidade, que incorporou a Smiles S.A.
   - **Não há evento nas ações dentro da janela.** O número de distribuição fica em 113 de 03/07 a 04/10, sem marca B, G, C ou S. O JCP com ex em 03/07 cai no pregão de entrada, portanto fora do retorno. O JCP com ex em 05/10 vem depois da saída (02/10).
   - **Os pregões são normais.** São 65 pregões, com volume financeiro médio de R$ 47,7 milhões (R$ 43,9 milhões no semestre anterior) e nenhum buraco.
   - **O alerta se justifica por dois motivos.** É a primeira janela do painel v11.1 com entrada depois do cancelamento do registro do emissor. Os dados contábeis da formação (ITR 1T17 da 023140) são do emissor extinto, enquanto o retorno é das ações da 024252. As 9 linhas de 7 companhias com saída depois do cancelamento, como a LAME3, têm formação e entrada antes dele e `janela_com_alerta = False`. Uma flag específica serve tanto quanto reusar `janela_com_alerta`. A decisão final é do usuário.
2. **DFP 2012: contar.**
   - A regra escrita (3.11 não nulo) passa. A regra aplicada de fato ao universo v11 (round15, `auditar_historico_inicial.py`) conta o ano pela presença de linhas DRE ÚLTIMO, sem teste de valor.
   - A contagem estrita (lucro diferente de zero, 4 DFP) é uma terceira regra, nunca aplicada às outras 368. A Vigor Alimentos (CVM 22772) tem exatamente 5 DFP (2011 a 2015) e o de 2011 tem 3.11 = 0, então também cairia nela. CELGPAR, Auren e CESP têm um DFP com 3.11 = 0, mas passam com folga.
   - **Efeito nas formações de 2015 a 2017: nenhum no conteúdo.** As variáveis (ROA TTM, crescimento da receita no mesmo documento, ativo do ano anterior) só chegam a 2013 e 2014; nenhuma usa a DFP 2012. A contagem alternativa só liga ou desliga a companhia inteira, ou seja, as 9 janelas juntas. Adotá-la só para a Smiles seria inconsistente; para a base toda, tiraria também a Vigor. Isso é decisão do usuário.

## O que foi conferido

### 1. Identidade (E21-01 e E21-03)
- **Cadastro (E11, sha256 8722...4ec0).** A 023140 é a Smiles S.A. (CNPJ 15.912.764/0001-20), com registro em 25/04/2013 e cancelamento em 01/07/2017 por incorporação. A 024252 é a Smiles Fidelidade (CNPJ 05.730.375/0001-20), com registro em 10/10/2017 e cancelamento em 01/09/2021.
- **Fontes.** Os sha256 dos 41 arquivos de `fontes.json` conferem.
- **Reorganização.** Os FRs de 06/06, 30/06, 01/07, 04/08 e 18/10/2017 confirmam a AGE da Smiles S.A. em 30/06 e a da incorporadora (eficácia) em 01/07. A troca é de 1 ON por 1 ON, com 123.856.952 ações novas, e o último pregão do SMLE3 é 20/10.
- **COTAHIST.** O SMLE3 tem 1.113 pregões BDI 02, de 29/04/2013 a 20/10/2017, todos com o ISIN BRSMLEACNOR1. O SMLS3 vai de 23/10/2017 a 04/06/2021.
- **Sem dupla contagem.** DFP 2016 e ITR 1T17 e 2T17 da 024252 (ids 69097, 69098 e 69099, entregues em 13/10/2017) têm receita zero e prejuízo, contra receita de 1.548.109 e lucro de 548.273 mil na DFP 2016 da 023140. Na `base_principal` v11.1 (sha256 b0fd...8064), a 024252 tem 5 linhas, de 2019-12-31 a 2020-12-31. Entre 2015-06-30 e 2017-06-30 ela tem 0, e a 023140 também tem 0.
- **Ressalva de contexto.** O ITR 2T17 da 023140 foi entregue em 03/08/2017, depois da extinção, e não é conhecido na formação de 2017-06-30.

### 2. Documentos DFP/ITR (E21-02)
- **ZIPs relidos de forma independente.** São 21 documentos da 023140: DFP 2012 a 2016 e 16 ITR em 14 datas de 2013 a 2017. O 1T13 e o 2T17 têm duas versões, e só a v2 tem DRE.
- **DFP 2012.** O id 26415 cobre 10/06 a 31/12/2012, com 3.01 = 3.11 = 0, porque a companhia era pré-operacional.

### 3. Candidato (E21-04)
- O esquema é idêntico ao dos 644 candidatos v11.1 (sha256 28bb...a85b): mesmas 12 colunas, na mesma ordem.
- O `instrument_id` recalculado com `candidate_instrument_id` é fa42fc14...fcba0e, igual ao da linha.
- Há zero colisões de company_id, ticker, isin, provider_symbol e instrument_id. O SMLS3 não sobrepõe o intervalo.

### 4. Os 15 proventos, um a um (E21-06)
Valor e data ex conferem literalmente com o aviso e com o sha256 do PDF. Cada ex tem mudança do número de distribuição e a marca do tipo na COTAHIST.

| # | Ex | Tipo | R$/ação | Documento | Dist. | Marca |
|---|---|---|---|---|---|---|
| 1 | 09/08/2013 | Dividendo | 0,1540984037 | Aviso 08/08/2013 | 100 para 101 | EDJ |
| 2 | 09/08/2013 | JCP | 0,1496964426 | Aviso 08/08/2013 | 100 para 101 | EDJ |
| 3 | 02/05/2014 | Dividendo | 1,3124657076 | Aviso 30/04/2014 | 101 para 102 | ED |
| 4 | 04/07/2014 | Restituição de capital | 8,170105919 | FR 03/07/2014 | 102 para 103 | ER |
| 5 | 23/12/2014 | JCP | 0,2630671 | Aviso 18/12/2014 | 103 para 104 | EJ |
| 6 | 20/04/2015 | Dividendo | 1,935115208 | Aviso 17/04/2015 | 104 para 105 | ED |
| 7 | 30/06/2015 | JCP | 0,05741663 | Aviso 29/06/2015 | 105 para 106 | EJ |
| 8 | 10/12/2015 | JCP | 0,15228314 | Aviso 08/12/2015 | 106 para 107 | EJ |
| 9 | 16/12/2015 | JCP | 0,033535847 | Aviso 14/12/2015 | 107 para 108 | EJ |
| 10 | 02/05/2016 | Dividendo | 2,72114093 | Aviso 29/04/2016 | 108 para 109 | ED |
| 11 | 03/10/2016 | JCP | 0,152397249 | Aviso 05/09/2016 | 109 para 110 | EJ |
| 12 | 02/01/2017 | JCP | 0,030269443 | Aviso 26/12/2016 | 110 para 111 | EJ |
| 13 | 20/03/2017 | Dividendo | 4,186773376 | Aviso 21/03/2017 (v3) | 111 para 112 | ED |
| 14 | 03/07/2017 | JCP | 0,118672651 | Aviso 06/06/2017 | 112 para 113 | EJ |
| 15 | 05/10/2017 | JCP (Smiles Fidelidade) | 0,074013382 | Aviso 29/09/2017 | 113 para 114 | EJ |

- **Contagem de mudanças.** O número de distribuição vai de 100 a 114 em exatamente 14 pregões (a linha 1 e a 2 compartilham o de 09/08/2013). Não há outra mudança nem marca de dinheiro fora desses 14 blocos. Faltantes: 0.
- **Teste de sanidade extra.** Dividindo o valor total do aviso pelo valor por ação, a contagem de ações vai de 122,17 milhões (2013) a 123.856.952 (06/2017) e 123.856.953 (09/2017, com a ação da GOL). Isso bate com o FR de 06/06/2017.
- **Restituição de 2014.** O fechamento cai de 46,25 para 38,02, coerente com os R$ 8,17.

### 5. Série (E21-07) e janelas (E21-08)
- **Recálculo independente.** Usei a convenção g = P/(P_anterior - D), com reinvestimento no ex, os fechamentos brutos da COTAHIST e os 14 valores digitados por mim a partir dos avisos. O adjusted_close da série é igual ao meu produto acumulado, a menos de uma constante em todas as 1.113 barras. Rodei também `b3_total_return.total_return` com esses eventos: 0 quebras e diferença máxima de 0,0 contra a série. Sem os eventos, são 14 quebras `unrecorded_cash_event`.
- **Arquivos de controle.** Os 5 arquivos de quebras, saltos e proventos têm só cabeçalho. Os sha256 do manifest conferem.
- **Janelas.** O retorno total de cada janela é igual ao de `janelas_candidatas.csv` (diferença máxima 2e-15):

| Formação | Retorno total | Retorno de preço |
|---|---|---|
| 2015-06-30 | -42,73% | -42,73% |
| 2015-09-30 | +16,10% | +15,54% |
| 2015-12-31 | +7,86% | +7,86% |
| 2016-03-31 | +29,31% | +20,49% |
| 2016-06-30 | +10,48% | +10,48% |
| 2016-09-30 | -18,99% | -19,04% |
| 2016-12-31 | +53,15% | +42,82% |
| 2017-03-31 | -4,16% | -4,16% |
| 2017-06-30 | +35,98% | +35,98% |

- **Entradas e saídas.** As datas que derivei coincidem com `smiles_limite_potencial_formacoes.csv`, com `potential_upper_bound = True` nas 9.
- **Sem os proventos documentados** quebram exatamente 2015-09-30, 2016-03-31, 2016-09-30 e 2016-12-31.

### 6. Yahoo (E21-05)
- Conferi a resposta arquivada: o sha256 f0b5...1769 bate com `fontes.json`, o HTTP é 404 e o erro é "No data found, symbol may be delisted".
- **Não reconsultei o Yahoo**, porque a rede aprovada é CVM e B3. Foi uma única consulta, mas a decisão não depende dela: o preço vem da série B3.

## Observações fora do escopo dos 8 itens
- No ITR 3T17 da 024252, o acumulado de 2017 é igual ao trimestre, porque a incorporação só entra a partir de 01/07/2017. Isso afeta só a leitura contábil de 2017 da 024252, que não está nas formações de 2015 a 2017.
- O ITR 1T13 (v1) e o 2T17 (v1) não têm linhas de DRE no dado aberto. O alerta de primeira versão ausente deve continuar tratando esses casos.
