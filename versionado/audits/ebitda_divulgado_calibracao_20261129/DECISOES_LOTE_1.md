# Lote 1: resultado, dúvidas e custo (29/11/2026)

**O Heitor aprovou D01 a D14 e os ajustes de preenchimento (as recomendações) e escolheu a opção (b), coletar os outros 90 de uma vez depois da etapa 1, em 29/11/2026 (21:50 no horário de Brasília; 30/11, 00:50 UTC), antes de medir.** O texto abaixo é o que foi enviado para decisão; a recomendação (a) não foi a escolhida.

**Nenhum erro foi calculado.** Os relatórios indicam que nenhum leitor nem o comparador viu o EBITDA calculado, e o medidor não rodou. As regras abaixo valem para todas as companhias. As recomendações não usaram números, mas eu conheço o efeito de cada resposta nos casos do lote. Por isso, a última coluna mostra o efeito. Fonte: `leitura/lote_01/comparacao/RELATORIO.md` e `duvidas_G7.csv`.

## Resultado dos 10 exercícios

| Situação | Exercícios |
|---|---|
| Mesmo EBITDA sem ajuste (`cvm`) nas duas leituras | **2**: CESP e Yduqs, ambos com a conta que prova a definição |
| Mesmo EBITDA ajustado | 5: Iguatemi, MMX, Somos, CESP e Marfrig |
| Falta nas duas leituras | 3: Grazziotin, Sabesp e Azul |
| As leituras divergem no resultado | 1: Coelce (um leitor registrou o valor, e o outro, falta) |

- **Quatro exercícios só têm o ajustado.** Em três, G7 deixou o `cvm` vazio (Iguatemi, MMX e Marfrig). Na Somos, não há valor sem ajuste no release.
- O comparador não achou um caso claro em que os dois leitores estejam errados. Na Coelce, ele achou uma lacuna das regras, e o leitor A2 também não marcou `G7:`. Nada foi desempatado.
- `validar()` recusou três linhas de leitores por causa da coluna em texto corrido (D06). As outras passaram na cópia de teste.
- Não houve sinal claro de que um leitor viu a leitura do outro, mas isso não prova que as leituras foram independentes. Alguns arquivos de saída longa ficaram na pasta da sessão, fora das pastas dos leitores. Os outros desvios estão nos relatórios.
- **Com as recomendações abaixo,** Coelce e Marfrig podem passar a ter `cvm`. Se isso se confirmar na releitura, seriam 4 de 10, dos quais 2 teriam prova da norma. A Sabesp pode ter só o ajustado. São poucos casos, e não dá para prever o total dos 100.

## Dúvidas para decidir

As letras (a), (b), (c) e (d) são as respostas do comparador.

| Nº | Dúvida | Recomendação | Efeito |
|---|---|---|---|
| D01 | O documento contradiz a unidade impressa na tabela (Grazziotin) | **(b)** Sem prova. Não corrigir nem deduzir a unidade | Exige mais prova: falta |
| D02 | Um texto fora dos contextos de P2 e B3 pode indicar que o EBITDA é ajustado? (Iguatemi e MMX) | **(a), só com vínculo expresso.** O texto conta se disser expressamente que a base ajustada ou gerencial vale para esse número, para essa tabela ou para todos os números do documento. Um texto próximo sobre outra medida não conta. Se não der para saber se o texto vale para o número, G7 | Exige mais prova: Iguatemi e MMX continuam sem `cvm` |
| D03 | A frase que prova o escopo também tem uma exceção gerencial (Iguatemi) | **(b)** A frase vale inteira: se provar o escopo, leva junto a indicação "gerencial". Se a exceção atingir o número, e não só disser como ele foi calculado, a frase não prova o escopo | Exige mais prova |
| D04 | A unidade pode vir de uma segunda tabela por meio de uma terceira? (MMX) | **(b)** Não. P5 e A4 só permitem comparação direta | Exige mais prova |
| D05 | Uma dúvida sobre a unidade de uma ocorrência esvazia outro campo? (MMX) | **(a)** Não. Vale só a linha 2 de G7: sem prova, a ocorrência não concorre nem cria conflito (A2) | Mantém o ajustado da MMX |
| D06 | Como preencher `coluna_literal` em texto corrido, e qual coluna da conta usar? (Somos e Yduqs) | Deixar vazia e escrever **`D06: texto corrido`** em `observacao`. O programa só aceita a coluna vazia com esse texto. A conta usa a coluna do **mesmo exercício, escopo e unidade** do valor em texto | Mantém a `conciliacao` da Yduqs. Exige mudar e testar o programa |
| D07 | O que prova `individual_unico` sem uma frase expressa? (Sabesp) | **(b)** No **mesmo documento do valor**, dois fatos: as demonstrações têm um só conjunto de colunas, e as notas **não trazem nenhuma controlada** (todas as investidas são por equivalência ou controle conjunto, ou não há investidas). Nada no documento pode indicar consolidado para os dados do exercício. Uma cláusula geral de contrato que cite "demonstrações consolidadas" não conta contra. Organograma sozinho não prova | Mantém dados: pode dar o ajustado da Sabesp |
| D08 | Até onde vale uma frase de escopo? (Coelce e Somos) | **(b)** Vale para a parte do documento que ela cobre (por exemplo, "neste relatório" = o relatório da administração), se o EBITDA estiver nessa parte e nada indicar outro escopo. **(c) não:** citar demonstrações consolidadas ao falar de outro assunto não prova | Mantém dados: Coelce e Somos têm escopo |
| **D09** | Rótulos `cvm` diferentes com o mesmo valor (Marfrig) | **(d)** Estas palavras não mudam o rótulo na comparação: "consolidado", "total", "do período", "do exercício" e "anual", além do ano ou da sigla do exercício (2018, 12M18). Se o resto do rótulo e o valor forem iguais (contando arredondamento), vale o número com mais casas; em empate, a primeira ocorrência por página e linha. Outras palavras continuam a diferenciar o rótulo (G7) | Mantém dados: a Marfrig pode ter `cvm`, sem prova da norma |
| D10 | Unidade, "(=)" e asterisco fazem parte do rótulo? | **(a)** Não na comparação de rótulos (conflito, repetição, P3, P5, A4 e D09). O texto copiado no CSV continua completo, e o asterisco continua marcando uma nota que precisa ser lida | Mantém dados: Yduqs e, se D08 provar o escopo, Coelce |
| D11 | EBITDA citado sem número (Azul) | `sem_ebitda` quando nenhum documento lido traz número de EBITDA ou LAJIDA, nem margem em número. `so_margem` só quando há margem **em número**. EBITDAR não conta como EBITDA | Só muda o motivo da falta |
| D12 | O ajustado só do trimestre leva o código `G7:`? (Yduqs) | Não. A linha 5 da tabela de G7 já responde: `sem_prova` | Só muda a contagem |
| D13 | Outra página do mesmo documento dá outra descrição para o total usado na conta (Coelce) | **(b)** Contam todas as descrições do **mesmo total** (mesmo número, exercício e escopo) no documento. Se uma delas o misturar com item que não é da linha, a conta não serve de prova. O leitor procura esse número nas outras páginas. Se não houver declaração que sirva, é `rotulo_sem_qualificador` | Exige mais prova: a Coelce fica sem prova pela conta. Aumenta o tempo de leitura |
| D14 | Qual documento registrar numa falta? (Coelce e Sabesp) | O do candidato que define o motivo (F4 e G5). Se nenhum documento tiver EBITDA, o último lido | Só muda o registro |

