# Documentos da correção de escala da v15.3 (07/12/2026)

Pendência 0o, etapa 6. O pesquisador escolheu "Baixar e registrar no PC" (07/12/2026): cada documento da correção de escala da v15.3 passa a ter zip e sha256 registrados. Nenhum valor muda. Esta pasta só registra; `erro_provado.csv` e os outros arquivos existentes ficaram como estavam.

## O que foi levantado

A correção está em `data/research/ff3_capitalizacao_v15_3_20261027/correcoes_capitalizacao_v15_3.csv`: 127 linhas, 11 companhias, todas da classe ON. Para cada linha procurei dois documentos.

- **Documento do mês:** o que o FF3 leu naquele mês. Vem da coluna `doc_ON` da linha `mensal` de `data/research/ff3_capitalizacao_v15_20261024/capitalizacao_documental_contemporanea.parquet`. As linhas `dezembro_formacao` não entram, porque a correção só mexeu nas mensais.
- **Documento de quebra:** o citado na `evidencia`. O script confere que ele é o mesmo que o FF3 leu no mês da quebra.
  - A Automob (027707) não tem quebra: a quantidade sobe 100 vezes e depois volta. Para ela, o papel é `volta`, e o documento é o lido em 2026-05, o FRE 157200.

Cada documento foi procurado no CSV principal de todos os zips de dados abertos da CVM que estão no PC: ITR, DFP e FRE. A quantidade de ações vem do mesmo zip:

- **ITR e DFP:** do `composicao_capital`, na linha com o mesmo CNPJ, `DT_REFER` e `VERSAO`.
- **FRE:** do `capital_social`, linha "Capital Integralizado". Quando há várias linhas assim, vale a de aprovação mais recente; o 103592, por exemplo, tem três.

Quando o mesmo documento aparece em vários zips, a escolha segue esta ordem:

1. a versão igual à que o FF3 leu;
2. depois, a safra de 24/11/2026 (`data/raw/safras/20261124`), para ITR e DFP;
3. ou o pacote do FRE baixado em 07/12/2026, para FRE.

A coluna `outros_zips_com_o_documento` conta os demais zips em que o documento aparece.

## Arquivos

- `levantar_documentos.py`: o script. Lê os zips só com `zipfile` e `csv`. Rodei assim, na raiz do repositório:
  `python -I -X utf8 data/audits/escala_v15_3_documentos_20261207/levantar_documentos.py --saida data/audits/escala_v15_3_documentos_20261207 data/raw data/research/round3/raw data/audits/capital_2011_2019_20261129/fontes C:/motor_execucoes/safra_20261031 C:/motor_execucoes/fre_capital_20261207`
- `documentos.csv`: uma linha por documento (38). As colunas são:
  - o que o FF3 leu: `tipo_ff3`, `versao_ff3`, `ref_ff3`, `pub_ff3` e `q_on_ff3`;
  - o que o pacote traz: `tipo_pacote`, `versao`, `dt_refer`, `dt_receb`, `qt_on`, `qt_total` e `qt_on_tesouraria`;
  - a escala: `escala_quantidade_no_pacote` e `escala_moeda`;
  - a origem: `zip` e `zip_sha256`;
  - o resultado: `situacao` e `causa`.
- `linhas.csv`: uma linha por linha da correção (127). Traz o documento do mês e o de quebra (ou volta), com a quantidade que cada um tem no pacote.

## Resultado

- **Documentos encontrados: 38 de 38, todos na versão que o FF3 leu.**
  - Por tipo: 17 ITR, 6 DFP, 5 FRE, 9 FRE NOVO e 1 FRE WEB.
  - Por papel: 27 documentos do mês, 10 de quebra e 1 de volta.
- **Nada precisou ser baixado para esta pasta.**
  - ITR e DFP já estavam na safra de 24/11.
  - Os FREs vieram do pacote baixado no mesmo dia pela etapa 4: `python -m marketdata atualizar fre-capital`, em `C:/motor_execucoes/fre_capital_20261207`.
  - Os pacotes FRE de 2010 a 2020 desse download têm o mesmo sha256 dos de `data/audits/capital_2011_2019_20261129/fontes`.
  - Por isso a pasta `C:/motor_execucoes/escala_v15_3_docs_20261207` não foi criada.
- **Quantidades:** em 37 documentos, a quantidade ON do pacote é igual à que o FF3 leu (razão 1,0). Nas 127 linhas, a quantidade do documento do mês é igual a `q_antes`.
- **Um documento sem quantidade:**
  - É o FRE 105300 da Enjoei (025259), de quebra, entregue em 31/05/2021 com versão 1 e categoria "FRE NOVO".
  - O pacote `fre_cia_aberta_2021.zip` o lista no índice com as 16 versões do FRE 2021, mas as tabelas de detalhe só trazem a última versão.
    - A última é a 16, ID 115750, entregue em 25/05/2022.
    - O mesmo acontece no FRE 2020, cujo detalhe só existe para a versão 16 (ID 104942).
  - Corroboração, sem substituir o 105300:
    - O FRE 2020 versão 16 (ID 104942, entregue em 28/05/2021, três dias antes do 105300) dá 197.855.783 ações ON integralizadas, por aprovação de 13/05/2021.
    - O FRE 2021 versão 16 (ID 115750) dá o mesmo número.
    - O FF3 leu 197.855.783 do 105300.
  - Não achei no PC o pacote de onde o FF3 tirou esse número, de quando a versão 1 ainda era a última.
  - O 105300 existe e tem sha256 do zip, mas a quantidade dele não se lê nos dados abertos de hoje. Isso toca a quebra das 6 linhas da Enjoei (2020-11 a 2021-04). Os documentos do mês dessas linhas estão todos no pacote e batem com `q_antes`.
