# Parte O: as linhas que a trava da liquidez da classe ainda segura

Feito no PC em 09/12/2026. Só leitura do motor e dos dados: nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório
público.

- Código do motor: master público em `3d3fce38`, regra `liquidez_classe_20261209c`, mais líquida por `volume_sem_o_maior_pregao`, com o
  `liquidez_conferida.json` das 81 linhas da N já aplicado.
- COTAHIST: a da N3, com `especi`.

## O mecanismo, em português simples

Uma companhia com duas classes (ON e PN, por exemplo) vale a soma de quantidade × preço de cada classe. Quando uma classe quase não
negocia, o motor passa a usar para ela o preço da classe mais líquida. Se isso muda o valor da companhia mais do que o limite da regra,
para cima ou para baixo, a linha fica presa na trava.

A mudança pode ser erro, porque as classes podem não ter a mesma base por ação:

- uma classe pode ter direito econômico diferente, como um dividendo múltiplo do da outra;
- a quantidade pode estar errada;
- a quantidade pode estar numa base diferente da do preço. É o caso da quantidade depois de um grupamento, desdobramento ou bonificação
  combinada com um preço de antes da data ex, ou o contrário.

A linha só sai da trava com documento que prove a mesma base. Sem documento, ela fica.

## Passo 1: a lista atual

| Tabela | Alta | Queda | Total |
|---|---|---|---|
| v15.3 | 56 | 77 | 133 |
| FF3 2.24 bruta | 56 | 80 | 136 |

- Controle: os casos e o fix, com e sem a lista, são iguais aos da N7 nas duas tabelas.
- União: 136 linhas de 30 companhias. São 133 nas duas tabelas e 3 só na 2.24 (007544 2026-11, 012696 2026-10 e 2026-11).
- Origem na N: 77 do grupo 3, 2 do grupo 1b (014362 2011-08 e 016861 2016-07) e 57 novas.
- Das linhas da N fora das 81, 20 saíram da trava com o código novo. O destino de cada uma está em
  `o_1_linhas_da_n_que_sairam_da_trava.csv`.

Os critérios a-h da N foram refeitos para a união, com a classe mais líquida medida pelo motor atual como referência. O critério b1 vira:
o `preco_de_referencia` é o preço dessa classe.

O resultado está em `criterios_uniao_atual.csv`: 20 linhas passam em tudo e 116 falham em algum critério. Nenhuma cai no grupo 1 ou 1b da
N, porque o motor atual já trata o preço de referência, a unit, o tipo do ISIN e os marcadores.

## Passo 2: prova por critério que falha, com a mesma regra para todas as companhias

### (a) Direito entre as classes (critério h)

A fonte é a tabela `direito_acao` do FRE, nos dados abertos de 2010 a 2023.

1. Vale o FRE mais recente antes do mês que traz as classes da troca.
2. Se a janela entre esse FRE e o mês tem possível reforma do estatuto, vale o FRE seguinte mais próximo cuja janela esteja limpa.

Conta como possível reforma, no IPE (dados abertos, `ipe_sha256.json`):

- qualquer entrega de Estatuto Social;
- ata de AGE, AGO/E ou AGESP (pela data de referência) com assunto em branco ou com termo de estatuto, classe, conversão, grupamento,
  desdobramento, bonificação, capital, resgate, incorporação, cisão, fusão ou unit.

A AGO sozinha não conta, porque só a AGE reforma o estatuto (Lei 6.404, arts. 132 e 135). Os fatos relevantes da janela ficam listados.

O resultado está em `direito_h.csv`:

| Resultado | Linhas | Quais |
|---|---|---|
| FRE de outro ano, sem reforma no IPE | 24 | 007544 de 2024 a 2026, pelo FRE 116205 de 2022; 011991 de 2020-07 a 2021-03, pelo FRE de 2022 |
| Possível reforma na janela | 11 | |
| Texto não informa | 21 | |
| Nenhum FRE traz as classes | 12 | |

- A 012696 passou a E1: o FRE de 2021/2022 dá à PNA prioridade mínima de 25% e à PNB 6% sobre o capital, sem múltiplo.
- Em MAPT, ESTR (008427) e SCLO/Cemepe (013854), o "texto não informa" se repete em todos os anos do FRE.

