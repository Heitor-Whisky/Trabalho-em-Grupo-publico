# Janelas fora do catálogo (25/12/2026)

A busca de erros de conta que entra no pacote (PR 244) propôs 189 janelas que o catálogo da época não tinha. Todas foram cruzadas com o catálogo da v17, com as regras curadas e com o PR 242, e as que sobraram foram lidas nos documentos. O resultado de cada uma está em `janelas_lidas.csv`:

| Resultado | Janelas |
|---|---:|
| Corrigida aqui | 83 |
| Já tratada (v17, regras curadas ou PR 242) | 77 |
| Fica como publicado, com o motivo | 29 |
| Espera a próxima atualização (documento de novembro de 2026 ou fora das tabelas) | 0 |

A lista da busca mudou depois da revisão do PR 244. As listas novas têm 220 janelas diferentes por ler, e 139 não estavam nas 189. O resultado delas está em `janelas_lidas_lista_nova.csv`: 15 corrigidas aqui, 55 já tratadas, 62 ficam como publicado e 7 esperam a próxima atualização.

Os mesmos erros foram procurados em todos os documentos liberados. Depois da rodada definitiva entraram as leituras da lista da próxima rodada (seção própria, abaixo). Ao todo são **1.654 regras em 627 documentos** (`linhas.csv`) e 12 valores em 11 documentos em que a regra de escala da v17 já ocupa a linha (`escala_valores.json`).

## Os critérios, iguais para todas as companhias

1. **Partes em zero (822 linhas, mais as 12 de escala).** A demonstração consolidada traz o lucro total e zero nas duas partes, a dos controladores (3.11.01) e a dos minoritários (3.11.02). É um campo não preenchido, quase sempre na coluna comparativa. O lucro da demonstração individual é, por construção, a parte dos controladores. Quando ele é igual ao total, os minoritários têm mesmo zero e o lucro é todo dos controladores. Folga de R$ 1 mil, e nenhuma quando o total é menor que R$ 1 milhão. Hoje o motor esvazia a parte dos controladores em quase todas: só a resolve quando o balanço do mesmo documento, na mesma data, mostra minoritários zero, e a coluna comparativa não tem esse balanço. A mutação do patrimônio do mesmo documento manda: se ela dá outro valor aos controladores, a linha só é corrigida quando outro documento publica a mesma janela com o valor proposto (saem 027707, 1T24, e 022675, 1S24). Não conta a mutação que só repete o lucro de outra janela (025682, nove meses de 2020, traz o do semestre).
2. **Diferença de acumulados (24 linhas).** As partes estão em zero, mas há minoritários. O acumulado até o fim do trimestre menos o acumulado anterior dá a parte de cada um, e a dos controladores repete o lucro da individual.
3. **Sinal dos minoritários (41 linhas).** O total menos o lucro da individual é igual à parte dos minoritários com o sinal contrário. Só a partir de R$ 3 mil, porque abaixo disso pode ser arredondamento, e nunca quando a mutação do próprio documento repete o sinal publicado (017973, 2010). Também não vale quando as partes publicadas são o acumulado menos o acumulado anterior: sai a 019615, 2T10 (38.026 = 84.924 menos 46.898; −26 = −56 mais 30), em que a individual difere dos controladores em todas as janelas do ano.
4. **Leitura do documento (767 linhas).** A coluna `prova` diz de onde vem cada número. O que o documento não prova fica vazio.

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

## As leituras da lista da próxima rodada (depois da definitiva)

