# Auditoria de 28/11/2026: quantidade de ações no valor de mercado

Auditoria do programa, da base v17 e da base viva `viva_20261125`, pedida pelo pesquisador em 28/11/2026. Quase tudo se reproduziu por caminho independente: manifestos, painel contra os ZIPs da CVM de 2011 a 2026, fórmulas, winsorização, retornos, momento, beta, camada de leitura e os oito coeficientes de H1 a H8. Esta pasta guarda o único achado que muda valores.

**Decisão do pesquisador (28/11/2026):** a v17 fica como está, com errata em [PENDENCIAS](../../../docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md), seção 0l. A correção entra só na base viva, por regra igual para todas as companhias.

## O mecanismo

O valor de mercado é a quantidade de ações em circulação vezes o preço. A quantidade vem do último documento da CVM conhecido na data (FRE, ITR ou DFP), mais os eventos de capital que o motor do FF3 aplica depois dele. A quantidade sai errada em três situações:

1. **FRE defasado ou campo errado.** O formulário traz uma quantidade que o ITR ou a DFP já entregue desmente.
2. **Evento já contido no documento.** O documento já traz a quantidade depois do grupamento, do desdobramento ou da incorporação, e o motor aplica o evento de novo.
3. **Incorporação somada pela vigência.** O motor soma as ações de uma incorporação por estimativa, e a emissão real foi outra.

## A regra

[triagem_quantidade.py](curadoria_capitalizacao/triagem_quantidade.py) compara, em toda linha da base viva com valor de mercado desde 31/03/2020:
- a quantidade **usada**;
- a do ITR ou DFP mais recente **entregue até a formação**;
- a do primeiro ITR ou DFP com data de referência **na formação ou depois**, só para conferir.

Uma razão fora de 1/1,15 a 1,15 conta como diferença. A composição do capital vem em unidades ou em milhares conforme a companhia, e o script acerta a escala pela potência de 1000.

| Classe | Linhas | Leitura |
|---|---|---|
| `usada_confere` | 7.511 | O documento seguinte confirma a quantidade usada |
| `anterior_confere` | 42 | A usada difere da seguinte, e havia documento entregue até a data com a quantidade certa |
| `nenhuma_confere` | 313 | As duas diferem da seguinte: mudança real de capital no trimestre, ou falta documento anterior na safra |
| `sem_seguinte` | 75 | Sem documento posterior para conferir |

A classe é triagem, não decisão. [triagem_quantidade.csv](curadoria_capitalizacao/triagem_quantidade.csv) lista as 355 linhas das duas classes do meio. A maioria é legítima: 242 das 313 de `nenhuma_confere` usam exatamente a quantidade do documento anterior, e o capital mudou no trimestre seguinte.

## Decisões

[decisoes_quantidade.csv](curadoria_capitalizacao/decisoes_quantidade.csv) tem uma linha por decisão. O valor proposto é a quantidade do documento vezes o preço de cada classe, calculado pelo script, que confere de novo a classe, a entrega até a data e o valor atual.

| Ticker | Formação | Decisão | Regra | Valor atual | Valor novo |
|---|---|---|---|---|---|
| MEAL3 | 30/06 de 2022, 2023 e 2024 | corrigir | `fre_defasado` | 0,31; 0,50; 0,24 bi | 0,46; 0,74; 0,36 bi |
| NEXP3 | 30/06/2021 | corrigir | `fre_defasado` | 0,095 bi | 0,209 bi |
| NGRD3 | 30/06/2021 | corrigir | `fre_defasado` | 0,92 bi | 1,35 bi |
| ENGI3 | 31/03/2021 | corrigir | `campo_do_formulario_errado` | 11,3 bi | 19,8 bi |
| RCSL3 | 30/09/2023 | corrigir | `evento_ja_contido_no_documento` | 0,11 bi | 0,22 bi |
| AMER3 | 31/03/2022 | corrigir | `fluxo_ja_contido_no_documento` | 41,0 bi | 29,4 bi |
| AURE3 | 31/12/2024 | corrigir | `fluxo_ja_contido_no_documento` | 12,3 bi | 8,8 bi |
| SOMA3 | 30/09/2021 | corrigir | `fluxo_ja_contido_no_documento` | 12,5 bi | 8,2 bi |
| MBRF3 | 30/09/2025 | anular | `fluxo_de_incorporacao_sem_documento` | 42,7 bi | NA |

- **MEAL3** tinha a decisão `manter, serie_errada` na curadoria da v17, de 2015-09 a 2026-06, sem conferência em documento. A decisão continua valendo nas demais linhas. Nas três formações de 30/06, o FRE anual repete 194.993.030 ações, e os ITR de março e de junho trazem 285.443.030.
- **AURE3:** a quantidade nova é a do ITR 3T24, o último documento entregue até a data. Ela fica 4,3% abaixo da DFP 2024, porque a incorporação da AES Brasil emitiu 45 milhões de ações em 31/10/2024.
- **MBRF3:** nenhum documento da safra entregue até 30/09/2025 dava a quantidade depois da incorporação da BRF, e a linha foi anulada. Os documentos baixados depois resolvem a linha (abaixo).
- **NGRD3 e SOMA3** não estão no conjunto mercado. Entram porque a regra é a mesma para todas as linhas.

