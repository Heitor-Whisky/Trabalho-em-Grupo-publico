# P16: FCA (015369) e Bemobi (025500), valor de mercado absurdo, e varredura (achado da P15)

Pedido: `pc/pedidos_008605/PEDIDO_P16.md` (commit privado c80f834c). Tudo foi só leitura, pelo `conferir --teto 4` (pico de 1,5 GB), sem RAD e sem download.

**Código e registro.** Usei o master público 12891208, que já traz as camadas da P13 e da P14. Extraí do commit só o código e as regras, em `motor_p16`, por `git archive`, sem checkout. O `motor_p13` da P15 era anterior a esse master.

## A base inteira oficial não completa nestas tabelas (achado)

O comando oficial (`executar_base_inteira`, em `p16_1_base_inteira.py.txt`) para logo no começo, nas duas tabelas, pela trava de tesouraria em escala trocada:

| tabela | linhas mensais | documentos |
|---|---:|---:|
| v15.3 | 669 | 146 |
| 2.24 bruta | 676 | 153 |

As listas estão em `passos_<tabela>_tesouraria_escala.csv`. Depois dela viria outra parada: o registro do master diverge em 3 linhas na v15.3 e em 4 na 2.24 bruta, as mesmas da P14.

Para chegar à pergunta, chamei os passos um a um, na mesma ordem de `calcular_base_inteira` (`p16_2_passos.py.txt`):
- erro provado mensal e de dezembro;
- estrutura;
- liquidez da classe, com e sem;
- B e C.

Cada parada oficial ficou registrada em `passos_<tabela>_<com|sem>.json`, em vez de parar. A FCA não está na lista da trava. A Bemobi está, mas só em 2022-03 a 2023-02 e em 2026-08 a 2026-10, fora das linhas absurdas.

**Depois de A, B e C,** com e sem liquidez e nas duas tabelas, seguem absurdas só estas linhas:
- **FCA 2015-12 `dezembro_formacao`:** me de R$ 630,6 trilhões. C não trata dezembro. As mensais de 2016-05 a 2016-10 já recebem `C:NA:escala_contradiz_capital`.
- **Bemobi 2021-02, 2021-03 e 2021-04 mensais:** me de R$ 340 a 473 bilhões. C fica `fora_do_alcance:sem_capital`, porque o FRE dos dados abertos é a versão 7, entregue em 2021-05-25.

## 1. FCA (015369): a quantidade está certa, o preço está noutra base

**Correção do que escrevi na P15.** Lá chamei o caso de erro de escala. Não é a quantidade que está fora de escala.

**A quantidade é a do documento.** O FRE dá 210.197.577.031.248 ON e 66.665.012 PN, sem mudança de 2010-07-20 até o aumento de 2016-10-11:
- FRE ref 2014 v4, entregue em 2014-09-25;
- FRE ref 2015 v4 (ID 56253), entregue em 2016-05-12;
- FRE ref 2016.

O ITR traz o mesmo número, arredondado ao milhar.

**O preço da B3 não está na mesma base por ação.**
- O último negócio de VSPT3 antes da linha foi em 2013-11-06, a R$ 3,00, com FATCOT 1. A linha de 2015-12 carrega esse preço como estimado.
- O FRE de 2014 registra o aumento de 2010: R$ 1.789.841.196,89 por 109.873.615.524.248 ON. O preço de emissão aparece como 16,29, rotulado "R$ por Unidade", mas a divisão dá R$ 0,0000163 por ação.
- O capital por ação é de R$ 0,0000082.
- A emissão de 2016 saiu a R$ 0,00001801 por ação.
- A B3 passou o FATCOT para 1.000.000 em 2016-10-28. O nível do preço não mudou: R$ 1,50 antes e R$ 1,50 depois.
- Tudo indica que a cotação sempre foi por milhão de ações. Mas a mudança de FATCOT é posterior à data de conhecimento da linha (2016-06-30), e nenhum documento entregue até ela dá esse fator.

**Proposta** (`erro_provado_dezembro_proposto_p16.csv`): 2015-12 `dezembro_formacao` com depois vazio, ou seja, **NA com causa** `escala_contradiz_capital`.
- É o mesmo teste e a mesma causa que C aplica às mensais vizinhas: me de 403 mil vezes o PL de R$ 1.564.068 mil em 31/03/2016 (ITR 1T16, entregue em 2016-05-11).
- Documentos e sha256 vão na linha: o FRE 2015 dos dados abertos, o FRE 2014 e o ITR 2016.

