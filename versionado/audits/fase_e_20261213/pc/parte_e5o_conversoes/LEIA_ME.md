# Conversões de PN em ON: proposta para 002429, 014826 e 017892

Só consulta: a cadeia não rodou, nenhum arquivo da `ff3_v2_25` mudou e nada foi baixado. Código lido: `83eecb52`.

## Por onde entra

**`fontes/reorganizacoes/conversoes_curadas.csv`, lido direto pelo e04.** Não é preciso mexer na `continuidade_v22` nem no eA5, que não trata conversão entre espécies. O arquivo não pede troca de ticker: cada linha tem companhia, classes, data de vigência, razão, fonte, nota, quantidade (só se for parcial) e `comprovado_em`. O e04 junta essas linhas às de `conversoes_classe` no mesmo motor, e a tesouraria da PN passa para a ON na vigência.

Três pontos:

- **O 017892 já está no arquivo, mas sem `comprovado_em`.** Na variante contemporânea, o e04 descarta linha sem essa data (regra D2). Basta preenchê-la.
- **O 014826 e o 002429 já têm a conversão curada, com prova, em `sucessoes_curadas_v25.csv`** (PCAR4 para PCAR3 e RANI4 para RANI3, razão 1). Esse arquivo só alimenta o e05 (preço e retorno). A quantidade de ações nunca recebeu a informação.
- **O arquivo é insumo declarado.** Se ele mudar, `config/ff3/insumos_v2_25.csv` precisa do sha256 e do tamanho novos. As rodadas E5 usam `insumos_v2_25_largo.csv`, que só lista pastas e não acusaria a troca. Como só o e04 o lê, a rodada pode começar em `--desde e04`.

## Entradas propostas

Arquivo pronto: `saidas/conversoes_curadas_proposta.csv` (o de hoje, com uma data preenchida e duas linhas novas).

| companhia | classes | vigência | razão | comprovado em | último pregão da PN |
|---|---|---|---|---|---|
| 002429 | PN para ON | 12/12/2020 | 1 | 08/12/2020 | RANI4, 11/12/2020 |
| 014826 | PN para ON | 29/02/2020 | 1 | 21/02/2020 | PCAR4, 28/02/2020 |
| 017892 | PN para ON | 20/08/2016 (já estava) | 1 (já estava) | 16/08/2016 | 19/08/2016 (a PN negociava na unit STBP11) |

A vigência é o dia seguinte ao último pregão, como no e01. `comprovado_em` é a entrega do fato relevante que fixou a data, e não a da assembleia, porque nos três casos a conversão ainda dependia do prazo de recesso ou da migração. Usar a data da assembleia daria o mesmo resultado nos 13 meses.

### Prova pelos FRE

| companhia | FRE antes (versão, entrega) | ON + PN | FRE depois (versão, entrega) | ON, com PN zero |
|---|---|---|---|---|
| 002429 | 97548 (v9, 08/10/2020) | 243.909.975 + 12.810.260 = 256.720.235 | 99320 (v11, 22/12/2020) | 256.720.235 |
| 014826 | 91253 (v18, 28/02/2020) | 99.679.851 + 168.355.350 = 268.035.201 | 91338 (v19, 04/03/2020) | 268.035.201 |
| 017892 | 56844 (v1, 25/05/2016) | 454.629.482 + 211.457.072 = 666.086.554 | 59438 (v2, 31/08/2016) | 666.086.554 |

### Atos societários (IPE, já na pasta `fontes`)

| companhia | documento | protocolo | o que diz | sha256 |
|---|---|---|---|---|
| 002429 | fato relevante, 08/10/2020 | 798607 | AGE e AGESP aprovam a conversão, uma ON por PN | 456b2906… |
| 002429 | fato relevante, 08/12/2020 | 814071 | a PN deixa de ser negociada em 14/12/2020; crédito em 15/12 | b4154908… |
| 014826 | fato relevante, 30/12/2019 | 728331 | AGE e AGESP aprovam a conversão, uma ON por PN | 4d9c35c9… |
| 014826 | fato relevante, 21/02/2020 | 740566 | a PN deixa de ser negociada em 02/03/2020 | ccd69440… |
| 017892 | atas da AGE e da AGESP, 17/06/2016 | 521187 e 521186 | aprovam a conversão, uma ON por PN | 823f31d1… e 7a594d0a… |
| 017892 | fato relevante, 16/08/2016 | 528372 | último pregão em 19/08/2016, STBP3 desde 22/08 | 0511453c… |