### (b) Quantidade de cada classe (critério e)

Há três fontes de "estado do capital", cada uma com data.

**A. Composição do capital do ITR/DFP.**

- Só existe de 2020 em diante. Os zips de 2010 a 2019 não têm essa tabela, nem os baixados de novo.
- Vale a quantidade integralizada menos a tesouraria, na data de referência.
- Algumas companhias informam em milhares. A quantidade igual só na escala de mil não prova a unidade: ela só confirma que nada mudou
  desde o estado anterior em unidades.

**B. Capital integralizado do FRE, por classe de PN quando há.**

- Vale a data de aprovação.
- Se essa data é a deliberação de um aumento por subscrição, vale a data do documento de homologação ou conclusão no IPE. Sem esse
  documento, a data fica desconhecida.
- Se FREs diferentes dão quantidades diferentes para a mesma data de aprovação (um cancelamento de ações sem data própria, por exemplo),
  a quantidade nova só vale com certeza a partir da entrega do FRE que a traz. Entre a entrega anterior e essa, a data é desconhecida.
  A exceção é a quantidade nova igual à de depois de um evento do FRE com data.

**C. Grupamento, desdobramento e bonificação do FRE.** Dão a quantidade antes e depois, na data de aprovação.

A regra:

1. Para cada classe da troca, vale o estado mais recente até o fim do mês.
2. Entre esse estado e o mês não pode haver marcador EG/EB/EX/EC na COTAHIST, salvo o do próprio evento, nem estado de data desconhecida.
3. Quando um evento muda a quantidade, a base certa é a do preço que a troca usa, que é o preço da classe mais líquida. Se o último
   negócio dela no mês é do ex em diante, vale a quantidade nova; se é anterior, vale a antiga.
4. Prova é a quantidade do documento igual à da linha nas duas tabelas, com diferença menor que 1 ação.
5. Casar só descontando a tesouraria da tabela, ou ter uma diferença que cabe nela, não prova nem desmente. Antes de 2020, a tesouraria por
   classe não tem documento.

O resultado está em `quantidade_e.csv`, com a comparação por classe, o documento, o sha256 do zip, a data de entrega, a data ex, o último
negócio da mais líquida e o efeito no valor.

### (c) Marcador depois do documento (critério f)

O fator e a data vêm do próprio FRE: a quantidade antes e depois e a data de aprovação. O ex vem da COTAHIST, pelo marcador da mais
líquida.

| Papel | Evento | Ex |
|---|---|---|
| MWET4 | Grupamento | 2015-09-11 |
| CTKA4 | Grupamento | 2016-04-29 |
| DOHL4 | Desdobramento | 2011-05-02 |
| PATI4 | Bonificação | 2016-08-23 |
| LUXM4 | Bonificação | 2015-05-05 |
| SGAS | Desdobramento | 2015-09-29 |

Na SGAS, a PN mais líquida não tem marcador: vale o da ON, e isso fica registrado.

### (d) Mais líquida sem negócio no mês (critério b2)

O motor usa o último preço da janela. Só confirmei esse tratamento; nunca liberei. São 20 linhas com b2.

## Resultado: três grupos

| Grupo | Linhas | Companhias | Altas | Quedas | Formações da base viva |
|---|---|---|---|---|---|
| 1, o documento desmente a linha | 20 | 8 | 15 | 5 | 0 |
| 2, a troca é legítima (proposta) | 59 | 13 | 15 | 44 | 1 |
| 3, falta prova | 57 | 18 | 26 | 31 | 4 |

### Grupo 1 (20 linhas)

> **Errata (parte O2, 09/12/2026):** os efeitos desta tabela estão errados em quatro companhias. A base de cada classe tem de seguir a data
> do preço dela, e as classes de PN de um mesmo documento valem juntas. Com isso:
>
> - 011070: −69%;
> - 008192: sem erro, e a trava a protege;
> - 012696 e 014869: efeito zero.
>
> Na 014605 e na 000094, o efeito aqui é medido ao preço da classe mais líquida; com o preço de cada classe ele é de +25% e +0,79%.
> Ver [../parte_o2/LEIA_ME.md](../parte_o2/LEIA_ME.md).

