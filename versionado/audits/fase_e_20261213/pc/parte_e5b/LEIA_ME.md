# E5b: o gerador do registro da tesouraria (código dc27b42)

O gerador transforma o veredito automático da tesouraria em entradas do registro, no formato do registro. O veredito vem de `marketdata/live/tesouraria_prova.py` (regra `tesouraria_prova_20261214`), já com a mudança dc27b42: o documento FRE é julgado na data da posição da tesouraria (`tes_ref`), e o balanço do FRE é o mais próximo dessa data.

O gerador grava propostas e nunca toca em `versionado/live`. O script é `scripts/e5b_registro.py`. Ele é um porte do `e5a_1_provas.py`, com os mesmos leitores: o índice dos zips da CVM, o BPP, a composição, os caches de preço da T1 (só lidos) e a movimentação da tesouraria nos trechos do RAD. O item 15.1 não entra, e os vizinhos do erro contrário ficam fora.

Há dois modos:

- **registro**: os alvos são as linhas do controle `tesouraria_escala_suspeita` que o registro do master não resolve. É o uso normal.
- **sem_registro**: os mesmos alvos, mas sem as camadas `conferencia_t1_20261211` e `conferencia_t2_20261211` e sem toda a `tesouraria_conferida`. Serve para provar que o gerador refaz o que a T1 e a T2 fizeram à mão.

## Resultado em uma frase

Sem o trabalho à mão, o gerador refaz 92 das 111 entradas de `tesouraria_conferida` e todas as 15 linhas de escala trocada que ele consegue provar. O depois dessas 15 bate com o registro com diferença 0,00% (o limite pedido era 0,01%). Não há nenhuma discordância de direção, ou seja, nenhum caso em que um lado diz certa e o outro diz trocada.

Em dois documentos, o gerador diz **certa** onde o registro corrige "posição superada": Metisa 7355 e Oi 82968, que somam 14 linhas por tabela. Esse é o limite da regra. "Certa" quer dizer que a quantidade bate na data `tes_ref` do próprio documento. A regra não vê que um documento entregue depois já tinha mudado essa posição. Se essas duas propostas fossem adotadas, o controle ficaria calado em 14 linhas que precisam de correção. Por isso elas não podem entrar sem a regra de posição da T2 (a posição mais recente entre os documentos entregues até a data `a` da linha).

No modo **registro** (o master como está), o gerador não propõe nada: são 0 alvos, porque as 682 linhas suspeitas da v15.3 e as 689 da 2.24 já estão resolvidas. Todos os arquivos de saída saem vazios (pasta `registro/`).

## O que o modo sem_registro produz

| | |
|---|---:|
| alvos (documento, classe) | 160 (153 documentos, 28 companhias) |
| veredito certa / escala_trocada / outra_causa / sem_prova | 94 / 4 / 3 / 59 |
| `tesouraria_conferida_proposta.json` | 94 documentos |
| `erro_provado_proposto.csv` (camada `prova_automatica_e5`) | 15 linhas |
| `erro_provado_datas_proposto.csv` | 15 linhas |
| `para_leitura.csv` | 62 (documento, classe); nenhuma linha deixou de reconciliar |
| linhas suspeitas que param antes do gerador (v15.3 / 2.24) | 669 / 676 |
| linhas que ainda param depois das propostas | 318 (52 documentos) / 321 (55) |

Fechamento da v15.3: 669 = 322 + 14 (certa) + 15 (escala trocada) + 318 (ainda param).

As propostas passam pelos leitores do pacote: `ler_erro_provado`, `ler_regras` e `ler_erro_provado_datas`. A conferência foi feita numa cópia do registro do modo, em `data/sem_registro/regras_somadas` na pasta de trabalho.

### Como cada linha de escala trocada é calculada

- A tesouraria verdadeira é a tesouraria da tabela dividida por 1000, nas classes suspeitas da linha.
- **depois = antes + soma(preço × (tesouraria da tabela − verdadeira))**.
- O preço é o da T2: me_classe/q_classe; sem quantidade, p_classe; sem ele, preco_mais_liquida.
- A linha só recebe proposta quando:
  - reconcilia, isto é, q = emitidas − tesouraria e me_documental = soma dos me_classe;
  - as duas tabelas dão o mesmo antes e a mesma variação;
  - nenhuma outra classe pendente da mesma linha ficou sem escala trocada. Esta regra é nova, em relação à T2: uma linha do erro provado resolve o mês inteiro no controle e calaria a outra classe.
- Mês que já está no registro: o antes é o último depois da cadeia.
- Mês que já tem uma linha de tesouraria no registro do modo não recebe proposta, porque o gerador nunca sobrescreve.
- O motivo traz o texto da prova:
  - a conta do balanço, o valor, o custo médio como está e com a tesouraria dividida por 1000, e a faixa de preço;
  - as observações decisivas do FRE, com id, versão, data da posição, data de entrega e sha256.