**Alternativa, só para o cartão, não proposta.** Se o pesquisador aceitar a cotação por milhão como regra, o valor seria R$ 630.592.931,09, com preço de R$ 3,00 por milhão de ações. Fica de fora porque o fator não tem documento até a data, e o preço é de 2013.

**De passagem, sem proposta:** as mensais de 2016-11 a 2017-01 dão R$ 315 milhões. O preço já vem dividido pelo FATCOT, mas a quantidade é a de antes do aumento de 2016-10-11 (210,2 trilhões contra 367,6 trilhões). Não são absurdas; é o atraso normal do documento.

## 2. Bemobi (025500): quantidade de antes do grupamento

**Correção do que escrevi na P15.** Aqui também não é erro de escala: é o mesmo padrão da Enjoei na P14.

- As linhas de 2021-02 a 2021-04 usam 18.339.103.855 ON do ITR 3T20 (ID 97800), com posição de 30/09/2020.
- Essa quantidade é de antes do grupamento de 2020-10-13, que levou a 41.176.470 ON, e da oferta de 2021-02-08, que acrescentou 49.732.622 ON a R$ 22,00.
- O FRE ref 2020 entregue em cada mês dá 90.909.092 ON, com capital de R$ 1.277.508.722,55 aprovado em 2021-02-08 e tesouraria vazia:

  | mês | versão do FRE | RAD | entregue em |
  |---|---|---|---|
  | 2021-02 | v3 | 100221 | 2021-02-17 |
  | 2021-03 | v5 | 102096 | 2021-03-19 |
  | 2021-04 | v6 | 102901 | 2021-04-15 |

  São os trechos já coletados em `C:/motor_execucoes/fre_versoes_rad_20261207`, com leitura `ok`.

**Proposta** (`erro_provado_proposto_p16.csv`): 3 linhas mensais, camada `conferencia_p16_20261211`, com depois = 90.909.092 × o preço da linha.

| mês | antes (R$) | depois (R$) |
|---|---:|---:|
| 2021-02 | 473.332.270.497,55 | 2.346.363.664,52 |
| 2021-03 | 339.456.812.356,05 | 1.682.727.292,92 |
| 2021-04 | 363.297.647.367,55 | 1.800.909.112,52 |

A queda é de 99,5% em cada linha. Os sha256 citam o zip do FRE de cada versão, o FRE 2020 dos dados abertos (grupamento e oferta) e o IPE 2021 (ata do CA de 2021-02-08 e anúncio de início).

## Validação (`validacao_p16.json`)

**Leitores:**
- mensal: 3 linhas sozinha, 441 somada ao master (438 + 3);
- dezembro: 1 sozinha, 13 somada (12 + 1).

**Passo do registro da base inteira:** nas duas tabelas, só as 4 linhas propostas mudam, e mudam para o depois proposto (o vazio vira NA). As divergências do master continuam iguais: 3 na v15.3, 4 na 2.24 bruta e 0 em dezembro. As duas tabelas trazem o mesmo "antes".

## 3. Varredura, sem proposta (`varredura_*`)

**Critério.** Nas duas tabelas, depois de A, B e C, entram as linhas com:
- me acima de R$ 1 trilhão;
- me/PL acima de 50 com giro de 12 meses acima de 0,1% (líquidas);
- à parte, me/PL acima de 50 sem giro medido, por falta de série casada.

Volume, giro e PL são medidos como na P15, com o PL da conta 2.03.

**Causa provável.** Uma regra igual para todas as companhias, nesta ordem:
- linha sem quantidade nas classes com preço (o me vem de outra fonte);
- quantidade acima de 5 vezes a mediana da companhia;
- quantidade abaixo de um quinto da mediana;
- preço fora de 5 vezes a mediana;
- PL pequeno perto da linha (com o maior PL dos 2 anos anteriores, o me/PL fica abaixo de 50);
- valor alto sem salto.

É só triagem: a causa de cada caso citado abaixo foi olhada linha a linha.

**Contagens:**

