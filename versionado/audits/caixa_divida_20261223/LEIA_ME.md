# Caixa e dívida lidos a menor: alcance na base v17 (23/12/2026)

Fonte: DFP e ITR dos dados abertos da CVM, 2011 a 2026, lidos na nuvem. Das 11.768 linhas da base principal da v17, 11.188 têm a mesma versão do documento nos dados abertos. As outras 580 usam versão que a CVM já substituiu ou não oferece; 558 foram estimadas pela última versão. Nada na base mudou.

## Caixa: conta 1.01.01 do balanço contra o saldo final da DFC (6.05.02), mesmo documento

| Situação | Linhas | Companhias |
|---|---|---|
| Iguais | 10.087 | 339 |
| DFC maior, e a diferença é toda a linha 1.01.02 (aplicações) | 578 | 53 |
| DFC maior, e a diferença é uma ou mais subcontas da 1.01.02 | 26 | 7 |
| DFC maior, cabe na 1.01.02 mas não fecha | 70 | 25 |
| DFC maior e não cabe (caixa de operação à venda, caixa restrito) | 77 | 24 |
| DFC menor (conta garantida, caixa restrito) | 349 | 49 |

As duas linhas com prova somam 604 linhas de 55 companhias: em 494 a diferença passa de 1% do ativo, em 381 passa de 5%. Na estimativa das 558, mais 46 linhas têm a mesma prova. Tolerância de R$ 2 mil.

O caixa médio passaria de 8,5% para 9,3% do ativo. A regra não deixa a série mais lisa: nas companhias afetadas, os saltos acima de 10 pontos vão de 59 para 63, porque a própria companhia às vezes muda o que soma ao caixa na DFC.

Linha a linha: `caixa_linhas.csv`.

**A prova mostra o que a DFC soma, não que a aplicação seja equivalente de caixa.** A revisão independente do PR 165 leu a nota de sete companhias: em Natura 12/2011, JBS 12/2019, Haga 12/2019, FICA 12/2017 e Grazziotin 12/2016 a nota confirma a DFC; na Marfrig 12/2019 (R$ 1.774,9 mi na nota e no balanço, R$ 8.410,1 mi na DFC) e na YDUQS 12/2019 (R$ 12,3 mi contra R$ 609,1 mi) ela confirma o balanço. As duas têm 44 das 604 linhas. O cartão do caixa foi refeito em 23/12/2026 com esse fato.

Conta de caixa restrito preenchida entre as linhas da prova recusa a troca. Nenhuma das 604 linhas tem esse nome hoje.

## As notas explicativas das 55 companhias (23/12/2026)

`notas_caixa.csv` tem 239 leituras: companhia, data, escopo, caixa do balanço, saldo da DFC, trecho lido, documento, protocolo e sha256 do arquivo da companhia. São 210 que confirmam a DFC e 29 que não. As notas que vieram sem texto no PDF do pacote (Minerva e Sinqia) foram lidas no PDF original, que está em base64 no `AnexoDocumento.xml` do `.dfp` ou `.itr`. Confirmar é a nota de caixa e equivalentes somar as aplicações ao total que a DFC mostra; o quadro do relatório da administração e a própria DFC não contam.

`montar_notas.py` tira da tabela os períodos da chave: da primeira à última leitura que confirma, sem nenhuma que negue no meio; a nota de uma DFP vale para os trimestres do mesmo exercício e a de um ITR só para a data dele. Em 23/12/2026 eram **45 períodos, um por companhia, que cobriam 525 das 604 linhas** (diferença acima de 1% do ativo em 442, acima de 5% em 334). Todo ano do período com linha trocada tem ao menos uma leitura que confirma; o programa para se faltar uma, e um teste cobra. As outras datas do ano entram por ela.

**Leituras de 25/12/2026.** Os períodos paravam nos balanços de 03/2026, e os de 06 e 09/2026 voltavam ao caixa do balanço. Foram baixados no computador do pesquisador, com a autorização dele, 24 ITR e DFP de 11 companhias; as 26 leituras (Grazziotin e FICA também pela coluna de 12/2024) entraram no fim de cada companhia em `notas_caixa.csv`, todas com o sha256 do arquivo interno. Todas confirmam a DFC. Grazziotin e FICA tinham a última leitura em 2021 e 2017: ligar essas datas às novas aplicaria a troca a anos cuja nota ninguém leu. Por isso o período agora se parte quando, entre duas leituras, há janela de um ano sem nenhuma leitura que confirme; a regra é igual para todas e junta-se à que já valia (uma leitura por ano). De 2024 em diante a troca da Grazziotin só alcança a individual: no consolidado o balanço já traz o total da nota.

`montar_janelas.py` faz `janelas_da_regra.csv`, com todas as janelas em que a DFC soma as aplicações, de todos os ITR e DFP dessas companhias, lidas ou não; `montar_notas.py --sem-leitura` lista as que ninguém leu. São 379 datas de balanço de 43 companhias: 60 ficam dentro de um período, em ano com outra leitura que confirma, e nelas a troca vale; nas outras fica o caixa do balanço. Três colunas comparativas já lidas entraram na tabela (Grazziotin 12/2020, FICA 12/2016 e Inepar 12/2017). Com elas, só um período antigo se partiu: o da FICA, de 2011 a 2017, ficou de 2011 a 06/2014 e de 2016 a 2017, porque ninguém leu a nota de 2015. Nenhuma linha da base muda por isso. Hoje são 51 períodos de 48 companhias.