Pastas: `recuperacoes_v29/saidas/docs` (002429), `recuperacoes_v25/saidas/docs` (014826) e `opa/docs` (017892).

## O que mudaria

Projetei a tesouraria das três companhias com o `motor_quantidades` do `83eecb52` e as posições que a E5o escolheu. Sem as entradas, a conta repete a ON da E5o nas 552 linhas comparáveis (de 646). Com elas, mudam 13 meses e nenhum dezembro:

| companhia | meses | tesouraria da ON | ITR ou DFP seguinte | valor de mercado |
|---|---|---|---|---|
| 002429 | 12/2020 e 01/2021 | 24.000 para 2.376.000 | 2.376.000 | −0,92% |
| 014826 | 03 e 04/2020 | 0 para 233.000 | 239.000 | −0,09% |
| 017892 | 08/2016 a 04/2017 | 1.227.749 para 6.138.745 | 6.139.000 | −0,74% |

Nenhuma linha fica indeterminada, e nenhuma âncora das emitidas atravessa a data da conversão. Isto é uma simulação do módulo: falta a rodada curta para confirmar.

## Correção da E5o

Escrevi que no 018465 o ITR de 30/06/2011 já trazia o saldo somado na ON e que levar de novo contaria em dobro. **Está errado.** O ITR traz 26.468 na ON e 8.295.088 na PN. Os 8.321.556 usados de agosto a outubro vêm da conversão que já está em `conversoes_curadas.csv`, e o ITR de 30/09/2011 confirma o número. O caso mostra que este caminho funciona.

A cautela com uma regra automática continua, por causa do **006211**: ele tem sucessão curada FRAS4 para FRAS3 com razão 1, mas as 2.400.000 ações em tesouraria foram canceladas. Levar o saldo para a ON seria errado. A soma ON + PN do FRE separa os dois casos.

## Outras conversões fora do cálculo de ações

`saidas/sucessoes_entre_especies.csv` lista as sucessões entre espécies da mesma companhia usadas no preço, com a situação no cálculo de ações. Fora o 002429 e o 014826, há outras com razão documentada e sem linha com data, como 005312, 017973, 006343, 009989, 003190, 008672, 006505, 004669, 009342 e 002437. Não conferi se a falta afeta outra coisa nessas companhias.

**Há um quarto caso com erro de tesouraria, o 019100, fora da proposta.** De 05/2016 a 04/2017 (12 meses), a E5o usa 13.583 na ON e descarta as 5.433.200 da PN. A PN virou ON 1 para 1 junto com um grupamento de 100 para 1 (CTAX4 para CTAX3, razão 0,01 já curada), o que daria 13.583 + 54.332 = 67.915; o FRE de 31/12/2016 traz 68.083. O valor fica 1,3% a 1,6% alto, igual na r3. Não incluí porque a conversão cai no mesmo dia do grupamento e porque em 04/2016 ela mexeria também nas emitidas, o que pede uma simulação própria.

## Para depois: emitidas do 014320 e do 021180

Os dois são das ações emitidas, não da tesouraria, e já existem na r3:

- **014320, 06 a 09/2016:** o FRE 57690 (14/06/2016) traz só 39.292.918 PN e o 58324 (28/07/2016) só 200.000.000 ON, com jeito de quantidade de uma emissão. Antes eram 505.260.684 ON e 508.525.506 PN; em 14/10/2016 (FRE 60058), 705.260.684 e 547.818.424, que são exatamente os saldos de antes mais as duas quantidades. A capitalização vai de R$ 3,27 bi em maio para R$ 0,03 bi em junho.
- **021180:** as emitidas passam de 671.784 para 168.877.126 (anotado na E5l).

## Arquivos

`scripts/simular_conversoes.py`, `scripts/conversoes_faltantes.py` e `scripts/montar_proposta.py`, com os argumentos no começo de cada um. `saidas/` tem a proposta, os sha256, as linhas que mudam e a lista de sucessões.
