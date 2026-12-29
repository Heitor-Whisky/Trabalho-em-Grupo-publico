# Pedido ao PC: rodada corrigida do motor (Base 4.0, fase F, F3)

Escrito em 25 e 26/12/2026. O pesquisador escolheu "Corrigir antes, publicar uma vez" (cartão de 25/12/2026 22:29 UTC).

## Regras

- Uma coisa pesada por vez; nenhum teste nem conferência durante a rodada. Os downloads do RAD param antes da etapa 5 ou já terminaram.
- Parou com erro ou número diferente do esperado: guardar o log, não contornar, não mudar código, avisar.
- Só se apaga o que a etapa 1 diz, e só com a resposta do pesquisador ao cartão do disco.
- Nunca rodar `fontes b3` nem `fontes yahoo` (sem licença).
- Ambiente: `MKL_THREADING_LAYER=sequential`, `MKL_CBWR=COMPATIBLE`, `PYTHONUTF8=1`, `PYTHONHASHSEED=0`; Python `C:/Users/hcarr/anaconda3/envs/P314/python.exe`.

## 1. Apagar a rodada de 25/12 (autorizado)

O pesquisador escolheu "Apagar quando for rodar" (cartão, 25/12/2026 23:25 UTC). Alvo único: `C:/motor_execucoes/vivo_rodada6` (inventário: 4.962 arquivos, 30.020.837.632 bytes). Antes:
1. nenhum processo do projeto rodando; a pasta segue sem junction nem symlink; o inventário feito de novo dá o mesmo;
2. os 214 arquivos de `backup_mestrado/rodada6_25dez` e os painéis de `backup_mestrado/fase_f_definitiva_20261225/montagem` já chegaram à nuvem (sem envio pendente).
Apagar só essa pasta e medir o disco: são precisos 52 GB (decimais) livres. NÃO apagar outra pasta.

## 2. Abrir os nomes, por renomear

Sufixo `_25dez` (não apagar) em `C:/motor_execucoes/vivo_rodada6_0`, `vivo_rodada6_1` e nas pastas `data/live/rodada6*` de 25/12. As `_ensaio` ficam como estão. Mandar a lista.

## 3. Código e conferência inicial

1. Árvore limpa; `git fetch origin master` e avanço rápido até b80ba9116e9ed035c9c9506407c3cebcf8fbf500, sem descartar nada.
2. sha256 de `versionado/live/regras_curadas.json`: 95acac52268dcff362ea19a02cb26a8cd4d32a261f39a50d0f2dda84991724ff (se a quebra de linha mudar o sha, comparar com `git show`).
3. `python scripts/conferir_fase_f.py --pc --sha256 --saida data/audits/fase_f_20261226/conferencia_inicial.json`. Insumo pendente ou diferente se lê antes de seguir; mandar o resumo.

## 4. Três preparos

```
python -m marketdata atualizar preparar rodada6_0 --dicionario versionado/live/dicionario_rodada6.json --juiz-ebitda C:/motor_execucoes/ebitda_divulgado_20261224/catalogo_ebitda_divulgado.json --quebras-receita --versoes-fora
python -m marketdata atualizar preparar rodada6_1 --safra data/raw/safras/20261224 --a-partir rodada6_0 --quebras-receita --versoes-fora
python -m marketdata atualizar preparar rodada6 --versao1 --a-partir rodada6_1 --quebras-receita --safra-guardada data/raw/safras/20261224
```

Guardar cada `preparo.json` e conferir em `trava_regras_curadas`: `rodada6_0` com 2.553 documentos e 24.555 regras; `rodada6_1` e `rodada6` com 2.590 documentos e 24.738 regras, fora só o 124210 v1 e o 125703 v1; nenhuma regra sem aplicar (a prova da nuvem, sem `--versoes-fora`, refez 2.578 documentos: `versionado/audits/prova_b1_nuvem_20261223/prova_b1.json`); em `rodada6`, `obra_concessao`, `juiz_ebitda`, `zero_comparativo`, `versoes_fora` presentes e sete contratos em `regras_de_contrato.ligadas`. Diferença: mandar por documento e esperar. Batendo tudo, seguir sem esperar resposta.

## 5. Rodada (cerca de 3h20)

Medir o disco (52 GB livres). `python -m marketdata atualizar rodar rodada6 --destacado`. Inteira, sem `--a-partir`. Conferir a cada 30 min etapa, memória e disco.

## 6. Depois (33 regras novas)

