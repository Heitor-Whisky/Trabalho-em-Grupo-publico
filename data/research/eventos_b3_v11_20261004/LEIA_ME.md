# Eventos corporativos da B3 das 32 companhias novas da v11 (04/10/2026)

São os proventos em dinheiro e os eventos em ações dos 35 códigos de emissor das 32 companhias novas. Os códigos vêm dos tickers dos candidatos e dos antecessores LVTC, MEGA e TRAD. Fase 4 do [plano v11](../../../docs/pesquisa/PLANO_V11.md).

## Método

O mesmo das coletas das [277](../eventos_b3_20261002/LEIA_ME.md) e das [58](../eventos_b3_recuperadas_20261003/LEIA_ME.md). O script [coletar_eventos.py](coletar_eventos.py) é uma cópia adaptada daquele, com a mesma regra de consulta, de nome e de paginação e o mesmo endpoint público da B3 (`listedCompaniesProxy/CompanyCall`). Só mudam as entradas:
- **Códigos:** vêm de [candidatos_novas_base.csv](../../audits/formacao_v11_20261004/candidatos/candidatos_novas_base.csv).
- **Nomes de pregão:** vêm da COTAHIST à vista local, com os BDI da política v1 (02, 05, 06, 07 e 08).
- **Sem sobreposição:** o script confere que nenhum código coincide com as coletas das 277 e das 58. Nada foi reaproveitado de coletas anteriores.

## Resultado ([manifest.json](manifest.json))

- **Registros:** 412 de proventos em dinheiro e 9 eventos em ações. As 71 respostas estão guardadas como vieram em `respostas/`, com sha256 no manifesto. Não houve nova tentativa nem limite de taxa.
- **Situação dos códigos:**
  - 30 com cadastro do mesmo emissor (`ok`).
  - 3 sem cadastro, consultados pelo nome da COTAHIST (`nome_cotahist`): LVTC, MEGA e TRAD. São os antecessores, e o nome é o mesmo do sucessor.
  - 2 com cadastro hoje de outro emissor (`nome_cotahist_emissor_divergente`), também consultados pelo nome da COTAHIST:
    - **BISA:** "BROOKFIELD", 0 registros;
    - **PTPA:** "EVORA", 166 registros de 1997 a 2016, ON e PN.
- **Identidade da PTPA:** verificada nas séries. Os 20 registros com pregão correspondente têm o fechamento anterior igual ao da COTAHIST; pela data com, são 6 de 6.
- **Sem proventos em dinheiro:** BISA, CLSA, DOTZ, IFCM, KRSA, MEGA, ONCO e SRNA.
- **Smiles:** a consulta "SMILES" (código SMLS) só devolve proventos com data com a partir de 04/12/2017. Nenhum provento da Smiles S.A. (SMLE3) entra.
- **Proventos em duplicidade:** os pares de códigos da mesma companhia (TRAD/ECOM, LVTC/WDCN) consultam o mesmo nome. Os registros repetidos são contados uma vez nas séries, como nas 277.

## Limitações

- A B3 não registra todos os eventos em ações: os grupamentos de BMTO3/BMTO4 (2015), TRAD3 (2024) e IFCM3 (2025) e a bonificação do PORT3 (2022). Nas séries, eles viram quebra de segmento.
- **Só na máquina local:** `respostas/`.