**Ajustes de preenchimento, sem efeito no valor:**
- Copiar o número sem "R$".
- Copiar o texto da unidade sem os parênteses externos.
- Registrar a prova do escopo na ordem: impressa junto ao valor, cabeçalho da página (F6), frase de P5 ou A1 e, por último, comparação de P5 ou A4.
- Se a versão for maior que 1, anotar "versão N". Isso, sozinho, **não** quer dizer reapresentação.
- Se o leitor achar duas respostas possíveis, marcar `G7:` ou citar a regra que decide.

**D05, D06, D07, D08, D09 e D10 mantêm valores, escopos ou provas que hoje podem se perder.** D07, D08, D09 e D10 podem colocar mais valores na medição. Em D01, D02, D03, D04 e D13, fiquei com a resposta que exige mais prova.

Para evitar novas paradas, sigo a G7 nos próximos lotes. Dúvidas novas vão ao Heitor **antes do medidor**, como já foi aprovado.

## Custo e proposta para os próximos passos

| Etapa | Medido no lote 1 | Estimativa para os outros 90 |
|---|---:|---:|
| Quatro leitores | 1,45 milhão de tokens | 13,1 milhões |
| Comparador | 0,38 milhão | 3,5 milhões |
| **Total** | **1,83 milhão**, 5 agentes, cerca de 25 min | **cerca de 16,5 milhões**, 45 agentes, pelo menos 4 h |

- A conferência antes do lote custou mais 0,36 milhão ou um pouco mais, e não se repete em cada lote. O preparo anterior também fica fora da tabela. Os tokens são os que o sistema informou, então a estimativa pode variar. D13 pode aumentar o tempo de leitura.
- Ainda faltam: aplicar as decisões, reler as páginas afetadas do lote 1, resolver as divergências, usar as reservas e conferir os resultados.

**Recomendação: continuar em duas etapas, com uma parada combinada antes.**
1. Aplicar as decisões ao formato e ao programa, com conferência. Reler as páginas do lote 1 afetadas por elas, em duas leituras separadas: cerca de 1 a 2 milhões de tokens (estimativa pouco precisa).
2. Coletar os **lotes 2 e 3 (20 exercícios)**: cerca de 3,7 milhões de tokens, 10 agentes, cerca de 1 hora.
3. **Parar e mostrar**, sem calcular erro: quantos valores `cvm` há (com e sem prova), as dúvidas novas, as faltas e o custo. O Heitor decide se a coleta segue para os outros 70, se para ali ou se muda o plano. **O critério é a quantidade de valores e o custo, nunca o erro.** Se parar, os pesos precisam ser refeitos com a chance de cada lote entrar, com nova conferência, e a precisão cai. Essa regra precisa ser aprovada antes de medir.

**Alternativas:** (b) coletar os outros 90 de uma vez, por cerca de 16,5 milhões de tokens, depois da etapa 1; (c) não coletar mais. Nesse caso, os 10 exercícios do lote 1 só servem de exemplo e **não** dão um erro confiável.