O efeito é a mudança no valor da linha com a quantidade do documento, ao preço da mais líquida, em parte do valor da linha.

| Companhia | Meses | Efeito | O que os documentos mostram |
|---|---|---|---|
| 011070 (SGAS) | 2015-09 | −127% | O desdobramento de 5 para 1 foi aprovado em 2015-09-17 e o ex foi em 2015-09-29. O último negócio da PN no mês foi em 2015-09-17, a 50,50, antes do ex. A linha já tem as quantidades depois do desdobramento (16.571.220 ON e 19.843.450 PN), mas a base do preço é a de antes (3.314.244 e 3.968.690). Fonte: FRE 55401. |
| 008192 (LUXM) | 2015-04 | −43% | A bonificação foi aprovada em 2015-04-28 e o ex da PN, a mais líquida, foi em 2015-05-05. A linha já tem a ON dobrada (1.532.000), mas no mês a base é 766.000. Fonte: FRE 46678. |
| 014605 | 2016-11 a 2017-02 | +31% a +35% | O aumento foi homologado em 2016-11-24 (ata do CA e comunicado no IPE). O FRE 74949 dá 73.478.111 ON e 139.432.535 PN; a linha tem a quantidade de antes. |
| 000094 (PATI) | 2016-12 a 2017-03 | +1,1% a +1,2% | O aumento foi homologado na AGE de 2016-12-13 (IPE). O FRE 64708 dá 16.703.586 ON e 747.626 PN; a linha não tem o aumento. |
| 012696 | 2026-10 e 2026-11 | +1,0% | O FRE dá a PNA em 5.052.280; a linha tem 4.884.049,66, uma divisão estimada. |
| 014869 | 2020-05 | −0,8% | A PNA da linha (28.797.378) é maior que a integralizada no FRE 92790 (28.252.700). |
| 014362 | 2020-10 a 2021-02 | menos de 0,01% | O FRE 65353 dá a quantidade inteira; a linha tem a composição em milhares × 1000. |
| 017949 | 2020-08 e 2020-09 | menos de 0,01% | Igual à 014362, com o FRE 72637. |

Nas 014362 e 017949 o erro é pequeno e não explica a trava. Elas estão no grupo 1 só porque o documento desmente a quantidade da linha.

### Grupo 2 (59 linhas, 13 companhias)

Origem: 28 do grupo 3 da N, 2 de outro grupo da N e 29 novas.

| Tipo de prova | Linhas | Até o mês | Depois | Não se sabe |
|---|---|---|---|---|
| Critérios a-h já provados no documento da tabela | 20 | 13 | 1 | 6 |
| Direito pelo FRE de outro ano, sem reforma no IPE | 22 | 13 | 9 | 0 |
| Quantidade confirmada por FRE ou ITR/DFP | 17 | 7 | 3 | 7 |

As 39 linhas que ganharam prova nesta parte são as duas últimas linhas da tabela: 20 com documento entregue até o mês, 12 depois e 7 sem
saber.

- Até o mês: todos os documentos da prova foram recebidos até o fim do mês.
- Depois: algum foi recebido depois, na versão 1, ou tem data de referência posterior ao mês.
- Não se sabe: a versão recebida depois é maior que 1, e a anterior pode ter saído antes do mês.

### Grupo 3 (57 linhas), pelo que falta

| O que falta | Linhas |
|---|---|
| Direito: o texto não informa | 21 (17 só isso; 4 também com b2) |
| Direito: nenhum FRE traz as classes | 12 (8 só isso; 4 também com b2) |
| b2 sozinho | 11 |
| Direito: possível reforma na janela | 9 (7 só isso; 2 também com quantidade) |
| Quantidade | 6 (4 só isso; 2 também com direito) |

As 6 linhas de quantidade:

- **008672, 2017-03 e 2017-04.** O FRE 64957, recebido em 2017-05-09, dá outra quantidade (38.577.343 ON e 54.793.994 PN) com a data de
  aprovação de 2010. A mudança aconteceu entre 2016-05-13 e 2017-05-09, sem data conhecida.
