# Mudanças da versão 2.24 do FF3

A 2.24 é a cópia da 2.23 (`scripts` e `fontes`, sem dados, saídas, logs e variantes; `fontes/integridade_inicial.json` não foi copiado porque a e00 o grava de novo) com documentos e preços até 30/11/2026. Nada em `ff3_v2`, `ff3_v2_23` ou nas versões anteriores foi alterado: elas só são lidas.

Mudou só:
1. **Versão:** `versao.py` (ROTULO 2.24, ROTULO_ANT 2.23, pacote novo `ff3_v3_11`, porque o eP1 espelha o pacote numa pasta própria e a e00 trata o `ff3_v3_10` como congelado).
2. **Caminhos dos insumos** (`comum.py` da 2.24 e da camada): o corte em 30/11/2026 fica nas cópias em `ff3_v2_24/insumos_corte_20261130` (`registro_corte.json` lá dentro). Elas foram feitas em `C:/motor_execucoes/ff3_v2_24_insumos_20261207` e copiadas byte a byte para a pasta da versão (1.579 arquivos, sha256 conferidos) depois que a primeira tentativa do `run_all` parou no e00: a integridade inventaria cada pasta de insumo pelo caminho relativo à pasta do Mestrado, e uma pasta fora dela dá erro. A camada foi refeita com o caminho novo e saiu idêntica (30 parquets).
3. **Corte:** as duas datas finais escritas no código (`e02` linha 1320, `cortes_mensais` até 30/11/2026; `e04` linha 850).
4. **Camada de dados própria** (`camada_dados/`, cópia de `ff3_v2/scripts`): caminhos, e 31 desempates de ordem (abaixo), autorizados pelo pesquisador em 07/12/2026 ("Corrigir e fixar desempates").
5. **Lógica, uma linha:** a D52 (capa defasada) aceita FRE como documento confirmador, decisão do pesquisador em 07/12/2026 (seção própria abaixo).
6. **Leitura do relatório, uma linha:** o `e15_relatorio.py` lê da versão anterior `disponibilidade_temporal` (nome da 2.23, D66) no lugar de `disponibilidade_historica` (nome da 2.22). Só a leitura do relatório; nenhum número da base muda (seção própria abaixo).
7. **Insumo, uma linha de evento:** o grupamento da FASA registrado pela B3 (1/37, com até 19/11/2026) entra na cópia cortada da coleta de 07/12, pelo mesmo caminho dos outros eventos da B3; nenhum código mudou (seção própria abaixo).

## Insumos e substituições

| insumo | 2.23 (13/10/2026) | 2.24 | motivo |
|---|---|---|---|
| ITR/DFP 2020-2026 | `data/raw/cvm` e round3 | safra `data/raw/safras/20261207`, cópia cortada (versões com DT_RECEB ≤ 30/11/2026) | documentos novos até 30/11; saíram 6 versões do ITR 2026 entregues de 01 a 04/12 |
| ITR/DFP 2010-2019 | `data/raw/cvm` e round3 | os mesmos | não mudam |
| FRE 2010-2026 | `cotacoes_v11_1/fontes/fre` + E12 | `C:/motor_execucoes/fre_capital_20261207`, cópia cortada | E12 foi apagado em 24/10; saíram 56 versões do FRE 2026 entregues de 01 a 04/12. A CVM guarda só a última versão de cada FRE: as versões que a 2.23 leu e foram substituídas não existem mais |
| COTAHIST à vista 2010-2025 | `cotahist_vista_v11_20261004/anos` | cópia byte a byte | — |
| COTAHIST à vista 2026 | idem (até 01/10/2026) | `cotahist_b3_20261207`, cortada em 30/11/2026 (324.223 linhas) | preços novos |
| COTAHIST zip 2026 (eB2) | `data/raw/b3/cotahist` | zip de 07/12 com os pregões ≤ 20261130 | o eB2 confere o zip com o parquet à vista |
| eventos B3 | 4 coletas de out/2026 | as mesmas (restauradas do git) + coleta de 07/12/2026 cortada em 30/11, mais o complemento de 07/12 (FASA e 7 códigos faltantes, seção própria) | eventos de out-nov; a coleta nova repete as antigas sem dupla contagem (conferido) |
| E08, E19, censo 486, candidatos v11.1, decisões de retorno | `data/audits/...`, `data/research/...` | restaurados do git (commit anterior a 25ca24c4) em `restaurados_git_25ca24c4`, 446/446 sha256 iguais ao manifest | apagados na limpeza de 24/10/2026 |
| cadastro CVM | `cad_cia_aberta_20261004.csv` (apagado, fora do git) | `data/raw/safras/20261124/cad/cad_cia_aberta.csv` | último retrato antes do corte; 5 situações e 1 cancelamento (RDNI3, 11/11) diferem |
| cadastro da v1 (`ticker_na_v1`) | `cotacoes_v11_1/dados/cadastro.parquet` (apagado em 09/10) | os 525 tickers com `ticker_na_v1` de `ff3_v2/dados/cadastro.parquet` | a marca sai igual; a 2.23 não a usa |
| camada de dados (`V2_DADOS`) | `ff3_v2/dados` (out/2026) | `ff3_v2_24/camada_dados/dados`, v2_01, v2_03-v2_07 refeitos; NEFIN copiado de `ff3_v2/dados` (não depende do corte) | dados até 30/11 |
| IPE | `ff3_v2_1/fontes/ipe` (até 06/10) | o mesmo | não há coleta nova: IPE de out-nov fica de fora (limite) |
| suplementos B3 (quantidade atual) | coletas de out/2026 | + retrato de 07/12/2026, que não tem data para cortar | limite |

