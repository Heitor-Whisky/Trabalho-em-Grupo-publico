# E5e: o gerador da E5c com a decisão no pacote (código ba2b466, PR 111)

O `scripts/e5e_registro.py` é o `e5c_registro.py` com a lógica própria trocada pelas funções do módulo `marketdata/live/tesouraria_registro.py`:

- a guarda da posição superada passou a ser `tr.posicao_superada`. As posições chegam do leitor do script no formato `{documento, data, entregue, quantidade}`, e o limite é `rule["limite_posicao_superada"]` (0,005);
- a decisão por documento passou a ser `tr.documento`;
- o cálculo do mês passou a ser `tr.linha`.

Continuam no script os leitores, os textos, a cadeia do registro, as datas da prova e a validação.

O detalhe da posição que trava (referência, última posição até a data a, unidade em mil) só entra no texto de `para_leitura.csv`. Ele é calculado depois que o módulo decide e não muda a decisão.

## Uma diferença de entrada em relação à E5c

O registro de ba2b466 já traz as 36 linhas da E5d (camada `conferencia_e5d_20261214`), que a E5c não tinha. Elas são leitura à mão, como a T1 e a T2.

Por isso, no modo **sem_registro**, a E5e deixa de fora as três camadas: T1, T2 e E5d. Assim os alvos são os mesmos da E5c: 160 pares (documento, classe), 153 documentos e 28 companhias. O modo **registro** usa o registro inteiro de ba2b466.

## Resultado

A E5e chega às mesmas decisões que a E5c:

- os vereditos são os mesmos (94 certa, 4 escala_trocada, 3 outra_causa, 59 sem_prova). A regra nova do PR 110 (A1), pela qual o FRE sozinho de outra data não prova a escala, não mudou nenhum veredito destes alvos;
- 86 entradas propostas para `tesouraria_conferida`;
- 15 linhas de erro provado;
- 188 itens para leitura;
- a guarda checou 156 linhas e travou 100;
- o controle continua parando em 381 linhas da v15.3 e 384 da 2.24;
- o modo registro continua vazio (0 alvos).

A comparação campo a campo está em `comparacao/diferencas_e5c_e5e.csv`, e o resumo em `comparacao/comparacao_e5c_e5e.json`:

| saída (sem_registro) | E5c | E5e | diferenças |
|---|---:|---:|---|
| tesouraria_conferida_proposta.json | 86 | 86 | 86 motivos: só o nome da regra (`tesouraria_prova_20261214` para `tesouraria_prova_20261215`) |
| erro_provado_proposto.csv | 15 | 15 | 15 motivos: o nome da regra e o formato do número na nota do módulo, com o mesmo valor |
| erro_provado_datas_proposto.csv | 15 | 15 | 15 sha_linha: mudam porque o motivo mudou (o sha_linha resume documento, sha256 e motivo); data_prova igual |
| para_leitura.csv | 188 | 188 | nenhuma |

No modo registro, as quatro saídas saem vazias nas duas.

Nenhuma diferença é de valor. Chaves, antes, depois, documento, sha256, data_prova, causas e detalhes são idênticos.

A nota do módulo escreve o número no formato inglês: "PN: tesouraria 27,151,000 para 27,151.000". A E5c escrevia no formato brasileiro: "27.151.000 para 27.151". Num registro em português, "27,151" pode ser lido como 27 vírgula 151. Se for para manter o padrão do registro, é melhor que `tesouraria_registro.linha` formate como o resto do texto.

## Como rodar e quanto custou

Cada passo rodou por `python -m marketdata conferir --esperar --teto 4`, um de cada vez. O conferir é o vigia de memória: põe o teto de 4 GB e deixa rodar um trabalho pesado por vez. O registro dos passos está em `log_rodadas.txt`.

- O sem_registro esperou na fila das 05:21 às 05:45, enquanto rodava a FF3 2.25 definitiva (pid 31452, de outra sessão). Depois levou 13 s, com pico de 0,44 GB.
- O registro levou 2,7 s, com pico de 0,27 GB.
- A comparação levou 0,6 s, com pico de 0,05 GB. A primeira tentativa parou só porque o nome do log levava o caminho inteiro do argumento; corrigi o `rodar.sh`.

Os leitores vêm do cache da E5c. A pasta de trabalho é `C:/motor_execucoes/fase_e_20261214/e5e`.
