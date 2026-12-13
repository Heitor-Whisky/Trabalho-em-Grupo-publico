# Regras a aprovar depois do piloto (29/11/2026)

**Aprovadas pelo Heitor em 29/11/2026 (17:42 UTC): todas as regras (P1 a P11 e Q1 a Q3) e a W1, com a W2 e o peso próprio das reservas ao lado.** O texto abaixo é o que foi aprovado. Quando foi enviado, nada tinha sido aplicado. Nenhum titular foi aberto, e nenhuma recomendação usou o EBITDA calculado. Detalhes do piloto: `leitura_piloto/comparacao/RELATORIO.md` e `divergencias.md`.

## O que o piloto mostrou

- 6 de 6 exercícios da reserva com EBITDA divulgado, em release, sem falta. Nas duas leituras de cada exercício, valor, rótulo, documento, escopo, período, unidade e fundamento são iguais. O comparador conferiu na imagem das páginas os 12 valores (6 sem ajuste e 6 ajustados). Ele viu as leituras antes das páginas, então não foi uma terceira leitura cega.
- Só 1 dos 6 (CBA) prova que segue a definição da CVM. Os outros 5 ficam em `cvm_sem_prova`. **São poucos casos: isso não estima a taxa dos 100.**
- **O acordo não vem de leituras totalmente independentes.** Três leitores consultaram o revisor automático (`advisor`), um tentou e não conseguiu, e dois leram parte do código do medidor.
- Os dois pares aplicaram a mesma regra de formas diferentes: o rótulo ajustado só pela nota ficou fora na Springs e entrou na Even.
- O piloto não testou faltas, uso das demonstrações financeiras, escopo individual nem PDF sem texto.

## A. Regras de coleta

| Nº | Ponto que o formato não resolve | Recomendação |
|---|---|---|
| P1 | Dúvida sobre seguir a norma: um trecho do formato tira o valor de `cvm`, outro o mantém | Dúvida sobre **ajuste** tira o valor de `cvm`. Dúvida só sobre a **norma** mantém o valor em `cvm_*` como `rotulo_sem_qualificador`, com observação |
| P2 | "Ajustado" no cabeçalho da coluna, no título ou na nota, e não no rótulo (SBF, Ferbasa, Springs, Even) | Cabeçalho da coluna, título do parágrafo ou do gráfico e nota chamada no rótulo contam para ajuste e conflito. O título da seção não muda as linhas de uma tabela que separa EBITDA de EBITDA ajustado |
| P3 | Vários rótulos ajustados | Primeiro, os que têm o termo de ajuste no próprio texto. Os ajustados só pelo contexto entram se não houver nenhum desses. Marca de nota e espaço não contam no tamanho do rótulo. Texto corrido só concorre se o valor estiver ao lado do rótulo |
| P4 | Documento com português e inglês (Springs: números diferentes) | Só a parte em português vale na escolha e na busca de conflitos. A diferença do inglês vai em `observacao` |
| P5 | Unidade ou escopo fora da tabela do EBITDA (Even, CBA, Ferbasa) | Aceitar a unidade de outra página quando a tabela dela repetir, na mesma coluna e no mesmo escopo, pelo menos duas linhas com a mesma descrição (igual, sem contar maiúsculas, acentos e marca de nota) e o mesmo número em módulo, e nada indicar outra escala. "Em Reais" indica moeda, não escala. O escopo pode vir de uma frase que valha para todo o documento ou da mesma comparação. **Testar na Even, na CBA e na Ferbasa antes dos titulares.** Se não passar no teste, é falta `unidade_nao_identificada` ou, no caso do escopo, `outro`, com observação |
| P6 | Conciliação incompleta (SLC, Even) | Se faltar uma das quatro linhas, campos da conciliação vazios, `nao_apresentada` e cópia das linhas em `observacao`. Uma DRE sem linha de EBITDA não serve |
| P7 | O que entra em `ajustes_literal` (Springs) | Só as linhas impressas entre o EBITDA sem ajuste e o ajustado escolhido, com um espaço entre rótulo e valor. Sem esse caminho, vazio, com observação |
| P8 | O que entra em `cvm_nota_literal` (Even, Ferbasa) | Só a nota chamada na linha ou o verbete de glossário do mesmo termo. Outros parágrafos vão em `observacao` |
| P9 | Regras menores | `declarado` antes de `conciliacao`. "EBITDA" antes de "EBITDA LTM". Se rótulo e valor se repetem, vale a primeira página. Copiar os cabeçalhos de duas linhas. Sinal impresso só vale se outras linhas mostrarem que o número já traz o sinal; senão, `mista`. Reserva do piloto não entra na coleta real sem seguir a regra de substituição |
| P10 | Colunas novas no CSV | **Não criar agora.** As informações ficam em `observacao` |
| P11 | Independência das leituras | Proibidos: `advisor` ou outro revisor, outra leitura, código e saídas do medidor. Temporários só na pasta do leitor. Ao fim, comparar também se pares diferentes aplicaram as regras do mesmo jeito |

