# GOL (BR_CVM_019569): a ON a 1/35 do preço da PN

Conferência de 14/12/2026. Ela segue o cartão do pesquisador "Fração do estatuto (rec.)". Nada foi gravado em `versionado/live`: os arquivos daqui são propostas.

## O mecanismo, em português simples

A ON da GOL nunca teve pregão próprio. Na COTAHIST de 2009 a 03/2026 não aparece nenhum negócio de GOLL3, nem no lote padrão nem no fracionário. Os tickers GOLL são todos de PN (GOLL4 e, desde 12/06/2025, GOLL54), de direitos ou de recibos. Como a regra só vale para classe sem pregão próprio, ela vale em todos os meses.

A AGE de 23/03/2015 fez duas coisas:
- desdobrou cada ON em 35 (de 143.858.204 para 5.035.037.140 ON);
- reformou o estatuto. No art. 5º, §3º, a PN passou a ter 35 vezes os direitos econômicos da ON: dividendos (alínea c), reembolso na liquidação (a) e tag along (b). O §7º permite converter 35 ON em 1 PN.

Por isso uma ON vale o preço da PN dividido por 35.

O estatuto de 30/05/2025 (IPE 1385204) mantém a mesma razão.

## Arquivos

| arquivo | o que é |
|---|---|
| `entrada_gol_estruturais.json` | A entrada de `capitalizacao/estruturais.json`: `direitos_economicos`, ON pelo preço da PN vezes 1/35, entrega 2015-03-23. |
| `erro_provado_proposto_gol.csv` | As 4 linhas de 2025-07 a 2025-10, camada `conferencia_gol_20261214`. |
| `erro_provado_datas_proposto_gol.csv` | A data da prova dessas 4 linhas. |
| `gol_antes_depois.csv` | O antes nas duas tabelas e o depois das 4 linhas. |
| `erro_provado_desdobro_proposto_gol.csv` | 13 linhas de 2015-03 a 2016-03, com depois igual ao antes. É uma proposta separada; ver abaixo. |
| `erro_provado_datas_desdobro_proposto_gol.csv` | A data da prova dessas 13 linhas. |
| `gol_efeito.json` | O efeito da entrada na base inteira das duas tabelas, em três cenários. |
| `gol_efeito_linhas.csv` | As linhas do efeito, com antes, depois e variação. |
| `validacao_gol.json`, `validacao_desdobro_gol.json` | O resultado dos leitores do master. |
| `registro_downloads_gol.txt` | O registro dos documentos baixados, com sha256. Os documentos estão em `C:/motor_execucoes/provas_gol_20261214/BR_CVM_019569`. |
| `scripts/` | `gol_1_entrada.py`, `gol_3_registro.py`, `gol_4_desdobro.py`, `gol_5_efeito.py`, nessa ordem. |

## (a) A entrada

A entrega é **2015-03-23**. É a data de entrega do documento mais antigo que prova os 35x: o Estatuto Social consolidado na AGE de 23/03/2015 (IPE 460568, sha `22321fce…cde9`). A ata da mesma AGE (IPE 460478, sha `dc5673a0…31d`) também é citada, e o estatuto de 2025 vai junto (sha `88a181ac…be63`).

O script confere três coisas: o sha256 de cada PDF, as frases do estatuto e da ata no texto, e o resultado de `validar_estruturais` sobre o `estruturais.json` vigente mais a entrada da GOL (só em memória).

A v12.3 aplicava a regra desde 2016-04, citando o FRE 55394. A prova, porém, é de 23/03/2015.

## (b) O efeito na base inteira

O efeito é medido com `estruturais_base_inteira` do master. As linhas que o erro provado já decide ficam fora da estrutura, como na ordem da base inteira.

1. **De 2016-04 a 2026-05, sem 2025-07 a 2025-10 (118 linhas).**
   - Na 2.24 bruta, a ON passa do preço da PN para PN/35, e o valor cai de 86% a 93%.
   - Na v15.3 essas linhas **não mudam de fato**: ela já tem a ON a 1/35 (camada correcao_v12_3). O script mostra uma queda ali porque divide a ON por 35 pela segunda vez, o que é um artefato da medição, não efeito.
   - Conferência: a 2.24 bruta depois da regra é igual à v15.3 de antes nos 118 meses (0 diferentes).
