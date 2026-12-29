# Errata da v17, reunida

A v17 é a âncora e não muda. Esta página reúne o que se sabe estar errado nela, com o valor certo e a fonte, até 26/12/2026. A lista completa está em [errata_v17.csv](../../versionado/audits/errata_v17_20261224/errata_v17.csv): 21.138 linhas de 365 companhias. O que a Base 4.0 muda, regra por regra, está em [MUDANCAS.md](base_4_0/MUDANCAS.md).

**Na base didática, que alimenta as regressões, são 4.578 linhas, numa base de 11.768 formações.** O valor da v17 foi conferido, em todas elas, contra o arquivo entregue.

O painel contábil da Base 4.0, publicado em 26/12/2026, já confirma ou corrige o que vinha do painel. A base didática da 4.0 só sai em janeiro: até lá, beta, momento, dívida sobre ativo, caixa, valor de mercado e retorno seguem medidos fora dela.

## Tamanho por variável na base didática

| Variável | Linhas | Companhias | Diferença mediana | Situação do valor certo |
| --- | ---: | ---: | ---: | --- |
| Beta | 933 | 98 | 0,09 | Medido; 12 não existiam na v17 |
| Dívida sobre ativo | 903 | 55 | 4,1 pontos, quase sempre para cima | 2 provados, 897 medidos, 4 dependem da rodada nova (MRV) |
| Momento de 12 meses | 658 | 176 | 2,1 pontos | Medido; 149 não existiam na v17 |
| Caixa | 526 | 46 | R$ 83 milhões; o certo costuma ser seis vezes o da v17 | Medido, com a nota explicativa lida |
| Valor de mercado | 317 | 120 | 20% nas que têm valor certo | 209 provados, 99 medidos (78 pela FF3 2.25 definitiva), 9 dependem da rodada nova; 27 não existiam na v17 |
| Retorno da janela seguinte | 246 | 133 | 1,1 ponto; 135 passam de 1 ponto | 26 provados, 213 medidos, 5 ficam sem valor, 2 dependem da rodada nova (Valid 09/2016 e Altona 03/2025) |
| Lucro de 12 meses | 340 | 90 | 9% | 321 confirmados na Base 4.0, 18 ficam sem valor, 1 medido |
| Receita de 12 meses | 136 | 64 | 12% | 44 confirmados na Base 4.0, 22 provados, 69 ficam sem valor, 1 medido |
| Caixa das operações de 12 meses | 43 | 24 | 11% | 11 confirmados na Base 4.0, 31 ficam sem valor, 1 medido |
| Retorno sobre o ativo do painel (`roa_ttm`) | 260 | 62 | 9% | 243 confirmados na Base 4.0, 17 ficam sem valor |
| Ativo médio, ativo de um ano antes, giro e caixa sobre ativo do painel | 91 | | 6% no ativo médio | 57 confirmados na Base 4.0, 34 ficam sem valor |
| Receita acumulada no ano, a do ano anterior e os crescimentos | 36 | 9 | na Hapvida, a receita certa é de cinco a oito vezes a da v17 | Confirmado na Base 4.0; 15 das linhas são da Hapvida |
| Alerta da janela seguinte (`janela_com_alerta` e as marcas que o compõem) | 68 | 25 | a marca passa de falsa a verdadeira | Provado: houve evento na janela e a v17 não avisava |
| Demonstração mais velha que a já entregue | 12 | 11 | um trimestre ou mais | Depende da rodada nova: mudam todas as contas da linha |
| Outros (Smart Fit 03/2023, Blue Tech 09/2020 e razões soltas) | 9 | | | Um provado, os demais medidos |

O arquivo [resumo_por_variavel.csv](../../versionado/audits/errata_v17_20261224/resumo_por_variavel.csv) traz a mesma conta para cada coluna do painel.

**No painel contábil há mais 16.560 células, que a base não lê:** 10.182 na visão da data e 6.378 na reapresentada. A maior parte vem de contas do resultado que o próprio documento desmente: a divisão do lucro entre controladores e minoritários, trimestres em zero ou trocados, sinal trocado e depreciação zerada. O lucro dos controladores de doze meses é o mais atingido: 660 células em cada visão. Nas reapresentadas pesa também a conta que muda de código entre documentos e foi somada mais de uma vez (capital investido, D&A e EBITDA estimado). Em 3.411 reapresentadas a coluna não está no painel entregue, então o valor da v17 é o da fonte e não pôde ser conferido aqui.

## Como ler a lista

- **`onde`**: `base`, `base e painel`, `painel, na data` ou `painel, reapresentado`. Um valor da base pode também estar no painel.
- **`data_formacao`** é a data da carteira; **`data_referencia`**, a da demonstração.
- **`valor_v17` e `valor_certo`** ficam na unidade da coluna `unidade`.
- **`situacao`**:
  - *provado*: o documento foi lido e dá o valor;
  - *confirmado na Base 4.0*: o valor é o do painel publicado em 26/12/2026;
  - *medido, a confirmar na rodada nova*: a conta foi refeita com a regra aprovada, e a base didática de janeiro ainda vai confirmá-la;
  - *o certo é ficar sem valor*: nenhum documento conhecido na data sustenta um número;
  - *depende da rodada nova*: `valor_certo` vazio, sem estimativa, com o motivo em `causa` ou `observacao`.
