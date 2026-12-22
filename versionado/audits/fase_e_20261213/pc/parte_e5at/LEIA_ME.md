# E5at: prova do PR 144 contra a _r47

A E5at roda o PR 144 no PC, desde o e02, e compara o resultado com a _r47, linha a linha. Também confere os insumos mesclados e registra leituras à parte da 022799.

## Rodada

- **Código:** head `95a1b9e9` do branch `claude/project-thread-fsu1j0`, no worktree `C:/motor_execucoes/wt_e5ao`.
  - Antes dele o coordenador indicou `113f06c7` e depois `dde75014`. A rodada só começou no `95a1b9e9`.
  - Esse head acrescenta a `CONVERSAO_PARCIAL_DESFEITA` e a linha da ata 392202.
  - A _r47 roda no `7d4ca4c2`. O código dele e o do `a8d46f2c` (pai do PR) só diferem em documento.
- **Base:** cópia da `_r47` (`C:/motor_execucoes/ff3_pacote_v2_25_r47`) para `C:/motor_execucoes/ff3_pacote_v2_25_e5at`.
- **Configuração:** `scripts/v2_25_pacote_pc_e5at.json`. As regras são as do `config/ff3/v2_25_pacote.json` do head. Saída, espelhos e declaração larga são os da _r47.
- **Execução, sob a trava** (`scripts/sob_trava_e5at.py` e `scripts/rodar.sh`):
  - a trava foi obtida às 11:07:58 de 22/12/2026, depois do FIM da _r47;
  - cadeia `--desde e02_documentos_acoes`: saída 0, 1.795 s;
  - conferir: saída 1, 42 s;
  - linhas: saída 0, 17 s.
- **O conferir** compara com a 2.24 e sai com 1 também na _r47. O log dele é igual ao da _r47 (32 tabelas diferentes, 10 só no pacote).
- **O log das linhas** difere da _r47 em 41 linhas: 912.303 contra 912.344.

## Comparação

Script: `scripts/e5at_comparar.py`. Log: `logs/log_e5at_comparar_1.txt`. Saídas: `saidas/e5at_linhas_que_mudam.csv` e `saidas/e5at_marcas_descarte.csv`.

- **Tabelas que diferem:** 13.
  - Onde as linhas aumentam: emitidas (+2), entradas curadas (+2) e descartes (+11).
  - Onde as linhas diminuem: a tesouraria temporal perde as 12 linhas dos documentos descartados, e o FRE desmentido perde o 46479 da 022799.
- **capitalizacao_documental:** 56 linhas mudam.
  - 33 mudam de valor, todas dentro das janelas esperadas. Nenhuma muda fora delas.
  - 23 mudam só em marcas ou colunas de apoio: 21 da 021636, 1 da 005380 e 1 da 022799.
- **Alertas** (limite 2,0): 919 nas mensais e 83 nas de formação, iguais à _r47. Nenhum some e nenhum é novo.
- **NA:** uma nova, a formação de 12/2019 da 021636 (ver abaixo). Três somem:
  - 004537 06/2020;
  - 016705 10 e 11/2023.

### Conforme o esperado

- **004537 06/2020:** NA → 513.596.062,79 (série 514.160.582,15). O documento da tesouraria passa de 94518 para 91592.
- **016705 12/2023:** mensal e formação vão de 8.077.814.762 para 9.503.112.480 (+17,64%), igual à série.
- **Empresas com variação pequena:**
  - 021180, 08 a 10/2023: −0,45%;
  - 022055: 07/2024 +0,24% e 08/2024 +0,03%;
  - 025100, 12/2022 (formação), 03 e 04/2023: −0,68%;
  - 025232, 11/2021: +0,01%;
  - 005380: só a marca.
- **022799:**
  - 08/2013: 137.537.059,40 → 139.088.995,40, igual à série.
  - 09/2013 a 04/2014: não mudam.
  - 05/2014 a 04/2015: +1,1284%.
  - Formação de 12/2014: +1,1718%.
