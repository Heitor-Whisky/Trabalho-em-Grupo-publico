# Últimas dúvidas antes de abrir os titulares (29/11/2026)

**O Heitor aprovou F1 a F8 (as recomendações) em 29/11/2026 (18:55 UTC), antes de abrir titulares.** O texto abaixo é o que foi aprovado. Quando foi enviado, nenhum titular tinha sido aberto, e nenhuma recomendação usou EBITDA calculado. As regras valem para todas as companhias. Fontes: `conferencia_abd/NOTA.md`, `ferramentas/NOTA.md` e `leitura_piloto/reaplicacao_final/RELATORIO.md`.

## Já corrigido, sem regra nova

A conferência mostrou que a reescrita do formato foi além do aprovado em quatro pontos. Voltei ao texto aprovado (a versão anterior está em `versoes/FORMATO_antes_da_restauracao.md`):

1. `declarado` só continua permitido com "ex-X" (A8) e "mais-valia" (Q2). A reescrita permitia para qualquer rótulo duvidoso da conta.
2. O passo 8 não contradiz mais o passo 5 nem o item das descontinuadas. `nao` não pode ser usado para um ajustado ilegível.
3. B4 vale só para escolher entre ajustados (P3).
4. O limite de lugar de B1 vale só para "Em reais", não para "R$".

O autoteste passou de novo: 711 de 711. Ele não confere o sentido do texto, e esta correção ainda não teve conferência independente.

## Para decidir

| Nº | Dúvida | Recomendação | Alternativa |
|---|---|---|---|
| **F1** | **Release anual com a data de entrega no lugar de 31/12 no índice.** Pelo assunto, há seis titulares: 014109/2020, 018350/2013, 010456/2019, 025763/2023, 025208/2024 e 009512/2020. As demonstrações de 025763/2023 têm o mesmo problema. Nenhum PDF foi aberto para confirmar | A referência do índice é só um metadado. O documento serve se **ele próprio** mostrar, na capa ou no título, o 4º trimestre ou o ano do exercício e se foi entregue entre 01/01 e 30/06 do ano seguinte. A busca começa pelos com referência em 31/12. **Se não houver um do mesmo tipo**, usa os outros, com a mesma ordem de idioma, entrega e lista. Vale para releases e demonstrações. Não vale para boletim nem documento de outro trimestre. Registrar em `observacao` | Só 31/12, como hoje: 025763/2023 vira falta, e os outros cinco dependem das demonstrações |
| F2 | O release tem EBITDA, mas nenhum valor com unidade e escopo provados (A2) | Conta como documento **sem EBITDA que sirva**, e a busca segue para as demonstrações (passo 1). Cada valor tem de ser provado **dentro de um só documento**. Nada é completado com outro. Não passa para outra versão do release | É falta |
| F3 | Dúvida em um só campo que não seja conflito, unidade ou escopo (por exemplo, número ilegível ou período) | Vale a lógica de A3: só esse campo fica vazio, e o motivo vai em `observacao`. No ajustado, o estado é `sem_prova`. Se nenhum campo tiver valor, é falta | A linha toda é falta |
| F4 | Os dois campos têm problemas diferentes, ou os valores candidatos têm motivos diferentes | A falta leva o motivo do `cvm`; sem candidato `cvm`, o do ajustado. Entre vários, vale o motivo do primeiro por página e linha. Só muda a contagem de motivos | Definir outra ordem de prioridade |
| F5 | A6: o que é "linha de ajuste" numa conciliação incompleta | Linha diferente de zero, **fora das quatro do art. 3º**, somada ou subtraída **depois** do resultado de partida da tabela (lucro ou EBIT) até o EBITDA. Em tabela que começa na receita, receita, custos e despesas operacionais comuns **não** contam. Impairment, equivalência, itens não recorrentes e parecidos contam em qualquer posição | Qualquer linha que iria em `outros_*` conta, como hoje |
| **F6** | **O cabeçalho da página ou o sumário prova o escopo (Even)?** Na p. 19 da Even, o cabeçalho diz "Consolidado". As páginas da outra parte do release dizem "Even ex-Melnick" | O **cabeçalho da própria página do valor** prova o escopo, se nada na página disser outra coisa. O sumário e o título de outra demonstração **não** provam. Com isso, o gráfico da Even pode ser usado, **só com o ajustado** (A2). O EBITDA sem ajuste continua fora | O cabeçalho não prova: a Even é falta |
| **F7** | **Escopo de segmento (CBA, p. 7).** A tabela abre a receita por negócio, mas a linha do EBITDA é da companhia inteira | O escopo é o da **linha do EBITDA**. Abrir outra linha por negócio não muda isso. EBITDA de negócio, subsidiária ou segmento não serve | A tabela não serve. O ajustado viria da p. 10, com o mesmo valor, ou a CBA seria falta |
| F8 | D2: 10 linhas da base (6 companhias) não têm FCA recebido até a data de formação. O primeiro chegou depois, então usá-lo seria informação do futuro | **Seguir o que já foi aprovado:** o W2 sem holdings não é calculado, e o relatório diz o motivo. Os outros resultados com e sem holdings continuam. Nenhuma das 10 está na amostra | Excluir as 10 linhas, ou calcular os dois limites, com todas como holdings e com nenhuma. As duas opções mudam D2 |

**F1, F2, F3, F6 e F7 evitam perder dados. F5 pode levar mais valores para a referência `cvm`.** F6 e F7 decidem os dois casos abertos do piloto. As alternativas são mais exigentes ou mantêm a regra de hoje.

## Depois da resposta

1. Levar as respostas ao formato, ao programa (se preciso) e ao pacote do leitor.
2. Conferir cada mudança de forma independente, inclusive as quatro correções acima, e repetir o autoteste.
3. Reaplicar F6 e F7 à Even e à CBA. Se algum outro valor do piloto mudar, aviso antes de abrir.
4. Abrir o **lote 1 (10 exercícios)**, com duas leituras separadas e uma comparação. Os lotes não serão trocados. Depois informo o custo.

Qualquer dúvida nova que apareça no lote 1 vai para `observacao`. Se exigir mudança de regra, a coleta **para**, e eu trago o caso antes de rodar o medidor. A regra não pode mudar depois que o primeiro erro for visto.