| tabela | liquidez | linhas | me > 1 tri | líquidas, P/PL > 50 | sem giro | companhias |
|---|---|---:|---:|---:|---:|---:|
| v15.3 | com | 215 | 4 | 182 | 29 | 47 |
| v15.3 | sem | 216 | 4 | 183 | 29 | 47 |
| 2.24 bruta | com | 223 | 4 | 190 | 29 | 47 |
| 2.24 bruta | sem | 224 | 4 | 191 | 29 | 47 |

O detalhe por companhia está em `varredura_por_companhia_<tabela>_<com|sem>.csv`.

**O que se destaca:**
- **Mais de 1 trilhão:** só a FCA de 2015-12 (acima) e a Americel de 2011-12 a 2012-04.
  - A Americel tem quantidade documentada (P14) e giro de 0,00001%. É caso de liquidez, não de escala.
- **Quantidade acima da mediana:** só a Bemobi (acima) e a **Sequoia (025160), de 2020-10 a 2020-12**.
  - A Sequoia usa 4,94 bilhões de ON do ITR 2T20 (ID 96000), contra uma mediana de 139 milhões, e o me chega a R$ 113 bilhões.
  - É o padrão da Bemobi e da Enjoei, a quantidade de antes da oferta ou do grupamento. É a única candidata a conferência no mesmo roteiro.
- **Quantidade abaixo da mediana:** Springer 2019-12 a 2020-07, Tecnosolo 2020-12 a 2021-10 e Embpar 2019-03 a 2019-04. Parecem grupamentos reais. O que explode o P/PL é o PL:
  - Springer: R$ 31.540 lido como reais, contra 72.476 mil em 2016. A escala do PL é suspeita.
  - Tecnosolo: falida, com PL de R$ 56 a 222 mil.
- **Linha sem quantidade nas classes com preço:** 30 linhas. O me vem de outra fonte (B:recuo_fre, estrutura ou classe sem preço). São Magazine Luiza 2011-06, AES Elpa 2017-04, Track & Field 2020-10, Longdis, RJ Capital, Capitalpart e a própria FCA de dezembro. O P/PL entra pelo me da linha, não pela quantidade.
  - Na Track & Field, a linha de dezembro de 2020 tem me de R$ 12,2 bilhões, contra cerca de R$ 850 milhões da classe com preço. É uma classe sem preço, o caso dos direitos econômicos ainda pendente.
- **PL de veículo recém-criado,** com o me plausível: Natura &Co (PL de R$ 100 em 2019-12 a 2020-02), Auren (R$ 500), Smiles 2017-10 (R$ 1.000) e Serena (R$ 100 mil). O P/PL absurdo vem do PL da holding antes da reorganização, não do valor de mercado.
- **PL pequeno ou recém-negativo, em companhias de fato caras ou em crise:** Braskem, Suzano 2020, Comgás 2023, CVC, Minerva, Marisa, Padtec, DTCom e outras. É sinal, não erro.

**Citações conferidas no arquivo.** O PL de 1.564.068 mil da FCA em 31/03/2016 está em `itr_cia_aberta_2016.zip` (BPP individual, versão 1). O ID 104839 é a versão 7 do FRE 2020 da Bemobi, entregue em 2021-05-25.

**A P15 rodou com o registro do master 40b1275,** anterior às camadas da P13 e da P14. A P16 usa o master 12891208.

## Arquivos

- `erro_provado_proposto_p16.csv`, `erro_provado_dezembro_proposto_p16.csv`, `efeito_p16.csv`, `validacao_p16.json`.
- `passos_<tabela>_<com|sem>.json`: as paradas oficiais e as decisões por tipo.
- `passos_<tabela>_tesouraria_escala.csv`.
- `varredura_<tabela>_<com|sem>.csv`, `varredura_por_companhia_*.csv`, `varredura_p16.json`.
- Scripts:
  - `p16_0_vspt.py.txt`: negócios da FCA na COTAHIST, com FATCOT;
  - `p16_0_fre.py.txt`: capital, aumentos e grupamentos do FRE dos dados abertos;
  - `p16_0_trechos.py.txt`: trechos RAD já coletados;
  - `p16_1_base_inteira.py.txt`: o comando oficial, que para;
  - `p16_2_passos.py.txt`, `p16_3_varredura.py.txt`, `p16_4_proposta.py.txt`.