- **Receita do trimestre que não é a diferença dos acumulados.** O resultado bruto igual à diferença não basta como prova: a companhia pode ter mudado a receita de bruta para líquida entre um documento e outro. A correção pede uma segunda prova. Na Afluente (022179), ela está no valor adicionado do próprio documento. No 2T14, o que sobra (12.563 menos 11.432) é a perda de 1.131 na desativação de bens; no 3T14, a receita líquida publicada (8.419) passa da bruta do trimestre (6.719), e um quadro do ITR seguinte traz 5.754.
- **Cosern (018139), receita bruta nos trimestres de 2010 e 2011.** Os trimestres trazem as deduções dentro do custo, na conta 3.02.01, e o ano traz a receita líquida. O catálogo da v17 já tratava assim o ITR 09/2011 (12251); aqui entram os ITR 03 e 06/2011 (7817 e 10390), pela mesma conta.
- **Cobrasma (004448), 1T25.** O semestre publicado depois (151454) dá 98 mil de receita e −9.166 mil de resultado operacional ao primeiro trimestre, contra 11.405 e 2.132 publicados: havia receita financeira na receita. Vale desde 15/08/2025. O resultado financeiro certo não está em nenhum documento e fica vazio. No 9M22 (121881), o resultado operacional de −14.503 vale desde a entrega do 132613.
- **Springer (010960), 1T15.** A receita publicada (28.409) é maior que a do semestre inteiro (23.002), e o lucro também não fecha com o semestre. O trimestre fica vazio desde 14/08/2015, menos a parte dos controladores (−6.658), que fecha com a individual: −8.983 no semestre e −2.325 no segundo trimestre. A subtração daria receita de 12.503, mas, ao contrário da Cobrasma, nada a confirma, e no lucro ela não fecha: −2.962, contra os −6.658 dos controladores.
- **Minoritários na conta 3.10** em Helbor 1T11 e 1T10 (8308; o 1T10 vale desde 11/08/2011, pela diferença entre o semestre e o segundo trimestre do 10821) e Sinqia 2T19 (86685): o critério geral pede a parcela com nome ou outro quadro, e a leitura achou a prova no documento vizinho.
- **CESP (002577), caixa de 12/2021.** O balanço da DFP 2021 traz caixa de 202 mil e aplicações de 505.780. O fluxo de caixa do próprio documento fecha em 428.231, e a DFP seguinte publica 428.231 e 77.751 para a mesma data: a soma é a mesma, 505.982. O caixa vale desde a entrega do próprio documento.
- **Documentos de novembro de 2026** (012190, 026034, 012653, 025160 e 006700): as linhas já estão na safra. No 162498 (012190), o comparativo do 3T25 repetia o trimestre errado do ITR do próprio período.

## As quatro que esperavam a próxima atualização (26/12/2026)

- **011223, ITR 06/2026 (163164).** As partes publicadas dos dois segundos trimestres não somam o total. A individual dá a dos controladores: 59.535 em 2026 e −37.035 em 2025 (R$ mil). O erro está no total: o primeiro trimestre (162370) omitiu os minoritários, −4 e −6, e a diferença caiu no segundo. A parte publicada dos minoritários, −1 e −4, é a mesma do resultado abrangente, mas não fecha com o total, e fica vazia, como no 159483. O total fica como publicado: a diferença é de 0,02%.
- **027693, ITR 09/2024 (143189), 3T23.** Controladores de 32.579 e minoritários de −74, contra 32.469 e 36 publicados. Também pela individual, que nos nove meses é igual à parte dos controladores.
- **004448, 3T25 (162721 e 153398): fica o total publicado.** O resultado abrangente do trimestre traz −1.122.083 mil, e o valor adicionado dos nove meses menos o do semestre, −1.122.084. O publicado é −1.117.803 e fica porque a diferença, de 0,4%, está abaixo do corte de 1%. A divisão entre os sócios (−1.112.401 para os controladores) não bate com a individual (−1.094.679) nem com o valor adicionado dela (−1.095.127), e nada prova a certa. A base já deixa vazia a parte dos controladores nessa data.
- **025895, 3T25 (152708 e 162357): fica o publicado.** O trimestre (−2.535) e a diferença dos acumulados (−2.490) discordam em 45 mil. O comparativo do ano seguinte e o resultado abrangente repetem o publicado.
- A Hotéis Othon (162570) foi para [minoritários no operacional](../minoritarios_no_operacional_20261225/LEIA_ME.md), com a janela inteira.

## Acumulado na base antiga (26/12/2026)

A revisão do PR 252 listou 103 células de março, de receita e EBIT de doze meses, que usam um primeiro trimestre desmentido pelo ITR seguinte (o semestre menos o segundo trimestre dá outro número). Os doze meses de março são o ano, mais o primeiro trimestre novo, menos o do ano anterior. Se a companhia mudou uma operação de lugar no meio do ano, o ano está numa base e o trimestre que se subtrai, em outra: a conta mistura as duas.