### Linhas que esperavam documento

A primeira rodada de decisões deixou 11 linhas à espera de documento que a pasta não tinha, e anulou a MBRF3 de 30/09/2025. Com autorização do pesquisador (28/11/2026), os documentos foram baixados do RAD e do IPE da CVM no computador do projeto: 94 documentos de 7 companhias, com sha256, em [documentos](documentos/). Os pacotes ficam fora do git; versionados ficam os scripts, o índice [fontes.json](documentos/fontes/fontes.json) e a tabela [composicao_documentos.csv](documentos/composicao_documentos.csv), uma linha por documento e versão.

[decisoes_documentos.py](documentos/decisoes_documentos.py) decide as 12 linhas pela mesma regra, com duas precisões tiradas da curadoria da v17:
- entre os documentos entregues até a data, vale a posição de capital mais recente: data de referência do ITR ou da DFP, data do capital no FRE (precedente NEXP3);
- um IPE (ata, fato relevante) serve de prova, e um documento entregue no próprio dia da formação conta (precedente SHUL4).

As quantidades vêm da tabela; a frase de cada IPE usado é conferida no texto extraído. A saída é [decisoes_documentos.csv](documentos/decisoes_documentos.csv), que substitui, nas mesmas linhas, a decisão `anular` da MBRF3 e as entradas `manter` de `decisoes_quantidade.csv`.

| Ticker | Formação | Regra | Documento | Valor atual | Valor novo |
|---|---|---|---|---|---|
| LEVE3 | 30/06/2012 a 31/03/2013 (4) | `evento_ja_contido_no_documento` | FRE 16301 v12, ITR 2T12 e 3T12, DFP 2012: 128.308.500 ON | 7,8 a 10,8 bi | 2,6 a 3,6 bi |
| GOAU3 | 31/12/2015 e 31/03/2016 | `documento_mais_novo_ignorado` | FRE 52231 v10 e DFP 2015: capital de 17/11/2015 | 0,65 e 1,00 bi | 1,46 e 2,24 bi |
| TELB4 | 31/03/2018 | `evento_ja_contido_no_documento` | DFP 2017, as três versões: 10.332.711 PN | 1,93 bi | 1,77 bi |
| CGRA3 | 30/06/2020 | `campo_do_formulario_errado` | DFP 2019: 23.100 ON e 297.600 PN em tesouraria | 0,31 bi | 0,51 bi |
| RNEW3 | 31/12/2022 | `documento_mais_novo_ignorado` | ITR 3T22 v1: 122.073.879 ON e 122.073.867 PN | 0,22 bi | 0,50 bi |
| RNEW3 | 31/03/2023 | `documento_mais_novo_ignorado` | FRE 123434 v11: capital de 02/02/2023 | 0,18 bi | 0,42 bi |
| AXIA3 | 31/12/2025 | `documento_mais_novo_ignorado` | FRE 154078 v13 e fato relevante de 22/12/2025, por classe | 192,9 bi | 143,3 bi |
| MBRF3 | 30/09/2025 | `fluxo_ja_contido_no_documento` | Ata de 22/09/2025 e FRE v4: 1.437.644.356 ON em circulação | 42,7 bi | 27,9 bi |

- **LEVE3:** o FRE 16301 v12 (19/04/2012) já trazia o capital depois do desdobramento de 1 para 3, e o FF3 aplicou o desdobramento de novo.
- **TELB4:** a PN usada, 18.565.123, é 10.332.711 + (10.332.711 − 2.100.299 do ITR 3T17). Leio isso como o aumento de capital de 11/01/2018 somado de novo, mas é dedução pela aritmética: o motor não foi conferido.
- **CGRA3:** a primeira rodada atribuiu ao FRE 94077 v5 os 7.350.361 PN em tesouraria. Estava errado: o FRE traz tesouraria zero. Os 7.350.361 e os 582.361 vêm do ITR 1T20 v1 (94518), entregue em 30/06/2020 às 20h48. Ele pôs no campo de quantidade o saldo em reais que a nota da DFP 2019 dá para as ações em tesouraria. A v2, de 09/07/2020, corrige.
- **RNEW3, 31/03/2023:** os documentos divergem 2,2%. A DFP 2022 v1, entregue em 28/03/2023, retrata 31/12/2022; o FRE v11, entregue em 09/02/2023, dá o capital de 02/02/2023. Vale a posição mais recente, a do FRE. Pela DFP, a linha ficaria dentro do limite de 15% da mesma forma.
- **AXIA3:** a PN de 31/12/2025 inclui a bonificação de 606.796.117 PNC, aprovada em 08/12 e efetivada na AGE de 19/12. O FF3 estimou 1.593.265.442 PNC. Em circulação: 142.559 PNA, 272.578.793 PNB e 590.982.202 PNC, a tesouraria por classe do fato relevante de 22/12/2025. Somam 5 ações a menos que a tesouraria do FRE, uma diferença não investigada. Cada classe vai ao preço da mesma classe na capitalização.
- **MBRF3:** a ata do conselho de 22/09/2025 confirma 602.799.006 ações novas e o capital de 1.437.644.362 ON. O fato relevante de 24/09 e os FRE v3 e v4, de 30/09, dão 6 ações em tesouraria. O ITR 3T25, de 10/11, traz 8.045.306 em tesouraria, mas saiu depois da data.

