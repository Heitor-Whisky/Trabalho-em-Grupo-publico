# Provento repetido nas 149 janelas `nao_testado` (pendência da v12)

Executar da raiz: `PYTHONUTF8=1 python data/audits/formacao_v12_20261017/pendencias/provento_repetido_nao_testado/testar.py` (execução leve: só os pregões dos papéis das janelas).
A pasta fica em `data/`, ignorada pelo git (`.gitignore`: `/data/`); para versionar, `git add -f`.

## O que é
Na base v11.4, 149 janelas de 3 meses cujo retorno vem da série B3 (139 `somente_b3`, 10 `corrigido_para_b3`, 23 papéis) têm
`provento_repetido_estado = 'nao_testado'`: o teste de provento repetido da v9 nunca rodou nelas. Aqui ele roda **pelo método da v9,
sem mudar regra nenhuma** (`data/audits/revisao_v9_20261003/proventos/classificar.py` e `comum.py`: tolerância relativa 1e-8, ruído
nos 250 pregões até o dia ex com mínimo de 20, teste do movimento bruto, gravidade parcelas > inconclusivo > repeticao > codigo_duplo).

O que mudou em relação a `comum.py` é só a generalização das duas construções da v9 (277 e recuperadas) para seis: 32 da v11,
Fictor (ATOM com os códigos auxiliares FICT e FASA), sucessões GOL/Azul e Smiles S.A. (proventos documentados do E21), cada uma com o
mapa código -> companhia do seu `construir.py`. A construção das sucessões não gravou `eventos_vinculados.parquet`: os eventos foram
refeitos com `total_return` e conferidos contra o `manifest.json` e contra cada pregão da série (6.380 pregões, nenhuma diferença).
A junção com a COTAHIST de `comum.series` não é usada pelo teste e foi omitida.

## Conferência do método
Antes de testar as 149, as funções generalizadas refizeram **todas as 1.788 janelas da série B3 dos alertas da v9**:
(A) com os insumos da v9 e (B) com o Ibovespa e o calendário desta rodada e as seis construções. Nos dois casos: classes iguais em
todas as janelas (24 `codigo_duplo`, 13 `inconclusivo`), `ret_alt_prov_rep_pct` igual nas 13 (diferença 0), os 45 eventos de
`proventos_repetidos_janelas.csv` da v9 iguais (classe, registros, k, contagem da série, resíduos e p95/p99 com diferença 0).

## Resultado
| estado novo | janelas |
|---|---|
| `sem_repeticao` | 148 |
| `codigo_duplo` | 1 |

- A única janela com provento de mais de um registro é a do ATOM3 (BR_CVM_015423, formação 2023-03-31): dividendo de 24/04/2023
  listado uma vez em cada código da consulta (ATOM, FASA, FICT; k = 1), somado uma vez pela série. Pela regra da v9 é `codigo_duplo`
  (sem ambiguidade, sem retorno alternativo). Os três códigos são do mesmo emissor (consultas auxiliares), não dois papéis negociados
  como no padrão MBRF/MRFG; a conclusão (contar uma vez) é a mesma. `codigo_duplo` está entre os valores neutros sugeridos para
  `window_alerts` (v9 e v11): a pendência fecha sem nenhum alerta novo de janela.
- As conferências internas do método passaram nas seis construções: todo provento vinculado das séries novas tem registro na fonte
  pelo mapa código -> companhia (`link_repeats`), a série somou cada pagamento o número de vezes esperado, e as recuperadas e as
  sucessões (mesma coleta de eventos para GOLL e AZUL) não dão contagens diferentes do mesmo provento (`cash_repeats`).
- Nenhuma janela `parcelas`, `inconclusivo` ou `repeticao`; logo nenhum `ret_alt_prov_rep_pct` e nenhuma janela com retorno
  alternativo diferente do usado em mais de 1 pp.
- O retorno usado (`return_yahoo_adj` da formação v11.2, igual ao da base) é igual ao da própria série B3 nas pontas da janela nas
  149 (diferença máxima 3e-16), inclusive nas 10 `corrigido_para_b3`.

## Saídas
- `resultado_teste.parquet`: uma linha por janela (company_id, formation_date como Date, provider_symbol, b3_symbol, construção da
  série, entry, exit, return_cross_check, retorno usado em %, `provento_repetido_na_janela` (nulo sem repetição),
  `ret_alt_prov_rep_pct`, `ret_uma_vez_pct`, `provento_repetido_estado_novo`).
- `proventos_repetidos_janelas.csv`: eventos, no formato da v9.
- `resultado.json`: contagens, conferências (reprodução da v9 A e B, eventos refeitos das sucessões, retorno usado), sha256 de
  insumos, código e saídas.