### Data da prova

`data_prova` é a entrega mais recente entre as provas decisivas, isto é, o balanço e as observações decisivas do FRE. Em 7 das 15 linhas ela cai depois do mês da linha: companhia 019615, meses 2019-10 a 2020-04 (`datas_prova_depois_da_data_a.csv`).

Nas 7, porém, já havia uma prova decisiva entregue antes da data da linha. Os ITR/DFP 88803 e 90940, entregues em 24/10/2019 e 14/02/2020, já mostram no balanço a escala trocada. O que empurra a data para depois são versões posteriores do FRE (2020) com a mesma posição. Não há olhar para a frente que mude o veredito.

Todos os 84 vereditos decididos pelo balanço têm a data de entrega do balanço. Nenhuma prova usou a tesouraria imputada da outra classe.

## Comparação com o registro do master (modo sem_registro)

Arquivos em `comparacao/`; contagens em linhas da v15.3 / 2.24.

**(a) certa × tesouraria_conferida**

| | pares | linhas |
|---|---:|---:|
| proposta e conferida | 92 | 322 / 326 |
| só proposta (Metisa 7355, Oi 82968: o registro diz posição superada) | 2 | 14 / 14 |
| só conferida (o gerador fica sem prova) | 19 | 105 / 107 |

**(b) escala_trocada × erro provado da T1/T2**, por mês (`b_erro_provado_gerador_x_registro.csv`)

- Batem: 15 linhas, da 016390, 019615 e 022454, todas da camada T1, com diferença máxima de 0,00%. Nenhuma linha fica fora dos 0,01%.
- As 229 linhas que só o registro tem, por motivo:

| motivo | linhas |
|---|---:|
| no escopo, mas o gerador ficou sem prova (escala trocada no registro) | 96 |
| fora do escopo: erro contrário (18 contrária + 4 de valor em reais, 025070) | 22 |
| outra causa, vai para leitura (tesouraria igual às emitidas, 021393) | 97 |
| o gerador diz certa e o registro diz posição superada (Metisa, Oi) | 14 |

**(c) O que fica para leitura** (`c_para_leitura_x_registro.csv`). Aqui o registro é atribuído por mês, como faz o controle.

| veredito do gerador / registro | pares | linhas |
|---|---:|---:|
| sem_prova / certa (tesouraria_conferida) | 19 | 105 / 107 |
| sem_prova / escala trocada | 40 (33 documentos) | 116 / 117 |
| outra_causa / tesouraria igual às emitidas | 3 | 97 / 97 |

A E5a contava 33 pares mais 7 da Wetzel PN "fora do registro". Aqui são 40 pares, porque a Wetzel PN fica coberta pelo mês do erro provado da Wetzel. As "linhas" são linhas (mês, classe) do controle, e por isso 116 linhas correspondem às 96 do registro.

**(d) Metisa 7355 e Oi 82968 agora**

- Os dois saem **certa**, pelo FRE como está, na data `tes_ref` (31/12/2009 e 31/12/2017).
- Na E5a, a Metisa 7355 saía escala_trocada. Essa é a única mudança de veredito entre a E5a e a E5b nos 160 alvos.
- O registro trata os dois como posição superada. Veja o resultado acima.

**(e) Os 4 casos da variante tes_ref**

Os quatro saem **certa**, pelo FRE como está (`d_e_metisa_oi_e_tes_ref.csv`):

- Metisa 7355, como suspeito;
- os vizinhos com fator 1000 Metisa 16543, CEG 74060 e 020990 8004.

**Regressão contra a E5a**

- Os 160 alvos são os mesmos e há 1 veredito diferente (7355).
- Nos 11 alvos FRE, o balanço não muda: todos ficam em "sem conta de tesouraria", tanto perto da entrega quanto perto de `tes_ref`.
- O FRE muda em 4 alvos, os da variante tes_ref.

## Como rodar e quanto custou

Cada passo rodou por `python -m marketdata conferir --esperar --teto 4`, um de cada vez, com o driver `scripts/rodar.sh` (registro em `log_rodadas.txt`):

- `e5b_registro.py <pasta> sem_registro`: 30 s e pico de 0,39 GB a frio; 4 s e 0,40 GB com o cache dos leitores;
- `e5b_registro.py <pasta> registro`: 2 s e 0,29 GB;
- `e5b_comparar.py <pasta>`: 0,5 s e 0,04 GB.

Uma rodada do modo registro parou (rc 1) porque não havia nenhum alvo. O script passou a gravar saídas vazias nesse caso, e a rodada foi refeita.

A pasta de trabalho é `C:/motor_execucoes/fase_e_20261214/e5b`. Ela guarda o cache dos leitores e a cópia do registro somado, que não vão para o git.
