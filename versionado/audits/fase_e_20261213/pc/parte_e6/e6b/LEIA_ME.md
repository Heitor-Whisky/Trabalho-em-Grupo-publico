# E6b: quando as ações novas chegaram (020060, 020648 e Bombril)

Conferência só de leitura, camada `conferencia_e6b_20261213`. Nada foi gravado em `versionado/live`.

**O pedido.** Os três maiores efeitos da E6 são estes:
- 020060 2015-03: +2.880%;
- 020648 2021-07 a 2021-10: cerca de +600%;
- Bombril 2020-04: +382%.

A pergunta é se as ações novas já estavam entregues no dia do preço de cada mês. A regra é "Contar desde a entrega", do pesquisador, de 13/12/2026: no mês cujo preço é anterior à chegada das ações novas, vale a quantidade antiga.

**A regra que usei, igual para as três.** A data de entrega é a de um documento que mostra as ações novas já escrituradas em nome de alguém. Pode ser:
- a emissão e entrega de ADRs;
- a compra das ações novas;
- a posição de um acionista informada como percentual do capital novo.

Nenhuma das três teve recibo negociado na B3. Por isso a triagem da E9e não as alcançava.

Os documentos estão em `C:/motor_execucoes/provas_e678_20261213/<companhia>`. Foram baixados do RAD da CVM, lidos só como texto e conferidos por sha256 (`registro_downloads_e6b.txt`, 30 documentos).

## O que os documentos mostram

| companhia | homologação | entrega (prova) | meses que a E6 não pegava |
|---|---|---|---|
| 020060 Lupatech | RCA de 30/09/2014 (IPE 440749) e Aviso de 30/09/2014 (440752) | 09/10/2014. O Fato Relevante 441959 diz que os ADRs, cada um de uma ação ordinária, já tinham sido emitidos e entregues aos credores. Na B3, LUPA3 negociou 21,8 milhões de ações em 01/10/2014, contra cerca de 0,5 milhão por dia em setembro | 2014-10 a 2015-02 |
| 020648 CEEE-D | 05/07/2021 (Fato Relevante 881232 e RCA 883866) | 08/07/2021. No Fato Relevante 882558, a Equatorial compra da CEEE-Par 64.925.900 ON, "aproximadamente 95,35%" das ON. Essa conta só fecha com as 68.090.916 ON do capital novo | nenhum: a E6 já pegava 2021-07 a 2021-10 |
| 012190 Bombril | RCA de 05/09/2019 (Aviso 709609: o aumento por conversão de debêntures foi homologado pelo Conselho). A AGOE de 27/04/2020 (758092), que a Q2 tomou como ato, só reformou o artigo 5º | 25/09/2019. Nos Comunicados 712507 e 713226, a Bonsucex tem 29.582.692 PN, 23,43% das PN, e a PREVI informa a diluição "em virtude da consolidação da conversão das debêntures". As duas contas só fecham com o capital já convertido | 2019-09 a 2020-03 |

## Resultado (`scripts/e6b_entrega.py`, `e6b_meses.csv`, `erro_provado_proposto_e6b.csv`)

Em todos os meses o último pregão, que é o do preço, é posterior à entrega. Nenhum mês volta à quantidade antiga.

As propostas são 18 linhas mensais, iguais nas duas tabelas (v15.3 e 2.24 bruta):

| companhia | meses | antes → depois |
|---|---|---|
| 020060 | 2014-10 a 2015-03 (6) | de R$ 6,3 a 14,2 mi para R$ 187,9 a 422,7 mi |
| 020648 | 2021-07 a 2021-10 (4) | de R$ 409 a 485 mi para R$ 2,87 a 3,41 bi; o depois é igual ao da E6 |
| 012190 | 2019-09 a 2020-04 (8) | de R$ 66 a 110 mi para R$ 302 a 531 mi |

**Fórmula:** depois = valor da linha + emitidas × preço da classe na linha. Se a linha não tem o preço da classe, uso o resíduo: o valor da linha menos a outra classe, dividido pela quantidade da classe.

**As 6 chaves que a E6 já propunha** (020060 2015-03, 020648 2021-07 a 2021-10 e 012190 2020-04) saem com o mesmo valor. A E6b as refaz com a prova da entrega. São 12 chaves novas.

**Validação** (`scripts/e6b_validar.py`, `validacao_e6b.json`). As propostas passam nos leitores do master:
- sozinhas;
- somadas ao registro, às propostas abertas da E7 e da E8 e às da E6, sem as 6 chaves refeitas: 1.017 linhas.

Nenhuma chave já está no registro nem nas propostas da E7 e da E8.

**Coerência com dezembro.** A linha de formação de dezembro da Lupatech (2014-12) já tem 4.696.917.000 ações. A da Bombril (2019-12) já tem o capital convertido, com valor de R$ 531,44 mi, igual à proposta mensal de 2019-12. As duas tabelas já contavam as ações novas em dezembro. O defeito era só nas linhas mensais, que usavam o FRE antigo.

## R$ 0,04 da 020060 está na base das 4,7 bi de ações?

Sim. O grupamento de 500 para 1 foi proposto na RCA de 31/03/2015 (462707) e aprovado na AGE de 15/05/2015 (Aviso 471953).

Na COTAHIST, LUPA3 fecha a R$ 0,04 até o fim de maio de 2015 e a R$ 7,30 em junho de 2015. As linhas da tabela acompanham:
- 2015-04 e 2015-05: 4.696.917.000 ações a R$ 0,04;
- 2015-06 em diante: 9.393.834 ações, que são 4.696.917.000 / 500.

O preço de 31/03/2015 (R$ 0,04) é anterior ao grupamento. Ele está na mesma base das 4.696.917.000 ações.

A quantidade é a da retificação de 31/03/2015. A RCA de 30/09/2014 dava 4.697.054.385 ações, e a retificação desconsiderou 137.385 delas por arredondamento dos créditos. Uso o número retificado também de 2014-10 a 2015-02. A diferença é de 0,003%.

## Para o pesquisador

1. **A data do ato da Q2 e do 17.1 do FRE estava atrasada nas duas companhias.**
   - Bombril: a Q2 tomou a AGOE de 27/04/2020 como ato, mas o Conselho já tinha homologado o aumento em 05/09/2019.
   - Lupatech: a data do 17.1, 31/03/2015, é a da retificação, não a da homologação.

   Por isso faltavam 12 meses. A regra da E6, a primeira data do FRE ou da ata posterior à deliberação, não separa homologação de reforma do estatuto ou de retificação. As outras propostas da E6 podem ter o mesmo atraso, que só cortaria meses, nunca acrescentaria. Não medi esse efeito.
2. **Preço velho da ON da Bombril.** De 2020-01 a 2020-03, a linha dá à ON (BOBR3) o preço de R$ 1,00. É o de um único negócio de 2.000 ações em 14/01/2020. Mantive o preço da linha, como manda a regra. Com o preço da PN, o valor seria maior.
3. **Liquidez da CEEE-D.** O valor de R$ 3,4 bi vem de CEED3 a cerca de R$ 50, com R$ 159 mil negociados em julho de 2021. A Equatorial ofereceu R$ 0,01 por ação ON na OPA (Fato Relevante 890506). A quantidade está provada. Se o preço deve contar é uma questão da regra de liquidez, não desta conferência.