## Linha em UTF-8 no COTAHIST 2026 (decisão do pesquisador, 07/12/2026: "Regravar a linha em latin1")

O zip oficial `COTAHIST_A2026.ZIP` da B3 (baixado em 07/12/2026, sha256 `3a15b9bb…`) tem uma linha de detalhe gravada em UTF-8 num arquivo latin1: linha 2.085.356 do original (2.083.859 da cópia cortada), pregão 22/10/2026, mercado 017, FR0T5L, "FROTA OCEÂNI", ISIN BRFR0TACNPA9. O "Â" ocupa 2 bytes (C3 82) e a linha fica com 246 bytes; o parser do marketdata exige 245 e parou o eB2. Regra: uma linha de detalhe que, lida como UTF-8, tem 245 caracteres é regravada em latin1 como o resto do arquivo e registrada; qualquer outro desvio para a rodada. Só a cópia cortada da 2.24 mudou (C3 82 → C2; zip `5ad0cdf3…` → `55576485…`); o zip da B3 em `data/research` continua com `3a15b9bb…`. A contagem e a numeração das linhas não mudam; o emissor FR0T não está na amostra. Bytes antes e depois, sha256 da linha e do zip em `insumos_corte_20261130/registro_corte.json` (`cotahist.zip_2026.regravacao_latin1`). Os zips de 2010 a 2025 não têm linha fora do tamanho.

A tentativa anterior do `run_all` (e00 e eB1 completos, eB2 parado) foi movida, sem apagar, para `C:/motor_execucoes/ff3_v2_24_tentativa_eB2_20261207`, e a rodada recomeçou com as pastas de saída vazias.

## Desempates de ordem na camada (31)

O passo v2_06 da camada saía diferente a cada rodada com os mesmos insumos (cerca de 75 mil linhas diárias de tesouraria). A causa principal: o casamento por data (`join_asof`) da tesouraria supõe as posições em ordem de data, e o `unique()` anterior as embaralhava, então uma posição podia ser corrigida por um evento posterior a ela (AALR3: tesouraria de 2017 a 2024 dividida por 1,288, a razão de um evento de 27/03/2025). As outras 30 trocas são da mesma natureza: empates e linhas repetidas resolvidos pela ordem interna do polars (`keep='any'`, ordenação instável antes de `keep='first'`/`'last'`, ordem de grupos). O padrão adotado é `sort(pl.all())` seguido da ordenação original com `maintain_order=True`: o empate passa a ser resolvido pela ordem de todas as colunas, sempre a mesma; a regra que se aplica não muda. Cada troca, com arquivo, linha, antes, depois e motivo, está em `camada_dados/trocas_de_ordem.json` e no diff abaixo.

Conferência: a camada rodou 5 vezes (3 em cópias de rascunho, 1 na pasta e 1 na pasta depois da mudança do caminho dos insumos) e os 30 parquets saíram com sha256 iguais nas 5.

## D52 aceita FRE como documento confirmador (decisão do pesquisador, 07/12/2026: "Qualquer documento, FRE incluso")

A rodada com o código da 2.23 parou no e10 (requisito obrigatório H27, 1 de 9 candidatas): BR_CVM_019100 ON, ITR 162726 (3T26, balanço 30/09/2026, entregue 16/11/2026) com 26.710.356 ações na capa, a quantidade de antes do grupamento com desdobramento de 31/07/2026 (razão composta 0,3); o FRE 162185 (09/11/2026) informa 8.013.000 = 26.710.356 × 0,3. O controle H27 aceita qualquer documento seguinte como confirmação; o motor (e02, D52) só aceitava ITR/DFP, e o próximo ITR/DFP da companhia é a DFP 2026 (2027). Regra nova, igual para todas as companhias: a capa pós-evento é defasada quando o documento seguinte, ITR, DFP **ou FRE**, confirma a quantidade de depois do evento (demais condições da D52 iguais: até 400 dias, sem evento nem aumento/redução do FRE no intervalo, 1%). Uma linha em `e02_documentos_acoes.py` (649-650 na 2.24): antes `z["tipo_doc"] in ("ITR", "DFP")`, depois `z["tipo_doc"] in ("ITR", "DFP", "FRE")`, mais um comentário.

Data de entrega: a D52 sempre usou o documento seguinte sem olhar a data de entrega dele, porque é evidência posterior por definição. Por isso só vale nas execuções retrospectivas (`_D49_ATIVA`: fora da contemporânea e da sensibilidade só documentadas), a base `pre_evento_capa_defasada` está em `comum.BASES_EVIDENCIA_POSTERIOR` (posição marcada como decidida por documento posterior) e o H29 confere que a contemporânea não tem documento nem âncora na base D52. A mudança não cria olhar adiante novo: só amplia o tipo do documento confirmador dentro da mesma regra retrospectiva.

A rodada que parou no e10 foi movida, sem apagar, para `C:/motor_execucoes/ff3_v2_24_rodada_antes_fre_20261207` (dados, logs, variantes, saida, manifest.json, fontes/integridade_inicial.json), e a 2.24 rodou de novo do zero. Classificações e meses de capitalização que mudaram contra ela: `classificacoes_que_mudaram_d52_fre.csv` e `capitalizacao_mensal_que_mudou_d52_fre.csv` na pasta de auditoria.

