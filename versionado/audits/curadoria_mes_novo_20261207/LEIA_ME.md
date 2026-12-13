# Revisão dos 16 casos da curadoria do mês novo (07/12/2026)

O que esta pasta revisa:

- Os 16 casos de `casos_para_curadoria.csv` do mês novo com a FASA, em `C:/motor_execucoes/capitalizacao_mes_novo_fasa_20261207`.
- A mesma lista está em `data/audits/ff3_v2_24_20261207`.

O trabalho foi só de leitura:

- Não mudei nenhum valor, regra, `erro_provado.csv` ou `estruturais.json`, nem a 2.24.
- Os zips foram lidos com `python -I`.

Arquivos:

- `revisao.csv`: uma linha por caso.
  - Colunas: `company_id, ano_mes, caso, classificacao, valor_documental, valor_proposto, documento, zip, sha256, causa`.
  - Os caminhos de `zip` são relativos a `Trabalho Fama 3 Fatores/` (cópias do corte da 2.24); o sha256 é o da cópia.
  - Os sha256 de origem estão em `ff3_v2_24/insumos_corte_20261130/registro_corte.json`:
    - FRE 2026: `7341c6db…`;
    - FRE 2025: `76c81b38…`;
    - ITR 2026: `0722205f…`;
    - ITR 2025: `6df2922b…`.
- `registro_download_rad.json`: pacote do FRE 161481 da OceanPact, baixado do RAD em 07/12/2026.
  - Está em `C:/motor_execucoes/curadoria_mes_novo_20261207/rad/161481.zip`, com sha256 `6f9c26ce93fa52f777adf99ab6b4a5693b2e5af0ef2106cf218bb0b331b0ae03`.
  - O pacote é dado não confiável: lido como XML, com DTD e entidade recusados, e nunca executado.
- `registro_download_rad_161294.json`: pacote do FRE 161294 da Gafisa, baixado do RAD em 07/12/2026 na segunda tentativa.
  - Está em `C:/motor_execucoes/curadoria_mes_novo_20261207/rad_161294_t2/161294.zip` (9.603.824 bytes), com sha256 `8f8f1bb37ad81e709d4bf58dbd231dc9619a7918275b88c3dc92b85f8d12578f`.
  - `registro_download_rad_161294_tentativa1.json`: a primeira tentativa recebeu do RAD uma página de 297 bytes de serviço indisponível, guardada em `rad_161294/161294_resposta.bin`.
  - Mesmo tratamento: dado não confiável, lido com `python -I`, nunca executado.
- `erro_provado_curadoria.csv`: as 6 linhas do mês novo com erro provado, no formato de `data/live/capitalizacao/erro_provado.csv`. Ver a seção própria abaixo.
- `scripts/*.py.txt`: os scripts de leitura usados, todos só leitura.

## Resultado

| Classificação | Casos |
|---|---|
| (a) `me_documental` certo; a série da B3 é que diverge | 11 |
| (b) `me_documental` errado, com prova | 2: IMC 2026-11 e OceanPact 2026-10 |
| (c) sem prova para decidir | 0 |
| `classe_pn_fora_do_conjunto`, não candidata a regra estrutural | 3 |

Os dois casos (b) são candidatos a erro provado. Não registrei nada: isso fica para quem decide.

## Por que a série diverge: quatro mecanismos da camada

A `mktcap_serie_v2` vem de `camada_dados` (`v2_06_acoes.py` e `v2_07_montar.py`). Ela tem quatro defeitos, que explicam os 11 casos (a).

1. **PN fantasma.**
   - As âncoras com quantidade zero são descartadas (`g.filter(pl.col("emitidas") > 0)`).
   - Assim, quando uma companhia deixa de ter PN, a última PN positiva fica na série para sempre.
   - Em seguida, `v2_07` avalia essa PN pelo preço da ON, com a marca `especie_sem_cotacao_estimada_pela_mais_liquida(PN)`.
   - Casos:
     - Contax: 226.042.163 PN, vindas de 2014;
     - Manguinhos: 150.588.206 PN, vindas de 2012;
     - Azul: 896.039.753 PN, vindas da DFP 2025.
   - Na IMC acontece o mesmo, mas a PN vem de um documento errado.
2. **FRE ignorado depois do primeiro ITR.**
   - A camada só usa o FRE antes do primeiro ITR/DFP da companhia.
   - Por isso, um aumento de capital que aparece primeiro no FRE só entra na série no ITR seguinte.
   - Casos: Gafisa 2026-11, PDG 2026-10 e Viveo 2026-11.
