# Prova do B1 na nuvem: as regras curadas nos documentos antigos (23/12/2026)

O preparo da rodada inteira refaz os controles dos documentos que as regras curadas alcançam. Antes de trocar um documento, ele prova que as linhas liberadas da v17 devolvem os controles que a v17 gravou. Este ensaio roda essa prova (`versionado/audits/fase_f_20261219/provar_b1.py`) com cópias das tabelas do PC, conferidas pelo sha256 de `preparar_v17.json` no caso dos controles e do catálogo.

## Resultado

| Item | Esperado | Achado |
|---|---|---|
| Documentos alcançados | 61 | 61 |
| Regras na rodada | 7.121 | 7.121 |
| Regras não aplicadas no arquivo escrito | nenhuma | nenhuma |
| Documentos fora da rodada | 162684 v1 e 162721 v1 | os mesmos (47 regras, que chegam com a safra) |
| Documentos sem diferença da v17 | 61 | 60: 38 devolvem as linhas gravadas e 22 não têm linha no arquivo da v17 |

Nos 22 sem linha, a prova só mostra que as regras antigas não tocariam nada, como a v17 já dizia; `provar_b1.py` os lista em `sem_linha_na_v17`.

A prova levou 5 minutos, com pico de 1,7 GB.

## O documento que não devolve: 110237 v1 (código CVM 000701, ITR 3T21)

Uma linha das 12 que a v17 guarda dele difere, e só no aviso. É o lucro consolidado do 3T20 (conta 3.11, R$ -20.194 mil). A parte dos controladores (R$ -20.377 mil) mais a dos minoritários (R$ 181 mil) dá R$ -20.196 mil, R$ 2 mil a menos. A v17 traz o aviso `income_attribution_unresolved_total_supported_by_same_document_dre`; o código de hoje aceita diferença de até quatro unidades da escala (R$ 4 mil, decisão de 26/09/2026) e não põe aviso. O valor, a situação e as restrições são iguais, e o motor não lê esse aviso: ele só vai para a linhagem. O mais provável, não provado, é que a linha tenha sido escrita antes da tolerância. A fase E achou a mesma linha pelo zip da CVM (`fase_e_20261213/pc/parte_e9j`).

Com `vintage.warnings_only`, o documento é refeito e o recibo lista a linha em `so_aviso_diferente`. Diferença em valor, situação, restrição, regra, escala, data ou no aviso que o motor lê (`owners_equal_total_no_nci_proven`) continua parando o preparo.

## Repetido com as 205 tabelas (24/12/2026)

O primeiro ensaio leu 51 das 205 tabelas, as que contêm os 61 documentos. Em 24/12/2026 as 205 foram copiadas do PC, só leitura, e a prova rodou com todas. O resultado é o mesmo: 61 documentos, 7.121 regras, o aviso do 110237 v1 e os mesmos 22 sem linha, e o arquivo de controles escrito é igual byte a byte ao do primeiro ensaio. Nenhuma outra tabela traz a mesma linha com outro conteúdo. A prova não precisa mais do PC: o preparo da rodada a repete sozinho.

## Com a despesa de sinal trocado (24/12/2026, noite)

O PR 219 acrescenta 139 regras em 19 documentos e muda a data da prova da BrasilAgro de 03/2022. A prova rodou inteira de novo, com as 205 tabelas e o preparo do head 86ef7ef3. Uma rodada anterior, no head 071595c4, sem três documentos da Ybyrá, também deu o esperado.

| Item | Esperado | Achado |
|---|---|---|
| Documentos refeitos | 82 (78 das regras curadas, 2 da IGB e 2 da BrasilAgro) | 82 |
| Documentos com regra na rodada | 78 | 78 |
| Regras na rodada | 7.252 | 7.252 |
| Regras não aplicadas no arquivo escrito | nenhuma | nenhuma |
| Fora da rodada | 162016 v1, 162684 v1 e 162721 v1 | os mesmos (55 regras) |
| Só o aviso diferente | 110237 v1 | 110237 v1, a mesma linha |

