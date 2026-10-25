# Capitalização documental do FF3 da v15 (24/10/2026)

É a capitalização da v12.4 (`data/research/ff3_capitalizacao_v12_4_20261018/capitalizacao_documental_contemporanea.parquet`) com duas linhas mensais da Azul (BR_CVM_024112) preenchidas a partir de documentos da CVM que o FF3 não tem. A curadoria `azul_lnme` foi aprovada pelo pesquisador em 24/10/2026, com as correções do verificador. A formação v15 lê este arquivo em `inputs.market_capitalization` (ver `data/audits/formacao_v15_20261024/preparar_formacao_v15.py`).

Para executar, a partir da raiz:

```
python data/research/ff3_capitalizacao_v15_20261024/corrigir.py
```

A receita é a do `corrigir.py` da v12.4, que você obtém com `git show a721174:data/research/ff3_capitalizacao_v12_4_20261018/corrigir.py`. O script confere o sha256 da origem contra o `saida_sha256` do manifesto da v12.4 (`6e12f8a5…d63e`).

## O que muda

Mudam 2 das 64.391 linhas. As outras 64.389 linhas, incluindo as de `dezembro_formacao`, ficam idênticas célula a célula. O esquema e a ordem das linhas não mudam.

| Linha | Antes | Depois | ln_me | Documento que fixa o valor (entregue antes de d) |
|---|---|---|---|---|
| 2018-03 (d 29/03/2018) | `me_documental` nulo, ON e PN `ausente` | 12.756.275.773,54 | 23,269289 | DFP 2017, RAD 72141 v2, entregue em 09/03/2018, página 2: 928.965.058 ON e 321.650.720 PN, das quais 103.000 PN em tesouraria |
| 2026-03 (d 31/03/2026) | `me_documental` nulo, ON `indeterminado`, PN `zero_documentado` | 12.524.060.812,55 | 23,250917 | Ata da RCA de 18/02/2026, IPE 1003825, página 4: 54.730.851.778.811 ON. Confirmada pela ata da AGE de 25/03/2026, IPE 1019989, página 2 (grupamento só a partir de 20/04/2026). Não há PN desde a conversão de 12/01/2026 (IPE 991388, página 2) |

### Como cada valor é calculado

- **2018-03.** Primeiro vem a convenção do FF3: a ON, sem preço próprio, é avaliada ao preço da PN (AZUL4 a 38,20). O resultado, 47.769.588.119,60, confere com o `mktcap_serie_v2` da própria linha. Em seguida vem a regra 0 da v12.3 (`direitos_economicos_classe`, ON / 75), aplicada só a esta linha. A conta é a mesma das linhas da v12.4 a partir de 2018-05.
- **2026-03.** As ações ON emitidas são avaliadas ao preço p_ON 0,00022883 (AZUL53 a 228,83 por lote de 1.000.000). A regra 0 não se aplica, porque não há PN.

### Por que se usam as ações emitidas em 2026-03

A única tesouraria pública na data d é a de 88.679 PN em 31/12/2025 (DFP 2025). O equivalente em ON depois da conversão de 75 para 1 e do grupamento de 12/02 não está documentado em d. Por isso o script usa as ações emitidas. O efeito é de -1,6e-9 em ln.

## Colunas alteradas

As colunas mudam só nas duas linhas e só nas classes da entrada. Nos campos por classe, o nome da coluna termina com o sufixo da classe (`_ON` ou `_PN`).

- **Por classe:**
  - `estado_`, `q_`, `circ_`, `emitidas_` e `tes_`;
  - `doc_`, `tipo_doc_`, `versao_`, `ref_` e `ref_efetiva_`;
  - `pub_`, `utilizavel_desde_` e `idade_` (idade = d − ref, como no FF3);
  - `me_`.
- **Na linha:** `q_PN_total`, `idade_doc_max_dias` e `me_documental`.
- **Só em 2018-03:** `q_PNA..q_PND` e `me_PNA..me_PND` passam a 0. A DFP só tem ON e PN, como nos meses documentados vizinhos.

Os sinalizadores internos do FF3 ficam como estavam, porque descrevem o acervo do próprio FF3. São eles:

- `tem_documento` e `quantidade_comprovada_completa`;
- `recon_*`, `base_documento_*` e `n_eventos_*`;
- `tes_doc_*` e `estimada_*`.

A lista exata de colunas por linha está em `manifest.json` (`linhas_alteradas`).

## Travas (SystemExit)

O script para com SystemExit nos casos abaixo.

- **Origem:**
  - o sha256 da origem não é o da v12.4;
  - a regra 0 da Azul está ausente em alguma das 92 linhas mensais da origem em que a ON é avaliada ao preço da PN. A regra 0 não é rodada de novo sobre o arquivo; ela é aplicada só à linha nova de 2018-03.