- **008672, 2017-05.** A linha só casa com esse FRE descontando a tesouraria da própria tabela.
- **010880, 2026-03.** A diferença cabe na tesouraria da tabela.
- **014605, 2014-06.** O aumento aprovado em 2014-06-11 só foi concluído em 2014-07-16 (IPE), e não há estado anterior no FRE.
- **016993, 2025-07.** Há um marcador EBG da EMAE4 em 2025-06-16, depois do último documento em unidades, e o ITR de 2025 está em
  milhares.

## O que resolveria o resto

`documentos_rad_que_resolveriam.csv` lista 54 documentos do RAD, só os links (o RAD não foi acessado):

| Documento | Para que serve | Quantos | Companhias |
|---|---|---|---|
| Estatuto Social vigente no mês (o último no IPE até o mês) | Linhas sem prova do direito | 44 | 10 |
| ITR/DFP do trimestre | A composição do capital no documento do RAD traz a quantidade em unidades | 6 | 4 |
| Documento que date a mudança do capital da 008672 entre 2016-05 e 2017-05 | Data efetiva da quantidade | 4 (2 linhas × 2 classes) | 1 |

As linhas com b2 não se resolvem com documento, porque esse tratamento é regra do motor.

## Proposta e validação

`proposta_liquidez_conferida_o.json` traz só as 59 linhas novas do grupo 2, no esquema do `liquidez_conferida.json`:

- `company_id`, `ano_mes`, `documento`, `sha256` (o do zip do FRE citado) e `motivo`;
- as chaves extras da N: `cotahist`, `documento_da_quantidade`, `classes_que_mudam`, `variacao` e `listas`;
- `tipo_de_prova` e `entregue_ate_o_mes`;
- `sha256_da_quantidade`, quando a quantidade foi provada aqui;
- `ipe`, quando o direito foi provado pelo FRE de outro ano.

Para validar (`o_9`, `validacao_proposta_o.json`):

1. Numa pasta de rascunho, juntei as 81 do master com as 59.
2. Li o arquivo com `ler_conferidas`.
3. Rodei `decisoes` nas classes medidas das duas tabelas.

| Tabela | Trava antes (alta/queda) | Trava depois (alta/queda) | Linhas que saem |
|---|---|---|---|
| v15.3 | 56 / 77 | 41 / 34 | 58 |
| 2.24 bruta | 56 / 80 | 41 / 36 | 59 |

Só saem linhas da proposta, nenhuma entra, e fora delas os casos e o fix ficam iguais.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `classificacao_trava_atual.csv` | As 136 linhas: grupo, subgrupo, critérios que falharam, tipo de prova da quantidade e do direito, documentos e sha256, entrega até o mês (por documento e no total), efeito no valor, comparação por classe, documentos do RAD |
| `proposta_liquidez_conferida_o.json` | As 59 linhas novas, não aplicadas |
| `documentos_rad_que_resolveriam.csv` | O que resolveria o grupo 3 |
| `criterios_uniao_atual.csv`, `direito_h.csv`, `quantidade_e.csv`, `estados_do_capital.csv` | Os passos intermediários |
| `validacao_proposta_o.json` | A validação |
| `resumo_o_1.json` | O controle do passo 1 |
| `../scripts/o_1..o_9*.py.txt` | Os scripts |
| `fre_zips_sha256.json`, `ipe_sha256.json`, `composicao_zips_sha256.json`, `itr_dfp_zips_sha256.json` | Os sha256 dos zips usados |

## Avisos

- Rodei com `python -I -X utf8`. O `-I` ignora `PYTHONUTF8` e `PYTHONHASHSEED`, por isso as saídas são ordenadas antes de gravar.
- Não abri nenhum documento do RAD nem a pasta do download em andamento.
- Pico de memória: o_1 1.363 MB. Os outros scripts ficaram abaixo de 200 MB (o_6 123 MB, o_8 104 MB, o_9 110 MB).
- A proposta não decide nada sozinha: só vale depois de aplicada no master pela regra de entrega.
- Os erros de quantidade do grupo 1 não foram aplicados em lugar nenhum. Eles valem para o painel além da trava, sobretudo 011070, 008192
  e 014605. Eles podem ir para `PENDENCIAS_PROXIMA_VERSAO.md` ou para o `erro_provado.csv`; a decisão é sua.