**Passo repetido, só no 115809 v2 (BrasilAgro).** O controle grava, em todas as linhas do documento, um passo na data de cada regra. Nas linhas que a regra não muda, ele repete o anterior. A v17 não guardou esses passos: em 7 linhas ela tem um passo e o refeito, dois; outras 360 nem estão no arquivo dela. O passo a mais é sempre o de 09/05/2023, e a leitura não muda em data nenhuma. O recibo lista as 367 linhas em `passo_repetido`.

O arquivo de controles vai de 1.317.635 para 1.325.556 linhas.

## Com a soma das partes e o lucro dos controladores (24/12/2026, noite)

O PR seguinte acrescenta 744 regras (54 `SIGN_FLIP_` e 690 `OWNERS_`). A prova rodou inteira sobre o head 9db7e6f0 do PR 219 com as duas correções.

| Item | Esperado | Achado |
|---|---|---|
| Documentos refeitos | 212 (210 das regras curadas e 2 da IGB) | 212 |
| Documentos com regra na rodada | 210 | 210 |
| Regras na rodada | 7.986 | 7.986 |
| Regras não aplicadas no arquivo escrito | nenhuma | nenhuma |
| Fora da rodada | 162005 v1, 162016 v1, 162632 v1, 162684 v1 e 162721 v1 | os mesmos (65 regras) |
| Só o aviso diferente | 110237 v1 | 110237 v1, a mesma linha |

Os dois documentos da BrasilAgro, que antes entravam só pela data da prova, agora têm regra. O arquivo de controles vai de 1.317.635 para 1.325.796 linhas.

## Com as contas que o próprio documento desmente (25/12/2026)

O PR 221 acrescenta 672 regras em 135 documentos. A prova rodou inteira de novo, no head 488bf15b, sobre o PR 219 e sem as do lucro dos controladores.

| Item | Esperado | Achado |
|---|---|---|
| Documentos refeitos | 209 (205 das regras curadas, 2 da IGB e 2 da BrasilAgro) | 209 |
| Documentos com regra na rodada | 205 | 205 |
| Regras na rodada | 7.904 | 7.904 |
| Regras não aplicadas no arquivo escrito | nenhuma | nenhuma |
| Fora da rodada | sete documentos da safra | os mesmos (75 regras) |
| Só o aviso diferente | 110237 v1 | 110237 v1, 112740 v1, 119539 v1, 119307 v1 e 151109 v1 |

Depois desta prova, as seis regras da Dexxos (6250) saíram: são 666 em 134 documentos. Com as do lucro dos controladores no master, duas do 12197 saíram, porque a mesma linha já fica vazia por elas: são 664, e a rodada espera 335 documentos com 8.630 regras. A prova se repete com todas juntas.

**Os quatro avisos novos não mudam valor.** No 112740, no 119539 e no 151109, some da 3.11 o mesmo aviso do 110237, pelo mesmo motivo: a soma dos sócios difere do total em R$ 1 mil, dentro da tolerância de quatro unidades da escala. No 119307, cinco linhas (3.07 a 3.11 do primeiro semestre de 2021) têm os mesmos passos e os mesmos avisos dos dois lados; a diferença está só na escrita do histórico, porque `vintage.warnings_only` recusa qualquer outra.

## Com as entregas do PR 231 (25/12/2026)

A prova rodou uma vez para a união do master, do PR 231 (head aafd23e4) e do PR seguinte, o da divisão do lucro entre os sócios.

| Item | Só o PR 231 | União |
|---|---|---|
| Documentos refeitos | 921 com regra curada | 1.216 |
| Regras na rodada | 13.537 | 17.348 |
| Regras não aplicadas no arquivo escrito | nenhuma | nenhuma |

Das 13.639 regras do catálogo do PR 231, 102 ficam fora: as de nove documentos da safra e as da 125703. As outras 13.537 estão todas no recibo da união. O arquivo de controles vai de 1.317.635 para 1.358.073 linhas. Só o aviso muda em 19 documentos.

