# Proventos e eventos em ações da B3 (02 e 03/10/2026)

São eventos corporativos dos 328 códigos de emissor (as quatro letras dos tickers candidatos e de seus antecessores), coletados das consultas públicas do site de empresas listadas da B3. É insumo das séries de retorno total em [../serie_b3_20261002](../serie_b3_20261002/LEIA_ME.md).

## Consultas

As duas consultas usadas são:
- **`GetListedSupplementCompany {issuingCompany}`:** cadastro do emissor (nome de pregão, código CVM) e eventos em ações (desdobramento, grupamento, bonificação, cisão etc.), com fator, data com e ISIN. A lista não é completa: há eventos que a B3 não registra e que a série de retorno total trata pelas marcas ex da COTAHIST.
- **`GetListedCashDividends {tradingName, página}`:** proventos em dinheiro (dividendo, JCP, rendimento, restituição de capital) por espécie. Traz valor, data com e o fechamento anterior à data ex, inclusive de quem saiu da bolsa.

## Nome usado na consulta de proventos

Os status estão em `emissores.parquet`.

| Situação | Nome consultado | Status | Códigos |
|---|---|---|---:|
| Cadastro da B3 do mesmo emissor (código CVM igual ao da companhia, ou nome igual a um dos nomes do código na COTAHIST, como nas sucessões AMBV → ABEV) | nome do cadastro | `ok` | 274 |
| Código sem cadastro na B3 (saída da bolsa ou mudança de código) | último nome de pregão do código na COTAHIST | `nome_cotahist` | 51 |
| Código hoje cadastrado para outro emissor (EMBR → "EMBRAST", JBSS → "JBS N.V.", TRPL → "FII TRPL"); os eventos em ações desse cadastro são descartados | último nome de pregão na COTAHIST | `nome_cotahist_emissor_divergente` | 3 |

**Nomes com barra.** O nome é consultado sem a barra, porque com "S/A" a consulta não devolve nenhum registro. Exemplo: "AMBEV S/A" devolveu 0 registros (02/10/2026) e "AMBEV SA", 40 (03/10/2026).

**Primeira coleta incompleta (02/10/2026).** A primeira coleta usava os nomes com barra e os cadastros de outro emissor. Por isso faltavam todos os proventos de 11 códigos: Ambev, Cury, Embpar, Klabin, IMC, Ourofino, TIM Participações (TIMP e TCSL), Embraer, JBS S.A. e Transmissão Paulista. A Ybyrá também foi consultada de novo, sem a barra, e não tem registros. As respostas daquela coleta continuam em `respostas/`. As novas consultas ficam em `cash_<código>_<nome>_<página>.json`, e a lista das trocas está em [manifest.json](manifest.json) (`query_name_changed_from_first_collection`).

## Coleta

- As respostas ficam como vieram em `respostas/`, com sha256 em [manifest.json](manifest.json).
- Há 0,6 s de intervalo entre consultas, e a coleta retoma sem repetir respostas já salvas.
- Script: [coletar_eventos.py](coletar_eventos.py).

## Tabelas

- `emissores.parquet`: código, companhia, cadastro da B3, nome consultado e status.
- `eventos_dinheiro.parquet`: 18.502 registros brutos.
- `eventos_acoes.parquet`: 623 registros brutos.

## O que foi conferido

**Valores sem ajuste, do mesmo emissor.** Para cada código, o fechamento anterior à data ex informado pela B3 foi comparado com o fechamento bruto da COTAHIST no mesmo dia e espécie. Nos 7.933 registros com pregão correspondente, os dois são iguais ([identidade_emissores.csv](../serie_b3_20261002/identidade_emissores.csv)). Isso confirma que os valores são da própria companhia e não têm ajuste. O valor é por `quotedPerShares` ações.

**Fatores dos eventos em ações**, calibrados pelos saltos de preço da COTAHIST:
- desdobramento e bonificação: novas ações por ação antiga = 1 + fator/100;
- grupamento: novas ações por ação antiga = fator.

**Repetições.** A B3 lista alguns proventos duas vezes, com valor, data com e aprovação idênticos. Podem ser repetição da fonte ou parcelas com datas de pagamento diferentes, que a consulta não informa. A série conta cada um uma vez.

**Lacunas.** A lista de eventos em ações é incompleta. Exemplos: o desdobramento da MGLU3 em 2017 e o grupamento da GFSA3 em 2017 não aparecem; a série os trata pelas marcas ex da COTAHIST. A troca de ações AMBV → ABEV em 2013 é tratada na junção da linhagem. Para alguns emissores a lista de proventos em dinheiro também é incompleta: a JBS S.A. tem só 10 registros. Os pregões com marca ex de provento sem valor registrado interrompem a série.