## Leitura da versão anterior no e15 (só relatório)

O `e15_relatorio.py` foi escrito para a 2.23 comparar-se com a 2.22 e lia do painel anterior a coluna `disponibilidade_historica`; na 2.23 ela passou a `disponibilidade_temporal` (D66), com as mesmas classes e contagens (comprovação contemporânea 38.440, reconstrução retrospectiva 2.038), e o e15 da 2.24 parou com `ColumnNotFoundError`. Linha 50-52 da 2.24: antes `LA("ff3_painel_acoes", columns=[..., "disponibilidade_historica", ...])`; depois `LA("ff3_painel_acoes", columns=[..., "disponibilidade_temporal", ...]).rename({"disponibilidade_temporal": "disponibilidade_historica"})`, mais um comentário. As tabelas de transição do relatório passam a comparar a 2.23 com a 2.24. Limite: o texto fixo do `RELATORIO_V2_24.md` ainda descreve as declarações D65-D70 da 2.23; o resumo da 2.24 está no LEIA_ME da pasta de auditoria (`data/audits/ff3_v2_24_20261207/LEIA_ME.md` do projeto). O run_all foi retomado do e15 (e15, eP1, e98, e99, todos com código 0).

Os scripts da 2.24 (e00 a eP1) não foram mudados além de caminhos, versão, corte, a linha da D52 e a leitura do e15: a 2.23 já tinha sido rodada duas vezes do zero com conteúdo idêntico em todas as saídas (`ff3_v2_23/REPRODUCAO_V2_23.md`), com diferenças só de ordem física das linhas e metadados de xlsx.

## Grupamento da FASA pela B3 (decisão de 07/12/2026: eventos da B3 com razão exata entram pelo caminho normal)

A coleta de eventos da B3 de 07/12 (`data/research/eventos_b3_20261207`) monta a lista de códigos a partir da série de referência da formação v17 (`marketdata/live/market_sources.py`, linhas 33, 45-57 e 144-159). A FASA (BR_CVM_015423) foi consultada só pelo código antigo ATOM, com suplemento vazio, e 7 códigos negociados em 2026 ficaram de fora (FICT, EQMA, MRSA, PASS, OBTC, RIOS, EGGY). Por isso a 2.24 não tinha o grupamento de FASA3 que a COTAHIST marca em 24/11/2026 (ESPECI `ON  EG`, DISMES 100 para 101), e o valor de mercado de 2026-11 saía 37 vezes maior (R$ 252,2 mi).

Coletas complementares de 07/12, com o coletor do projeto, em pastas próprias, lidas com `python -I`: `eventos_b3_fasa_20261207` (código FASA: GRUPAMENTO, fator 0,02702702702 = 1/37, aprovado em 20/10/2026, último dia com 19/11/2026, ISIN BRFASAACNOR6; o cadastro da B3 traz 1.185.465 ON = 43.862.205 / 37) e `eventos_b3_faltantes_20261207` (os 7 códigos: nenhum evento de ações; FICT sem suplemento). O sha256 de cada resposta está no manifest de cada pasta.

Entrada: a linha da FASA foi acrescentada a `insumos_corte_20261130/eventos_b3_20261207_cortado/eventos_acoes.parquet` (755 para 756 linhas; sha256 `9c488b66…` para `03af5688…`). O arquivo anterior está guardado em `C:/motor_execucoes/ff3_v2_24_insumos_20261207/eventos_b3_antes_complemento`, e o `registro_corte.json` da pasta registra as coletas, os sha256 e a linha (`complemento_20261207`). Nenhum código mudou: a camada lê essa pasta (`camada_dados/scripts/comum.py`, `EVENTOS_B`). O suplemento da coleta de 24/10 (43.862.205 ON, em `eventos_b3_fictor_v11_20261004`) continua sendo a quantidade atual da B3 para a FASA; a camada já o marca como `defasagem_de_base_ignorada` em `conferencia_ancoras`.

Efeito: a camada, refeita duas vezes com sha256 iguais, muda só na FASA (o evento em `eventos`/`eventos_aplicados` com data ex 23/11, ações de 23/11 em diante e o mktcap de 2026-11). A 2.24 rodou de novo do zero (125 passos com código 0, e10 com todos os requisitos obrigatórios atendidos, pytest 33). Mudou só 2026-11: na capitalização, a linha mensal da FASA nas quatro saídas (1.185.465 ações, R$ 6,82 mi, `n_eventos_ON` 1); o retorno de novembro da FASA, antes nulo (`evento_acoes_comprovado_sem_razao`), passa a -46,4%; e, por ele, o retorno da carteira S/L, os fatores SMB e HML de 2026-11 e as tabelas que os repetem. Nenhuma classificação de documento mudou. A rodada anterior foi movida, sem apagar, para `C:/motor_execucoes/ff3_v2_24_rodada_antes_fasa_20261207`; comparação em `capitalizacao_mensal_que_mudou_fasa_b3.csv` e `resumo_fasa_b3.json` na pasta de auditoria.

## Diferenças exatas (diff unificado contra a origem)

Origem: `ff3_v2_23` para `scripts`/`fontes`; `ff3_v2/scripts` para `camada_dados/scripts`. Arquivos não listados são idênticos byte a byte.

