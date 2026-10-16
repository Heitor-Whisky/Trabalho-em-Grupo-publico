# E21 — Smiles S.A. original (CVM 023140) como companhia autônoma (revisão v11.2, 05/10/2026)

O tema documenta a identidade e os dados de mercado da **Smiles S.A. original** (CVM 023140, CNPJ 15.912.764/0001-20, SMLE3, ISIN BRSMLEACNOR1). É candidata a entrar como companhia autônoma. Ela **não** é juntada com a Smiles Fidelidade (CVM 024252, SMLS3), que já está no painel v11. O resumo e os itens estão em [resultado.json](resultado.json).

## 1. Identidade ([identidade.json](identidade.json))

| Campo | Smiles S.A. (023140) | Smiles Fidelidade (024252) |
|---|---|---|
| CNPJ | 15.912.764/0001-20 | 05.730.375/0001-20 |
| Constituição | 10/06/2012 | 22/01/2003 (Webjet Participações S.A.) |
| Registro na CVM | 25/04/2013, categoria A | 10/10/2017, categoria A |
| Cancelamento | 01/07/2017, elisão por incorporação | 01/09/2021, elisão por incorporação |
| Setor (cadastro) | Comércio (Atacado e Varejo), não financeiro | Comércio (Atacado e Varejo) |
| Ação | SMLE3, de 29/04/2013 a 20/10/2017 (1.113 pregões, BDI 02, NM) | SMLS3, desde 23/10/2017 |

Fonte: cadastro da CVM de 04/10/2026, guardado na E11 (sha256 em identidade.json).

**Reorganização de 2017:**
- **Quem incorporou quem:** a Webjet Participações S.A., renomeada Smiles Fidelidade S.A., incorporou a Smiles S.A. A Webjet era subsidiária integral da GOL Linhas Aéreas. O objetivo declarado era aproveitar os prejuízos fiscais do Grupo GOL.
- **Datas:**
  - 06/06/2017: RCA e fato relevante da proposta;
  - 09/06/2017: fato relevante da relação de troca;
  - 30/06/2017: AGE da Smiles S.A.;
  - 01/07/2017: AGE da incorporadora. É a data da eficácia, e a 023140 é extinta;
  - 03/08/2017: fim do prazo de retirada, sem nenhum exercício;
  - 27/09/2017: listagem da 024252 no Novo Mercado;
  - 10/10/2017: registro da 024252 na CVM;
  - 20/10/2017: último pregão do SMLE3;
  - 23/10/2017: primeiro pregão do SMLS3.
- **Troca de ações:**
  - 1 ON da Smiles Fidelidade por 1 ON da Smiles S.A.: 123.856.952 ações novas.
  - A relação foi fixada sem atribuir valor à Webjet. Antes da troca, a GOL ficou com 1 ação após um grupamento.
  - O recesso seria de R$ 3,17 (patrimônio contábil) ou R$ 9,346871381 (patrimônio a mercado) por ação. Ninguém o exerceu.
- **De 01/07 a 20/10/2017**, a 023140 já estava extinta. Mesmo assim, o SMLE3 seguiu negociado como "ações de emissão da Smiles", conforme o fato relevante de 18/10/2017. Esse PDF foi arquivado sob as duas companhias, com o mesmo sha256 (protocolos 583028 e 583029). O JCP com ex em 05/10/2017 foi declarado pela Smiles Fidelidade e pago aos titulares do SMLE3.

## 2. Documentos DFP/ITR e regra 5/5 ([documentos_cvm.csv](documentos_cvm.csv), [documentos_regra.json](documentos_regra.json))

São 21 documentos da 023140 nos ZIPs locais. A tabela traz tipo, data de referência, versão, ID_DOC, DT_RECEB, receita 3.01 e lucro 3.11 (individual e consolidado).
- **DFP:** 2012 a 2016, todas na versão 1.
- **ITR:** 16 documentos de 2013 a 2017, em 14 datas de referência. O 1T13 e o 2T17 têm duas versões; a versão 1 deles não tem linhas de DRE no dado aberto, e a versão 2 tem.