- **Marca `leitura_descartada_data_prova`:** 15 linhas novas, 32 no total. Todas ficam entre a entrega do documento descartado e a prova.
  - Os 11 descartes só da tesouraria marcam exatamente as linhas que usavam o documento.
  - O 133130 da 016705 não é usado por linha nenhuma. Ele tem a mesma prova do 130588 (09/07/2024), e as duas linhas marcadas são as do 130588.

### Diferente do esperado

1. **021636, conversão de 24/03/2020.**
   - **O que acontece:** a linha de `conversoes_curadas` leva as 1.627.706 ações para a classe `PN`. Mas a PN da companhia é a PNA, tanto nas classes do FRE (`acoes_docs_classes`) quanto nas emitidas da _r47.
   - **03 a 05/2020:** ficam com q_PN 1.627.706 (sem letra) e q_PNA 8.739.500. A PNA perde o preço próprio: `classe_sem_preco_valida` e `estimada_PNA` passam a verdadeiros, e ela é estimada pelo preço da ON.
     - O me_documental sobe +5,92%, +5,14% e +4,54%, em vez de cair cerca de 1,4%.
     - Com a conversão na PNA, 03/2020 daria 31.352.518 × 3,89 + 10.367.206 × 2,63 = 149.227.046,80, igual à série.
   - **Formação de 12/2019:** vira NA. A projeção para trás desfaz a conversão na ON (32.980.224 emitidas, o esperado). No destino, porém, não acha a classe `PN` no estado, que só tem PNA, e a PN fica indeterminada.
     - Com a PNA daria 32.980.224 × 5,14 + 8.739.500 × 3,66 = 201.504.921,36, o esperado.
   - **Regra igual para todas, em proposta:** a conversão para "preferenciais", sem letra, vai para a única classe de PN que a companhia tem. Isso pode ser feito na própria linha curada (`classe_destino` PNA) ou no motor.
2. **016705, 10 e 11/2023: NA → 4.746.863.100 e 4.759.708.240.** A série tem 9.477.466.200 e 9.503.112.480, razão de 1,997, logo abaixo do alerta.
   - **De onde vem a PN:** as linhas usam 200.000 PN do FRE 124153 v2 (entregue em 14/03/2023), que é o aumento aprovado em 04/01/2022 (`logs/log_e5at_detalhes_2.txt`).
   - **Por que não vêm dos ITR:** as PN de 116.574.000 do ITR 130588, e as 553.320 do ITR 130585, estão descartadas por inconsistência (`descartado_por_inconsistencia`).
   - **O que os FRE seguintes dizem:** os FRE de 2023 a 2025 nos dados abertos (135772 v5, entregue em 18/04/2024; 145166; 155935) trazem uma aprovação de 19/04/2023 com 116.574.000 ON e 116.574.000 PN.
   - **Conclusão:** em 10 e 11/2023 a PN de 116.574.000 já existia, mas o primeiro documento que a mostra e conta para essas linhas é o ITR 133131, entregue em 15/12/2023. O valor de 10 e 11/2023 conta só 200.000 PN. A rodada não deixa NA, e a decisão é do pesquisador.
3. **016101, 09/2024: 199.458.538,93 → 258.537.942,31 (+29,62%), contra a série de 185.141.290.**
   - Vem da linha `Q_016101_1283905_ON`, que a E5as retirou em `a4568625`: nem a ata nem os avisos 1283907 e 1284554 escrevem a data do crédito ou do primeiro pregão.
   - A conciliação da ON passa de `concordancia_positiva` para `divergencia`.

### Pontos pedidos pelo coordenador