### ff3_v2_24\scripts\comum.py

sha256 origem d402e8de31f9d88057bf226fd45704ca3172dd9aafd858fd5366f8ea0c0a0c82  
sha256 2.24 215e4fb20a489b4575362298981cc390a221b558338087ec7fb0dcb3b0b10b58

```diff
--- ff3_v2_23\scripts\comum.py
+++ ff3_v2_24\scripts\comum.py
@@ -55,0 +56,5 @@
+# v2.24: camada de dados própria (cópia dos scripts de ff3_v2 em camada_dados/scripts, insumos cortados em 30/11/2026); ff3_v2/dados fica como está (a v2.23 o lê)
+V2_DADOS = BASE / "camada_dados" / "dados"
+# v2.24: insumos cortados em 30/11/2026 e insumos apagados em 24/10/2026 restaurados do git do projeto (commit anterior a 25ca24c4); cópia byte a byte de C:/motor_execucoes/ff3_v2_24_insumos_20261207 dentro da pasta da versão, porque o e00 inventaria os insumos pelo caminho relativo à pasta do Mestrado
+INSUMOS_V224 = BASE / "insumos_corte_20261130"
+RESTAURADOS_V224 = INSUMOS_V224 / "restaurados_git_25ca24c4"
@@ -114,3 +119,3 @@
-COTAHIST = PROJ / "data/research/cotahist_vista_v11_20261004/anos"
-E08 = PROJ / "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa"
-E19 = PROJ / "data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos"
+COTAHIST = INSUMOS_V224 / "cotahist_vista_anos"                     # v2.24: 2010-2025 iguais a cotahist_vista_v11_20261004/anos; 2026 até 30/11/2026
+E08 = RESTAURADOS_V224 / "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa"
+E19 = RESTAURADOS_V224 / "data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos"
@@ -118 +123,2 @@
-COTAHIST_ZIPS = sorted(list((PROJ / "data/research/round3/raw").glob("COTAHIST_A*.ZIP")) + list((PROJ / "data/raw/b3/cotahist").glob("COTAHIST_A*.ZIP")), key=lambda p: p.name)
+COTAHIST_ZIPS = sorted(list((PROJ / "data/research/round3/raw").glob("COTAHIST_A*.ZIP")) + [p for p in (PROJ / "data/raw/b3/cotahist").glob("COTAHIST_A*.ZIP") if p.name != "COTAHIST_A2026.ZIP"]
+                       + [INSUMOS_V224 / "cotahist_zip" / "COTAHIST_A2026.ZIP"], key=lambda p: p.name)      # v2.24: 2026 até 30/11/2026
@@ -122 +128,2 @@
-EVENTOS_B = [PROJ / "data/research" / d for d in ("eventos_b3_20261002", "eventos_b3_recuperadas_20261003", "eventos_b3_v11_20261004", "eventos_b3_fictor_v11_20261004")]
+EVENTOS_B = [RESTAURADOS_V224 / "data/research" / d for d in ("eventos_b3_20261002", "eventos_b3_recuperadas_20261003", "eventos_b3_v11_20261004", "eventos_b3_fictor_v11_20261004")] \
+    + [INSUMOS_V224 / "eventos_b3_20261207_cortado"]                 # v2.24: coleta da B3 de 07/12/2026 (eventos até 30/11/2026)
```

### ff3_v2_24\scripts\e02_documentos_acoes.py

sha256 origem 605f95b6c7c4c1d3f37620694290e11bafeaf373a27a6ded46be12e53f8897dd  
sha256 2.24 754c41a9f85b2c1692eb750a8f1ff789bf3058c193473230867001cb68b41fa5

```diff
--- ff3_v2_23\scripts\e02_documentos_acoes.py
+++ ff3_v2_24\scripts\e02_documentos_acoes.py
@@ -649 +649,2 @@
-                            seg_ = [z for z in docs[i + 1:] if z["tipo_doc"] in ("ITR", "DFP") and x["data_ref"] < z["data_ref"] <= x["data_ref"] + _td52(days=400) and z["emitidas"] and z["emitidas"] > 0
+                            # v2.24 (decisão do pesquisador, 07/12/2026): o documento seguinte que confirma a capa defasada pode ser ITR, DFP ou FRE, como no controle H27
+                            seg_ = [z for z in docs[i + 1:] if z["tipo_doc"] in ("ITR", "DFP", "FRE") and x["data_ref"] < z["data_ref"] <= x["data_ref"] + _td52(days=400) and z["emitidas"] and z["emitidas"] > 0
@@ -772 +773 @@
-    pastas = [V1 / "fontes/fre", PROJ / "data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/fontes"]
+    pastas = [__import__("comum").INSUMOS_V224 / "fre"]       # v2.24: FRE 2010-2026 baixados em 07/12/2026 (fre_capital_20261207), versões com DT_RECEB até 30/11/2026
@@ -1320 +1321 @@
-            cortes = cortes_mensais(_d(2009, 1, 1), _d(2026, 10, 31))
+            cortes = cortes_mensais(_d(2009, 1, 1), _d(2026, 11, 30))      # v2.24: corte em 30/11/2026
```

### ff3_v2_24\scripts\e04_capitalizacao.py

sha256 origem a1e6bb87dd786ac5b9e45da57b7a64a1250f2c8635c241b44a31ccb3db7f759f  
sha256 2.24 73f9e659cc48ac4a055ddbff2235e826494bc65d3423a951b74ad7d982f04b44

