# Janelas fora do catálogo (25/12/2026)

A busca de erros de conta que entra no pacote (PR 244) propôs 189 janelas que o catálogo da época não tinha. Todas foram cruzadas com o catálogo da v17, com as regras curadas e com o PR 242, e as que sobraram foram lidas nos documentos. O resultado de cada uma está em `janelas_lidas.csv`:

| Resultado | Janelas |
|---|---:|
| Corrigida aqui | 75 |
| Já tratada (v17, regras curadas ou PR 242) | 77 |
| Fica como publicado, com o motivo | 27 |
| Espera a próxima atualização (documento de novembro de 2026 ou fora das tabelas) | 10 |

A lista da busca mudou depois da revisão do PR 244. As listas novas têm 220 janelas diferentes por ler, e 139 não estavam nas 189. O resultado delas está em `janelas_lidas_lista_nova.csv`: 15 corrigidas aqui, 55 já tratadas, 62 ficam como publicado e 7 esperam a próxima atualização.

Os mesmos erros foram procurados em todos os documentos liberados. Ao todo são **1.290 regras em 582 documentos** (`linhas.csv`) e 12 valores em 11 documentos em que a regra de escala da v17 já ocupa a linha (`escala_valores.json`).

## Os critérios, iguais para todas as companhias

1. **Partes em zero (840 linhas, mais as 12 de escala).** A demonstração consolidada traz o lucro total e zero nas duas partes, a dos controladores (3.11.01) e a dos minoritários (3.11.02). É um campo não preenchido, quase sempre na coluna comparativa. O lucro da demonstração individual é, por construção, a parte dos controladores. Quando ele é igual ao total, os minoritários têm mesmo zero e o lucro é todo dos controladores. Folga de R$ 1 mil, e nenhuma quando o total é menor que R$ 1 milhão. Hoje o motor esvazia a parte dos controladores em quase todas: só a resolve quando o balanço do mesmo documento, na mesma data, mostra minoritários zero, e a coluna comparativa não tem esse balanço. A mutação do patrimônio do mesmo documento manda: se ela dá outro valor aos controladores, a linha só é corrigida quando outro documento publica a mesma janela com o valor proposto (saem 027707, 1T24, e 022675, 1S24). Não conta a mutação que só repete o lucro de outra janela (025682, nove meses de 2020, traz o do semestre).
2. **Diferença de acumulados (24 linhas).** As partes estão em zero, mas há minoritários. O acumulado até o fim do trimestre menos o acumulado anterior dá a parte de cada um, e a dos controladores repete o lucro da individual.
3. **Sinal dos minoritários (43 linhas).** O total menos o lucro da individual é igual à parte dos minoritários com o sinal contrário. Só a partir de R$ 3 mil, porque abaixo disso pode ser arredondamento, e nunca quando a mutação do próprio documento repete o sinal publicado (017973, 2010).
4. **Leitura do documento (383 linhas).** A coluna `prova` diz de onde vem cada número. O que o documento não prova fica vazio.

## Casos lidos

- **JHSF (020605).** O 1T24 publicado tem despesa de vendas R$ 1.250 mil menor que a do 1T25. A mutação e o fluxo de caixa do próprio documento já traziam o lucro certo (141.967, e não 143.217). O 2T24 herda a diferença: 168.768. A regra que dava 6.023 aos minoritários no 2T24 (complemento da divisão do lucro) partia do total errado e sai: a linha publicada, 7.273, está certa.
- **Pomifrutas (019658), 2021.** O semestre tem o custo do primeiro trimestre com o sinal trocado (+20, e não -8.420), e o erro passa ao terceiro trimestre, calculado por diferença.
- **Fica Empreendimentos (020630), 2022.** O semestre do ITR 06/2022 não tem o custo. O ITR 06/2023 o traz.
- **BHG (020907).** Até 2012 a parte dos minoritários saiu com o sinal trocado. Nos nove meses de 2010 o lucro publicado é o resultado antes do imposto: o total fica vazio e a parte dos controladores fica, provada pela individual.
- **Contas de cima com data posterior.** Quando só um documento seguinte prova a conta (JHSF e Fica), a regra vale desde a entrega dele, e até lá o publicado continua.