**Regra escrita:** 3.11 não nulo no exercício atual (ÚLTIMO), anos de 2011 a 2025.
- DFP 2012–2016: 5 anos. ITR 2013–2017: 5 anos. **A regra passa.**
- **Ressalva:** a DFP 2012 (id 26415) tem receita e lucro iguais a zero. O exercício vai de 10/06/2012 a 31/12/2012, com a companhia pré-operacional.
- Pela contagem estrita (lucro diferente de zero) seriam só 4 DFP, e a regra não passaria. **Decisão do usuário.**
- **Decisão (v11.3, auditoria da v11.2):** a DFP 2012 fica na contagem. Zero é valor observado, não ausência, e a regra não exige lucro positivo nem exercícios operacionais completos. Descrição correta: cinco DFP, a primeira de um exercício parcial e pré-operacional; não cinco anos completos de operação.

**Sobreposição com a 024252** ([sobreposicao_24252.csv](sobreposicao_24252.csv)):
- A DFP 2016 (id 69097) e os ITR 1T17 e 2T17 (ids 69098 e 69099) foram entregues em 13/10/2017.
- São as demonstrações próprias da Webjet antes da incorporação, com receita zero e prejuízo. Por exemplo, a DFP 2016 tem −18.892 mil, contra receita de 1.548.109 mil e lucro de 548.273 mil na DFP 2016 da 023140.
- **Não há dupla contagem:**
  - os emissores são distintos e os números também;
  - na base_principal v11.1, a BR_CVM_024252 tem 5 linhas, a primeira em 2019-12-31, e nenhuma nas formações de 2015-06-30 a 2017-06-30;
  - o SMLS3 começa em 23/10/2017.

## 3. Candidato ([candidato_smle3.csv](candidato_smle3.csv), [colisoes_candidato.json](colisoes_candidato.json))

- **Linha:** `BR_CVM_023140, SMLE3, BRSMLEACNOR1, ON, 2013-04-29, 2017-10-20, false, SMLE3.B3, (vazio), SMILES, fa42fc14…ba0e, b3_cotahist_total_return`.
- **instrument_id:** `candidate_instrument_id("BR_CVM_023140","SMLE3","BRSMLEACNOR1")`.
- **Colisões:** nenhuma com os 644 candidatos da v11.1 nem com as séries B3 existentes.
- **Descarte da v11:** a linha SMLE3 de descartados_v11.csv é um descarte sob a 024252 (ticker_de_outro_emissor), não um candidato.

## 4. Yahoo ([yahoo_SMLE3.json](yahoo_SMLE3.json))

Foi feita uma única consulta ao endpoint chart, com period1=0. Resposta: HTTP 404, "No data found, symbol may be delisted". **Não há série no Yahoo.** A fonte de preço é a série B3.

## 5. Proventos ([proventos_documentados.csv](proventos_documentados.csv)/.parquet, [proventos_conferencia.json](proventos_conferencia.json))

São 15 proventos em 14 datas ex, um para cada mudança do número de distribuição do SMLE3 na COTAHIST. **Nenhum falta.**
- **Por tipo:** 5 dividendos, 9 JCP e 1 restituição de capital: R$ 8,170105919 em 04/07/2014, a redução de capital de R$ 1 bilhão.
- **Esquema:** as 13 colunas dos eventos em dinheiro da B3 (lidas por `cash_events`) e, depois delas, as colunas de documentação: tipo, valor, data com e data ex, documento, protocolo, sha256 e fechamentos.
- **Origem do fechamento:** `closingPricePriorExDate` vem da COTAHIST, não da B3. Por isso a identidade pelo fechamento da B3 não se aplica, porque seria circular.
- **Conferências feitas:**
  - o valor aparece literalmente no texto;
  - o ex do documento é o pregão com a marca D, J ou R;
  - a data com fica entre o pregão anterior e o ex. Em 30/12/2016 não houve pregão.

