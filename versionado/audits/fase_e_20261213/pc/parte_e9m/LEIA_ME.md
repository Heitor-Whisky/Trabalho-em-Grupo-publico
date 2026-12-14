# E9m: o PL consolidado de 2010 da 003174 (Cia Docas de Imbituba)

Conferência só de leitura feita no PC em 14/12/2026, a pedido da revisão do PR 108 (M2).

## A dúvida

Com a chave estendida, o PL consolidado de 31/12/2010 da 003174 passa a valer R$ 85.263 mil, com não controladores em zero. O PL individual do próprio período é −R$ 72.562 mil.

A diferença no ativo (+160,8 mi) é quase igual à diferença no PL (+157,8 mi). Por isso a revisão levantou a hipótese de que 2010 tenha sido reapresentado, e não de que se trate só de escopo.

## Resposta curta

**Não é reapresentação, e não é um saldo de 2010.** A coluna consolidada "31/12/2010" dos ITR de 2011 é uma cópia do balanço consolidado de **31/03/2011**: as 7 contas não zero conferidas são idênticas, centavo a centavo.

- O individual de 2010 nunca muda. Vale −72.562 de PL e 88.959 de ativo em todos os documentos que o trazem: DFP 2010, os três ITR de 2011, DFP 2011 v1 e DFP 2011 v2.
- Entre 31/12/2010 e 31/03/2011, o PL **individual** passa de −72.562 para +86.368. Ou seja, o salto de PL aconteceu no 1º trimestre de 2011, e o consolidado de 31/03/2011 (85.263) já o inclui.
- A DFP 2011 v1 não traz consolidado de 2010. A DFP 2011 v2 traz esse consolidado zerado, que é o zero marcado na v17.

Com a regra aceita ("aceitar o comparativo"), o PL de 2010 da 003174 entra com o valor de 31/03/2011. Esse valor tem documento, mas está errado para a data.

Fiz o mesmo teste de cópia nas outras 5 companhias da regra (004693, 021334, 024929, 025704 e 026069). Nenhuma tem o comparativo igual ao saldo de um trimestre posterior. **A 003174 é o único caso.**

## Os números (dado aberto da CVM, R$ mil)

Fonte: zips `itr`/`dfp_cia_aberta_2010..2012` no PC, lidos com `python -I` (`linhas_003174_2010.csv`). A DFP 2011 v1 e o ITR 1T11 v2 não estão nos zips atuais da CVM, que guardam só a última versão de cada documento; esses dois vêm das contas candidatas da rodada5, montadas a partir de safras antigas.

| documento | versão (ID) | entrega | escopo | data do saldo | PL (2.03) | ativo (1) | não controladores (2.03.09) |
|---|---|---|---|---|---:|---:|---:|
| DFP 2010 | 1 (6164) | 31/03/2011 | individual | 31/12/2009 | −30.007 | 128.292 | |
| DFP 2010 | 1 (6164) | 31/03/2011 | individual | 31/12/2010 | **−72.562** | **88.959** | |
| DFP 2010 | 1 (6164) | 31/03/2011 | consolidado | — | não há | não há | |
| ITR 1T11 | 2 (8687) e 3 (8744) | 30/05/2011 | individual | 31/12/2010 | −72.562 | 88.959 | |
| ITR 1T11 | 2 e 3 | 30/05/2011 | consolidado | "31/12/2010" | **85.263** | **249.762** | 0 |
| ITR 1T11 | 3 (8744) | 30/05/2011 | individual | 31/03/2011 | 86.368 | 249.405 | |
| ITR 1T11 | 2 e 3 | 30/05/2011 | consolidado | 31/03/2011 | **85.263** | **249.762** | 0 |
| ITR 2T11 | 1 (11093) | 15/08/2011 | individual | 31/12/2010 | −72.562 | 88.959 | |
| ITR 2T11 | 1 (11093) | 15/08/2011 | consolidado | "31/12/2010" | 85.263 | 249.762 | 0 |
| ITR 2T11 | 1 (11093) | 15/08/2011 | consolidado | 30/06/2011 | 85.850 | 218.984 | 0 |
| ITR 3T11 | 1 (12924) | 14/11/2011 | individual | 31/12/2010 | −72.562 | 88.959 | |
| ITR 3T11 | 1 (12924) | 14/11/2011 | consolidado | "31/12/2010" | 85.263 | 249.762 | 0 |
| ITR 3T11 | 1 (12924) | 14/11/2011 | consolidado | 30/09/2011 | 101.689 | 260.202 | 0 |
| DFP 2011 | 1 (15733) | 30/03/2012 | individual | 31/12/2010 | −72.562 | 88.959 | |
| DFP 2011 | 1 (15733) | 30/03/2012 | consolidado | 31/12/2010 | não há | não há | |
| DFP 2011 | 2 (16150) | 12/04/2012 | individual | 31/12/2010 | −72.562 | 88.959 | |
| DFP 2011 | 2 (16150) | 12/04/2012 | consolidado | 31/12/2010 | 0 | 0 | 0 |
| DFP 2011 | 2 (16150) | 12/04/2012 | consolidado | 31/12/2011 | 99.850 | 269.250 | 0 |

