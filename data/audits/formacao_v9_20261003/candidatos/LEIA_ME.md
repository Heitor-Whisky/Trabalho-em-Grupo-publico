# Candidatos de instrumento da formação v9: os da v8 mais os das 58 companhias recuperadas (03/10/2026)

Script: [preparar_candidatos_v9.py](preparar_candidatos_v9.py), em três passos (`base`, `renomeacoes`, `final`). Etapa 7c do [plano da base v9](../../../../docs/pesquisa/PLANO_BASE_V9_ADIADO.md).

A regra é a mesma das 277: [formação v6](../../formacao_v6_20261002/candidatos/preparar_candidatos.py) e [v8](../../formacao_v8_20261002/candidatos/preparar_candidatos_v8.py).

1. **Candidatos de base** (`candidatos_brutos_58.csv`, `descartados_58.csv`): saem de `normalize_candidates`, aplicada à aba Tickers com as janelas revisadas da [round14](../../../research/round14/LEIA_ME.md). As janelas trazem os pregões BDI 02, 05, 06, 07, 08 e 58 do mesmo ticker e ISIN. A cobertura (2011-01-03 a 2025-12-30) e a tolerância são as mesmas da v8.
   - São 127 janelas.
   - O GOLL54 (Gol, ISIN BRGOLLA01PR5, produto A01P) é descartado por não ser ação, pela mesma regra.
2. **Sucessões da aba** (`sucessores_propostos_58.csv`, `renomeacoes_validadas_58.csv`): 15 pares saem de `propose_successors`, com mesma companhia, mesma classe e até 10 dias corridos entre as janelas. Todos são aceitos, como as 53 sucessões da aba na v6.
   - **Evidência mecânica por par:** pregões entre o último negócio do antigo e o primeiro do novo (1 ou 2), salto de preço e CNPJ.
   - **Salto na junção:** LLIS3 → VSTE3 (Veste) tem ln 2,01, provavelmente um grupamento não registrado pela B3. Como nas 277 (ABEV3, RAIL3, TIET4), a série da B3 abre um segmento novo na junção.
   - **Contax:** a janela de 2025 do CTAX3 (Contax volta a negociar depois do LIQO3) fica como candidato separado, fora da fusão CTAX3 → LIQO3, que a apagaria.
   - **Resultado:** 110 candidatos das 58 companhias, sendo 15 com antecessor, 45 com fim aberto e 54 censurados à esquerda.
3. **Renomeações pelo Yahoo** (`renomeacoes_propostas_58.csv`): a regra da v6 procura no Yahoo os tickers negociados em 2025 sem série, primeiro pelo ISIN e depois pelo nome. Três estão nessa situação: GOLL4, RNEW11 e AZUL4.
   - Nenhuma busca pelo ISIN achou outro símbolo, e por isso nenhuma renomeação foi aceita.
   - As buscas pelo nome acharam RNEW11 → RNEW3, que já é candidato, e AZUL4 → AZUL3 (ações ON da Azul depois do Chapter 11, em 2026). Ambas mudam de classe e ficam para decisão do pesquisador. O efeito seria, no máximo, as datas de 2026 da Azul.
4. **Fonte de preço** (passo `final`, pela regra da v8): Yahoo quando o símbolo `.SA` tem barras na [coleta do Yahoo](../../../research/precos_yahoo_20261003/LEIA_ME.md); senão, a série `<ticker>.B3` das [séries da B3 das recuperadas](../../../research/serie_b3_recuperadas_20261003/LEIA_ME.md).
   - **Por fonte:** 64 candidatos usam o Yahoo e 46 a B3 (42 símbolos). Nenhum fica sem série.
   - **Saídas:**
     - `candidatos.csv`: os 500 candidatos da v8, byte a byte, seguidos dos 110 novos.
     - `series_b3_sem_yahoo.parquet`: os símbolos da v8 sem alteração, seguidos dos 42 novos, com as mesmas 16 colunas.
   - **Proveniência:** como a formação grava o sha256 do arquivo suplementar inteiro em cada barra B3, o hash de proveniência das linhas B3 das 277 muda na formação v9, mas os valores não mudam.