```diff
--- ff3_v2_23\scripts\e04_capitalizacao.py
+++ ff3_v2_24\scripts\e04_capitalizacao.py
@@ -850 +850 @@
-            if d.month == 12 and date(d.year + 1, 6, 30) <= date(2026, 10, 31):
+            if d.month == 12 and date(d.year + 1, 6, 30) <= date(2026, 11, 30):      # v2.24: corte em 30/11/2026
```

### ff3_v2_24\scripts\e15_relatorio.py

sha256 origem 90aec335fd03efce07a329275d9f5d843c18358f2925634580ac55a2d00112c8  
sha256 2.24 e0b30a7acc7ff907d097331def372959f29f38de9f3734f2801655dedb7d4913

```diff
--- ff3_v2_23\scripts\e15_relatorio.py
+++ ff3_v2_24\scripts\e15_relatorio.py
@@ -50,2 +50,3 @@
-        pa_ = LA("ff3_painel_acoes", columns=kp + ["portfolio_principal", "w", "peso_totalmente_valido", "disponibilidade_historica", "peso_com_disponibilidade_historica_comprovada",
-                                                  "sem_tesouraria_publicada"]).filter(janela)
+        # v2.24: na 2.23 a coluna "disponibilidade_historica" da 2.22 passou a "disponibilidade_temporal" (D66); só a leitura do relatório muda
+        pa_ = LA("ff3_painel_acoes", columns=kp + ["portfolio_principal", "w", "peso_totalmente_valido", "disponibilidade_temporal", "peso_com_disponibilidade_historica_comprovada",
+                                                  "sem_tesouraria_publicada"]).rename({"disponibilidade_temporal": "disponibilidade_historica"}).filter(janela)
```

### ff3_v2_24\scripts\versao.py

sha256 origem d5719d59114b80be891f5d280e53794a28b2d26abb4776bf39129341d496c04b  
sha256 2.24 f41ec9b2e12a8a505fefd41d716dca5dc1517f45187b6d7e5608dc33c561676f

```diff
--- ff3_v2_23\scripts\versao.py
+++ ff3_v2_24\scripts\versao.py
@@ -6,3 +6,3 @@
-ROTULO = "2.23"          # versão desta pasta
-ROTULO_ANT = "2.22"       # versão anterior (comparações por chave, decomposição, integridade)
-PACOTE = "ff3_v3_10"      # v2.23: pacote acadêmico gerado por esta versão (os anteriores ficam congelados no e00)
+ROTULO = "2.24"          # versão desta pasta
+ROTULO_ANT = "2.23"       # versão anterior (comparações por chave, decomposição, integridade)
+PACOTE = "ff3_v3_11"      # v2.24: pacote acadêmico gerado por esta versão (os anteriores ficam congelados no e00)
```

### ff3_v2_24\fontes\integridade_inicial.json

gravado pela e00 em cada rodada (inventário dos insumos); sem diff de texto.  
sha256 origem 3a2db8c19824d72355693923a0da5460738275d7474edd4a5bc86106a2ad0ee0  
sha256 2.24 ee1bcfea800c62302137deaf87a642cf3ddd6e04291b407a07f32d7cfb4aa6df

### ff3_v2_24\fontes\recuperacoes_v25\aplicar\saidas_sem_evento_v29.csv

regravado pelo eA5_recuperacoes em cada rodada; sem diff de texto.  
sha256 origem e4c70e96c6daa6b84a35a6d1cd80a74a068a5faa0283e278ff7979548b1196d7  
sha256 2.24 772736d291fc18f5f23b23f35f12bcc515041e75e8171743cd745c7bcd08bd1c

### ff3_v2_24\camada_dados\scripts\comum.py

sha256 origem 7ee2805870482575fe95ce61f67051d83037094f365f9988dfbb57a1d10bf9ec  
sha256 2.24 6d037fa8aeb28b9f0145435767d8ffc0c7d9237d35bac82aac9f8af93c7d08b2