- **`natureza`** separa o erro (`erro`) do que é troca de fonte ou de regra (`série de preços`, `fórmula`), do que faltava (`faltava`), da data de conhecimento (`data`) e do que pode acabar certo (`em aberto`).
- **`tambem_mudam`** dá as colunas calculadas a partir da corrigida, que não têm linha própria. O valor de mercado, por exemplo, leva junto `ln_me`, `bm`, `ln_bm` e `bm_pl_total`.

**Cuidados:**
- Nas células tiradas dos documentos em 24 e 25/12/2026, a `causa` junta as regras do catálogo que alcançam a companhia, a conta e os doze meses da célula (24 nas comparações com o ano anterior). Quando há mais de uma, a lista não separa quanto cada uma pesa. A `fonte` dá o número dos documentos na CVM, e a prova de cada um está em [regras_curadas.json](../../versionado/live/regras_curadas.json).
- Em 37 células de dívida, o documento lido vale mais que o painel da Base 4.0, que ainda traz o valor da v17: Tecblu 09/2013, Blue Tech 03/2020, Pomifrutas 03 e 09/2018, CESP 06/2022 e Auren 12/2022. A `observacao` avisa em cada linha.
- A dívida sobre ativo certa mantém a definição da v17, com o arrendamento que a companhia põe dentro da dívida. A Base 4.0 tira o arrendamento, e isso é mudança de definição, não errata.
- Nos valores de mercado em que o último documento da prova só saiu depois da formação, a `observacao` dá a data. Quem quiser só o que se sabia na época deve tratá-los à parte.
- Nove valores de mercado seguem sem valor certo: três da Iguatemi (a preferencial vale pela unit, conta que só sai na rodada nova) e seis em que a FF3 2.25 fica a três vezes ou mais da v17 e falta ler o documento (Minupar 03/2012, Lupatech 03/2013, PRIO Forte 12/2017 e 03/2018, Serena Geração 03/2018 e Sequoia 06/2026).
- No beta, no momento e na maior parte dos retornos, a v17 não leu errado: usou o preço ajustado do Yahoo, e a série completa da B3 dá outro número.

## Conhecido, mas sem linha na lista

| O que é | Tamanho | Por quê |
| --- | ---: | --- |
| Saídas da bolsa cuja janela a v17 não tem | 60 janelas | A linha não existe na v17; os retornos estão no [registro](../../versionado/live/deslistagem/registro_deslistagem.csv) |
| Retornos que mudam entre 0,1 e 1 ponto com a série da B3 | 691 janelas | Só há a contagem ([medição](../../versionado/audits/yahoo_b3_completa_20261224/LEIA_ME.md)); a lista sai com a rodada nova |
| Janelas sem o rótulo que compara as duas fontes de preço (`return_cross_check`), sem alerta de evento | 709 janelas | Falta só o rótulo, o retorno não muda ([janelas sem rótulo](../../versionado/audits/janelas_sem_rotulo_20261224/LEIA_ME.md)) |
| Valores de mercado que a auditoria da Base 4.0 apontou e a v17 tinha certos | 57 formações | A FF3 2.25 definitiva confirma a v17 até 1%; quase todos são GOL, Azul e Track & Field, em que a ação ordinária vale a fração do estatuto |
| Células do painel que mudam na Base 4.0 e que nenhuma leitura mediu como erro | 75.895 na data e 14.947 reapresentadas | São sobretudo dívida, caixa, EBITDA e as razões deles, em que a 4.0 muda a regra ou a fonte. A causa de cada célula sai com o relatório de atribuição da base, em janeiro |
| Células que uma medição mudava e a Base 4.0 mantém como na v17 | 34 | A v17 estava certa ou nada a desmente, como o lucro da Smiles em 06/2020; saíram da lista |
| Células medidas que o painel da v17 não publica | 14.342 | Sem coluna ou linha na entrega, não há valor a corrigir |
| Linhas da v17 que a Base 3.0 não tem | 73 | Estão em [linhas_fora_da_base_3_0.csv](../../versionado/audits/errata_v17_20261224/insumos/linhas_fora_da_base_3_0.csv); a causa de cada uma não foi levantada |
| Crescimentos com base na companhia-veículo | 180 células | Só há a contagem ([veículo](../../versionado/audits/veiculo_20261208/LEIA_ME.md)); o certo é ficar sem valor |
| Células do painel que as regras da rodada5 mudaram | 17.334 na data | A comparação é com a rodada4, não com a v17 ([recibo](../../versionado/audits/conferencia_20261209/pc/parte_r5/LEIA_ME.md)). As de lucro, receita e caixa das operações que chegam à base estão na lista |
| Células de comparativo zerado ou copiado na visão reapresentada | perto de 2.000 | Listas do [recibo da fase E](../../versionado/audits/fase_e_20261213/pc/parte_e9p/LEIA_ME.md); aqui só entrou a visão da data |

Erros que não são um valor de célula, como símbolos ausentes, textos do dicionário e o teste de Clark-West, continuam em [v17_errata_e_antigos.md](pendencias/v17_errata_e_antigos.md).

## Como refazer

`python versionado/audits/errata_v17_20261224/montar.py` lê as fontes versionadas, confere cada valor da v17 e para se algum não bater. Errata nova entra na fonte do tema, e o programa refaz a lista.