3. **Grupamento aplicado duas vezes.**
   - O ITR 2T26 da Azevedo & Travassos (ID 160887) foi entregue em 14/08, depois do grupamento de 1 para 10 (ex 09/07). Ele já traz cerca de 40 milhões de ações, a quantidade nova.
   - A camada aplica o 0,1 de novo, e a série fica 10 vezes abaixo.
4. **Campo de quantidade com o valor do capital.**
   - A DFP 2025 e os ITR de 2026 da Revee trazem 120.115.000 "ações".
   - Esse número é o capital em reais (R$ 120.115 mil).
   - O FRE 159397 dá as duas coisas separadas: 10.171.150 ações e R$ 120.115.081,52. A B3 confirma 10.171.150.

O registro da B3 (`supplement_*.json`, coletado em 07/12/2026) bate com o documento usado pelo FF3 em todos os casos (a).

- Esse registro é de hoje, não da data do mês, então serve só de corroboração, nunca como prova.

## Caso a caso

**Contax (019100), 2026-10 e 2026-11: (a).**

- A B3 fez um desdobramento de 1500 e um grupamento de 1/5000 no mesmo dia, ex 31/07/2026. O resultado líquido é 0,3: cada 10 ações viraram 3.
- Outubro usa o ITR 2T26: 26.710.356 × 0,3 = 8.013.106,8 ações.
- Novembro usa o FRE 162185, com 8.013.000 ações, que é a mesma quantidade com as frações arredondadas.
- A série fica cerca de 29 vezes acima. O grupamento não é a causa: a causa são as 226 milhões de PN fantasma (mecanismo 1).
- O ITR 3T26 (ID 162726, entregue em 16/11) ainda traz 26.710.356, a contagem anterior ao grupamento. A camada descarta esse número, e o FF3 usa o FRE.

**Manguinhos (009989), 2026-10: (a).**

- O ITR 2T25 traz 67.692 mil ON e nenhuma PN. Desde então a companhia não entregou outro documento.
- A série soma as 150 milhões de PN fantasma.
- O preço é o último negócio, de 10/08/2026.

**Gafisa (016101), 2026-11: (a).**

- O FRE 162362 traz 157.368.971 ON, com aprovação em 30/10/2026, igual ao registro da B3.
- A série parou no ITR 1T26 (24.516 mil) porque a companhia não tem ITR 2T26 nem 3T26 no corte (mecanismo 2).

**PDG (020478), 2026-10: (a).**

- O FRE 161835 traz um aumento de capital aprovado em 08/10/2026, de 3,29 para 27,19 milhões de ações.
- O preço caiu de 1,08 para 0,18. Isso é compatível com a diluição: com o FRE, o valor passa de 3,55 para 4,90 milhões de reais.
- A série ficou no ITR (mecanismo 2).

**IMC (023574), 2026-11: (b).**

- O ITR 3T26 (ID 162471) traz dois erros:
  - ON = 28.667.654.000, 100 vezes a quantidade real;
  - PN = 2.866.765.400, que é a ON vezes 10 repetida na coluna de PN.
- A IMC só tem ON.
- A prova é o FRE 2025 ID 155177 (entregue em 09/03/2026, no zip FRE 2025 do corte):
  - 286.676.540 ON e nenhuma PN;
  - na distribuição, a PN em circulação é 0.
- A nota explicativa do ITR 1T26, já curada no FF3 (v2.14), confirma as 286.676.540 ON.
- O valor proposto é 286.676.540 × 0,63 = R$ 180.606.220,20.
  - Segue a mesma convenção da curadoria v2.14: sem tesouraria, porque o número de ações em tesouraria é incerto.
- A série (1,98 bilhão de reais) também erra, porque soma 2,86 bilhões de PN vindas da DFP 2025.

**Azul (024112), 2026-10 e 2026-11: (a).**

- Em 2026 os documentos não trazem PN:
  - o ITR 2T26 e o ITR 3T26 trazem 368.557.924 ON;
  - o FRE 162765 traz 402.268.105 ON, com aprovação em 09/11.
- A série soma 896 milhões de PN fantasma.
- AZUL97, AZUL98 e AZUL99 são certificados de depósito (ISIN BRAZULCDA…), não uma classe do capital.

**OceanPact (025534), 2026-10: (b).**