| Data com | Data ex | Tipo | R$/ação | Marca | Documento |
|---|---|---|---|---|---|
| 08/08/2013 | 09/08/2013 | Dividendo + JCP | 0,1540984037 + 0,1496964426 | EDJ | Aviso de 08/08/2013 |
| 30/04/2014 | 02/05/2014 | Dividendo | 1,3124657076 | ED | Aviso de 30/04/2014 |
| 03/07/2014 | 04/07/2014 | Restituição de capital | 8,170105919 | ER | FR de 03/07/2014 |
| 22/12/2014 | 23/12/2014 | JCP | 0,263067100 | EJ | Aviso de 18/12/2014 |
| 17/04/2015 | 20/04/2015 | Dividendo | 1,935115208 | ED | Aviso de 17/04/2015 |
| 29/06/2015 | 30/06/2015 | JCP | 0,05741663 | EJ | Aviso de 29/06/2015 |
| 09/12/2015 | 10/12/2015 | JCP | 0,152283140 | EJ | Aviso de 08/12/2015 |
| 15/12/2015 | 16/12/2015 | JCP | 0,033535847 | EJ | Aviso de 14/12/2015 |
| 29/04/2016 | 02/05/2016 | Dividendo | 2,72114093 | ED | Aviso de 29/04/2016 |
| 30/09/2016 | 03/10/2016 | JCP | 0,152397249 | EJ | Aviso de 05/09/2016 |
| 30/12/2016 | 02/01/2017 | JCP | 0,030269443 | EJ | Aviso de 26/12/2016 |
| 17/03/2017 | 20/03/2017 | Dividendo | 4,186773376 | ED | Aviso de 21/03/2017, versão 3 |
| 30/06/2017 | 03/07/2017 | JCP | 0,118672651 | EJ | Aviso de 06/06/2017 |
| 04/10/2017 | 05/10/2017 | JCP (declarado pela 024252) | 0,074013382 | EJ | Aviso de 29/09/2017 |

## 6. Série e janelas

**Série** ([../../../../research/serie_b3_smiles_v11_2_20261005](../../../../research/serie_b3_smiles_v11_2_20261005/LEIA_ME.md)):
- 1.113 barras;
- 15 proventos ligados, todos no pregão ex do documento;
- 0 quebras, 0 mudanças de distribuição sem evento, 0 saltos.

**Janelas** ([janelas_candidatas.csv](janelas_candidatas.csv)): as 9 formações de 2015-06-30 a 2017-06-30 **não quebram**. As entradas e saídas são iguais às da auditoria independente.
- **Sem os proventos documentados**, 4 janelas quebrariam: 2015-09-30, 2016-03-31, 2016-09-30 e 2016-12-31.
- **A janela de 2017-06-30** vai de 03/07 a 02/10/2017 e fica inteira depois da extinção da 023140. A série não é afetada. **A inclusão dessa formação é decisão do usuário.**

## Reprodução (da raiz; PYTHONUTF8=1)

1. `baixar.py`: baixa uma fonte. Os índices IPE de 2013 a 2017 foram baixados por ele.
2. `extrair_ipe.py`: gera ipe_smiles.csv.
3. `baixar_lote.py`: baixa os 35 documentos do RAD/ENET.
4. `extrair_textos.py`: confere o sha256 e grava textos/.
5. `documentos.py`.
6. `yahoo_diagnostico.py`: uma consulta só; recusa repetir.
7. `proventos.py`.
8. `identidade_candidato.py`.
9. `data/research/serie_b3_smiles_v11_2_20261005/construir.py`.
10. `janelas.py`.
11. `gravar_resultado.py`.

[fontes.json](fontes.json) registra url, sha256, consultado_em (UTC) e data_disponibilidade (a Data_Entrega do IPE). [fontes_locais.json](fontes_locais.json) registra os insumos locais com sha256.