**Três perguntas em que o comparador não deu recomendação.** Esta é a minha, sempre a opção que exige mais prova:

| Nº | Pergunta | Recomendação |
|---|---|---|
| Q1 | Uma linha financeira com "ex-X" pode provar a linha do art. 3º se X aparecer ao lado? (Ferbasa) | **Não.** Fica sem essa prova. O valor continua como `rotulo_sem_qualificador` |
| Q2 | "Mais-valia" na D&A impede a prova da conciliação? (Ferbasa) | **Sim, por ora.** A definição do projeto aceita mais-valia de aquisição, mas o rótulo não diz sempre que se trata dela. Fica registrado, sem mudar o valor |
| Q3 | Segunda versão entregue no mesmo dia precisa ser aberta? (SBF) | **Sim.** Vale a primeira, pela ordem já aprovada. Se o número for diferente, é falta `valores_conflitantes`. Se for igual, só uma observação |

**Se aprovadas:** atualizo `FORMATO_COLETA.md`, aplico as regras às 12 leituras do piloto (sem trocar valor sem abrir a página) e testo P5 nas três companhias. P2, P3 e P5 dependem da leitura, e o programa não confere isso. Se alguma regra mudar um valor do piloto, trago o caso antes de seguir.

## B. Pesos: o que as duas conferências recomendam de forma diferente

Os dois pareceres pedem para ajustar os pesos ao tamanho conhecido de cada estrato. A diferença aparece quando há vagas sem valor:

- **W1, ajuste único (conferência dos pesos; já em `REGRA_PONDERACAO.md`).** `peso_cal` é calculado uma vez, com os 100 titulares. Se faltam casos, o estrato perde peso no total. A soma dos casos lidos aproxima quantos exercícios do estrato **têm o valor**. Com reserva, a vaga volta a ter o peso do titular. A leitura é direta só para os titulares; com reservas, é aproximada.
- **W2, tamanho total do estrato sempre (Fable).** Ao juntar estratos, cada um entra com o tamanho da base, só com os casos lidos. Sem faltas, é igual à W1. Com faltas, supõe que os lidos representam os não lidos do mesmo estrato.

**Recomendação: W1 como principal e W2 ao lado.** W1 não supõe que quem divulga represente quem não divulga, e o erro é medido só em quem divulga. Nenhuma das duas corrige a falta de divulgação. Quando um nível não coincide com estratos inteiros (`bloco8_3`), W2 usa a população da base por estrato **e** nível, que é conhecida. Uma célula sem nenhum caso lido fica sem cobertura e aparece no relatório.

**Reservas:** os dois pareceres concordam que a reserva herda o peso do titular. O Fable pede também o resultado com o peso próprio, ao lado. A chance das 33 reservas está em `pesos_reservas.csv` (diferença de até 5,7% contra o Fable). O peso próprio da BR_CVM_020524 é de cerca de 177, bem acima dos titulares do controle. Por isso, o principal é o herdado. Ele continua aproximado: a chance de uma reserva ser lida depende das faltas.
