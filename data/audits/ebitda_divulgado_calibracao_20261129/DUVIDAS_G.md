# Dúvidas G, e a regra de desempate (29/11/2026)

**O Heitor aprovou G1 a G7 (as recomendações) em 29/11/2026 (19:21 UTC), antes de abrir titulares.** O texto abaixo é o que foi aprovado. Quando foi enviado, nenhum titular tinha sido aberto, e nenhuma recomendação usou EBITDA calculado. Fontes: `conferencia_f/NOTA.md`, `ferramentas/NOTA.md` e `leitura_piloto/reaplicacao_F/RELATORIO.md`.

## O que foi conferido depois de F1 a F8

- **Programas, pacote, hashes e F8:** sem erro, e nenhuma recusa afrouxada. O autoteste passou em 727 de 727, e o conferente fez 3.341 conferências próprias sem falhas.
- **As quatro correções do formato:** confirmadas, frase por frase.
- **Piloto:** a Even fica `lido` só com o ajustado do gráfico da p. 19, e a CBA mantém os dois valores. Não mudou valor, documento, escopo, unidade nem situação fora do previsto em F6 e F7. Na Even, `ajustes_literal` e a conciliação do valor retirado ficam vazios por outras regras.
- **F1:** o filtro de download tinha pulado 14 releases que F1 poderia alcançar, todos fora do lote 1. Pelo assunto, 8 são do 1º trimestre e 2 são boletins, e F1 exclui os dois tipos. **Os 4 sem assunto, da BR_CVM_018724/2021 (lote 5), foram baixados sem abrir.** O `2_baixar.py` ganhou uma regra igual para todas as companhias: baixar o release sem assunto quando não houver release em 31/12. O pacote tem 225 documentos, os hashes conferem e `lotes.csv` não mudou. Essa mudança, feita depois da conferência, só passou pelo gerador do pacote e pelo autoteste. Pela recomendação G1, não é preciso baixar outros. Se a resposta for a alternativa, é preciso rever os releases não baixados.

## Para decidir

| Nº | Dúvida | Recomendação | Alternativa |
|---|---|---|---|
| G1 | Um documento com referência em 31/12 também precisa mostrar o período na capa ou no título? | **Não.** A referência basta, a menos que o próprio documento mostre outro período. Nesse caso, ele não serve, e a busca segue como se ele não existisse | Exigir a prova de todos, o que pode criar faltas |
| **G2** | O release só tem EBITDA do trimestre, individual, de negócio, subsidiária ou segmento, ou só margem. Ou um desses valores tem prova, mas o consolidado de doze meses não tem | Se o release não tiver **nenhum valor `cvm` ou ajustado que sirva** (consolidado ou `individual_unico`, doze meses, unidade e escopo provados), ele conta como sem EBITDA que sirva. A busca segue para as demonstrações, como em F2. Se houver ao menos um valor que sirva (por exemplo, só o ajustado da Even), a busca **não** segue | Falta, sem olhar as demonstrações |
| G3 | Um número da conciliação não pode ser lido pela regra, como "- 12,3" com espaço | A conciliação fica vazia, com `nao_apresentada`, e as linhas impressas vão em `observacao`. O EBITDA continua, sem a prova `conciliacao`. Ele só fica como `declarado` se a declaração servir (A6 continua valendo) | A linha toda é falta |
| G4 | F6 diz que o "título de outra demonstração" não prova o escopo. P5 e A4 ainda podem usar uma tabela identificada como consolidada só pelo título? | **Sim.** O título sozinho não prova. Se P5 ou A4 ligarem essa tabela ao EBITDA, a prova é a comparação, e o título identifica a tabela comparada | P5 e A4 não podem usar essa tabela, o que pode criar faltas |
| G5 | O release tem EBITDA sem prova, e as demonstrações não têm EBITDA. Qual é o motivo da falta? | O do **release**, pela ordem de F4. `sem_ebitda` só quando nenhum documento lido tiver EBITDA. Sai do formato a frase que limita F4 a um documento. Só muda a contagem de motivos | O do último documento lido |
| G6 | Uma tabela separada de subsidiária ou segmento na mesma página impede que o cabeçalho "Consolidado" prove o escopo? (F6) | **Não.** Só conta o que se refere à linha, tabela ou gráfico do EBITDA usado. Se não for possível saber a qual deles uma indicação se refere, o cabeçalho não prova | Qualquer indicação na página impede a prova |
| **G7** | **Regra de desempate para novas dúvidas de leitura.** Cada rodada de conferência encontra alguns casos raros. Sem uma regra, a coleta para em cada um | Se as regras não resolverem, o leitor usa **a opção que exige mais prova**: o valor fica fora ou sem prova (`rotulo_sem_qualificador`). Ele registra a dúvida em `observacao` com o código **`G7:`**. O comparador junta todos os casos. **Se a mesma dúvida aparecer em três ou mais exercícios, ou tirar o valor de algum**, eu trago a questão **antes de rodar o medidor**. Se a decisão mudar uma regra, reaplico essa regra a todos os exercícios já lidos, abrindo a página de novo. O relatório lista todos os casos G7 | Parar a coleta a cada dúvida |

**G7 substitui a frase de `DUVIDAS_FINAIS.md` que manda parar a coleta sempre que uma dúvida exigir mudança de regra.** Até lá, nenhum erro terá sido calculado: os leitores e o comparador não veem o EBITDA calculado, e o medidor só roda depois que os 100 exercícios e as dúvidas estiverem resolvidos. Assim, uma mudança de regra antes disso não pode ser escolhida pelo erro. Depois do primeiro erro, nenhuma regra muda. Ainda há um limite: ler os documentos mostra quantos casos cada regra afeta, e isso pode influenciar a escolha. Por isso, toda mudança precisa da aprovação do Heitor e aparece no relatório.

**G2 e G3 podem manter valores que hoje virariam falta, e G4 e G6 podem manter provas de escopo.** G1 mantém a regra atual. As alternativas são mais exigentes, exceto em G5.

## Depois da resposta

1. Levar G1 a G7 ao formato e ao `LEIA_ME_LEITOR.md`, com edições pequenas, e rodar o autoteste. Um conferente compara as edições, frase por frase, e confere a mudança do `2_baixar.py`.
2. Se essa conferência não achar nada que mude um valor, abrir o **lote 1**: 10 exercícios, duas leituras separadas e uma comparação. Se achar, corrigir e conferir de novo antes de abrir.
3. Informar o custo do lote 1 e o que ele mostrar antes de abrir os outros 90.
