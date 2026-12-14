# E6c: a CTAX11 entra em composicao_units.json

Conferência só de leitura, feita em 14/12/2026. Nada foi gravado em `versionado/live`. A entrada e o arquivo inteiro ficam aqui como proposta para o PR.

**Decisão do pesquisador de 14/12/2026 (cartão "Aceitar pelo estatuto").** A composição da CTAX11 provada pelo estatuto vale em 2015 e 2016. A diferença de cerca de 5% entre o preço da unit e o das ações fica anotada como de mercado.

Como regra igual para todas: **a conferência pelos preços não barra uma unit cuja composição o documento prova.**

## A entrada (`entrada_ctax11_e6c.json`)

| campo | valor |
|---|---|
| company_id, unit | BR_CVM_019100 (Atma), CTAX11 |
| composicao | 1 ON + 4 PN |
| entrega | 2013-04-02: Estatuto Social, IPE 373542, o documento mais antigo que prova a composição (§ 2º: "Cada Unit representará 1 (uma) ação ordinária e 4 (quatro) ações preferenciais de emissão da Companhia") |
| fim | 2016-04-20: ata da AGE de 20/04/2016, IPE 511603 (conversão das PN em ON e extinção das units), a mesma da conferência Q1 |
| documento e sha256 | estatuto de 2013 (`126e1aaa…`), estatuto de 12/05/2015, IPE 471204, que repete a frase (`c95319f9…`), e a ata do fim (`add3561d…`) |

O script confere a frase no texto dos dois estatutos e a do fim no texto da ata, e recalcula os sha256 dos arquivos.

O arquivo inteiro proposto é `composicao_units_proposta_e6c.json`. Ele tem a CTAX11 nas `units` e a lista de `pendentes` vazia, e passa em `validar_units` do master: 14 units, 0 pendentes.

## O controle de hoje barra a entrada

`conferir_units` do master **para** com o arquivo novo:

> composição não reproduz a unit nos preços da B3 (desvio mediano 2,5% em 353 pregões)

A tolerância é de 2%. Portanto, a regra nova precisa de código. O controle continua valendo para as outras units. Para uma unit cuja composição tem documento, o desvio é anotado e não barra. Isso pede um campo na entrada (por exemplo, um desvio aceito com documento) ou uma regra no `conferir_units`. O desenho fica para o PR.

Para medir o efeito, troquei `conferir_units` em memória por uma versão que anota o desvio da CTAX11 e não para. As outras units seguiram o controle de hoje. O código do master não foi alterado.

## O efeito (`scripts/e6c_ctax11.py`, `e6c_linhas_que_mudam.csv`, `e6c_resultado.json`)

Rodei `medir` + `decisoes` do master nas duas tabelas (v15.3 e 2.24 bruta), só da 019100, com o registro de hoje e com o novo. As duas tabelas dão o mesmo resultado.

**Hoje:** 9 linhas vão aos casos (`liquidez_classe_unit_e_o_papel_liquido`).

**Com a entrada:** nenhum caso fica. 10 linhas passam a ter a ON pelo preço implícito da unit (unit menos 4 PN). Delas, 9 mudam de valor e uma (2015-08) fica igual. Nenhuma está no `erro_provado.csv` do master, e nenhuma passa da trava de alta ou queda.

| linha | antes (R$ mi) | depois (R$ mi) | variação | ON |
|---|---:|---:|---:|---|
| 2015-02 | 550,4 | 644,7 | +17,1% | 1,60 → 2,39 |
| 2015-03 | 644,1 | 586,1 | −9,0% | 3,00 → 2,51 |
| 2015-04 | 611,8 | 592,9 | −3,1% | 2,69 → 2,53 |
| 2015-05 | 601,4 | 562,4 | −6,5% | 2,77 → 2,44 |
| 2015-06 | 365,7 | 387,0 | +5,8% | 1,30 → 1,48 |
| 2015-07 | 287,2 | 334,6 | +16,5% | 1,01 → 1,41 |
| 2015-09 | 190,4 | 162,0 | −14,9% | 0,77 → 0,53 |
| 2015-10 | 127,6 | 99,2 | −22,3% | 0,50 → 0,26 |
| 2015-11 | 51,0 | 46,3 | −9,3% | 0,17 → 0,13 |

A linha 2015-02 não ia aos casos hoje. Ela muda porque a composição agora existe na data. Nenhuma linha de 2013, 2014 ou 2016 muda. O registro de cada linha está em `documento_novo` e nos `classes_novo_*.parquet`.
