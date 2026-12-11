# Parte P10, primeira parte: os FREs da coleta contra as linhas da trava ainda sem prova

Data: 11/12/2026, no PC. A segunda parte, as units pendentes, vem num commit à parte.

**Fontes:**
- código e registros do master público 5cfa6883 (`motor_p9m`: `liquidez_conferida.json` com 158 entradas, `erro_provado.csv` com 424 linhas);
- as linhas da trava do estado A da P9, que é esse master;
- os trechos dos FREs da coleta do RAD (`C:/motor_execucoes/fre_versoes_rad_20261207/trechos`, 24.439 conferidos contra o zip), lidos só como texto;
- a lista da coleta (`coleta_fre_retomada_20261210/lista.csv`), para a versão e a data de entrega.

**Como rodou:** pelo `conferir --teto 4`, com pico de 0,3 GB. Sem RAD, sem baixar nada, nada gravado em `data/live`.

## Lista

| tabela | alta e queda acima do limite | com erro provado no master | sem prova |
|---|---:|---:|---:|
| v15.3 | 63 | 20 | 43 |
| 2.24 bruta | 65 | 20 | 45 |

A 2.24 bruta tem a mais a 012696 de 2026-10 e 2026-11.

Para cada linha, li no FRE vigente no fim do mês (o último entregue até lá):
- a quantidade de cada classe, do `CapitalSocial.xml`, que divide a PN entre as classes;
- o direito de cada classe, do `DireitoClasseEspecieAcao.xml`;
- a tesouraria;
- os eventos.

O formato novo (2023 em diante) não tem o trecho de direito nem a divisão das classes.

## Resultado (`classificacao_p10.csv`)

| destino | linhas | companhias |
|---|---:|---|
| erro provado mínimo proposto | 14 | 007544, 008427 2024-03, 014362 (5), 014869, 016993 (4), 017949 (2) |
| b2: o FRE não prova liquidez | 7 | 007544 (também mínima), 008605 (2), 013854 (2), 014451 2016-05, 020648 |
| nenhum FRE entregue até o mês | 7 | 005207 (3), 006629, 011215 (2), 012262 |
| quantidade igual, direito sem prova no trecho | 10 | 008427 (9: o FRE remete ao item 18.2), 014397 (o FRE só descreve a ON) |
| o FRE não resolve conflito de documentos | 3 | 014451 2017-09, 014605 2014-06, 016993 2025-07 |
| formato novo: sem leitura ou sem direito | 3 | 011223 2024-02, 012696 (2) |
| outro | 2 | 008192 2015-04, 010880 2026-03 |

A 007544 conta em duas linhas da tabela, por isso a soma dá 46.

### Erro provado mínimo (`erro_provado_proposto_p10.csv`, 14 linhas)

**O que acontece nessas linhas.** O FRE vigente dá a quantidade exata de cada classe. A linha tem outra quantidade por um de dois motivos:

- o ITR em milhares vezes mil (66.303.000 contra 66.302.693, por exemplo);
- a PN dividida entre PNA e PNB por estimativa (014362, 014869, 017949).

**O valor muda pouco.** O valor segue a regra da O2: troca a quantidade e mantém o preço da classe na linha.
- A maior variação é de +0,028% (007544).
- Na 014869, a quantidade muda muito (PNB 989.984 na linha, 1.534.662 no FRE), mas PNA e PNB têm o mesmo preço na linha, e o valor não muda.

**Validação:** passa no `validar_erro_provado` do master, sozinho e junto das 424 linhas (438 no total). Nenhuma companhia e mês já está no registro, e o antes é igual nas duas tabelas.

**Tesouraria:**
- a 017949 tem movimento de tesouraria no FRE (27.180 compradas e canceladas no exercício), com saldo final zero;
- as demais não declaram tesouraria.

**Decisão do pesquisador:** como as mínimas da O3, entram no registro ou ficam só anotadas.

### Os casos que pedem atenção

