# Dúvidas a fechar antes de abrir os titulares (29/11/2026)

**O Heitor aprovou todas as recomendações em 29/11/2026 (18:19 UTC), antes de abrir titulares.** O texto abaixo é o que foi aprovado. Quando foi enviado, nada tinha sido aplicado e nenhum titular tinha sido aberto. As recomendações não usaram EBITDA calculado. Elas valem para todas as companhias, não só para os casos citados. **A1 e A2 evitam perder dados que o piloto mostrou (CBA e Even); as alternativas mais exigentes estão ao lado.** Fontes: `ferramentas/NOTA.md`, `conferencia_preparo/NOTA.md` e `leitura_piloto/reaplicacao/RELATORIO.md`.

## O que já foi conferido

- As regras P1 a P11 e Q1 a Q3 foram levadas ao `FORMATO_COLETA.md`. Onde o texto aprovado deixa dúvida, ficou a regra anterior até esta decisão. No código mudaram Q2, P6 e P9, além da ligação com os pesos. O autoteste passou em 580 de 580, todos sintéticos.
- **Pesos (W1 e W2):** uma segunda implementação não achou diferença em 2.151.279 comparações sintéticas. As saídas sem pesos não mudaram nos casos testados. O total da base é 2.516 por rodada. Falta o W2 sem holdings (D2). Nada foi medido com dados reais.
- **Afrouxamento:** em 60.000 linhas aleatórias, 155 que eram recusadas passaram a ser aceitas, todas por Q2. O valor continua sem prova pela conta (`nao_verificavel`).
- **P5 no piloto:** a Even **não prova a unidade** e, pelo texto, vira falta. A unidade da CBA está impressa, mas o escopo não é provado. A Ferbasa prova o escopo da p. 5, e a SBF tem os mesmos valores nas duas versões. Fora da Even, não mudou valor, documento, escopo, unidade nem fundamento.
- As 12 linhas do piloto passam em `validar()` com uma conferência fictícia, só na cópia de teste. Isso não confere as regras que dependem da leitura.

## A. Decisões que podem mudar quais valores entram

| Nº | Dúvida | Recomendação | Alternativa |
|---|---|---|---|
| **A1** | **Escopo sem frase clara (CBA, p. 2).** O release diz que as **demonstrações financeiras** são consolidadas, não que os números do release são | Essa frase basta se nenhuma tabela, nota ou título usado indicar outro escopo (individual, controladora, proporcional, "pro forma" ou segmento). Registrar a página em `observacao`. Sem nenhuma frase e sem a comparação de P5, continua sendo falta | Exigir uma frase sobre os números do release. A CBA, o único caso com prova da norma, vira falta |
| **A2** | **Unidade não provada na tabela, mas um gráfico traz o ajustado com unidade própria (Even, p. 19)** | Valor sem unidade ou escopo provado **não concorre**, e as regras de escolha valem entre os que têm prova. A tabela da Even sai, inclusive o EBITDA sem ajuste. Se o gráfico também provar escopo, período e rótulo, a linha fica `lido` só com o ajustado. Se algum faltar, é falta | Falta para todo o exercício, como hoje |
| A3 | Conflito ou falta de prova só em um dos campos, `cvm` ou `ajustado` (P4, Q3 e passo 7) | Um não anula o outro. O campo com problema fica vazio, com o motivo em `observacao`, e o outro continua. Exige mudar o programa, com teste: `ajustado_presenca` ganha `conflito` (valores diferentes) e `sem_prova` (unidade ou escopo). Sem nenhum valor, é falta | Anular a linha toda, como hoje |
| A4 | P5: o que conta como linha igual | Sinais "(-)", "(+)" e "(=)" no começo não contam na descrição. Abreviação ou palavra diferente conta, e a linha não bate. Percentual não conta. A linha que se quer provar pode ser uma das duas, porque o mesmo rótulo e número em uma tabela identificada como consolidada são prova direta. Se só uma tabela imprime o escopo, ele vem dela, desde que a outra não indique outro | Não aceitar a própria linha. O escopo da Ferbasa (p. 5) deixa de ser provado |
| A5 | P1: dúvida só sobre a norma, mas as quatro linhas fecham | "Medida não contábil" não é dúvida sobre a norma. Sem diferença declarada, vale `conciliacao`. Se o documento disser que o valor **difere** da norma, é `rotulo_sem_qualificador` | Sempre `rotulo_sem_qualificador` |
| A6 | P6: conciliação incompleta com linha de ajuste diferente de zero, copiada em `observacao` | Ela impede `declarado`, e o valor fica `rotulo_sem_qualificador`. Só o leitor consegue conferir isso | Aceitar `declarado` |
| A7 | **P9: o programa recusa `conciliacao` quando a nota diz só que as demonstrações seguem a CVM, ou quando o rótulo é "EBITDA CVM"** | O programa **deixa de recusar** `conciliacao` por causa do texto. O leitor usa `declarado` primeiro, quando a declaração é sobre o EBITDA. Os dois vão para a referência `cvm`, então a medição não muda | Manter a recusa. Uma conta que fecha pode ir para `cvm_sem_prova` |
| A8 | Q1 e `declarado`: a linha financeira tem "ex-X", mas o rótulo declara a norma | "ex-X" impede `conciliacao`, não `declarado`, como em Q2 | "ex-X" impede os dois |