- **Linha de destino:**
  - a linha mensal não existe;
  - a data d é outra;
  - `me_documental` já está preenchido;
  - alguma classe da entrada tem quantidade positiva e estado de origem fora de {ausente, indeterminado}. Uma classe zerada na entrada (a PN de 2026-03) tem de estar `zero_documentado` com quantidade 0.
- **Preço:** o preço da classe na linha (`p_PN` 38,20 em 2018-03, `p_ON` 0,00022883 em 2026-03) e `preco_mais_liquida` diferem do preço do documento, com tolerância relativa de 1e-9.
- **Evidência:**
  - o sha256 de um PDF de `data/audits/v15_20261024/c2/evidencias/` não confere;
  - um documento que fixa o valor foi entregue depois de d, ou a quantidade foi publicada depois de d.
- **Conferência da quantidade:**
  - emitidas − tesouraria ≠ quantidade;
  - em 2018-03, o valor pela convenção do FF3 é diferente do `mktcap_serie_v2`.
- **Saídas existentes:**
  - as saídas existem com conteúdo diferente do recalculado. Nesse caso o script recusa e não grava nada;
  - só parte das saídas existe.

  Se as saídas existem e são idênticas, o script não grava nada, ou seja, é idempotente. O parquet é comparado pelo conteúdo, porque os bytes mudam a cada gravação. O CSV é comparado pelo texto.

## Evidências

| Documento | Arquivo em `data/audits/v15_20261024/c2/evidencias/` | sha256 | Entrega |
|---|---|---|---|
| DFP 2017, RAD 72141 v2 | `72141_azul_dfp_2017_composicao_capital_direitos_pn.pdf` | d42c0277…864d | 09/03/2018 |
| ITR 1T25, RAD 147565 (corroboração da razão) | `147565_azul_itr_1t25_direitos_pn.pdf` | 60c8349f…07e5 | 14/05/2025 |
| Fato relevante, IPE 991388 | `991388_azul_fato_relevante_13012026_conversao_pn_on.pdf` | 941c93b9…688f | 13/01/2026 |
| Ata da RCA, IPE 1003825 | `1003825_azul_ata_rca_18022026_aumento_capital.pdf` | 062e8ca9…4f96 | 18/02/2026 |
| Ata da AGE, IPE 1019989 | `1019989_azul_ata_age_25032026_grupamento.pdf` | 33a03208…95a3 | 25/03/2026 |

Os PDFs do RAD 72141 e 147565 têm 8.388.608 bytes. O PDF real termina em `%%EOF`, e o resto do arquivo é zero; nada está truncado (conferido pelo verificador).

## Razão de 75 (ECONOMIC_RATIO)

A única linha `direitos_economicos_classe` que este script cria (2018-03) cita a fonte primária:

- DFP 72141, páginas 94 e 97;
- ITR 147565, página 71;
- IPE 991388, página 2;
- último mês com PN: 2025-12.

Essa citação **substitui a do "Insper"** nas 92 linhas `direitos_economicos_classe` da Azul do `data/research/ff3_capitalizacao_v12_3_20261018/correcoes_capitalizacao.csv`. Essas linhas não são reemitidas, e nenhum valor muda.

O ITR 147565 e o IPE 991388 são posteriores a 2018-03 e servem só de corroboração. O valor dessa linha se apoia apenas na DFP 72141, entregue antes de d.

## Registros do verificador (não alteram valores)

- **`mktcap_serie_v2` de 2026-03.** O valor da linha (12.530.557.080) implica cerca de 54,757 trilhões de ações, 0,05% acima do documento. Por isso ele não serve para reconciliar a quantidade: vale a do documento. A RCA, a AGE e o ITR 1T26 posterior concordam em 54.730.851.778.811.
- **Documentos de 26/03/2026.** O programa de recompra de 26/03/2026 e o aviso de aumento por subscrição privada (RCA de 26/03, entregue em 02/04/2026) foram examinados. Nenhum dos dois altera a quantidade em 31/03.
- **Linhas `dezembro_formacao`.** As linhas `dezembro_formacao` da Azul não aplicam a razão de 75, o que vem da v12.3. A formação lê só as linhas mensais.
- **Registro do caso.** Este caso é uma entrada de capitalização do FF3 (DOCUMENTED_QUANTITIES e linhas do CSV), não uma linha de `c2/regras_valor.json`.

## Saídas

- `capitalizacao_documental_contemporanea.parquet`: o mesmo esquema e a mesma ordem de linhas da v12.4.
- `correcoes_capitalizacao_v15.csv`: as colunas do CSV da v12.3, com 4 linhas:
  - 2018-03: ON e PN `quantidade_documental_fora_do_ff3`, e ON `direitos_economicos_classe` 1/75;
  - 2026-03: ON `quantidade_documental_fora_do_ff3`.
- `manifest.json`: o sha256 da origem, das evidências, do código e das saídas, as linhas e colunas alteradas e as notas.

As marcas da base v15 que dependem deste CSV estão descritas em [marcas_pendentes_v15.md](marcas_pendentes_v15.md).
