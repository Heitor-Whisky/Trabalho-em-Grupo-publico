# Achados de pesquisa

O que a pesquisa concluiu, com que força, e o que não se sustentou. A fonte de tudo é a v17: [LEIA_ME da base](../../data/exports/mestrado_didatico_v17_20261030/LEIA_ME_BASE_DIDATICA_V17.md) e [especificação](../pesquisa/ESPECIFICACAO_V17.md). Amostra desde 2012, retorno de 3 meses, 11.513 linhas no ampliado e 9.518 no mercado.

## O que se sustenta

**ROA prevê retorno entre empresas.** H1 (MQO): 0,100, t 3,53, p BH 0,003. H2 (Fama-MacBeth): 0,086, t 2,78, p BH 0,012. Com duas ressalvas: o t de H2 cai para 0,20 sem as linhas da transição do IFRS 16, e nos efeitos fixos o coeficiente é 0,003 (t 0,10). A leitura é entre empresas, não dentro da mesma empresa no tempo.

**Momento 12-1 prevê retorno.** H5: 0,030, t 3,02. H6: 0,031, t 3,25. É o achado mais estável: passa nas três condições nos dois modelos e não muda nos efeitos fixos sem tamanho.

**A ordenação tem algum conteúdo, a magnitude não.** O IC médio é positivo (0,07 no mercado, t 3,27) enquanto o R² fora da amostra é negativo.

## O que é frágil

**ln(B/M) depende da especificação, não dos dados.** H7 passa (1,847, t 3,78), H8 fica sensível (1,315, t 2,44). Na especificação antiga, com B/M em nível e dois tamanhos, o t é 1,17 na v17 e o Fama-MacBeth tem sinal negativo (t −2,11). A significância vem de uma escolha feita depois de ver resultados. **Não descreva como achado robusto.**

**FCO/ativo não é robusto.** H3: 0,082, t 2,06, p BH 0,05004, p bruta 0,119. H4: 0,047, t 1,28. A ponte do FCO quase não move o coeficiente (de 0,079 para 0,082).

## O que não se sustentou

**Nenhum modelo supera a média fora da amostra.** O R² é negativo em todos os conjuntos, e o melhor p de Clark-West é 0,16. O R² transversal fica perto de zero (0,3% no melhor caso, p 0,39). As 26 datas desde 2020 não são teste virgem: foram vistas da v11 à v16.2.

**Tamanho nos efeitos fixos é mecânico.** `ln_me` é a soma dos retornos passados, e a média da empresa usa o futuro. Um placebo sem previsibilidade dá −5,97 ± 0,39, contra −5,53 observado. Com média só do passado, −0,09. O mesmo problema explica −3,10 em `ln_assets`.

**B/M em nível ao lado de `ln_me` e `ln_assets` gera sinal espúrio.** O sinal negativo do Fama-MacBeth era forma funcional.

**Quase tudo cai com disciplina de múltiplos testes.** Na v16.2, 14 significativos viravam 9 por BH e 4 por Holm, e 3 dos 4 eram os mecânicos.

**A amostra importa mais do que parecia.** Na v14.1, o t de ROA era 4,20 na base principal e 2,66 nos critérios anteriores.

## O que escrever junto de qualquer resultado

1. A especificação da v17 não é pré-registro de estudo virgem: ln(B/M), um só tamanho e as 26 datas vêm depois de resultados vistos.
2. A escolha das linhas do FCO usou o reapresentado para validar. O valor respeita o corte, mas é curadoria, não regra mecânica.
3. O retorno é Adjusted Close, sem custos. Não é retorno total auditado.
4. Long-short é a melhor de uma família, sem custos: t 3,40 com retorno winsorizado e 2,54 com bruto, na v16.2.
5. Cerca de 13% das linhas não têm a primeira versão do documento, medido na v16.2.

## Estudos feitos com o kit

| Estudo | Pergunta | Resultado | Fonte |
|---|---|---|---|
| Accruals, exemplo de 31/10/2026 | A parte do lucro que não virou caixa prevê retorno? | Sinal negativo. MQO: −0,083, p BH 0,034, resultado. Fama-MacBeth: −0,057, p BH 0,104, sensível. Demonstração do kit: a especificação foi escrita já com os resultados da v17 à vista | [examples/estudo_accruals](../../examples/estudo_accruals/ESPECIFICACAO.md) |