```diff
--- ff3_v2\scripts\comum.py
+++ ff3_v2_24\camada_dados\scripts\comum.py
@@ -10,2 +10,5 @@
-BASE = Path(__file__).resolve().parents[1]                  # ff3_v2
-A = BASE.parent                                             # Trabalho Fama 3 Fatores
+BASE = Path(__file__).resolve().parents[1]                  # ff3_v2_24/camada_dados (v2.24: camada de dados própria da versão 2.24)
+A = BASE.parents[1]                                         # Trabalho Fama 3 Fatores (v2.24: um nível acima, porque a camada está dentro de ff3_v2_24)
+# v2.24: insumos cortados em 30/11/2026 e insumos apagados em 24/10/2026 restaurados do git do projeto (commit anterior a 25ca24c4); cópia byte a byte de C:/motor_execucoes/ff3_v2_24_insumos_20261207 dentro da pasta da versão, porque o e00 inventaria os insumos pelo caminho relativo à pasta do Mestrado
+INSUMOS_V224 = BASE.parent / "insumos_corte_20261130"
+RESTAURADOS_V224 = INSUMOS_V224 / "restaurados_git_25ca24c4"
@@ -18,10 +21,11 @@
-COTAHIST = PROJ / "data/research/cotahist_vista_v11_20261004/anos"
-CENSO = PROJ / "data/audits/revisao_v11_1_20261004/universo_486_conciliacao"
-CADASTRO = PROJ / "data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts/fontes/cad_cia_aberta_20261004.csv"
-EVENTOS_B = [PROJ / "data/research" / d for d in
-             ("eventos_b3_20261002", "eventos_b3_recuperadas_20261003", "eventos_b3_v11_20261004", "eventos_b3_fictor_v11_20261004")]
-CVM_ZIPS = [PROJ / "data/raw/cvm/dfp", PROJ / "data/raw/cvm/itr", PROJ / "data/research/round3/raw"]
-FRE_DIRS = [V1 / "fontes/fre", PROJ / "data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/fontes"]
-E08 = PROJ / "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa"
-E19 = PROJ / "data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos"
-DECISOES_RETORNO = PROJ / "data/audits/revisao_v11_1_20261004/retornos/decisoes_retorno_v11_1.csv"
+COTAHIST = INSUMOS_V224 / "cotahist_vista_anos"                     # v2.24: 2010-2025 iguais a cotahist_vista_v11_20261004/anos; 2026 até 30/11/2026
+CENSO = RESTAURADOS_V224 / "data/audits/revisao_v11_1_20261004/universo_486_conciliacao"
+CADASTRO = PROJ / "data/raw/safras/20261124/cad/cad_cia_aberta.csv"      # v2.24: o cadastro de 04/10/2026 foi apagado e não está no git; vale o último retrato anterior ao corte
+EVENTOS_B = [RESTAURADOS_V224 / "data/research" / d for d in
+             ("eventos_b3_20261002", "eventos_b3_recuperadas_20261003", "eventos_b3_v11_20261004", "eventos_b3_fictor_v11_20261004")] \
+    + [INSUMOS_V224 / "eventos_b3_20261207_cortado"]                 # v2.24: coleta da B3 de 07/12/2026 (eventos até 30/11/2026)
+CVM_ZIPS = [INSUMOS_V224 / "cvm/dfp", INSUMOS_V224 / "cvm/itr", PROJ / "data/raw/cvm/dfp", PROJ / "data/raw/cvm/itr", PROJ / "data/research/round3/raw"]   # v2.24: 2020-2026 da safra 20261207 cortada em 30/11/2026
+FRE_DIRS = [INSUMOS_V224 / "fre"]       # v2.24: FRE 2010-2026 baixados em 07/12/2026 (fre_capital_20261207), versões com DT_RECEB até 30/11/2026
+E08 = RESTAURADOS_V224 / "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa"
+E19 = RESTAURADOS_V224 / "data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos"
+DECISOES_RETORNO = RESTAURADOS_V224 / "data/audits/revisao_v11_1_20261004/retornos/decisoes_retorno_v11_1.csv"
@@ -31 +35 @@
-EVENTOS_NOVOS = FONTES / "eventos_b3_v2"
+EVENTOS_NOVOS = A / "ff3_v2" / "fontes" / "eventos_b3_v2"      # v2.24: coleta da v2 (out/2026), só lida; v2_02 não roda na camada da 2.24
```

### ff3_v2_24\camada_dados\scripts\v2_01_universo.py

sha256 origem d0e6d90f7286e937cf7458dc87a16828f081b712dac44d1494fecdd71e797f2f  
sha256 2.24 9ced94bcba1d016a0ab96ec9014ff2b22897e39ee335556dd22ef2872df0c997

```diff
--- ff3_v2\scripts\v2_01_universo.py
+++ ff3_v2_24\camada_dados\scripts\v2_01_universo.py
@@ -123 +123 @@
-    t.drop("cvm_cadastro", "codigo_cvm_486", "cnpj", "cnpj_manual").write_parquet(DADOS / "tickers_v2.parquet")
+    t.drop("cvm_cadastro", "codigo_cvm_486", "cnpj", "cnpj_manual").sort("ticker").write_parquet(DADOS / "tickers_v2.parquet")
```

### ff3_v2_24\camada_dados\scripts\v2_03_pregoes.py

sha256 origem 93d76358d882c8a06aaa32760bc9035d72bf9e19b65754173fda2fdc53d32e74  
sha256 2.24 ef108e9714e1b058903ea6e69cb1d5cf144d83aa0ae53a63e148f1d61ecd653b

```diff
--- ff3_v2\scripts\v2_03_pregoes.py
+++ ff3_v2_24\camada_dados\scripts\v2_03_pregoes.py
@@ -18 +18 @@
-CANDIDATOS = PROJ / "data/audits/formacao_v11_1_20261004/candidatos_formacao_v11_1.csv"
+CANDIDATOS = __import__("comum").RESTAURADOS_V224 / "data/audits/formacao_v11_1_20261004/candidatos_formacao_v11_1.csv"      # v2.24: restaurado do git
```

### ff3_v2_24\camada_dados\scripts\v2_05_eventos.py

sha256 origem 4c0da6fbe010dc89b28ca9d3e18a1608694164e425b3a970866f36af6fdc77a6  
sha256 2.24 33733efd7bb06a879f04b4e1485ff92d6f89e045448d6157bc86319db3f0be4d