Entraram também três notas de DFP já lidas na bateria de estresse ([valores_a_corrigir.csv](../causas_estresse_20261223/valores_a_corrigir.csv)): Bahema 12/2016, Afluente G&T e Afluente Transmissão 12/2011. A Sinqia 12/2020, da mesma lista, já estava na tabela. A CESP 12/2021 fica de fora: a DFC (R$ 428.231 mil) menos o caixa (R$ 202 mil) não é a linha de aplicações do balanço (R$ 505.780 mil), e o critério não a alcança; a prova dela é a coluna de 2021 da DFP de 2022, que é correção de conta e não troca pelo saldo da DFC.

Ficam com o caixa do balanço:

- **A nota não confirma, em nenhuma data lida:** Marfrig, YDUQS, Dexxos, LPS, Anhanguera, SYN, Veste, Tecnosolo, Imbituba e Estrela. Mundial em 2012, Cogna em 12/2011 e Pomifrutas em 2011 e 2012 (aplicações à parte, na nota 4.2) também não; as três confirmam depois, e as datas antes da primeira confirmação ficam com o balanço.
- **Fora do período lido ou sem nota legível:** Tec Toy 03/2017 e Azevedo & Travassos Energia (027626) 09/2025 e 12/2025, não lidos (documentos 153516 e 155963; até 0,44% do ativo). Em 24/12/2026 foram baixados, por engano, os da Azevedo & Travassos S.A. (011975): nela o caixa do balanço já é o da nota e o da DFC, e nada muda. A Schulz de 03/2026 foi lida nesse dia e confirma.

Casos em que a confirmação vem mais da política do que do quadro: WEG 12/2011 (a política aceita aplicações com liquidez imediata até 365 dias), Springer 2012 (a nota 5 não dá valores), Grazziotin (a nota se chama "Disponibilidades", e o texto trata os certificados como "aplicações financeiras equivalentes de caixa"), Tec Toy 12/2013 (a nota inclui as aplicações, mas soma R$ 668 mil a menos que a DFC, diferença que já está no caixa do balanço) e Minerva de 2016 a 2018 (a nota 5 junta no título "títulos e valores mobiliários", e a política chama de equivalentes as aplicações de liquidez imediata).

**A prova de cada leitura é o protocolo do RAD, a versão do documento e o trecho.** O RAD monta o pacote na hora do pedido, e o sha256 dele muda a cada vez; o que se repete é o do arquivo da companhia dentro dele (`.dfp`, `.itr` ou, desde 2023, o `.xml` com o código dela), na coluna `sha256_arquivo_interno`. Faltam 211 das 239 leituras: os pacotes tinham sido descartados, e o site da CVM passou a bloquear parte dos pedidos em 23/12/2026. A coluna se completa quando o pacote for baixado por outro motivo.

Com a troca, a soma "caixa mais aplicações" parte do caixa do balanço, para não contar a aplicação duas vezes (`research_indicators.py`).

## Dívida: contas 2.01.04 e 2.02.01 contra a soma das contas abaixo delas

Em 65.008 contas-mãe (documento, escopo e prazo) das companhias da base, a mãe veio zerada com valor nas contas abaixo em três documentos. Nos três, o passivo do prazo só fecha com a soma das contas de baixo, descendo até a primeira conta preenchida, e fecha exato:

| Documento | Dívida na mãe | Pela soma | Na base v17 |
|---|---|---|---|
| Viver, DFP 12/2021 | R$ 211,2 mi (o longo prazo vem zero) | R$ 226,2 mi | sim, 4,6% do ativo a menos |
| Mosaico, ITR 06/2021 | zero | R$ 1,1 mi | sim, 0,16% do ativo a menos |
| CESP, DFP 12/2022 | zero | R$ 2.064,1 mi | não |

Casos que a regra não toca: CESP ITR 06/2022 (mãe preenchida, difere 0,02% do ativo) e Auren DFP 12/2022, em que a filha repete a mãe e a mãe está certa.

## A regra no motor

`marketdata/analytics/balance_evidence.py`, com duas chaves do dicionário, cada uma `{"enabled", "version", "source", "tolerance": "2000"}`. Decisões do pesquisador (cartões de 23/12/2026):

- **Dívida, "Somar se o passivo fechar":** `debt_from_children` ligada em `versionado/live/dicionario_rodada6.json`. Falta a prova no PC com a chave sozinha.
- **Caixa, "Só onde a nota explicativa confirmar":** `cash_from_cash_flow` só troca com a nota lida da companhia no período (`notes`: `{company_id, start, end, source}`). Ligada em `versionado/live/dicionario_rodada6.json` com as notas lidas em 23/12/2026 (abaixo). Falta a prova no PC com a chave sozinha.

 Aplicado aos mesmos documentos da CVM, o código do motor acha as mesmas 604 linhas de 55 companhias no caixa e os mesmos dois documentos da base na dívida. O valor vem do mesmo documento e da mesma data, então nada posterior entra.

`extrair_cvm.py` tira as contas de cada ZIP dos dados abertos. A comparação linha a linha está em `caixa_linhas.csv`.