2. **De 2015-03 a 2016-03 (13 linhas): a entrada não pode entrar sozinha.**
   - Nesses meses as duas tabelas ainda têm a quantidade de ON de antes do desdobramento (141.711.479 líquidas, documento 37332). O FRE que traz as 5.035.037.140 é o 55394, entregue em 29/04/2016.
   - Aplicar 1/35 a essa quantidade derruba a ME em 49,75% sem documento.
   - A quantidade certa é a desdobrada (q_ON × 35; a tesouraria desdobra junto) a PN/35, o que dá **o mesmo valor de hoje**.
   - Daí a proposta `erro_provado_desdobro_proposto_gol.csv`: 13 linhas com depois igual ao antes (diferença máxima de 2e-7) e data da prova 2015-03-23. A linha do erro provado decide o mês, e a estrutura não passa de novo por ele.
   - Com essas 13 linhas, a regra só muda 2016-04 a 2026-05.
3. **De 2011-05 a 2015-02 (46 linhas): antes da prova.**
   - Vão à lista da curadoria (`estrutura_antes_da_prova`) sem mudar valor.
   - Antes da AGE de 2015, ON e PN não tinham a razão de 35, então a linha que está lá é a certa.

| cenário | 2.24 bruta: linhas que mudam | v15.3: linhas que "mudam" |
|---|---|---|
| só o registro do master | 135 (2015-03 a 2026-05) | 135, das quais 122 por divisão dupla |
| mais as 4 linhas de 2025 | 131 | 131 (118 por divisão dupla) |
| mais as 4 e as 13 do desdobro | 118 (2016-04 a 2026-05) | 118, todas por divisão dupla: efeito real zero |

Achado à parte, que não foi corrigido aqui: de 2015-09 a 2016-03 a PN da linha é 139.318.357. O FRE 55394 traz 203.383.968 PN depois do aumento aprovado em 04/09/2015, e a tabela só passa a 201.300.093 em 2016-04. É um atraso de quantidade da PN, para outra conferência.

## (c) As linhas de 2025-07 a 2025-10

- **Depois:** 8.196.784.980.878 ON (ITR 2T25, já sem as 2.109 em tesouraria) × p_PN / 35 + 969.160.400.803 PN × p_PN, com o preço da linha.
- **Quantidade:** segue a regra "Contar desde a entrega". O Fato Relevante de 16/07/2025 diz que a preferência terminou em 14/07/2025, e a COTAHIST mostra o volume acima de 1 bilhão de ações a partir de 15/07 (conferência E8). A 2025-06 fica como está.
- **Antes:** vem da **2.24 bruta**, a linha-base do FF3 que `erro_provado_base_inteira` confere. Com o registro do master, aplica 4 e tem 0 divergentes na 2.24 bruta. Na v15.3 dá 4 divergentes (`valor_da_base_nao_e_antes_nem_depois`), o que é esperado, porque a v15.3 já tem a ON a 1/35 com a quantidade antiga.
- **Documentos:** a ata da RCA de 06/06/2025 (IPE 1387960), o Fato Relevante de 16/07/2025 (IPE 1401527), o ITR 151438 e o estatuto de 23/03/2015.
- **Data da prova:** 2025-08-15, a entrega do ITR 2T25, o último documento citado. Ela é posterior ao fim de 2025-07, então a linha de julho fica com `prova_posterior`.
- **Validação:** `validar_erro_provado`, `ler_erro_provado`, `ler_erro_provado_dezembro` e `ler_erro_provado_datas` passam sobre uma cópia do registro mais as 4 linhas (1.012 linhas mensais) e mais as 13 (1.025).
- Estas 4 linhas substituem as da camada `conferencia_e8_20261213` (parte_e8), que tinham a ON ao preço da PN.

| mês | p_PN | antes 2.24 bruta | antes v15.3 | depois |
|---|---|---|---|---|
| 2025-07 | 0,00655 | 20.974.899 | 2.753.697 | 7.881.970.386 |
| 2025-08 | 0,00512 | 16.395.647 | 2.152.519 | 6.161.173.798 |
| 2025-09 | 0,00569 | 18.220.943 | 2.392.154 | 6.847.085.725 |
| 2025-10 | 0,00509 | 16.299.578 | 2.139.906 | 6.125.073.170 |

O depois de 2025-07 a 2025-10 fica entre 6,1 e 7,9 bilhões, como o cartão dizia.

## Como refazer

Rode no worktree com `MARKETDATA_ROOT`/`MARKETDATA_CONFIG` do projeto e cada passo por `python -m marketdata conferir --esperar --teto 4`. A saída fica em `C:/motor_execucoes/fase_e_20261214/gol`.

1. `gol_1_entrada.py <provas_gol_20261214> <provas_e678_20261213> <saida>`
2. `gol_3_registro.py <saida>`
3. `gol_4_desdobro.py <saida>`
4. `gol_5_efeito.py <saida>/entrada_gol_estruturais.json <saida>`
