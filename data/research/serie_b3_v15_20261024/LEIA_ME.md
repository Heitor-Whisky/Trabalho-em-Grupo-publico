# Séries da B3 com os eventos documentados (v15)

As séries de retorno total da B3 dos 9 papéis com eventos documentados em [../eventos_documentados_v15_20261024](../eventos_documentados_v15_20261024/LEIA_ME.md) foram refeitas por [construir.py](construir.py).

## Como

- Cada origem é refeita pelo próprio construtor, importado sem mudança de regra:
  - [../serie_b3_20261002/construir.py](../serie_b3_20261002/construir.py);
  - [../serie_b3_v11_20261004/construir.py](../serie_b3_v11_20261004/construir.py), só para a BISA3.
- Os eventos documentados entram como registros no formato das respostas da B3, ao lado dos registros da B3:
  - em dinheiro: companhia, espécie, data com e valor por ação;
  - em ações: ISIN do pregão anterior, rótulo, fator e data com.
- **Conferência do método.** Rodado sem os eventos novos, o mesmo construtor reproduz as séries congeladas nas duas origens: mesmas linhas e valores, com diferença em ponto flutuante de no máximo 10⁻⁹, vinda da ordem da soma dos proventos.

## Resultado

- As 31 quebras que os eventos documentados explicam saem ([resolvidas.csv](resolvidas.csv)), e nenhuma quebra nova aparece:
  - BLUT3, BRPR3, FRAS4, JBSS3, LAME3, LAME4, LCAM3 e ZAMP3: 30 quebras;
  - BISA3: 1 quebra.
- O retorno diário nas datas resolvidas é moderado (|log| até 0,08), com uma exceção: a BLUT3 cai 44% no dia do grupamento de 100:1 (de R$ 0,08 para R$ 4,48; o esperado era cerca de R$ 8). O fator está documentado, e a variação é a do mercado num papel de centavos.
- `series_b3_formacao_v15.parquet`: as séries da formação v14 com as séries desses 9 símbolos substituídas. É o insumo `supplementary_prices` da formação v15.

Os parquets não são versionados. Os hashes estão em [manifest.json](manifest.json).
