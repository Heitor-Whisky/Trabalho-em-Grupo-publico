# P12: PR 53 (composições de units) no PC

**Escopo:** só leitura, sem RAD. Rodei o código do PR 53 (head edd8ed7, exportado em `motor_p12`) com a COTAHIST inteira: os 18 zips de `C:/motor_execucoes/cotahist_20261208`, lidos pelo `ler_cotahist` do branch. Rodei na v15.3 e na 2.24 bruta.

**Comparação:** o `composicao_units.json` do PR, com 7 units, contra o mesmo registro sem as 4 novas. As conferidas são as do PR.

## 1. Medição (`p12_1_resultado.json`, `casos_mudam_*.csv`)

| tabela | `unit_e_o_papel_liquido` | trava | casos que mudam | fora das 4 companhias |
|---|---:|---:|---:|---:|
| v15.3 | 69 → 44 | 61 → 82 | 46 | 0 |
| 2.24 bruta | 69 → 44 | 63 → 84 | 46 | 0 |

**Confirma a P10:**
- os casos de unit passam de 69 para 44;
- entram 21 linhas na trava;
- nada muda fora das 4 companhias.

**A trava de partida é 2 linhas menor que na P10** (61 contra 63; 63 contra 65). O PR 53 já traz as conferidas de 2016-05 e 2016-06 da 008605 (P7/P9), e a P10 mediu sem elas. Os +21 são os mesmos.

**`conferir_units` aceita as 7 units:**

| unit | desvio mediano | pregões |
|---|---:|---:|
| RNEW11 | 0,97% | 2.096 |
| ALUP11 | 0,51% | 2.227 |
| ENGI11 | 0,58% | 2.684 |
| IGTI11 | 0,72% | 614 |
| KLBN11, SAPR11, TIET11 | abaixo de 0,5% | |

## 2. As 21 linhas novas da trava (`linhas_p12.csv`, `classificacao_p12.csv`)

**Quais são:** RNEW 2013-08 e 2015-08 a 2017-02 (20 linhas), e ALUP 2016-09.

**O que vale para todas:**
- **O preço novo é o preço por ação da unit, e os documentos o apoiam.** O FRE vigente da Renova diz:
  - as PN participam dos lucros "em igualdade" com as ON;
  - nem a ON nem a PN "serão negociadas isoladamente";
  - a unit é 1 ON + 2 PN.
- **O preço antigo é velho:** o último negócio da ON foi a 21,00 em 23/07/2015, a 19,00 em 21/01/2016 e a 14,00 ou 14,50 em 2016, num papel que não negocia isolado.
- **Sem evento:** o 17.3 da Renova está vazio em todas as versões vistas, e não há marcador EG, EB, EX ou EC entre o último negócio e o fim do mês.

**A prova ou a falta dela está na quantidade:**

| classe | linhas | causa |
|---|---:|---|
| `prova` | 1 | RNEW 2016-05: a quantidade de cada classe é a do FRE vigente (RAD 57003, 2016 v1, entregue em 30/05/2016: 236.874.031 ON e 81.898.898 PN, aprovação de 18/12/2015) |
| `desmentida` | 10 | RNEW 2016-06 a 2017-02: o FRE vigente traz o aumento de capital aprovado em 21/06/2016 (278.916.250 ON), e a linha segue com 236.874.031. O preço da unit está certo; a quantidade não. ALUP 2016-09: o FRE de 31/08/2016 traz 554.233.455 ON e 196.652.815 PN (aprovação de 23/08/2016), e a linha tem 491.224.430 ON e 185.625.225,88 PN, uma quantidade reconstruída e fracionária |
| `sem_prova` | 10 | RNEW 2013-08 e 2015-08 a 2016-04: a quantidade da linha difere da do FRE vigente em mais de uma ação (por exemplo, 236.883.455 contra 236.844.286 ON), e antes de 2020 os dados abertos não têm a composição do ITR para confirmar |

**Sobre a pergunta do 21,00:** o 21,00 da ON (23/07/2015) não é de antes de um evento societário de quantidade. O 17.3 está vazio e não há marcador. É só um preço de um papel que não negocia isolado.

**O que muda na Renova desde 2016-06 é o capital:** um aumento de 42 milhões de ON, que a linha não acompanha. Para essas 9 linhas, o defeito a provar é a quantidade, e o caminho é o registro de erro provado (O2, com o preço da classe na linha). A trava não resolve isso.

## 3. Entrada proposta (`proposta_liquidez_conferida_p12.json`)

**A entrada:** uma, RNEW 2016-05, pela mesma regra do `acrescimo_20261210` (cartão "Liberar as 59"):
- o direito das classes e a quantidade de cada classe vêm do FRE vigente no mês, com diferença menor que uma ação;
- sha256 do zip do FRE 57003: `ab6041de…`.

**Validação (`validacao_conferida_p12.json`):**
- numa cópia das regras do PR com a entrada a mais, `ler_conferidas` aceita (160 → 161);
- na v15.3 a trava vai de 82 a 81, e na 2.24 bruta de 84 a 83;
- só essa linha muda.

**Não apliquei nada:** fica para a decisão.

**Errata (P12b, 11/12/2026):** as contagens da trava acima foram medidas sem o registro do erro provado em `decididas`. Com o registro e as conferidas do PR 53 (07be4e1), das 21 linhas novas ficam 18 na trava: a 2016-05 sai pela conferida, e a 2016-06 e a 2016-12 pela `unica_A`. A trava é de 59 na v15.3 e 61 na 2.24 bruta. Ver `../parte_p12b/LEIA_ME.md`.
