# E1: documentos da saída da bolsa (13/12/2026)

Fila: `versionado/audits/deslistagem_20261208/fila_documentos.csv`, com 65 janelas (58 `a_documentar` e 7 `confirmar_saida`).
Resultado: `registro_deslistagem.csv`, com 58 linhas nas colunas de `return_rules.REGISTRY_COLUMNS`, e mais 7 janelas sem linha (ver abaixo).
O registro ainda não foi aplicado à base. Antes de aplicar, há quatro lacunas da regra para o pesquisador decidir (seção 4).

## 1. Contagem por tipo

| tipo | linhas |
|---|---|
| dinheiro | 19 |
| troca | 30 (11 delas com uma parte em dinheiro) |
| sem_valor | 6 |
| sem_documento | 3 |
| **total** | **58** |

### Janelas da fila que ficaram sem linha (7)

- **BR_CVM_015423, ATOM3: não é saída da bolsa.** O código mudou para FICT3 (comunicado de 19/12/2024, protocolo 1317820), e a série continua com outro código. Isso deve ser tratado como continuidade de símbolo, não como saída.
- **Saída não confirmada (6).** As seis janelas `confirmar_saida` com último pregão em 01/10/2026 continuam negociando no COTAHIST 2026. Não foram marcadas `sem_documento`, porque não há evento de saída para documentar:
  - BR_CVM_020478, PDGR3;
  - BR_CVM_021342, OSXB3;
  - BR_CVM_024058, AALR3;
  - BR_CVM_025534, OPCT3;
  - BR_CVM_025658, AGXY3;
  - BR_CVM_025682, VVEO3.

  A sétima `confirmar_saida`, NGRD3, saiu de fato: houve OPA e ela está no registro.

## 2. sem_documento (3): a companhia saiu sem valor negociável na B3

| companhia | o que o documento diz | por que não entra valor |
|---|---|---|
| BR_CVM_020842 Magnesita | Leilão da OPA unificada, em 10/12/2018. Padrão: R$ 19,85 mais 0,1998 ação da RHI Magnesita N.V., listada em Londres. Alternativa: R$ 35,56 em dinheiro. | Não há série da ação de Londres na B3. |
| BR_CVM_022845 Biosev | Incorporação de ações pela Hédera, de capital fechado: 1 ação por ação, com opção de venda a US$ 2. | A ação recebida não tem cotação. |
| BR_CVM_019569 GOL (GOLL54) | Incorporação pela GLA, de capital fechado: 35 ON por PN, último pregão em 27/03/2026. Antes houve OPA a R$ 11,45 por lote de 1.000 PN (R$ 0,01145 por ação; fechamento a 0,00975), e quem não vendeu ainda podia vender pelo mesmo preço mais SELIC até 25/03/2026. | Quem ficou recebeu ação fora de bolsa. |

Nos três casos existe um valor em dinheiro documentado que o acionista podia escolher: a alternativa em dinheiro da Magnesita, a opção de venda da Biosev e o preço da OPA da GOL. Seguindo a convenção do protocolo, ficaram NA com causa, e a decisão está na seção 4.

## 3. sem_valor (6): falência, autofalência ou liquidação sem oferta

O último negócio fica marcado, com o cenário de −100%.

| companhia | evento |
|---|---|
| BR_CVM_022500 Brasil Pharma | falência decretada |
| BR_CVM_020184 CCX | dissolução e liquidação; a B3 cancelou a listagem |
| BR_CVM_017914 MMX | falência confirmada pelo TJRJ |
| BR_CVM_011207 Tecnosolo | recuperação judicial convolada em falência |
| BR_CVM_010472 Saraiva | pedido de autofalência |
| BR_CVM_019658 Pomi | pedido de autofalência |

## 4. Lacunas da regra B1 (`return_rules.delisting_corrections`) que o registro expõe

Cada lacuna está escrita como uma regra igual para todas as companhias. Por enquanto o registro só documenta. Nada disso foi aplicado.

1. **Troca com parte em dinheiro (11).** A regra lê `relacao_troca × incorporadora` e ignora `valor_dinheiro`. O registro guarda as duas partes: CESP, Fibria, Hering, brMalls, Bematech, Sinqia, Pardini, Smiles, GNDI, Focus e Dommo. Proposta: somar o dinheiro à parte em ações.
2. **Incorporadora sem pregão no último dia da companhia (9).** Ação nova, que só começa a negociar no pregão seguinte: CESP/AURE3, Ambev/ABEV3, Rumo/RAIL3, TIM/TIMS3, Iguatemi/IGTI11, Omega/MEGA3, Sinqia/EVTC31, JBS/JBSS32 e Natura/NATU3.
   - Hoje a regra levanta erro, e **um erro derruba o registro inteiro**.
   - Proposta: usar o primeiro pregão da incorporadora depois do último dia da companhia.
   - Avaliadas assim, as nove trocas ficam entre 0,88 e 1,04 do fechamento da companhia que saiu: CESP 1,007; Ambev 1,000; Rumo 1,039; TIM 0,984; Iguatemi 1,007; Omega 0,879; Sinqia 1,016; JBS 1,002; Natura 0,944.
