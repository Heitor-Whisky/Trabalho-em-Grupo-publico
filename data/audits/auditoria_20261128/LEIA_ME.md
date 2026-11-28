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
- **MBRF3:** nenhum documento da safra entregue até 30/09/2025 dá a quantidade depois da incorporação da BRF. O valor fica NA, com causa, pelo critério usado na Brisanet (Bloco 8). A linha volta quando o documento da incorporação for lido.
- **NGRD3 e SOMA3** não estão no conjunto mercado. Entram porque a regra é a mesma para todas as linhas.

### À espera de documento

Estas linhas ficam como estão. A prova está em documento que a pasta não tem, e valor sem documento não entra.

| Ticker | Formações | O que falta |
|---|---|---|
| LEVE3 | 30/06/2012 a 31/03/2013 (4) | Quadro de capital do FRE 16301 v12 ou composição do ITR 2T12. O valor está 3 vezes maior: desdobramento de 1 para 3 aplicado sobre quantidade que já era a posterior |
| GOAU3 | 31/12/2015 e 31/03/2016 | Composição do capital de 2015 e 2016 |
| TELB4 | 31/03/2018 | Composição do capital de 2018 |
| CGRA3 | 30/06/2020 | Versão 1 do ITR 1T20 ou DFP 2019. A safra só guarda a versão 2, entregue depois da formação |
| RNEW3 | 31/12/2022 e 31/03/2023 | Versão 1 do ITR 3T22. A safra só guarda a versão 2, entregue em 12/05/2023 |
| AXIA3 | 31/12/2025 | Documento da emissão de PN de dezembro de 2025 |

Os ZIPs DFP e ITR de 2011 a 2019 (`data/research/round3/raw`) não trazem a composição do capital. Por isso a triagem começa em 2020, e antes disso só ficam os casos que o salto do valor entre formações vizinhas mostrou.

### Fora das decisões

- **Linhas sem ticker** (companhias fora da amostra, 16 das 42 de `anterior_confere`): não examinadas.
- **Razão em potência de 10** (AMOB3, IGBR3, SEQL3, MEAL3 em 2026): a composição do capital do formulário é que está fora de escala, ou há grupamento. MEAL3 em 2026 já tem curadoria do Bloco 8.
- **Contax, 30/09/2026:** os ITR repetem 26.710.356 ações e o motor usa 8.013.000, do FRE de 08/07/2026 com um grupamento. O preço sobe de 0,47 para 1,10 em julho, o que confirma o grupamento. Fica como está.
- **GOLL54, 30/09/2025:** o FRE de maio é anterior à emissão da saída da recuperação judicial. Decisão anterior do projeto, não reconferida.

## A capitalização corrigida

[corrigir.py](../../research/ff3_capitalizacao_auditoria_20261128/corrigir.py) grava a capitalização nova: a do Bloco 8 com as 11 linhas decididas. As travas são as do `corrigir.py` do Bloco 8. Mudam só `me_documental` e duas colunas de registro, `me_documental_antes_auditoria` e `correcao_auditoria`. O log das linhas está em [correcoes_capitalizacao_auditoria.csv](../../research/ff3_capitalizacao_auditoria_20261128/correcoes_capitalizacao_auditoria.csv).

## O que falta para a base viva nova

Esta pasta entrega a capitalização. A base viva só muda quando a cadeia rodar de novo, na máquina do projeto:

1. Formação viva com `market_capitalization` apontando para `data/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet`.
2. Camadas da base viva com `correcoes_capitalizacao_auditoria.csv` acrescentado a `live_capitalization`, para a marca `capitalizacao_viva_corrigida` cobrir as 11 linhas.
3. Base viva, trava contra a `viva_20261125` (só as 11 linhas, a winsorização das datas delas e a marca podem mudar), portão de qualidade e release.

## Sensibilidade na v17

Com 16 linhas da v17 corrigidas pelo fator, sem refazer a winsorização, H5 a H8 mudam na terceira casa. As 16 são LEVE3 (4), MEAL3 (3), GOAU3 (2), RNEW3 (2), ENGI3, CGRA3, MBRF3, AMER3 e AURE3. As que esperam documento entram pelo fator provável.

| | Momento, MQO | Momento, FM | ln(B/M), MQO | ln(B/M), FM |
|---|---|---|---|---|
| Publicada | 0,0301 (t 3,02) | 0,0310 (t 3,25) | 1,847 (t 3,78) | 1,315 (t 2,44) |
| Corrigida | 0,0301 (t 3,01) | 0,0310 (t 3,25) | 1,855 (t 3,78) | 1,325 (t 2,45) |

## Reproduzir

Da raiz, com o Python do projeto:

```
python data/audits/auditoria_20261128/curadoria_capitalizacao/triagem_quantidade.py
python data/research/ff3_capitalizacao_auditoria_20261128/corrigir.py
```

O primeiro lê a base viva, a capitalização do Bloco 8 e os ZIPs DFP e ITR de 2020 a 2026 da safra de 24/11/2026, todos com sha256 conferido. O segundo é idempotente. `tests/test_capitalizacao_auditoria.py` confere que só as linhas decididas mudam.
