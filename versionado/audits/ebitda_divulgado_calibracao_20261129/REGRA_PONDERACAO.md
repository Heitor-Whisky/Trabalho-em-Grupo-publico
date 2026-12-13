# Regra de ponderação do erro (registrada em 29/11/2026, antes de abrir titulares)

Segue a opção 1a do Heitor e a conferência independente dos pesos (`pesos_conferencia/NOTA.md`). Nenhuma escolha aqui usou EBITDA divulgado nem resultado de erro. Se algo precisar mudar depois de aberto o primeiro titular, o relatório mostra o resultado pelas duas regras.

1. **Peso.** `peso` = 1 / chance de a linha sair **titular** (`3_probabilidades.py`, 100.000 sementes).
2. **Calibração.** Uma vez, com os 100 titulares: `peso_cal` = `peso` × N_h / soma dos pesos do estrato, em que N_h é a população da **base de estudo** (`pesos_calibrados.csv`, `4_calibrar_pesos.py`). A soma dá 2.516 linhas. **Não é refeita depois das faltas.** Isso suporia que quem divulga representa quem não divulga.
3. **Resumo principal.** Por nível, rodada, medida e referência (`cvm`, `cvm_sem_prova` e `ajustado`, sem misturar): percentis, parcela dentro de 1% e 5% e média, com `peso_cal`, divididos pela soma de `peso_cal` dos casos medidos. O nível é o da rodada medida (`bloco8_3` ou `dfc2`), não o estrato. No nível vazio, só existem `ebit_mais_dva` e `ebit_mais_dfc`, com a cobertura ao lado.
4. **Reservas.** A reserva que substitui um titular herda o `peso_cal` dele, e o nível é o da própria reserva. Os dois nunca entram juntos. Isso é aproximado: a chance de a reserva ser lida depende das faltas e não foi calculada. Vaga sem reserva fica `falta_sem_reserva`. Não há sorteio novo.
5. **Sempre ao lado:** o resultado só com titulares lidos, o resultado sem pesos (marcado como **não** sendo da base), as contagens e o peso de cada tipo de falta por estrato e o n efetivo. Nenhum deles é escolhido pelo resultado.
6. **Holdings (D1 e D2, aprovadas em 29/11/2026, 18:19 UTC).** Todos os resultados saem com e sem as companhias cujo setor **do FCA na data** começa com "Emp. Adm. Part.", inclusive grupos operacionais. No relatório, isso se chama "com e sem companhias de administração de participações". No W2 sem elas, o tamanho de cada estrato ou célula também as exclui, pela mesma fonte. Se alguma linha da base ficar sem setor, ela é contada à parte e o W2 sem holdings não é calculado.
7. **Intervalos.** Bootstrap dentro do estrato, com os pesos. É aproximado, porque a regra de uma companhia por amostra liga os estratos. `vazio_outras_causas`, com 5 titulares, é só exemplo.

## O que o relatório precisa dizer

- População: a base de estudo (2.516 linhas nos seis estratos; a linha `fora`, BR_CVM_025682 de 2022, está na base, não tem cota e tem chance zero). Unidade: companhia e exercício, no máximo um por companhia. Erro **só de quem divulga EBITDA**.
- A amostra do controle soma 1.356 de 1.559 linhas. É o percentil 3,9 dos sorteios, o que não prova viés. Mas **nenhum dos 25 controles está no quarto das linhas com menor chance de sair** (acontece em 2,9% dos sorteios). Calibrar acerta o total, mas não traz essas linhas.
- Nenhum titular de 2014. A precisão é baixa para ano, setor ou norma.
- Se os pesos mudam uma conclusão, os dois resultados aparecem.

## Aprovado pelo Heitor em 29/11/2026 (17:42 UTC), antes de abrir titulares

- **Reservas:** o principal é o peso herdado do titular (item 4). Ao lado, o resultado com o peso próprio de cada reserva (`pesos_reservas.csv`, gravado antes de abrir titulares). Para esse resultado ao lado, o peso próprio é multiplicado pelo mesmo fator de calibração do estrato.
- **Faltas:** esta regra usa W1 (ajuste único). O Fable propõe W2 (cada estrato sempre com o tamanho da base). W1 e W2 estão em `PROPOSTAS_POS_PILOTO.md`, seção B. **Decisão: W1 como principal e W2 ao lado.** No W2, cada estrato entra com N_h da base; quando o nível divide estratos (`bloco8_3`), usa a população da base por estrato e nível. Célula sem nenhum caso lido fica sem cobertura e aparece no relatório.
