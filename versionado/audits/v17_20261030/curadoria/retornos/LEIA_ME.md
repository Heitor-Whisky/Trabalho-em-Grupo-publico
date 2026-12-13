# Curadoria de retornos (D8), Fase 2 da v17

Nenhum dado foi alterado. Estas são as listas para a Fase 4. Base de comparação: formação e base v16.2.

## Resultado

A fila de `break_bar_queue` sobre toda a população tem **312 barras em 304 janelas**, das quais **304 barras em 297 janelas** na base. Os relatórios citavam "312 janelas, 304 na base": os números são de barras. As barras fortes (|ln Yahoo| > 0,10) são 29, 26 delas na base.

| Decisão | Barras | Fortes | Barras na base |
|---|---:|---:|---:|
| corrigir | 2 | 2 | 1 |
| suspender | 5 | 2 | 4 |
| manter | 305 | 25 | 299 |

**Linhas que mudam na base:**
- **CTSA3 2020-06-30:** retorno de +0,52% para **−9,98%**.
- **GSHP3 2018-12-31:** −54,1% fica suspenso.
- **KLBN4 2013-09-30, ENEV3 2014-03-31 e PRIO3 2014-09-30:** suspensos, ver "Achado novo".
- **Fora da base, só pelo momento:** OIBR3 2011-12-31 (de −3,3% para +17,9%) e TASA4 2011-06-30 (suspenso).

O momento muda em 25 formações, 23 na base (`momento_afetado.csv`). O retorno mensal dos betas passa pelo mesmo caminho das correções de evento.

## Casos pedidos

- **GSHP3 2019-03-27.** A leitura de bonificação com fator residual de 2,92 não se sustenta. A "BONIFICACAO" da B3 é uma parcela **in natura**: 1 cota do FII GSFI11 (referência de cerca de R$ 9,21) ou 1 debênture perpétua por ação, além de R$ 3,0697 em dinheiro. A cota só negociou em 30/04/2019, depois da saída da janela. Sem preço observado, **suspende**. Faixa não adotada: +72,5% a +139,2%.
- **CTSA3 2020-07-02.** Bonificação de 183,21% em **PN**, não em ON. O Yahoo tratou como desdobramento da ON (fator 2,8321). Vale a fórmula da E02: saída ON + proporção × saída PN + provento. O salto de 2 de julho é em boa parte real (0,44 log, ou +54,9%, a preço observado de ON + PN, contra 0,50 log no Yahoo); o erro vem depois, porque ON e PN divergem. Quatro formações de momento (2020-09-30 a 2021-06-30) precisam da janela corrigida.
- **PDGR3, LUPA3, RCSL4 e VIVR3 (barras G).** Todas as razões foram achadas em documento, e todas iguais ao que o Yahoo aplicou. A janela documental difere 0,0 pp em todas. **Manter.** A queda do dia não é erro de fator: vem do tique (preço de R$ 0,01 a R$ 0,04 antes do grupamento) e do mercado. PDGR3 2025 entra a R$ 0,01, então seu retorno é impreciso, embora seja negócio observado. RCSL4 2015 teve proposta de 100:1, mas o aviso fixa 75:1; o Yahoo está certo.
- **FRAS3 2014-04-15.** Não entra na fila de janelas: a barra só apareceu no levantamento do momento da revisão. Continua como bonificação legítima, sem decisão aqui.

## Achados novos

- **OIBR3 2012-03-30 (código BRTO3 na época).** Provento omitido por B3 e Yahoo: 1 ação B/C por ação, resgatada a R$ 2,543282. A queda de 13,80 para 11,20 é esse pagamento. O caso não estava na lista.
- **Três suspensões do E10 nunca aplicadas.** 56 das 59 suspensões do E10 estão em `correcoes_retorno_v12_1`; KLBN4 2013-09-30, ENEV3 2014-03-31 e PRIO3 2014-09-30 não. As três são do mesmo ramo de outras 28 que foram suspensas (`yahoo_fator_teorico_sem_reconstrucao`). Procurei decisão posterior: os arquivos `.py`, `.md`, `.json` e `.csv` de `revisao_v11_20261004`, `revisao_v11_1_20261004`, `revisao_v11_2*`, `formacao_v12_20261017` e `formacao_v12_1_20261017` não citam essas janelas fora de `reconstrucoes.csv`, e o rótulo atual delas é `sem_comparacao_b3_quebra`, não um rótulo de manutenção verificada. Sugiro suspender por coerência, mas **peço conferência do pesquisador**: elas tiram três retornos das linhas da base (+2,1%, −22,2% e −59,0%), com movimento pequeno na barra (|ln| < 0,04), e o Yahoo aplicou fator teórico.
- **TASA4 2011-07-07.** Reestruturação Polimetal: 1000 PN viram cerca de 1004 PN mais 225 a 247 ON, conforme a renúncia do controlador. Não confirmei o montante final, e a faixa passa de 1 pp: suspende. Janela fora da base; atinge o momento de 2 formações da base.

## Regra das 283 barras fracas

Ficam como estão, com o motivo em `decisoes.csv`: o movimento do dia é menor que 0,10 log. **Limite:** essa regra não detecta omissão de provento ou de razão abaixo de 0,10 log. Nas barras S, 140 das 167 fracas têm veredito próprio do E10.

## Rótulos

`concordante` herdado aparece em 119 janelas da fila, todas na base. `reapply_break_rule` as levará a `sem_comparacao_b3_quebra`. Em 16 delas a razão foi provada: `rotulos_reaplicar.csv` propõe `yahoo_confirmado`, a aplicar por `decisions` em `relabel`. Outras 27 linhas da fila não têm rótulo, porque a tabela de alertas é a da v12.1; GSHP3 e JFEN3 2018 são desse grupo.

## Arquivos

- `decisoes.csv`: uma linha por barra, 312 linhas, nas colunas pedidas. `razao_documentada` é ações novas por antiga. Em CTSA3 2020 ela é de PN por ação.
- `correcoes_propostas.csv`: 7 linhas no formato de `correcoes_retorno_v12_1` (2 `documental`, 5 `suspend`). Datas em texto ISO.
- `momento_afetado.csv` e `rotulos_reaplicar.csv`.
- `fila_barras.parquet` e `fila_barras_com_razao.parquet`: fila do módulo, sem e com as razões documentadas. Com elas, 17 barras fortes passam a `confere` e nenhuma com razão diverge. As 12 fortes restantes têm `sem_razao_documentada`, porque não são evento de razão (S, D, in natura ou classe diferente).
- `medidas_barras_fortes.parquet`: retorno documental da janela de cada barra forte.
- `fontes/`: 174 documentos do RAD e o índice IPE 2026, com sha256 em `fontes/fontes.json`. Parte dos arquivos `.html` é a página do RAD, não o documento; só cito PDFs e um `.doc` lido como bytes. `textos/` tem o `pdftotext`.
- `scripts/`: `gerar_fila.py`, `selecionar_docs.py`, `baixar.py`, `baixar_ipe_2026.py`, `ler_doc_word.py`, `medir_janelas.py`, `decidir.py`.