- O aumento de capital foi aprovado em 16/09/2026 e aparece no FRE 161481 (versão 6, entregue em 28/09): 474.511.000 ON.
- A CVM só guarda a última versão de cada FRE nos dados abertos. No corte, só o FRE 162688, de 16/11, tem a tabela de capital.
- Por isso, em outubro a contemporânea voltou ao ITR 2T26 (199.959.554 ações, referência 30/06).
- O pacote do 161481 foi baixado do RAD e lido.
- O valor proposto é (474.511.000 − 4.612 em tesouraria pelo ITR 2T26) × 8,98 = R$ 4.261.067.364,24. A quantidade é a mesma da linha de 2026-09.
- A série acerta por acaso: ela ancora o ITR 3T26 na data de referência (30/09), antes da entrega, em 09/11.

**Viveo (025682), 2026-11: (a).**

- O FRE 162180 traz 1.286.324.129 ON, com aprovação em 30/10, igual ao registro da B3.
- A série ficou em 322.820.608, a quantidade do ITR 3T26. Esse ITR tem referência 30/09, anterior ao aumento (mecanismo 2).

**Azevedo & Travassos (027626), 2026-10 e 2026-11: (a).**

- Confirmam cerca de 40 milhões de ON: o FRE 161811 (40.012.478 ações, aprovação em 18/08), o ITR 3T26 e a B3 (40.013.440).
- A série aplica o grupamento duas vezes (mecanismo 3).
- O preço confirma: foi de 0,17 a 1,23 no dia ex.

**Revee (027650), 2026-10: (a).**

- O FRE 159397 traz 10.171.150 ON.
- A série usa o valor do capital como se fosse quantidade (mecanismo 4).

**AXIA (002437), 2026-10 e 2026-11, e Vale (004170), 2026-11: não candidatas a regra estrutural.**

- O que fica fora da soma são golden shares da União:
  - na AXIA, 1 PN classe S (FRE 162881);
  - na Vale, 12 PN classe E (FRE 162286).
- Nenhuma delas tem pregão nem preço.
- Em outubro, o 0,666 da AXIA é arredondamento da partição da PN total do ITR 2T26 entre PNA, PNB e PNC, que é uma estimativa.
- Nenhuma classe com quantidade e preço fica de fora, ao contrário da Schulz.

## Fora da lista: quatro linhas erradas que o detector não apontou

Estas linhas não viraram caso porque o `me_documental` e a série erram juntos, então o detector não as vê.

- Na primeira versão desta revisão (9d29cb3b) elas ficaram só informadas.
- Agora as quatro estão provadas e foram anexadas ao `revisao.csv` com `caso=fora_da_lista_me_e_serie_erram_juntos` e `classificacao=b_me_documental_errado_com_prova`, que é a mesma classificação das duas linhas (b) da lista.
- Gafisa ficou provada pelo FRE 161294, baixado do RAD: versão 9, entregue em 10/09/2026, com capital emitido, subscrito e integralizado de 157.368.967 ON aprovado em 31/08/2026. A tabela abaixo é a da primeira versão; os valores provados estão em `erro_provado_curadoria.csv`.
- A causa é leitura do motor, e nenhuma regra foi mudada.

| Linha | me_documental | O que os documentos dizem | Mecanismo |
|---|---|---|---|
| IMC 2026-10 | 2,40 bilhões | Soma 2.866.765.400 PN do ITR 2T26 (ID 160721), a mesma PN duplicada; com só a ON, 286.676.540 × 0,76 ≈ 217,9 milhões | erro do ITR aceito |
| PDG 2026-11 | 0,49 milhão | O ITR 3T26 (referência 30/09, entregue em 13/11, 3.287 mil) deslocou o FRE 161835 (23/10, 27.194.915), marcado `posterior`; com o FRE, 27.194.915 × 0,15 ≈ 4,08 milhões | documento entregue depois, mas com referência anterior, vence |
| Revee 2026-11 | 73,3 milhões | O ITR 3T26 traz o capital em reais no campo de quantidade; com o FRE, 10.171.150 × 0,61 ≈ 6,20 milhões | erro do ITR aceito |
| Gafisa 2026-10 | 5,39 milhões | Usa o FRE 2025 versão 25 (ID 161015, entregue em 21/08, 24.515.924 ações aprovadas em 15/01/2026). O FRE 2026 versão 9 (ID 161294, entregue em 10/09) está no índice do corte, mas sem tabela de capital; a linha de 2026-09, da base anterior, o leu com 157.366.967 | versão substituída fora dos dados abertos; falta prova no corte, seria preciso baixar o 161294 |

