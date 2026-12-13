# Conferência no PC do registro da curadoria do mês novo (07/12/2026)

Esta conferência é só de leitura, com uma execução leve do mês novo. Não registrei nada no catálogo nem troquei a tabela vigente. Também não mudei nenhum valor ou regra, nem `data/live`.

Código: commit `ce4cde1f` (branch `claude/curadoria-mes-novo-20261207`), usado destacado.

O registro é `data/live/capitalizacao/erro_provado.csv`, com 361 linhas e sha256 `c30747d207ff4cbfc99cb348772389fae50bc0dc554151972551746976d57f25`. A execução de 07/12 tinha usado `a4156e7f…`, sem as 6 linhas.

## Execução

O comando é o mesmo da rodada de 07/12 que gerou `C:/motor_execucoes/capitalizacao_mes_novo_fasa_20261207`. Mudam só o rótulo e a pasta de saída:

```
python -m marketdata atualizar capitalizacao mes_novo_registro_20261207
  --base-capitalizacao ".../Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet"
  --anterior data/research/ff3_capitalizacao_unica_20261203/capitalizacao_documental_contemporanea.parquet
  --regras data/live/capitalizacao
  --saida C:/motor_execucoes/capitalizacao_mes_novo_registro_20261207
  --mes-cobertura 2026-11 --fre-capital C:/motor_execucoes/fre_capital_20261207 --patrimonio rodada4_base
```

- Ambiente: Python P314, `MKL_THREADING_LAYER=sequential`, `MKL_CBWR=COMPATIBLE`, `PYTHONUTF8=1`, `PYTHONHASHSEED=0`, `POLARS_MAX_THREADS=2`.
- A base é a tabela contemporânea da 2.24, com sha256 `b838dab897ee95d563b5e11b02f5dc62652035cf7b8ad896f619840979c20b97`, conferido antes de rodar.
- A execução saiu com exit 0.
- Saídas:
  - `manifest.json`: sha256 `14ecd422…`;
  - parquet: sha256 `3e6c32b3533d16b6c3735a7910ef345f721d55d55df77a4c1f6a0f3fdbb74b07` (dados `922dc8f3…`).
- Não toquei nas pastas antigas.
- A comparação foi feita pelo script `scripts/conferir_registro.py.txt`, só de leitura.

## Resultado

**(a) As 6 correções foram aplicadas.** No manifesto, `correcoes_por_tipo_e_mudanca` tem `A:erro_provado:curadoria_mes_novo_20261207|valor_para_valor: 6`. Os dois grupos estruturais seguem como antes: 2 `classe_a_somar` e 2 `NA:pendente_triagem`. Em `correcoes_mes_novo.csv`, `antes` e `depois` casam exatamente com `erro_provado_curadoria.csv` nas seis linhas:

| Linha | antes | depois |
|---|---|---|
| IMC 023574 2026-10 | 2396615874.4 | 217874170.4 |
| IMC 023574 2026-11 | 19866684222.0 | 180606220.2 |
| OceanPact 025534 2026-10 | 1795595379.16 | 4261067364.24 |
| PDG 020478 2026-11 | 493050.0 | 4079237.25 |
| Revee 027650 2026-11 | 73270150.0 | 6204401.5 |
| Gafisa 016101 2026-10 | 5393063.28 | 34620732.74 |

**(b) `erro_provado_ainda_nao_aplicavel` tem 0 linhas** (o último mês da base é 2026-11), e `erro_provado_congelado_nao_aplicado` também é 0.

**(c) Fora essas 6 linhas, o parquet é igual ao da rodada anterior.**

- As duas rodadas têm 64.671 linhas, as mesmas colunas e as mesmas chaves (`company_id`, `ano_mes`, `finalidade`).
- Mudaram 24 células: 4 colunas em cada uma das 6 linhas, que são `me_documental`, `me_documental_antes_mes_novo`, `correcao_mes_novo` e `documento_mes_novo`.
- Fora das 6 linhas, 0 células mudaram.

**Casos para curadoria: 16 → 19.** É o efeito esperado da correção, e não um defeito novo:

- Entram 4 casos `serie_diverge`: IMC 2026-10, PDG 2026-11, Revee 2026-11 e Gafisa 2026-10. Antes, o `me_documental` e a série erravam juntos; agora o `me_documental` está certo e a série B3 da camada continua errada.
- Sai 1 caso, OceanPact 2026-10, porque o valor corrigido (4,26 bilhões) ficou perto da série (4,25 bilhões).
- IMC 2026-11 continua como caso, agora com o valor corrigido.

## ITR 2T26 da IMC (ID 160721)

Composição do capital, do ITR entregue em 13/08/2026 (referência 30/06/2026, versão 1):

| Campo | Quantidade |
|---|---|
| ON integralizadas | 28.667.654.000 |
| PN integralizadas | 2.866.765.400 |
| Total | 31.534.419.400 |
| Tesouraria ON / PN | 0 / 0 |

- Fontes:
  - `data/raw/safras/20261207/itr/itr_cia_aberta_2026.zip`, sha256 `0722205f10db5bb9017ac844dcfb09ab1a3811f957ed62d678750f00807bd500`;
  - a mesma leitura na cópia do corte da 2.24, `ff3_v2_24/insumos_corte_20261130/cvm/itr/itr_cia_aberta_2026.zip`, sha256 `6209f0b8…`.
- O ITR 2T26 tem o mesmo defeito do ITR 3T26 (ID 162471): a ON vem 100 vezes maior (286.676.540 × 100) e a PN é a ON vezes 10.
- O ON certo de outubro não veio desse ITR. Na linha de outubro, `doc_ON = notas_157470`, de tipo `CURADO_ITR_NOTA_EXPLICATIVA`: é a nota explicativa do ITR 1T26 curada, de referência 31/03 e entregue em 14/05, com 286.676.540 ON. Só a PN veio do ITR 160721 (`doc_PN = 160721`, `estimada_PN = true`).
- Isso confirma o `motivo` corrigido no commit `ce4cde1f`, "PN inexistente somada à ON certa". A frase "A ON que o ITR 2T26 traz não foi conferida" fica respondida aqui: o ITR traz 28.667.654.000, e o motor não a usou.