Todas foram lidas. Na maioria, o publicado fica: o trimestre isolado do ITR seguinte é o errado ou está em branco, o catálogo já corrige, ou nada diz de qual documento é a diferença.

**Critério, igual para todas as companhias.** O acumulado publicado passa à base nova quando:

1. o lucro final é o mesmo, e a diferença está entre a operação continuada (3.09) e a descontinuada (3.10);
2. a descontinuada dos nove meses é a do ano, ou seja, o ano ficou na base nova;
3. o comparativo do ano seguinte repete a base antiga (quando ele já vem na nova, a conta está certa sozinha);
4. o mesmo período do ano seguinte também está na base nova: o publicado é o acumulado seguinte menos o trimestre isolado. Senão, trocar um lado só misturaria as bases, como na 026077 (PR 252);
5. o efeito nos doze meses passa de 1%;
6. as outras colunas do próprio ano não contradizem a leitura;
7. o ano anterior acompanha. Os doze meses do período corrigido são o ano anterior, mais o período, menos o mesmo período do ano anterior. Se a DFP do ano reapresenta o anterior sem a operação, o período do ano anterior também passa à base nova, desde a entrega dessa DFP. Senão, corrigir um lado levaria o erro para um ano antes. A coluna `ano_anterior_reapresentado` do CSV marca essas janelas.

**Dois caminhos, também iguais para todas.** Se só a receita passa do corte, e os quatro trimestres isolados já estão na base nova, os doze meses ficam com a soma dos trimestres (`keep_sum` em `versionado/live/quebras_excecoes.json`), e nenhum documento muda. Nos demais casos corrige-se a conta, e o efeito nos anos vizinhos é medido e registrado abaixo.

O valor é o do ITR seguinte: o acumulado menos o trimestre isolado dele. Vale desde a entrega desse ITR, porque antes dela ninguém sabia da mudança. As contas mudam até o terceiro nível (3.04.04); o detalhe abaixo fica como publicado. `procurar_base_antiga.py` passa o critério em todas as companhias dos dados abertos, também no semestre desmentido pelos nove meses, e grava `base_antiga.csv`, com oito janelas (a condição 6 é de leitura):

| Companhia | Janela | O que mudou de lugar | Doze meses (R$ mil) |
|---|---|---|---|
| 022187 | 1T12 | ganho de 186.515 na venda de participação, da descontinuada para o operacional | EBIT de 03/2013: −372.701 para −559.216 |
| 021300 | 1T17 | 3.285, da descontinuada para o operacional | EBIT de 03/2018: 310.369 para 307.084 |
| 008575 | 1T17 | operação com receita de 25.419, para a descontinuada | receita de 03/2018: 2.342.620 para 2.368.039, pela soma dos trimestres |
| 020630 | 1T24 | ganho de 21, da descontinuada para o operacional | EBIT de 03/2025: −233 para −254 |
| 020028 | 1S16 | lucro de 1.939, para a descontinuada | EBIT de 06/2017: 100.678 para 102.617 |
| 025003 | 1S20 | fica o publicado | as colunas do próprio ano não fecham: o lucro do 1T20 mais o do 2T20 dá 46.370, contra 42.004 no semestre, e nada prova qual está certa |
| 023574 | 1S25 | fica o publicado | o publicado está confirmado: o 1T25 reapresentado (−7.417) mais o 2T25 (16.274) dá 8.857, contra 8.858 |
| 026158 | 1T22 | fora da base | não está entre as companhias da base |

Na 022187, a receita e o custo do trimestre também diferem, em 523, com o mesmo resultado bruto. O publicado está certo: no comparativo do ITR 06/2013 (30557), o semestre (3.138) menos o segundo trimestre (−12) dá 3.150. O errado é o ITR 20260, que traz 3.714 e 41; corrigi-lo fica para a próxima versão.