O recibo é `prova_b1_uniao_17348.json`, na pasta do projeto (`auditoria_base40_20261224`).

## A prova final, com a divisão do lucro e a depreciação zerada (25/12/2026)

Rodada com o código e o catálogo do PR 239 (75d34414), que já contém os PRs 231 e 238.

| Item | Esperado | Achado |
|---|---|---|
| Documentos refeitos | 1.585 (1.568 das regras curadas e 17 das datas de prova) | 1.585 |
| Documentos com regra na rodada | 1.568 | 1.568 |
| Regras na rodada | 18.023 | 18.023 |
| Regras não aplicadas no arquivo escrito | nenhuma | nenhuma |
| Fora da rodada | 31 documentos da safra (152 regras) e o 125703 (uma) | os mesmos |

O arquivo de controles vai de 1.317.635 para 1.372.426 linhas. Só o aviso muda em 21 documentos. A rodada6_1 não foi medida, porque esta prova não monta a safra.

O recibo desta prova é `prova_b1_final_18176.json`, na pasta do projeto (`auditoria_base40_20261224`). Se uma regra mudar depois dela, a prova se repete. Os recibos anteriores e os sha256 das tabelas copiadas estão na pasta do projeto (`fase_f_20261219/prova_b1_nuvem_20261223`).

## O catálogo único da rodada corrigida (25/12/2026, noite)

Rodada com o master do PR 247 (981e99a3) e o catálogo que soma as versões substituídas do RAD: 24.777 regras em 2.592 documentos. A anterior, com 24.187 regras em 2.553 documentos, deu 2.539 refeitos.

| Item | Esperado | Achado |
|---|---|---|
| Documentos refeitos | | 2.578 |
| Documentos com regra na rodada | 2.554 | 2.554 |
| Regras na rodada | 24.593 | 24.593 |
| Regras não aplicadas no arquivo escrito | nenhuma | nenhuma |

As outras 184 regras são de 37 documentos que chegam com a safra (183) e do 125703 (uma). A prova levou 11 minutos e chegou a 11,8 GB de memória. O recibo dela é o `prova_b1.json` do commit b80ba911, de onde sai a rodada corrigida.

## As leituras para a versão seguinte (26/12/2026)

Rodada com o commit 96612ec do PR 251: 24.995 regras em 2.594 documentos. É a segunda: a revisão mudou o conteúdo de duas regras de um documento da safra, e o recibo guarda o sha256 do catálogo. Os números são os mesmos da primeira, no cc67b38.

| Item | Esperado | Achado |
|---|---|---|
| Documentos refeitos | 2.578 | 2.578 |
| Documentos com regra na rodada | 2.554 | 2.554 |
| Regras na rodada | 24.785 | 24.785 |
| Regras não aplicadas no arquivo escrito | nenhuma | nenhuma |

Ficam fora 210 regras: 209 de 39 documentos da safra e a do 125703. Contra a prova anterior entram na lista o 143189 (duas) e o 163164 (quatro), e o 162570 passa de quatro para 24. A prova levou dez minutos e chegou a 11,9 GB de memória.

## O segundo passo das leituras (26/12/2026)

Rodada com o commit 527917d e as exceções de receita do PR 252, já com o acumulado na base antiga: 25.245 regras em 2.613 documentos.

| Item | Esperado | Achado |
|---|---|---|
| Documentos refeitos | 2.597 | 2.597 |
| Documentos com regra na rodada | 2.573 | 2.573 |
| Regras na rodada | 25.035 | 25.035 |
| Regras não aplicadas no arquivo escrito | nenhuma | nenhuma |

Ficam fora as mesmas 210 regras em 40 documentos da prova anterior. A prova levou dez minutos e chegou a 11,8 GB de memória. `prova_b1.json`, aqui, é o recibo dela, e `conferir_fase_f.py` o lê para fechar o B1.
