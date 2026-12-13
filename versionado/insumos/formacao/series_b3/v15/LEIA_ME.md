# Séries da B3 com os eventos documentados (v15)

As séries de retorno total da B3 dos 10 papéis com eventos documentados em [../eventos_documentados_v15_20261024](../../../../research/eventos_documentados_v15_20261024/LEIA_ME.md) foram refeitas por [construir.py](construir.py).

## Como

- Cada origem é refeita pelo próprio construtor, importado sem mudança de regra:
  - [../serie_b3_20261002/construir.py](../../../../research/serie_b3_20261002/construir.py);
  - [../serie_b3_v11_20261004/construir.py](../../../../research/serie_b3_v11_20261004/construir.py), só para a BISA3;
  - [../serie_b3_v12_20261017/construir.py](../../../../research/serie_b3_v12_20261017/construir.py), só para a BRST3.
- **Origem v12 restaurada.** A limpeza 25ca24c tinha tirado o construtor da v12 e os insumos que ele lê. Eles voltaram do commit anterior (fc97ac4), com os bytes do git. Cada sha256 confere com o manifest congelado da v12.
  - Arquivos restaurados:
    - o construtor e o `quebras.csv` da origem;
    - `eventos_b3_v12_20261017/eventos_dinheiro.parquet` e `eventos_acoes.parquet`;
    - `round17/janelas_ticker_v12.csv`;
    - `formacao_v12_20261017/candidatos/candidatos_novas_base.csv`;
    - `formacao_v11_2_20261005/resultado/calendario.parquet`.
  - O `cotacoes.parquet` da v12, não versionado, sai do `build_quotes` do próprio construtor, a partir de `cotahist_vista_v11_20261004`. Ele tem de existir na pasta da origem antes da primeira rodada, porque `run` o copia antes do `main`; o mesmo vale para a v11.
  - Os bytes desse parquet diferem do manifest congelado (Polars mais novo), mas a série que sai dele é idêntica linha a linha à congelada.
- Os eventos documentados entram como registros no formato das respostas da B3, ao lado dos registros da B3:
  - em dinheiro: companhia, espécie, data com e valor por ação;
  - em ações: ISIN do pregão anterior, rótulo, fator e data com.
- **Conferência do método.** Rodado sem os eventos novos, o mesmo construtor reproduz as séries congeladas nas três origens.
  - São as mesmas linhas e valores, com diferença em ponto flutuante de no máximo 10⁻⁹.
  - A diferença vem da ordem da soma dos proventos: de uma rodada para outra, até 4·10⁻¹⁵ em poucas barras de papéis sem evento novo.

## Resultado

- As 34 quebras que os eventos documentados explicam saem ([resolvidas.csv](resolvidas.csv)), e nenhuma quebra nova aparece:
  - BLUT3, BRPR3, FRAS4, JBSS3, LAME3, LAME4, LCAM3 e ZAMP3: 32 quebras;
  - BISA3: 1 quebra;
  - BRST3: 1 quebra.
- O retorno diário nas datas resolvidas é moderado: |log| até 0,073 fora da BLUT3. Nos três eventos acrescentados em 24/10/2026:
  - FRAS4, 06/12/2011: +0,035;
  - FRAS4, 05/04/2013: +0,009;
  - BRST3, 07/01/2025: +0,065.
- A BLUT3, um papel de centavos, tem as três maiores variações, com os fatores documentados:
  - grupamento de 100:1 em 2014: −44% no dia (de R$ 0,08 para R$ 4,48; o esperado era cerca de R$ 8);
  - grupamento de 30:1 em 2018: −13%;
  - desdobramento de 2021: +9%.
- Ficam quebras sem documento:
  - FRAS4: as cinco de 2010–2011;
  - BRST3: a de 22/12/2025.
- `series_b3_formacao_v15.parquet`: as séries da formação v14 com as séries desses 10 símbolos substituídas. É o insumo `supplementary_prices` da formação v15.

Os parquets não são versionados. Os hashes estão em [manifest.json](manifest.json).