O limite de 15% vale para a quantidade total, ON mais PN, como na triagem. Na TELB4, o valor muda 8%, porque a PN vale menos que a ON, mas a quantidade total muda 17%.

Antes de 2020, a triagem não teve como varrer todas as linhas, porque os ZIPs DFP e ITR de 2011 a 2019 (`data/research/round3/raw`) não trazem a composição do capital. Os casos desse período são os que o salto do valor entre formações vizinhas mostrou.

### Fora das decisões

- **Linhas sem ticker** (companhias fora da amostra, 16 das 42 de `anterior_confere`): não examinadas.
- **Razão em potência de 10** (AMOB3, IGBR3, SEQL3, MEAL3 em 2026): a composição do capital do formulário é que está fora de escala, ou há grupamento. MEAL3 em 2026 já tem curadoria do Bloco 8.
- **Contax, 30/09/2026:** os ITR repetem 26.710.356 ações e o motor usa 8.013.000, do FRE de 08/07/2026 com um grupamento. O preço sobe de 0,47 para 1,10 em julho, o que confirma o grupamento. Fica como está.
- **GOLL54, 30/09/2025:** o FRE de maio é anterior à emissão da saída da recuperação judicial. Decisão anterior do projeto, não reconferida.

## A capitalização corrigida

[corrigir.py](../../research/ff3_capitalizacao_auditoria_20261128/corrigir.py) grava a capitalização nova: a do Bloco 8 com as 22 linhas decididas (10 de `decisoes_quantidade.csv` e 12 de `decisoes_documentos.csv`). As travas são as do `corrigir.py` do Bloco 8. Mudam só `me_documental` e duas colunas de registro, `me_documental_antes_auditoria` e `correcao_auditoria`. O log das linhas está em [correcoes_capitalizacao_auditoria.csv](../../research/ff3_capitalizacao_auditoria_20261128/correcoes_capitalizacao_auditoria.csv).

## O que falta para a base viva nova

Esta pasta entrega a capitalização. A base viva só muda quando a cadeia rodar de novo, na máquina do projeto:

1. Formação viva com `market_capitalization` apontando para `data/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet`.
2. Camadas da base viva com `correcoes_capitalizacao_auditoria.csv` acrescentado a `live_capitalization`, para a marca `capitalizacao_viva_corrigida` cobrir as 22 linhas.
3. Base viva, trava contra a `viva_20261125` (só as 22 linhas, a winsorização das datas delas e a marca podem mudar), portão de qualidade e release.

## Sensibilidade na v17

Com as 22 linhas corrigidas pelo valor documental, 20 delas no conjunto mercado, `ln_me` e `ln_bm` mudam pelo logaritmo do fator. A winsorização não foi refeita. H5 a H8 mudam na terceira casa:

| | Momento, MQO | Momento, FM | ln(B/M), MQO | ln(B/M), FM |
|---|---|---|---|---|
| Publicada | 0,0301 (t 3,02) | 0,0310 (t 3,25) | 1,847 (t 3,78) | 1,315 (t 2,44) |
| Corrigida | 0,0301 (t 3,01) | 0,0310 (t 3,24) | 1,851 (t 3,78) | 1,316 (t 2,44) |

## Reproduzir

Da raiz, com o Python do projeto:

```
python data/audits/auditoria_20261128/curadoria_capitalizacao/triagem_quantidade.py
python data/audits/auditoria_20261128/documentos/decisoes_documentos.py
python data/research/ff3_capitalizacao_auditoria_20261128/corrigir.py
```

O primeiro lê a base viva, a capitalização do Bloco 8 e os ZIPs DFP e ITR de 2020 a 2026 da safra de 24/11/2026, todos com sha256 conferido. O segundo lê só a tabela dos documentos baixados. O terceiro é idempotente. Os scripts de download estão em `documentos/scripts`. `tests/test_capitalizacao_auditoria.py` confere que só as linhas decididas mudam.