- **Escala:** nenhum dos CSVs de quantidade tem coluna de escala, nem o `composicao_capital` do ITR/DFP nem o `capital_social` do FRE. Os pacotes só informam a escala das demonstrações (`ESCALA_MOEDA`).
  - Nos 23 ITR e DFP, `ESCALA_MOEDA` é `MIL`. São 22 documentos de nove companhias com fator 10^-3 e o ITR 152990 da Automob.
  - Na Nordon (009083), os documentos do mês são FREs (2086, 12295, 17080 e 26886). O pacote não traz nenhuma informação de escala, e a comparação é FRE contra FRE: 6.621.487 nos FREs de 2010 a 2013 contra 6.621.486.930 no FRE 46980 de 2015.
  - Nas nove companhias com ITR ou DFP, `MIL` combina com a quantidade publicada em milhares. O FRE seguinte traz cerca de 1000 vezes a quantidade do último ITR ou DFP:
    - Em sete, cai exatamente nos milhares publicados: arredondada em seis e truncada na 025046 (50.602.842 contra 50.602).
    - Em duas, a quantidade mudou entre os dois documentos: Enjoei (195.468 mil contra 197.855.783) e 025895 (64.329 mil contra 64.663.063).
    - A evidência da v15.3 já registra isso como nível com quebra, com preço contínuo.
  - Na Automob, o ITR 152990 traz 3.788.605.704 ações, 100 vezes o FRE 157200 (37.886.057). A escala `MIL` não explica esse fator.
- **Pasta de staging:** a evidência dos FREs de 2021 e de 2025 está só em `C:/motor_execucoes/fre_capital_20261207`. Os de 2010 a 2020 estão também em `data/audits/capital_2011_2019_20261129/fontes`. Essa pasta precisa ficar para que os sha256 registrados aqui continuem conferíveis.

## Outras conferências feitas no PC na mesma etapa (07/12/2026, commit b3b70243)

- **Reprodução de 03/12:** rodei `python -m marketdata atualizar capitalizacao capunica_repro_20261207` com a origem de 28/11, o esperado `capunica_20261203.json` e `--mes-cobertura 2026-10`, saída em `C:/motor_execucoes/capunica_repro_20261207`.
  - Igual ao gravado:
    - a tabela, célula a célula (64.391 × 174);
    - o CSV de correções, com sha256 `62469687…`;
    - `c_nao_testadas.csv` e `revisao_b_documento_seguinte.csv`;
    - o `log_marca.csv`, byte a byte.
  - O sha256 do parquet difere: `03b44e71…` contra `360f93d5…`.
    - Python 3.14.9 e polars 2.1.0, a mesma versão do contêiner.
    - A diferença está só no campo `created_by` do rodapé: `build <unknown>` no PC contra `build 7f902bd3…` no contêiner.
    - Os bytes de dados são idênticos (3.558.870). Trocando essa string e o prefixo de tamanho dela, o rodapé também fica idêntico.
- **Suíte:** `1 failed, 2027 passed, 28 warnings in 321.53s`.
  - A falha é o assert do sha256 do parquet em `test_reproduz_a_capitalizacao_unica_de_03_12`, pelo motivo acima.
  - `tests/test_reintegrate_panel.py` passou (4 de 4).
- **FRE e casos extremos:** `python -I -c "import marketdata"` funciona.
  - O download `fre-capital` trouxe os 17 pacotes de 2010 a 2026, com sha256 em `C:/motor_execucoes/fre_capital_20261207/fre_baixados.json`.
  - `-k casos_extremos` passou sem pular: as 760 linhas batem, sem coluna divergente.
  - O teste lê os FREs de `data/audits/capital_2011_2019_20261129/fontes`, não o download de hoje. Os pacotes de 2010 a 2020 dos dois lugares têm o mesmo sha256, então o resultado vale para os dois.
- **Brisanet, ITR 143189:**
  - Está em `data/raw/safras/20261124/itr/itr_cia_aberta_2024.zip`, sha256 `c2fb52cb213cf5fc09e75a47aec60fffe027e0e49ad630744861907842237189`.
  - No pacote: CD_CVM 027693, DT_REFER 2024-09-30, VERSAO 1, DT_RECEB 2024-11-13.
  - Também está nas safras de 04/11 (`28c0e841…`) e em `data/research/round3/raw` (`5082a00a…`), com a mesma versão e a mesma data.
