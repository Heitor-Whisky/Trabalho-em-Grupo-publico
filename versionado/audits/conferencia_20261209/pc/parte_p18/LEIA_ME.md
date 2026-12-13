# P18: Sequoia (025160), de 2020-10 a 2020-12, pelo roteiro da Bemobi (P16)

Pedido do tópico da 008605, de 11/12/2026. Foi só leitura, pelo `conferir --teto 4`, sem RAD e sem download.
- Os documentos vieram da coleta local do RAD (`C:/motor_execucoes/fre_versoes_rad_20261207`) e dos dados abertos já baixados: FRE, ITR e DFP de 2020 e IPE de 2020.
- O código e o registro são os do master 918c2e6 (`motor_p17m`). Pico de memória: 0,54 GB.

## O defeito

As três linhas mensais usam **4.942.408.361 ON do ITR 2T20** (ID 96000, posição de 30/06/2020, entregue em 2020-09-15). Essa quantidade é anterior a dois eventos:
- o **grupamento de 50 para 1**, aprovado na AGE de 2020-09-15, que deixou 98.848.161 ON;
- a **oferta de 2020-10-05**, que emitiu mais 28.070.175 ON a R$ 12,40.

Somando, 98.848.161 + 28.070.175 = **126.918.336 ON**. Com o preço de depois do grupamento, o valor de mercado chega a R$ 64 bi, R$ 97 bi e R$ 113 bi.

## Os documentos entregues até cada mês

| mês | FRE vigente no fim do mês | ON | tesouraria |
|---|---|---:|---|
| 2020-10 | ref 2020 v3, RAD 97655, entregue em 2020-10-15 | 126.918.336 (capital de R$ 437.542.909,14, aprovado em 2020-10-05) | vazia |
| 2020-11 | v4, RAD 98747, entregue em 2020-11-17 | a mesma | vazia |
| 2020-12 | v5, RAD 99105, entregue em 2020-12-09 | a mesma | vazia |

**As três versões** trazem o grupamento de 2020-09-15 (de 4.942.408.361 para 98.848.161) e a oferta de 2020-10-05 (28.070.175 ON a R$ 12,40).

**O FRE dos dados abertos** (v7, ID 99476, entregue em 2021-01-06) traz o mesmo grupamento e a mesma oferta. As versões v1 e v2, de 2020-09-30 e 2020-10-06, ficam antes da v3. A lista está em `p18_0_docs.log`.

**O IPE de 2020** tem:
- a ata da AGE de 2020-09-15, com o grupamento;
- a ata do CA de 2020-10-05, com o aumento e o preço da oferta;
- o prospecto definitivo de 2020-10-05;
- o anúncio de início de 2020-10-06 e o de encerramento de 2020-11-10.

**O ITR 3T20** (ID 98210, posição de 30/09) foi entregue em 2020-11-10. Ele é anterior à oferta, e o FRE v4, entregue depois dele no mesmo mês, já a inclui. Em dezembro, o aumento de 2020-12-24, das opções, só aparece no FRE v7, entregue em 2021-01-06. Por isso dezembro fica com 126.918.336 ON, a mesma regra de data de entrega da Bemobi.

## Proposta (`erro_provado_proposto_p18.csv`, camada `conferencia_p18_20261211`)

`depois` = 126.918.336 × o preço da linha:

| mês | antes | depois | efeito |
|---|---:|---:|---:|
| 2020-10 | 64.251.320.393,00 | 1.649.938.368,00 | −97,4% |
| 2020-11 | 96.624.083.457,55 | 2.481.253.468,80 | −97,4% |
| 2020-12 | 112.637.486.547,19 | 2.892.468.877,44 | −97,4% |

- A linha de 2020-10 tinha também 900 PN do ITR 2T20, que entravam no valor pelo preço da ON. O FRE vigente traz nenhuma PN, e a proposta segue o FRE.
- **Ordem de grandeza:** a linha de dezembro_formacao de 2020-12 (DFP, 127.150.021 ON) dá R$ 2.897,7 milhões; a proposta para a mensal de dezembro fica 0,18% abaixo. A oferta, a R$ 12,40, valia a companhia em R$ 1.573,8 milhões.

## Validação (`validacao_p18.json`, `p18_1_proposta.py.txt`)

- **Leitor:** a proposta sozinha dá 3 linhas; somada ao master, dá 441 (438 + 3). Não havia linha da 025160 no registro, nem no mensal nem no de dezembro.
- **Passo do registro da base inteira, nas duas tabelas:** só as 3 linhas mudam, com o valor proposto. As divergências continuam 3 na v15.3 e 4 na 2.24 bruta, como no master.
- **Proposta só mensal:** nada vai para o registro de dezembro, porque a linha de dezembro_formacao já usa o DFP certo.