Conferi conta a conta, no ITR 1T11 v3, a coluna consolidada "31/12/2010" contra a de 31/03/2011. As duas são iguais em ativo total (249.762), caixa (868), empréstimos de curto prazo (17.071) e de longo prazo (4.774), PL (85.263) e não controladores (0). As contas candidatas da rodada5 dão o mesmo resultado nas 7 contas não zero, nas versões 2 e 3 do ITR (`copia_coluna_comparativa.csv`).

## Respostas às três perguntas

1. **O comparativo individual de 31/12/2010** vale −72.562 de PL e 88.959 de ativo no ITR 12924, na DFP 2011 v1 e na DFP 2011 v2, como em todos os outros documentos. Ele nunca é ~85 mi.
2. **O comparativo consolidado de 2010**, documento a documento, está na tabela. Vale 85.263 nos ITR 1T11 (30/05/2011), 2T11 (15/08/2011) e 3T11 (14/11/2011). Não aparece na DFP 2011 v1 (30/03/2012) e vale 0 na DFP 2011 v2 (12/04/2012). Nos ITR, é sempre igual ao consolidado de 31/03/2011.
3. **Nota explicativa sobre reapresentação ou ajuste de 2010:** não consegui conferir. Não há PDF dos ITR de 2011 nem da DFP 2011 da 003174 no PC, e baixar da CVM precisa da autorização do Heitor. Os números não indicam reapresentação: o individual de 2010 é o mesmo em todas as versões, e o consolidado "de 2010" coincide com o de 31/03/2011.

## O que isso muda

A decisão "aceitar o comparativo" foi tomada com este caso de exemplo. Os números mostram que, na 003174, o comparativo não é um saldo de 2010.

Se a regra deve barrar esse caso sem tratar a 003174 de forma especial, uma condição igual para todas seria esta: **recusar o comparativo consolidado que é idêntico, em todas as contas não zero, ao saldo consolidado de um trimestre posterior**. No conjunto da E9l, essa condição só pega a 003174.

## Arquivos

| arquivo | conteúdo |
|---|---|
| `linhas_003174_2010.csv` | linhas da 003174 nos zips da CVM (BPA e BPP, consolidado e individual, 2009 a 2012, contas 1, 1.01.01, 2.01.04, 2.02.01, 2.03 e 2.03.09), com zip, sha256 e data de entrega |
| `copia_coluna_comparativa.csv` | para cada documento que ficou no lugar de um zero comparativo na E9l, quantas contas do comparativo consolidado são iguais ao saldo de cada trimestre posterior |
| `scripts/e9m_1_zips.py` | leitura dos zips (`python -I`, só biblioteca padrão) |
| `scripts/e9m_2_copia.py` | teste de cópia sobre as contas candidatas da rodada5 |
