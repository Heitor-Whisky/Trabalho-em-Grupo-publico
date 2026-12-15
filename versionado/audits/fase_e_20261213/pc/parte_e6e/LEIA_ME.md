# E6e: GOL (BR_CVM_019569), atraso da quantidade de PN de 2015-09 a 2016-03

Conferência de 14/12/2026. Só li dados. Os downloads ficaram em pasta própria, foram lidos com `python -I` e não foram executados. Nada foi gravado em `versionado/live` e nada foi apagado. A validação foi feita sobre o registro do master d6f3b80.

## O mecanismo, em português simples

Em julho de 2015 a GOL fez um aumento de capital só com PN novas. A administração aprovou o aumento em 14/07/2015, o prazo de preferência foi de 16/07 a 21/08 (prorrogado) e as sobras foram rateadas até 01/09.

Na RCA de 04/09/2015 o conselho homologou o aumento inteiro:
- 64.065.611 PN novas;
- o capital passou a 5.035.037.140 ON e 203.383.968 PN;
- as ações novas têm direito a dividendos "a partir desta data".

A linha do FF3 continuou com as 139.318.357 PN de antes (FRE 37332, de 2014) até 2016-03. Só em 2016-04 passou a 201.300.093, quando veio o FRE 55394.

## Quando as PN novas chegaram ao mercado

- Não houve recibo de subscrição negociado: na COTAHIST de 07 a 10/2015 só aparecem GOLL4 e o direito GOLL2, este de 16/07 a 07/08.
- A homologação de 04/09/2015 é o ato que cria as ações. A partir dela as PN novas são iguais às antigas.
- A Delta comunicou, em carta de 10/09/2015 divulgada em 15/09 (IPE 484881), que adquiriu mais 24.625.570 PN e passou a 16,2% das PN. Essa conta só fecha com as 203,4 milhões de PN do capital novo.

Pela regra "Contar desde a entrega" (13/12/2026), as PN novas contam desde 04/09/2015. Isso é antes do fim de setembro, então **as 7 linhas de 2015-09 a 2016-03 estão erradas**.

## PN em circulação (sem tesouraria)

Os números vêm da composição do capital no XML de cada documento do RAD (arquivo `ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml`). Os zips de dados abertos de 2015 e 2016 não trazem a composição.

| documento | posição | PN no capital | PN em tesouraria | PN em circulação | ON (tesouraria) | entrega |
|---|---|---|---|---|---|---|
| ITR 2T15 v2 (50551) | 30/06/2015 | 139.318.357 | 1.606.596 | 137.711.761 | 5.035.037.140 (0) | 2015-09-11 |
| ITR 3T15 (51551) | 30/09/2015 | 203.383.968 | 1.550.671 | 201.833.297 | 5.035.037.140 (0) | 2015-11-11 |
| DFP 2015 (54661) | 31/12/2015 | 203.383.968 | 1.526.769 | 201.857.199 | 5.035.037.140 (0) | 2016-03-29 |
| ITR 1T16 v2 (56516) | 31/03/2016 | 203.383.968 | 31.649 | 203.352.319 | 5.035.037.140 (0) | 2016-05-13 |

O FRE 55394 confirma as 203.383.968 PN, com data de aprovação de 04/09/2015.

## As linhas propostas

A posição usada em cada mês é a da última data de referência até o fim do mês:
- ITR 3T15 de 2015-09 a 2015-11;
- DFP 2015 de 2015-12 a 2016-02;
- ITR 1T16 em 2016-03.

A fórmula é `depois = q_ON da linha × 35 × p_PN / 35 + PN em circulação × p_PN`, com o preço da linha. A ON da linha (141.711.479) é a quantidade de antes do desdobramento de 1 em 35. A fórmula do pedido, `q_ON da linha × p_PN/35`, dividiria por 35 uma quantidade não desdobrada. Por isso a ON entra desdobrada (×35) a PN/35, como nas 13 linhas do desdobro que já estão no registro. Assim, o valor da ON fica o mesmo da linha.

O antes vem da 2.24 bruta, que nesses meses é igual à v15.3 e igual ao antes das linhas do desdobro.

