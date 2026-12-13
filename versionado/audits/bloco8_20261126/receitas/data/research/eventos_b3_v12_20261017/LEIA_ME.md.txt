# Eventos corporativos da B3 das companhias novas da v12 (17/10/2026)

Fase 3 do [plano v12](../../audits/v12_20261016/PLANO_FASES_2_A_6.md). O script [coletar_eventos.py](coletar_eventos.py) usa `marketdata.sources.b3.listed_companies.collect_to_folder`, com a mesma regra das coletas das 277, das 58 e da v11:
- endpoint público `listedCompaniesProxy/CompanyCall`;
- nome de pregão pela COTAHIST (BDI da política v1);
- respostas guardadas com sha256 e 0,6 s entre consultas.

## Códigos

- **Coletados:** 57 códigos de quatro letras, dos candidatos das 56 e dos antecessores deles (BRIT da Brisanet). Nenhum coincide com coletas anteriores; o script confere isso.
- **Não consultados de novo:** AMBV, GETI e IMCH, das 3 antecessoras do D1. Esses três já estão na coleta das 277 ([eventos_b3_20261002](../eventos_b3_20261002)), e as séries B3 deles usam aqueles eventos.

## Resultado ([manifest.json](manifest.json))

- **Consultas:** 115, sem nova tentativa.
- **Eventos:** 951 em dinheiro e 8 em ações.
- **Emissores** ([emissores.parquet](emissores.parquet)):
  - 53 com o nome da COTAHIST igual ao do cadastro da B3;
  - 4 com o nome divergente: BHGR, CAFE, TMAR e UOLL. Nesses quatro, a identidade é conferida na série B3, provento a provento, e ali dá 100%.