- **008192, 2015-04: não é erro de quantidade.**
  - A bonificação foi aprovada em 28/04/2015. A ON (LUXM3) já negociou ex em 30/04, com "ON EDB", a 10,00. A linha tem a ON de depois (1.532.000), coerente com esse preço.
  - O último negócio da PN no mês, a mais líquida, foi em 14/04, a 18,87, antes do evento. A linha tem a PN de antes (964.800 = 975.000 − 10.200 de tesouraria), coerente com esse preço.
  - O defeito é a troca, que daria à ON o preço de antes da PN, e a trava segura isso (critério h). Fica na trava.
  - O FRE 2015 v1 (1.532.000 ON e 1.932.000 PN) não corrige nada no mês.
- **010880, 2026-03.** O FRE 2025 v1 dá 1.601.900 PN e a linha 1.575.000. A divisão PNA/PNB é estimada, e a diferença pode ser tesouraria (o ITR não divide). Não proposto.
- **014451 2017-09, 014605 2014-06 e 016993 2025-07.** O FRE fica do lado da linha nos conflitos que a O3 achou entre documentos: o estatuto contra o FRE, e o ITR contra o IPE. O FRE não desempata.
- **008427.** A quantidade confere em todos os 9 meses. O direito, no FRE, remete ao item 18.2, que não está no trecho, e não há estatuto no IPE. Com o PDF do FRE do RAD (item 18.2), as 9 linhas poderiam sair; isso exige pedir ao RAD.

### Controle do direito

O direito lido no FRE só pôde ser comparado com a leitura do estatuto da O3 numa companhia, a 014451, e as duas leituras são iguais:
- PNA: prioridade de 10% sobre o capital;
- PNB: dividendo 10% maior que o da ON.

As outras companhias da O3 não têm o trecho de direito nesses FREs.

**Nenhuma linha nova sai da trava por regra nesta parte.** As linhas que passariam nos critérios de direito e de quantidade param no b2, num conflito de documentos ou no item 18.2.

## Arquivos

- `classificacao_p10.csv`;
- `linhas_p10.csv` (FRE vigente e seguinte, leitura, sha256 do zip);
- `classes_p10.csv`;
- `direitos_p10.csv`;
- `quadro_erro_provado_p10.csv` (as duas tabelas);
- `erro_provado_proposto_p10.csv`;
- `validacao_p10.json`;
- `sem_prova_*.csv`;
- os scripts em `scripts/`.

# Segunda parte: as units pendentes de `composicao_units.json`

**O que li:** os trechos da coleta dos FREs das 11 pendentes e das 3 documentadas, que servem de controle positivo. Li só o texto, sem extrair nem executar nada.

**Cobertura (`units_cobertura_p10.csv`):**
- todos os FREs da lista têm trecho conferido contra o zip, menos um da TAEE11;
- dos zips, só um da KROT11 ainda está no disco (`zip_no_disco`);
- o sha256 das propostas é o do zip do RAD; o trecho foi conferido contra esse zip quando ele foi baixado.

**A busca.** A primeira busca olhava janelas curtas em volta da palavra "unit" e perdia frases. A segunda (`p10_6`) olha o trecho inteiro de cada FRE: "unit" ou "certificado", seguido de N ações ordinárias e M preferenciais, nos dois sentidos (`units_composicao_direta_p10.csv`).

**Controle positivo:**
- TIET11 (1+4) e SAPR11 (1+4) aparecem nos trechos;
- a KLBN11 não aparece, porque o documento dela é a tabela `outro_valor_mobiliario` dos dados abertos, que não está nos trechos do RAD (os trechos têm direito, capital, tesouraria e aumentos).

**O que isso significa:** quando a busca não acha nada, só se pode concluir que a frase não está nos trechos. O FRE inteiro (item 18) pode ter.

## Resultado