| mês | p_PN | posição | PN em circulação | antes | depois | variação | data da prova |
|---|---|---|---|---|---|---|---|
| 2015-09 | 3,67 | ITR 3T15 | 201.833.297 | 1.031.379.498 | 1.260.809.328 | +22,2% | 2015-11-11 |
| 2015-10 | 3,55 | ITR 3T15 | 201.833.297 | 997.655.918 | 1.219.583.955 | +22,2% | 2015-11-11 |
| 2015-11 | 3,41 | ITR 3T15 | 201.833.297 | 958.311.741 | 1.171.487.686 | +22,2% | 2015-11-11 |
| 2015-12 | 2,52 | DFP 2015 | 201.857.199 | 708.195.187 | 865.793.069 | +22,3% | 2016-03-29 |
| 2016-01 | 1,53 | DFP 2015 | 201.857.199 | 429.975.649 | 525.660.077 | +22,3% | 2016-03-29 |
| 2016-02 | 2,31 | DFP 2015 | 201.857.199 | 649.178.921 | 793.643.646 | +22,3% | 2016-03-29 |
| 2016-03 | 2,77 | ITR 1T16 | 203.352.319 | 778.452.646 | 955.826.720 | +22,8% | 2016-05-13 |

- **Formato:** igual ao de `erro_provado.csv`, com camada `conferencia_e6e_20261214`.
- **Documentos citados:** a ata da RCA de 04/09/2015 (IPE 483559), a composição do capital da posição e a ata da AGE de 23/03/2015.
- **Data da prova:** a entrega do último documento citado, que é o da composição. Ela é posterior ao fim do mês em todas as linhas, então elas ficam com `prova_posterior`.
- **Substituição:** as 7 linhas substituem, nesses meses, as da camada `conferencia_gol_20261214` (depois igual ao antes). As de 2015-03 a 2015-08 ficam.

### Validação no master d6f3b80

Fiz uma cópia de `versionado/live/capitalizacao`, troquei as 7 linhas da GOL de 2015-09 a 2016-03 e as datas delas. Sobre essa cópia:
- `validar_erro_provado`, `ler_erro_provado`, `ler_erro_provado_dezembro` e `ler_erro_provado_datas` passam (1.026 linhas antes e depois da troca);
- `erro_provado_base_inteira` decide e muda os 7 meses nas duas tabelas;
- na 2.24 bruta não há divergência;
- na v15.3 há as 4 divergências já conhecidas de 2025-07 a 2025-10, porque o antes delas é da 2.24 bruta.

## Achado à parte: a ON da linha

A linha tem 141.711.479 ON, que é a quantidade antiga líquida de 2.146.725 ON em tesouraria (FRE de 2014). Nos quatro documentos acima a tesouraria de ON é zero. A ON em circulação é 5.035.037.140, o que equivale a 143.858.204 ON antigas.

Com a ON do documento, o depois subiria cerca de 1,5% da parte da ON. Por exemplo, em 2015-09 seria 1.268,7 milhões em vez de 1.260,8 milhões. O valor está na coluna `depois_com_on_do_documento` de `gol_pn_antes_depois_e6e.csv`.

Não entrou nas linhas propostas, porque o pedido era só a PN. Vale o mesmo para as linhas de 2015-03 a 2015-08: o ITR 2T15 já traz ON em tesouraria igual a zero.

## Arquivos

| arquivo | o que é |
|---|---|
| `erro_provado_proposto_e6e.csv` | As 7 linhas propostas. |
| `erro_provado_datas_proposto_e6e.csv` | A data da prova dessas linhas. |
| `gol_pn_antes_depois_e6e.csv` | Antes, depois, PN, posição e a alternativa com a ON do documento. |
| `composicao_capital_gol_2015_2016.csv` | A composição do capital lida dos quatro documentos do RAD, com o sha256 do zip. |
| `validacao_e6e.json` | O resultado dos leitores do master sobre a cópia. |
| `registro_downloads_e6e.txt` | Os 12 documentos baixados, com sha256 e link. Os arquivos estão em `C:/motor_execucoes/provas_e6e_20261214/BR_CVM_019569`. |
| `scripts/e6e_1_composicao.py` | Rodar com `python -I` (só biblioteca padrão; lê os zips baixados). |
| `scripts/e6e_2_linhas.py` | Rodar pelo `python -m marketdata conferir --esperar --teto 4`. |