Na 020028, o primeiro e o segundo trimestres de 2016 têm o mesmo defeito e também mudam. A equivalência patrimonial (3.04.06) some por inteiro na base nova: os 1.100 do primeiro e os 805 do segundo passam à descontinuada. Os doze meses de 03/2017 vão de 84.194 para 85.294. Os trimestres somam 1.905, e o semestre, 1.939: os 34 que faltam estão em outras receitas (3.04.04), e nenhum documento diz de qual trimestre são. Por isso, na reapresentada, quando o motor soma os trimestres em vez de usar o semestre, o EBIT de doze meses sai 34 acima (menos de 0,05%): 135.199 em 06/2016, 121.708 em 09/2016 e 85.328 em 03/2017.

**Efeito nos anos vizinhos (visão reapresentada, R$ mil):**

- **020028.** A DFP de 2016 (63083, de 10/03/2017) reapresenta 2015 sem a operação. Os 911 do primeiro trimestre de 2015, os 731 do segundo e os 1.642 do semestre também passam à descontinuada, desde essa data: o comparativo do 60567 prova, porque os nove meses (150.984) menos o terceiro trimestre (56.395) dão 94.589 no semestre. O EBIT de doze meses de 03/2016 vai de 178.502 para 178.313, e o de 06/2016, de 135.462 para 135.165. O ano de 2014 nunca foi reapresentado: por isso o EBIT de 03/2015 vai a 178.147 e o de 06/2015 a 187.575, 0,5% e 0,9% abaixo do que seriam só na base antiga.
- **008575.** Aqui a correção da conta teria de descer a 2016, e 2015 nunca foi reapresentado: a receita de 03/2016, hoje certa, cairia 1%. Por isso vale a soma dos trimestres de 2017 e 2018, que não toca em outra célula. O EBIT de 03/2018 fica 148 abaixo (0,04%). Em 03/2017 fica o publicado: receita de 2.111.272, contra 2.107.528 toda na base nova (0,2%), e EBIT de −1.577, contra −5.447. Este passa de 1% porque o EBIT é quase zero.
- **021300.** A descontinuada de 2016 (4.109) está toda no quarto trimestre, e nenhum documento reapresenta o primeiro trimestre de 2016. O EBIT de 03/2017 vai de 244.298 para 247.583 (1,3%), a soma do que os documentos provam.
- **022187 e 020630.** Não há descontinuada no ano anterior, e nada mais muda.

**Lidos na mesma lista, com outro defeito:**

- **027650, 1T24.** A coluna do resultado saiu com o sinal trocado (+27). O resultado abrangente e o valor adicionado do próprio documento trazem −27. O EBIT de 03/2025 passa de −140 para −86.
- **013854, 1T22.** O lucro já estava corrigido para −69. O valor adicionado do próprio documento (insumos de 65, impostos de 2, aluguéis de 2, sem resultado financeiro) mostra que a despesa operacional também é 69, e não 58.

**Lidos e mantidos, além dos citados:** na 009083 (individual, 2017 a 2025), o primeiro trimestre publica a receita sem o PIS e a Cofins, e o ano os põe no custo. O mesmo acontece no trimestre do ano seguinte, e a diferença quase se anula nos doze meses. Na 025232, em 2023, a base mudou outra vez no quarto trimestre, e o primeiro não está em nenhum documento nessa base.

**Depreciação que repete a janela anterior.** No valor adicionado consolidado da DFP de 2013 da Eucatex (005770), a depreciação do ano (86.193) é a dos nove meses. O fluxo de caixa do mesmo documento traz 116.850, e a DFP seguinte também. A busca em todas as companhias, com a mesma prova dupla, achou só mais dois casos, na individual: 020060, nove meses de 2013 (7.854, e não 5.307), corrigido, e 025623, fora da base. Na 020060 (33023), a coluna inteira do valor adicionado repete a do semestre. A depreciação vale desde a entrega, pelo fluxo de caixa do próprio documento; o resto vem do comparativo do ano seguinte (41982) e vale desde 03/11/2014. Com a correção, os doze meses de 09/2014 da Eucatex são 122.701 na visão reapresentada (116.850 + 92.569 − 86.718), e o quarto trimestre de 2013, 30.657 na visão da data (30.132 com os nove meses reapresentados). O motor confirma os dois. Na primeira versão da DFP (34671), a correção vale desde a segunda (34716), a que foi lida.