Os dois primeiros mecanismos de leitura do motor estão nas causas destas linhas:

- uma versão substituída do FRE some dos dados abertos;
- um documento entregue depois, mas com data de referência anterior, desloca um documento mais novo.

Eles também explicam a OceanPact de outubro.

## Erro provado: `erro_provado_curadoria.csv`

Seis linhas do mês novo, todas com documento entregue antes da data `a` do mês. O formato é o de `data/live/capitalizacao/erro_provado.csv`, com as mesmas colunas na mesma ordem e `camada = curadoria_mes_novo_20261207`.

- `antes` é o `me_documental` da saída do mês novo com a FASA (`C:/motor_execucoes/capitalizacao_mes_novo_fasa_20261207/capitalizacao_documental_contemporanea.parquet`).
- `depois` é a quantidade provada × o fechamento do último pregão do mês.
- `documento` traz o tipo, o ID e o caminho do zip.
- `sha256` é o sha256 do zip.
  - Os zips só existem no PC, em `C:/motor_execucoes`, e não estão versionados; o `motivo` de cada linha diz isso.
  - A cópia do corte da 2.24 tem outro sha256.

| Linha | antes | depois | Documento |
|---|---|---|---|
| IMC 2026-10 | 2.396.615.874,40 | 217.874.170,40 | FRE 155177 (dados abertos FRE 2025) |
| IMC 2026-11 | 19.866.684.222,00 | 180.606.220,20 | FRE 155177 (dados abertos FRE 2025) |
| OceanPact 2026-10 | 1.795.595.379,16 | 4.261.067.364,24 | FRE 161481 (RAD) |
| PDG 2026-11 | 493.050,00 | 4.079.237,25 | FRE 161835 (dados abertos FRE 2026) |
| Revee 2026-11 | 73.270.150,00 | 6.204.401,50 | FRE 159397 (dados abertos FRE 2026) |
| Gafisa 2026-10 | 5.393.063,28 | 34.620.732,74 | FRE 161294 (RAD) |

Gafisa: (157.368.967 − 2.000 em tesouraria, pelo ITR 1T26) × 0,22, que é o fechamento da GFSA3 em 30/10.

Este arquivo **não** foi aplicado. `data/live/capitalizacao/erro_provado.csv`, `estruturais.json` e a 2.24 não mudaram. Registrar as linhas é decisão do pesquisador.

## Nota de 07/12/2026, depois da revisão

O texto acima é o da revisão e não foi reescrito. Duas coisas mudaram depois dele.

- As 6 linhas de `erro_provado_curadoria.csv` entraram em `data/live/capitalizacao/erro_provado.csv` em 07/12/2026, no commit e2aa8c13, por decisão do pesquisador, com `camada = curadoria_mes_novo_20261207`. Onde acima se lê "Não registrei nada", "não foi aplicado" ou que `erro_provado.csv` não mudou, vale para o momento da revisão.
- O `motivo` da linha IMC 2026-10 foi corrigido, nos dois CSV, em `revisao.csv` e em `scripts/gerar_erro_provado.py.txt`. O texto antigo vinha do modelo da linha de 2026-11 e dizia que o ITR 2T26 (ID 160721) traz ON 28.667.654.000 (x100). O próprio `antes` desmente isso: 2.396.615.874,40 = (286.676.540 + 2.866.765.400) × 0,76. A ON lida em outubro foi a certa, e só a PN errada entrou, como já dizia a tabela "Fora da lista". Com a ON x100, o `antes` seria cerca de 23,97 bilhões. Nenhum valor mudou: `antes`, `depois`, documento e sha256 são os mesmos.
- Falta conferir no PC qual ON o ITR 2T26 ID 160721 traz (ou de onde veio a ON de outubro). O novo `motivo` diz que isso não foi conferido.
- Falta também rodar o mês novo no PC com o registro completo e a base até 2026-11. O esperado são 6 correções `A:erro_provado:curadoria_mes_novo_20261207` e `erro_provado_ainda_nao_aplicavel` com 0 linhas. Se a saída de 07/12 já for a vigente, com 2026-10 e 2026-11 congelados, as 6 linhas só entram com a base refeita (decisão D1: correção de mês congelado só entra com a base refeita).