- **Eucatex (005770), 2020 a 2025.** A conta 3.10 traz a "Participação minoritária". O mecanismo é o de `minoritarios_na_descontinuada_20261224`, que deixou estas janelas de fora porque a diferença é pequena (até R$ 13 mil). Aqui elas entram porque as partes não somam o total publicado e o motor esvazia a divisão. O lucro total passa a ser o de 3.09, e a variação dos minoritários no balanço confirma a parte deles. São 28 janelas: as onze em que a conta não fecha e as 17 vizinhas que fecham com o total errado, para que os trimestres e os anos fiquem na mesma base. De 2020 a 2022, menos o semestre de 2022, a 3.10 tem o sinal contrário ao da parte dos minoritários: ela sai de 3.09 menos o lucro da individual. No 1T21, 1T22, 1T24 e 1T25 as regras daqui trocam as da divisão do lucro, que partiam do total publicado. No 1T22 a mutação traz 74.764 aos controladores, mas os dois documentos e a individual trazem 85.373. Antes de 2020 o valor adicionado repete o total publicado, e as janelas ficam como estão.
- **Colunas do trimestre.** A Sergen (010596) repetiu o acumulado no 2T13 e no 3T13. O semestre publicado omite R$ 37 mil de custo: o resultado operacional do segundo trimestre sai R$ 37 mil melhor, o do terceiro R$ 37 mil pior, e o dos nove meses está certo. Em 003204, 3T11, e 016861, 2T11, o acumulado menos o anterior dá outro trimestre, e o documento do ano seguinte publica exatamente esse. Em 022330, 1T12, a coluna inteira saiu com o sinal trocado.
- **009539, exercício de julho de 2021 a junho de 2022.** O primeiro trimestre, e o comparativo de 2020 no mesmo documento (110137), têm o mesmo defeito. O de 2021 tem R$ 767 mil de operação descontinuada que o semestre desmente, e a parte dos minoritários com o sinal trocado. No terceiro trimestre, a individual (14.917) e a divisão dos sócios saem da diferença entre os nove meses e o semestre: 13.845 e 4.496.
- **Manguinhos (009989), 2009 a 2011.** Os 161 e 195 na linha dos minoritários, em 2009 e 2010, são o saldo deles no balanço, e não lucro; em 2011 a linha traz 86 e a mutação, -265. A linha fica vazia nos três anos. A parte dos controladores é a da individual.

## O que fica aberto

- **25 janelas de trimestre isolado** diferem do acumulado menos o acumulado anterior, e nada além disso diz qual dos dois números vale. A lista está em `janelas_lidas_lista_nova.csv`. A maior é a da TIM (024929), 3T19: 744.774 publicados, contra 871.016.
- **003549, 2T20 (107954):** a coluna consolidada está em branco, com zeros, e a regra de escala da v17 já ocupa as linhas.
- **009539, julho a setembro de 2020 no documento original (98906):** o total é de 19.147, e o valor adicionado, de 18.633.
- **Manguinhos, trimestres de 2010 e 2011 (10421, 19557, 11894, 21450, 12993 e 22960):** as provas se contradizem em parte.
- **012572, 2023 e 2024:** o total é igual à individual e as partes publicadas são outras (nove meses de 2024: total de -11.951, controladores -10.442, minoritários -1.509).
- **001520, 2T25:** o lucro do trimestre, -8.514, não fecha com o semestre, -11.879.

- **Refinaria de Petróleos de Manguinhos (009989), 2024 e 2025:** a parte dos minoritários está somada em 3.10. A parte dos controladores fica provada; o total ainda difere por dezenas de milhares de reais, sem regra.
- **50 janelas com partes em zero e lucro da individual diferente do total** (Riosulense, Padtec, Conservas Oderich e outras) ficam como estão: falta prova da divisão.
- **PRIO Forte (027740), 1T24:** três documentos, dois totais (273.234 e 274.144). Precisa ser lida no RAD.
- **Fora das tabelas da rodada:** as dez janelas marcadas "espera a próxima atualização", com o valor certo já anotado quando há prova.

## Como conferir

`python versionado/audits/janelas_fora_do_catalogo_20261225/gerar_regras.py` refaz cada valor dos critérios 1 a 3 a partir de `linhas.csv` e confere o catálogo; `--gravar` grava. Passadas pelos controles do motor com a DRE dos documentos, as 1.290 linhas chegam ao valor certo ou vazio, e nenhuma conta vizinha perde valor. O catálogo da v17 inteiro não está na nuvem: a prova B1 confirma que nenhuma linha tem duas regras.

## Para entrar no repositório

Só depois da rodada definitiva e do PR 242, porque muda o catálogo. Nesta ordem:

1. Copiar esta pasta e `tests/test_janelas_fora_do_catalogo.py`, e rodar o gerador daqui com `--gravar`.
2. Rodar `trimestre_isolado_20261225/gerar_regras.py --gravar`. Com a divisão do semestre da Azevedo e Travassos (130320) provada aqui, o 2T22 deixa de ficar vazio e recebe -17.561.
3. Aplicar `testes_a_ajustar.patch`, na raiz da pasta entregue (`git apply`): em `test_divisao_do_lucro_complemento.py` entra o prefixo `WINDOW_READ_20261225_`, e em `test_divisao_do_lucro.py` a parte esperada dos minoritários sai do total corrigido, quando outra regra o corrige (Eucatex).
4. Escrever o arquivo de `versionado/live/regras_release/` com as marcas `WINDOW_READ_20261225_` e as onze de escala, e pôr os onze documentos na lista de `tests/test_live_vintage.py`.
5. Prova B1, motor antes e depois, e revisão independente.