## O que fica aberto

- **Mesma receita desencontrada em outras companhias.** A lista [receita_a_ler.csv](receita_a_ler.csv) traz 419 colunas de 110 companhias (166 consolidadas, de 53) em que o resultado bruto fecha com a diferença dos acumulados e a receita não. Mais da metade das consolidadas (89) é comparativa, e várias são reclassificação legítima: a 023310 tem a mesma distância em todo segundo trimestre de 2014 a 2017, e a 022616 e a 024392 mudam entre receita bruta e líquida. Só corrigir com segunda prova, como a coluna do ano seguinte ou a nota.
- **Refinaria de Manguinhos (009989), 2013.** Os ITR 06 e 09/2013 trazem a receita bruta na conta 3.01 (141.803 no semestre; o valor adicionado diz 139.323), e o primeiro trimestre (53.585) e o ano (115.915) trazem a líquida. Nenhuma diferença entre eles é receita de verdade: por isso o 2T13 fica como publicado, 51.080. Os trimestres líquidos, 35.458 e 13.834, estão em `versionado/audits/receita_apresentacao_20261129/prova_extremos.md`; a nota 20 dos ITR 34246 e 41005, lida no RAD em 25/12/2026, os confirma. Com eles, os seis meses líquidos são 89.043 e os nove, 102.877. Trocar a receita bruta pela líquida nesses documentos muda também o custo (3.02) e a versão reapresentada em 2017, e fica para a próxima versão.

- **25 janelas de trimestre isolado** diferem do acumulado menos o acumulado anterior, e nada além disso diz qual dos dois números vale. A lista está em `janelas_lidas_lista_nova.csv`. A maior é a da TIM (024929), 3T19: 744.774 publicados, contra 871.016.
- **003549, 2T20 (107954):** a coluna consolidada está em branco, com zeros, e a regra de escala da v17 já ocupa as linhas.
- **009539, julho a setembro de 2020 no documento original (98906):** o total é de 19.147, e o valor adicionado, de 18.633.
- **Manguinhos, trimestres de 2010 e 2011 (10421, 19557, 11894, 21450, 12993 e 22960):** as provas se contradizem em parte.
- **012572, 2023 e 2024:** o total é igual à individual e as partes publicadas são outras (nove meses de 2024: total de -11.951, controladores -10.442, minoritários -1.509).
- **001520, 2T25:** o lucro do trimestre, -8.514, não fecha com o semestre, -11.879.

- **50 janelas com partes em zero e lucro da individual diferente do total** (Riosulense, Padtec, Conservas Oderich e outras) ficam como estão: falta prova da divisão.
- **PRIO Forte (027740), 1T24:** três documentos, dois totais (273.234 e 274.144). Lida no RAD: a demonstração do resultado fecha em 273.234, e os quadros que trazem 263.751 copiam a individual. Fica o publicado.
- **Fora das tabelas da rodada:** as quatro janelas marcadas "espera a próxima atualização", com o valor certo já anotado quando há prova.

## Como conferir

`python versionado/audits/janelas_fora_do_catalogo_20261225/gerar_regras.py` refaz cada valor dos critérios 1 a 3 a partir de `linhas.csv` e confere o catálogo; `--gravar` grava. Passadas pelos controles do motor com a DRE dos documentos, as linhas corrigidas chegam ao valor certo ou vazio, e nenhuma conta vizinha perde valor. O catálogo da v17 inteiro não está na nuvem: a prova B1 confirma que nenhuma linha tem duas regras.

## Para entrar no repositório

Um gerador lê o que os outros gravaram. Quando um deles muda, rodar com `--gravar`, nesta ordem: `colunas_de_outro_periodo_20261224`, `minoritarios_na_descontinuada_20261224`, `lucro_da_individual_20261225`, esta pasta e `trimestre_isolado_20261225`. Faltam, para uma rodada:

1. Escrever o arquivo de `versionado/live/regras_release/` com as marcas `WINDOW_READ_20261225_` e as onze de escala, e pôr os onze documentos na lista de `tests/test_live_vintage.py`.
2. Prova B1, motor antes e depois, e revisão independente.
