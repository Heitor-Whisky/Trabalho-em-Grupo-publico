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

`notas_caixa.csv` tem 198 leituras: companhia, data, escopo, caixa do balanço, saldo da DFC, trecho lido, documento, protocolo e sha256 do pacote do RAD. São 168 que confirmam a DFC, 26 que não e 4 ilegíveis (a nota veio em imagem ou com fonte sem texto). Confirmar é a nota de caixa e equivalentes somar as aplicações ao total que a DFC mostra; o quadro do relatório da administração e a própria DFC não contam.

`montar_notas.py` tira da tabela os períodos da chave: da primeira à última leitura que confirma, sem nenhuma que negue no meio; a nota de uma DFP vale para os trimestres do mesmo exercício e a de um ITR só para a data dele. São **45 períodos, um por companhia, que cobrem 524 das 604 linhas** (diferença acima de 1% do ativo em 436, acima de 5% em 328). As datas no meio do período que não foram lidas uma a uma entram pela primeira e pela última nota dele.

Ficam com o caixa do balanço:

- **A nota não confirma, em nenhuma data lida:** Marfrig, YDUQS, Dexxos, LPS, Anhanguera, SYN, Veste, Tecnosolo, Imbituba e Estrela. Mundial em 2012 e Cogna em 12/2011 também não; as duas confirmam depois, e as datas antes da primeira confirmação ficam com o balanço.
- **Fora do período lido ou sem nota legível:** Sinqia de 03/2014 a 12/2015, Tec Toy 03/2017, Schulz 03/2026 e Azevedo & Travassos 09/2025 e 12/2025 (o RAD não entregou o documento).

Casos em que a confirmação vem mais da política do que do quadro: WEG 12/2011 (a política aceita aplicações com liquidez imediata até 365 dias), Springer 2012 (a nota 5 não dá valores), Grazziotin (a nota se chama "Disponibilidades", e o texto trata os certificados como "aplicações financeiras equivalentes de caixa"), Pomifrutas 2011 (caixa e aplicações em quadros separados da nota 4, com a política que os soma) e Minerva 2016 e 2017 (a nota 5 junta no título "títulos e valores mobiliários", e a política chama de equivalentes as aplicações de liquidez imediata).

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