3. **Valor fora da B3** (Magnesita, Biosev, GOL; seção 2). Opções:
   - manter NA com causa;
   - ou usar o valor em dinheiro documentado que o acionista podia escolher, como regra para toda saída cujo padrão é um ativo sem cotação na B3.
4. **Segundo ativo.** Terra Santa: além de 0,08588495 SLCE3, o acionista recebeu 3,32367074 LAND3, que é a maior parte do valor; por isso a validação dá 0,081. Mosaico: a ação do Banco Pan veio com um bônus de subscrição. A regra lê um só ativo.

## 5. Convenções adotadas

- **OPA em dinheiro:** o preço pago no leilão.
- **Resgate de remanescentes atualizado pela SELIC:** usa o valor do resgate quando o documento o quantifica (Providência 10,69; Tempo 4,28; Somos 24,76; Wilson Sons 18,84; Serena 12,78). Quando não quantifica, usa o preço da OPA: Kora 8,80; Neogrid 33,82.
- **Somos:** o valor de 24,76 inclui a parcela contingente de 2,44, paga conforme o documento.
- **Focus:** a parcela em dinheiro é R$ 8,1274582081, o valor-base atualizado pelo CDI. A parcela contingente, que depende de arbitragem, não foi quantificada e ficou fora.
- **Opções de escolha do acionista:** vale o padrão do protocolo, isto é, o que recebe quem não se manifestou. A alternativa fica em `decisoes_e1.csv`. Casos: Boa Vista 8,00; Clear Sale 10,56; Carrefour Brasil 8,50; Dommo (0,0375 PRIO3 + 0,4625); Magnesita.
- **Proventos pré-aprovados pagos à parte da troca não entram no valor de saída:** Pardini 2,154 por ação; BRF 2,086; JBS 1,00. Pardini dá 0,888 na validação porque o fechamento ainda carregava o dividendo; somando-o, a razão vai a cerca de 0,99.
- **Escala:** todos os valores estão na escala do último fechamento. GOL foi conferida: o preço por lote de 1.000 vira R$ 0,01145 por ação.

## 6. Validação contra o COTAHIST (`validacao_e1.txt`)

A validação compara cada valor com o fechamento do último pregão da companhia que saiu.

- **Dentro de ±4%:** quase todas as linhas.
- **Fora da faixa, todas explicadas:**
  - IGB (0,693): mercado raso depois da OPA, com fechamento de 175,99 contra os R$ 121,95 pagos;
  - OGPar (0,590): OGXP3 pouco negociada; a relação 1,0801817020 é a do protocolo, confirmada no comunicado do recesso, que fixou o último pregão em 10/01/2019;
  - Terra Santa (0,081): segundo ativo (seção 4);
  - Pardini (0,888): dividendo à parte (seção 5);
  - Focus (0,954): a parcela contingente, ainda sem valor, ficou de fora;
  - Omega (0,879): avaliada no primeiro pregão de MEGA3.
- **Sem pregão da incorporadora no dia:** as nove trocas com ação nova estão na lacuna 2 da seção 4.

## 7. Arquivos

| arquivo | o que é |
|---|---|
| `registro_deslistagem.csv` | O registro (58 linhas). `documento` = nome do arquivo baixado (data, tipo, protocolo) + link da CVM. `sha256` do arquivo baixado. `publicado_em` = `Data_Entrega` do índice IPE pelo protocolo. |
| `decisoes_e1.csv` | Uma linha por janela, com documento, sha256, data, link e a observação: trecho, alternativas, datas. |
| `e1_decisoes.psv` | Entrada lida à mão (separador `\|`), de onde o registro é montado. |
| `construir_registro.py` | Monta o registro e confere as regras: colunas, tipos, chave única, documento não vazio, um sha por protocolo, protocolo no índice IPE, troca com relação e incorporadora, dinheiro com valor. |
| `validar.py`, `validacao_e1.txt` | Conferência contra o COTAHIST. |
| `ipe_busca.py`, `candidatos_ipe.py`, `selecionar.py` | Busca no índice IPE. |
| `baixar.sh`, `pegar.sh`, `trechos.py`, `cotacao.py` | Download (pasta própria, sem executar nada) e leitura. |

Os PDFs ficam fora do git, em `C:/motor_execucoes/deslistagem_docs_20261213/<company_id>/`, junto com o texto extraído por `pdftotext` e `registro_downloads.txt` (companhia, nome, sha256, link). O documento da Dommo foi arquivado pela PRIO (CVM 022187) e está na pasta da Dommo.

Para remontar:

```
python -I -X utf8 construir_registro.py <fila.csv> e1_decisoes.psv <registro_downloads.txt> <pasta_ipe> <saida>
```

A pasta IPE usada foi `C:/motor_execucoes/trava_provas_20261210/baixados/ipe`.