```diff
--- ff3_v2\scripts\v2_05_eventos.py
+++ ff3_v2_24\camada_dados\scripts\v2_05_eventos.py
@@ -67 +67 @@
-          .unique(["company_id", "isinCode", "label", "fator", "data_com"]))
+          .sort(pl.all()).unique(["company_id", "isinCode", "label", "fator", "data_com"], keep="first", maintain_order=True))
@@ -93,2 +93,2 @@
-           .sort("data_entrega")
-           .unique(["company_id", "classe", "data_aprovacao", "razao"], keep="last")
+           .sort(pl.all()).sort("data_entrega", maintain_order=True)
+           .unique(["company_id", "classe", "data_aprovacao", "razao"], keep="last", maintain_order=True)
@@ -127 +127 @@
-    so_fre = (so_fre.with_columns(pl.col("razao").log().round(3).alias("_lr")).sort("company_id", "classe", "_lr", "data_aprovacao")
+    so_fre = (so_fre.with_columns(pl.col("razao").log().round(3).alias("_lr")).sort(pl.all()).sort("company_id", "classe", "_lr", "data_aprovacao", maintain_order=True)
@@ -147 +147 @@
-    loc = (so_fre.select("evento_id", "company_id", "_aprov_ev", "razao").unique("evento_id").join(classes_ev, on="evento_id")
+    loc = (so_fre.select("evento_id", "company_id", "_aprov_ev", "razao").sort(pl.all()).unique("evento_id", keep="first", maintain_order=True).join(classes_ev, on="evento_id")
@@ -184 +184 @@
-    ev = ev.sort("company_id", "data_ex", "classe")
+    ev = ev.sort(pl.all()).sort("company_id", "data_ex", "classe", maintain_order=True)
@@ -187 +187 @@
-                  pl.col("assetIssued").alias("ativo_emitido")).sort("company_id", "data_com").write_parquet(DADOS / "eventos_outros.parquet")
+                  pl.col("assetIssued").alias("ativo_emitido")).sort(pl.all()).sort("company_id", "data_com", maintain_order=True).write_parquet(DADOS / "eventos_outros.parquet")
@@ -189 +189 @@
-        .sort("company_id", "data_aprovacao").write_parquet(DADOS / "eventos_fre_descartados.parquet")
+        .sort(pl.all()).sort("company_id", "data_aprovacao", maintain_order=True).write_parquet(DADOS / "eventos_fre_descartados.parquet")
```

### ff3_v2_24\camada_dados\scripts\v2_06_acoes.py

sha256 origem c5792312d2172d48a9d26a8468a592842e7d2d61a05265f609d8773a94929a2d  
sha256 2.24 4f6537f82dd8291d37839679e7f9c2bdc6306f80239846565ff383e30bcd0b93

```diff
--- ff3_v2\scripts\v2_06_acoes.py
+++ ff3_v2_24\camada_dados\scripts\v2_06_acoes.py
@@ -54 +54 @@
-         .sort("company_id", "ano_fre", "_p", "aprov", descending=[False, False, False, True])
+         .sort(pl.all()).sort("company_id", "ano_fre", "_p", "aprov", descending=[False, False, False, True], maintain_order=True)
@@ -60 +60 @@
-        .unique(["company_id", "ano_fre"])
+        .sort(pl.all()).unique(["company_id", "ano_fre"], keep="first", maintain_order=True)
@@ -113 +113 @@
-    return ev.select("company_id", "especie", "data_ex", "razao", "label", "fonte").unique(["company_id", "especie", "data_ex", "razao"])
+    return ev.select("company_id", "especie", "data_ex", "razao", "label", "fonte").sort(pl.all()).unique(["company_id", "especie", "data_ex", "razao"], keep="first", maintain_order=True)
@@ -259 +259 @@
-    return pl.DataFrame(b3).sort("codigo").unique("company_id", keep="last")
+    return pl.DataFrame(b3).sort(pl.all()).sort("codigo", maintain_order=True).unique("company_id", keep="last", maintain_order=True)
@@ -264,2 +264,2 @@
-    return (evs.sort("data_ex").with_columns(pl.col("razao").log().cum_sum().over("company_id", "especie").alias("_cum"))
-            .select("company_id", "especie", pl.col("data_ex").alias("data"), "_cum").sort("data"))
+    return (evs.sort(pl.all()).sort("data_ex", maintain_order=True).with_columns(pl.col("razao").log().cum_sum().over("company_id", "especie").alias("_cum"))
+            .select("company_id", "especie", pl.col("data_ex").alias("data"), "_cum").sort("data", maintain_order=True))
@@ -281 +281 @@
-    par = par.sort("_dd").unique("_i", keep="first")
+    par = par.sort(pl.all()).sort("_dd", maintain_order=True).unique("_i", keep="first", maintain_order=True)
@@ -312 +312 @@
-    anc = pl.concat([itr, fre, b3_anc]).filter(pl.col("emitidas").is_not_null()).sort("company_id", "especie", "data")
+    anc = pl.concat([itr, fre, b3_anc]).filter(pl.col("emitidas").is_not_null()).sort(pl.all()).sort("company_id", "especie", "data", maintain_order=True)
@@ -321 +321 @@
-                 .sort("trades_count", descending=True).unique(["company_id", "especie"], keep="first"))
+                 .sort(pl.all()).sort("trades_count", descending=True, maintain_order=True).unique(["company_id", "especie"], keep="first", maintain_order=True))
@@ -346 +346 @@
-    passos = pl.concat(linhas).sort("company_id", "especie", "data").unique(["company_id", "especie", "data"], keep="last", maintain_order=True)
+    passos = pl.concat(linhas).sort("company_id", "especie", "data", maintain_order=True).unique(["company_id", "especie", "data"], keep="last", maintain_order=True)
@@ -362,2 +362,2 @@
-        .filter(pl.col("tesouraria").is_not_null()).sort("company_id", "especie", "data").unique(["company_id", "especie", "data"], keep="first")
-    fator = (evs.sort("data_ex").with_columns(pl.col("razao").log().cum_sum().over("company_id", "especie").alias("_cum"))
+        .filter(pl.col("tesouraria").is_not_null()).sort("company_id", "especie", "data", maintain_order=True).unique(["company_id", "especie", "data"], keep="first", maintain_order=True)
+    fator = (evs.sort(pl.all()).sort("data_ex", maintain_order=True).with_columns(pl.col("razao").log().cum_sum().over("company_id", "especie").alias("_cum"))
@@ -365 +365 @@
-    tanc = tanc.join_asof(fator.sort("data"), on="data", by=["company_id", "especie"], strategy="backward") \
+    tanc = tanc.sort("data", maintain_order=True).join_asof(fator.sort("data", maintain_order=True), on="data", by=["company_id", "especie"], strategy="backward") \
@@ -367 +367 @@
-    diario = diario.join_asof(fator.sort("data"), on="data", by=["company_id", "especie"], strategy="backward") \
+    diario = diario.join_asof(fator.sort("data", maintain_order=True), on="data", by=["company_id", "especie"], strategy="backward") \
@@ -397 +397 @@
-    ult = ult.pivot(on="especie", index="company_id", values="emitidas").rename({"ON": "on_serie", "PN": "pn_serie"}, strict=False)
+    ult = ult.sort("company_id", "especie").pivot(on="especie", index="company_id", values="emitidas").rename({"ON": "on_serie", "PN": "pn_serie"}, strict=False)
@@ -401 +401 @@
-    cmp.write_parquet(DADOS / "conferencia_b3_atual.parquet")
+    cmp.sort("company_id").write_parquet(DADOS / "conferencia_b3_atual.parquet")
```