| unit | composição no FRE | primeira entrega achada (FRE, versão) | controle pelos preços (master) | proposta |
|---|---|---|---|---|
| RNEW11 | 1 ON + 2 PN | 14/10/2011 (12046 v5) | 2.096 pregões, desvio mediano 0,97% | sim, com a chave `PNA` (a única preferencial tem esse nome na tabela) |
| ALUP11 | 1 ON + 2 PN | 30/05/2013 (28831 v8) | 2.227 pregões, 0,51% | sim |
| ENGI11 | 1 ON + 4 PN | 19/08/2022 (120137 v5) | 2.684 pregões, 0,58% | sim |
| IGTI11 | 1 ON + 2 PN | 03/10/2022 (120823 v6) | 614 pregões, 0,72% | sim |
| CTAX11 | 1 ON + 4 PN | 29/05/2013 (28811 v1) | reprovada: 2,4% em 354 pregões | não; vai à curadoria |
| VVAR11, CPLE11, KROT11, TAEE11, ABRE11, STBP11 | não achada | — | — | NA com causa: a frase não está nos trechos |

**CTAX11 por ano:**

| ano | desvio mediano |
|---|---:|
| 2013 | 1,7% |
| 2014 | 1,8% |
| 2015 | 5,8% |
| 2016 | 6,1% |

Em 2015 e 2016 a soma das classes passa a unit em cerca de 5%. Isso sugere que a composição mudou ou que a unit acabou em 2015, mas nenhum trecho diz isso.

**Os seis sem composição.** Os trechos só mencionam a unit de passagem:
- a conversão entre classes para formar units (VVAR11 e CPLE11);
- o preço de recompra (TAEE11 e KROT11);
- a oferta inicial (ABRE11);
- na STBP11, nenhuma frase fala de unit.

**Fim das units.** Nenhum trecho diz quando uma unit acabou. Todas as frases achadas sobre fim (`units_fim_p10.csv`) falam do cancelamento de units individuais a pedido do titular ou num grupamento. Fica NA para todas.

**IGTI11.** O mesmo trecho diz que a PN tem 3 vezes o direito econômico da ON. Isso não afeta o preço: nos 8 meses, a ON negocia e a PN recebe o preço implícito (unit menos a ON, dividido por 2), perto do preço de mercado dela (9,50 contra 9,40 em 2022-10).

## Efeito na liquidez da classe

Medi com o código do master, as conferidas do master e as cotações da P1, numa cópia de rascunho do registro (`validacao_p10_units/`, fora do repositório).

**Os casos `unit_e_o_papel_liquido`** caem de 69 para 44 nas duas tabelas. Nenhum caso muda fora das 4 companhias.

**A trava cresce em 21 linhas:**

| tabela | trava antes | trava depois |
|---|---:|---:|
| v15.3 | 63 | 84 |
| 2.24 bruta | 65 | 86 |

**De onde vêm as 21 linhas:**
- **RNEW11, 20 linhas (2013-08, e 2015-08 a 2017-02).** Antes de 2017-03, a PN não tinha série na bolsa e a ON negociava pouco. A linha carregava o último preço da ON (21,00 de 23/07/2015) por meses, e a PN herdava esse preço. Com a composição, as duas classes passam ao preço por ação da unit (8,50 a 10,20). A queda passa do limite, e a trava segura a linha. É o caso que a trava foi feita para mostrar: o preço novo vem do papel que negocia.
- **ALUP11, 1 linha (2016-09).** A PN negociou a 3,35 e a ON herdava esse preço. Com a unit a 16,17, as duas passam a 5,39 (+61%).

**Decisão do pesquisador:** registrar as 4 composições, e com elas as 21 linhas, que vão à trava para conferência.

## Arquivos da segunda parte

- `units_cobertura_p10.csv`;
- `units_composicao_direta_p10.csv`;
- `units_fim_p10.csv`;
- `units_quadro_p10.csv`;
- `proposta_composicao_units_p10.json`, no esquema da entrada `units` do `composicao_units.json`;
- `validacao_units_p10.json`;
- `units_casos_mudam_<tabela>.csv`;
- `units_diagnostico_p10.json`;
- `units_diag_classes_p10.csv`;
- os scripts `p10_4` a `p10_7`.