## B. Definições de leitura

| Nº | Dúvida | Recomendação |
|---|---|---|
| B1 | "Em reais" (P5) | Na tabela do EBITDA, ou no título ou cabeçalho dela, é unidade `reais`. Em qualquer outro lugar, é só moeda |
| B2 | Motivo da falta sem escopo provado | `escopo_nao_identificado`, que já existe e é mais claro que `outro`. Não muda o resultado |
| B3 | P2: título de tabela (SLC), e ajuste que só aparece no glossário | O título não torna ajustadas todas as linhas quando a tabela separa EBITDA de EBITDA ajustado; sem essa separação, vale para as linhas. O glossário do **mesmo termo** conta como nota: se disser que o valor é ajustado, ele vai para `ajustado_*` |
| B4 | P3: "ao lado" no texto corrido | Na mesma frase e sem outra oração entre o rótulo e o valor. A Springs continua na p. 14 |
| B5 | P7: "entre", e ajustes em outra página | Vale a **conta impressa**, e não a posição. O caminho pode estar em outra página se rótulo (sem contar maiúsculas e nota) e valor forem iguais. As linhas vão só em `ajustes_literal`, nunca em `outros_*` |
| B6 | P6: o que copiar em `observacao` | Toda a tabela impressa até o EBITDA |
| B7 | P9: sinal impresso | Vale quando o sinal do rótulo, "(-)" ou "(+)", contradiz o sinal do número. Nos outros casos, vale a forma da tabela, como já está no formato |
| B8 | Q3: diferença só de arredondamento, e release em inglês no mesmo dia | Arredondamento não é conflito: vale a primeira versão. Um release em outro idioma **não** é segunda versão e não é comparado |
| B9 | P11: o que o leitor pode abrir | `FORMATO_COLETA.md`, `localizar.py` (pode rodar), `rotulos.py`, a lista de documentos e o PDF dele. **Proibidos:** `medir_erro.py`, `ponderar.py`, autotestes, `NOTA.md` das ferramentas, cópias desses arquivos, `amostra.csv`, pesos, outras leituras e qualquer revisor, como o `advisor`. As orientações da `NOTA.md` de que o leitor precisa passam para o formato |
| B10 | Reserva do piloto chamada para substituir | Duas leituras novas, por agentes que não leram o piloto. As leituras do piloto não entram |

## C. Antes de abrir, depois da sua resposta

1. Levar as respostas ao formato e ao programa (A3 e A7), com casos sintéticos, e repetir o autoteste.
2. Conferir as mudanças com casos próprios, sem usar os do autor.
3. Reaplicar as regras ao piloto. **Se algum valor mudar além do que A1 e A2 descrevem, aviso antes de abrir.**
4. Gerar um arquivo só com as chaves dos 100 e os documentos de cada um, para os leitores não abrirem outros arquivos.
5. Abrir os titulares em lotes, com duas leituras separadas e um comparador por lote. **São muitos agentes.** Primeiro faço um lote de 10 e meço o custo. Depois digo o tamanho total antes de continuar, para você decidir.

## D. Holdings

| Nº | Dúvida | Recomendação |
|---|---|---|
| D1 | Fonte do setor: cadastro atual (34 das 133 chaves) ou FCA na data (30)? Elas divergem em 4. O parecer fala em 15, e a origem desse número não foi achada | **FCA na data**, para não usar informação do futuro. O recorte pega todo setor que começa com "Emp. Adm. Part.", inclusive grupos operacionais. Por isso, o nome no relatório será "com e sem companhias de administração de participações" |
| D2 | W2 sem holdings: o tamanho de cada grupo inclui as holdings? | **Não.** Conta só as companhias sem holdings, pela mesma fonte de D1. Se alguma linha da base ficar sem setor, ela é contada à parte e o W2 sem holdings não é calculado |