### ff3_v2_24\camada_dados\scripts\v2_07_montar.py

sha256 origem 9460b37da85b2ae85cac3207035d1ab38e1b073e64b496a094fc5160bb0cac6e  
sha256 2.24 b15e6d01dc9efaaed88e8a5f7a3e47b4df11a6776921be204078de00d48f8c04

```diff
--- ff3_v2\scripts\v2_07_montar.py
+++ ff3_v2_24\camada_dados\scripts\v2_07_montar.py
@@ -31 +31 @@
-        .unique(["ticker", "data_ex", "razao"])
+        .sort(pl.all()).unique(["ticker", "data_ex", "razao"], keep="first", maintain_order=True)
@@ -39 +39 @@
-        .unique(["ticker", "data_ex", "razao"])
+        .sort(pl.all()).unique(["ticker", "data_ex", "razao"], keep="first", maintain_order=True)
@@ -49 +49 @@
-    return out.unique(["ticker", "data_ex", "razao"]).sort("ticker", "data_ex")
+    return out.sort(pl.all()).unique(["ticker", "data_ex", "razao"], keep="first", maintain_order=True).sort("ticker", "data_ex", "razao")
@@ -150 +150 @@
-    v1 = pl.read_parquet(V1 / "dados/cadastro.parquet").select("ticker").unique().with_columns(pl.lit(True).alias("ticker_na_v1"))
+    v1 = pl.read_parquet(__import__("comum").INSUMOS_V224 / "v1_cadastro" / "cadastro.parquet").select("ticker").unique().with_columns(pl.lit(True).alias("ticker_na_v1"))
@@ -168 +168 @@
-        .sort("negocios", descending=True).unique(["company_id", "classe", "_mref"], keep="first") \
+        .sort(pl.all()).sort("negocios", descending=True, maintain_order=True).unique(["company_id", "classe", "_mref"], keep="first", maintain_order=True) \
@@ -198,2 +198,2 @@
-        on=["company_id", "ticker", "data_mes"], how="left").sort("negocios", descending=True, nulls_last=True) \
-        .unique(["company_id", "data_mes"], keep="first").select("company_id", "data_mes", pl.col("preco_valido").alias("preco_mais_liquida"),
+        on=["company_id", "ticker", "data_mes"], how="left").sort(pl.all()).sort("negocios", descending=True, nulls_last=True, maintain_order=True) \
+        .unique(["company_id", "data_mes"], keep="first", maintain_order=True).select("company_id", "data_mes", pl.col("preco_valido").alias("preco_mais_liquida"),
@@ -216 +216 @@
-        .sort("data_preco", descending=True).unique(["company_id", "data_mes"], keep="first") \
+        .sort(pl.all()).sort("data_preco", descending=True, maintain_order=True).unique(["company_id", "data_mes"], keep="first", maintain_order=True) \
@@ -220 +220 @@
-    k_unit.write_parquet(DADOS / "acoes_por_unit.parquet")
+    k_unit.sort("unit").write_parquet(DADOS / "acoes_por_unit.parquet")
@@ -245 +245 @@
-        .agg(pl.col("marca_tesouraria").filter(pl.col("marca_tesouraria") != "").unique().str.join(",").alias("marca_tesouraria")) \
+        .agg(pl.col("marca_tesouraria").filter(pl.col("marca_tesouraria") != "").unique().sort().str.join(",").alias("marca_tesouraria")) \
```