```
python -m marketdata atualizar comparar rodada6
python -m marketdata atualizar atribuir rodada6 --a-partir rodada5 --regra versionado/live/regras_release/veiculo_20261213b.json --regra versionado/live/regras_release/conflito_rotas_desempate_20261213.json --regra versionado/live/regras_release/zero_comparativo_20261214.json --regra versionado/live/regras_release/comparativo_copiado_20261214.json --regra versionado/live/regras_release/capex_obra_concessao_20261209b.json --regra versionado/live/regras_release/juiz_ebitda_divulgado_20261208.json --regra versionado/live/regras_release/divida_pelas_filhas_20261223.json --regra versionado/live/regras_release/divida_outras_obrigacoes_20261223.json --regra versionado/live/regras_release/divida_pela_nota_20261224.json --regra versionado/live/regras_release/linha_documento_recente_20261224.json --regra versionado/live/regras_release/risco_sacado_20261223.json --regra versionado/live/regras_release/caixa_pela_dfc_20261223.json --regra versionado/live/regras_release/data_prova_escala_20261224.json --regra versionado/live/regras_release/data_tardia_herdada_20261224.json --regra versionado/live/regras_release/sinal_trocado_20261224.json --regra versionado/live/regras_release/lucro_dos_controladores_20261224.json --regra versionado/live/regras_release/divisao_do_lucro_20261225.json --regra versionado/live/regras_release/erros_de_conta_20261224.json --regra versionado/live/regras_release/schlosser_trimestres_20261225.json --regra versionado/live/regras_release/colunas_de_outro_periodo_20261224.json --regra versionado/live/regras_release/minoritarios_na_descontinuada_20261224.json --regra versionado/live/regras_release/controladores_com_o_total_20261224.json --regra versionado/live/regras_release/trimestre_isolado_20261225.json --regra versionado/live/regras_release/total_da_individual_20261225.json --regra versionado/live/regras_release/divisao_do_lucro_complemento_20261225.json --regra versionado/live/regras_release/depreciacao_zerada_20261225.json --regra versionado/live/regras_release/rota_dre_acordo_20261225.json --regra versionado/live/regras_release/leitura_de_pessoa_20261225.json --regra versionado/live/regras_release/minoritarios_no_operacional_20261225.json --regra versionado/live/regras_release/total_contra_socios_20261225.json --regra versionado/live/regras_release/depreciacao_sinal_e_omitida_20261225.json --regra versionado/live/regras_release/lucro_da_individual_20261225.json --regra versionado/live/regras_release/janelas_fora_do_catalogo_20261225.json
python -m marketdata atualizar publicar rodada6 --anterior rodada5 --regra versionado/live/regras_release/veiculo_20261213b.json --regra versionado/live/regras_release/conflito_rotas_desempate_20261213.json --regra versionado/live/regras_release/zero_comparativo_20261214.json --regra versionado/live/regras_release/comparativo_copiado_20261214.json --regra versionado/live/regras_release/capex_obra_concessao_20261209b.json --regra versionado/live/regras_release/juiz_ebitda_divulgado_20261208.json --regra versionado/live/regras_release/divida_pelas_filhas_20261223.json --regra versionado/live/regras_release/divida_outras_obrigacoes_20261223.json --regra versionado/live/regras_release/divida_pela_nota_20261224.json --regra versionado/live/regras_release/linha_documento_recente_20261224.json --regra versionado/live/regras_release/risco_sacado_20261223.json --regra versionado/live/regras_release/caixa_pela_dfc_20261223.json --regra versionado/live/regras_release/data_prova_escala_20261224.json --regra versionado/live/regras_release/data_tardia_herdada_20261224.json --regra versionado/live/regras_release/sinal_trocado_20261224.json --regra versionado/live/regras_release/lucro_dos_controladores_20261224.json --regra versionado/live/regras_release/divisao_do_lucro_20261225.json --regra versionado/live/regras_release/erros_de_conta_20261224.json --regra versionado/live/regras_release/schlosser_trimestres_20261225.json --regra versionado/live/regras_release/colunas_de_outro_periodo_20261224.json --regra versionado/live/regras_release/minoritarios_na_descontinuada_20261224.json --regra versionado/live/regras_release/controladores_com_o_total_20261224.json --regra versionado/live/regras_release/trimestre_isolado_20261225.json --regra versionado/live/regras_release/total_da_individual_20261225.json --regra versionado/live/regras_release/divisao_do_lucro_complemento_20261225.json --regra versionado/live/regras_release/depreciacao_zerada_20261225.json --regra versionado/live/regras_release/rota_dre_acordo_20261225.json --regra versionado/live/regras_release/leitura_de_pessoa_20261225.json --regra versionado/live/regras_release/minoritarios_no_operacional_20261225.json --regra versionado/live/regras_release/total_contra_socios_20261225.json --regra versionado/live/regras_release/depreciacao_sinal_e_omitida_20261225.json --regra versionado/live/regras_release/lucro_da_individual_20261225.json --regra versionado/live/regras_release/janelas_fora_do_catalogo_20261225.json --textos versionado/live/dicionario_base/textos_base_4_0.json --so-montar
```

`atribuir` com saída 1 quer dizer célula sem causa: é resultado; mandar `sem_causa_por_rota.csv`. `--so-montar` não publica; não publicar sem novo pedido. `pit_no_rewrite` com recusadas: mandar a lista inteira das células, não contornar.

Correções novas a seco, sobre o painel montado (mandar a mensagem inteira):

```
python -c "import sys, polars as pl; from marketdata.cadeia_base.base import add_corrections as f; n = pl.read_csv('versionado/live/correcoes_valor/correcoes_notas_20261223.csv', infer_schema_length=0); _, a, d = f(n.clear(), n, pl.read_parquet(sys.argv[1])); print(a.height, 'entram', d.height, 'dispensadas')" <painel_fundamentos.parquet da rodada6>
```

Depois, por `python -m marketdata conferir`, uma por vez: `versionado/audits/instrumento_20261031/conferir_leitura.py`.

## 7. Entregar

1. Guardar na rodada, sem apagar: os três `preparo.json`, os recibos, a pasta de atribuir, `qualidade.json`, `release.json` e o manifesto da montagem.
2. Copiar para `backup_mestrado/fase_f_corrigida_20261226/montagem`: `painel_fundamentos.parquet` das duas visões, `qualidade.json`, `release.json`, manifesto, `reescritas_por_regra.parquet`; parquet acima de 9 MB também em pedaços. Mandar os sha256.
3. Uma linha ao fim de cada etapa: espaço depois de apagar; conferência inicial; cada preparo; motor largado (hora e PID); cada 60 min de motor; fim ou parada.