- **a) Conversões desfeitas:** só uma linha, a 021636 12/2019 (formação), com `n_conversoes_desfeitas_ON` = 1 e `_PN` = 0. As outras conversões curadas com `q_convertida` (004170, 015458, 006505, 004723) não são desfeitas em linha nenhuma.
- **b) Descartes:** ver as marcas acima.
- **c) 016705:** o FRE 124153 traz mesmo 200.000 PN (`Capital Integralizado`, aprovação de 04/01/2022, total 116.774.000).
- **d) 022055 08/2024:** emitidas ON 513.456.043, do FRE 140567 v3 (entregue em 08/08/2024), já na _r47.
  - Só a tesouraria muda: de 205.900 (ITR 139652, descartado) para 41.000 (ITR 135845).
  - A distância à série (80.177.271,31) já vinha da _r47.
- **e) Fora das companhias do PR:** nada muda.

## Insumos mesclados

Script: `scripts/e5at_insumos.py`. Log: `logs/log_e5at_insumos_3.txt`. Confere as 18 linhas que o PR acrescenta, contra o `a8d46f2c`.

- **Contra as propostas:** cada linha é igual à proposta da E5as (`30857185`) ou à da ata 392202 (`saidas/proposta_quantidades_curadas_2_25_ata.csv`).
- **sha256:** recalculado de cada arquivo citado.
  - Zips dos dados abertos fixados na 2.25. O FRE 2014 fica em `insumos_corte_20261130/fre`, fora de `cvm/`.
  - XML do FRE do RAD.
  - PDFs do IPE.
- **Trecho:** achado em cada arquivo, em todas as partes separadas por " | ". O campo vazio do zip aparece no trecho como "None".
- **Nomes e CPF:** nenhum nas linhas.
- **Resultado:** 16 OK. As duas linhas de `quantidades_curadas` (016101 e 022799) só diferem da proposta na observação, que o coordenador reescreveu.
  - A da 016101 continua no PR, embora tenha sido retirada (item 3 acima).
- Nas duas primeiras execuções o script tinha um defeito, que não estava nos insumos: o caminho do FRE 2014 e os trechos com " | ". Por isso só o log da terceira está aqui.

## Leituras à parte da 022799

As leituras foram feitas no pacote da _r46, sem a trava.

- **Ata de 30/08/2013:** no índice do IPE de 2013 é o protocolo 392202 (Conselho de Administração, Ata, "Aumento do capital social||Verificação da subscrição integral das novas ações").
  - Foi entregue em 30/08/2013. O índice não traz a hora.
  - Também há o comunicado 392195, do mesmo dia.
  - Log: `logs/log_e5at_022799_1.txt`.
- **A ata baixada:** o Heitor autorizou no cartão "Baixar a ata", em 22/12/2026 às 13:56 UTC.
  - Está em `C:/motor_execucoes/ipe_e5as_20261222/392202.pdf`, com sha256 em `saidas/ipe_e5as_indice.csv`.
  - O que diz: 131.520 ON emitidas por exercício de opções, capital passando a 11.787.203 ON, subscrição integral verificada na data, integralização à vista até 30/12/2013.
  - Não escreve data de crédito nem de pregão.
  - Linha proposta: `saidas/proposta_quantidades_curadas_2_25_ata.csv`, feita por `scripts/propor_ata.py`.
  - O texto do PDF traz nomes de conselheiros. Por isso fica fora do repositório.
- **02/2014:** 111.978.428,50 contra a série de 122.586.911,20.
  - A ON passou de SNSL3M para SNSL3 em 03/02/2014. O e04 usa o fechamento de SNSL3 em 28/02/2014 (9,50), e a camada repete o de SNSL3M de 31/01/2014 (10,40).
  - O valor do e04 é o certo.
  - Logs: `logs/log_e5at_022799_fev2014.txt` e `logs/log_e5at_022799_tickers.txt`.

## Nomes

Nenhum script, log ou saída desta parte tem nome de pessoa física ou CPF. A conferência usa os hashes de palavras do arquivo fora do repositório, acrescidos dos nomes da ata 392202.
