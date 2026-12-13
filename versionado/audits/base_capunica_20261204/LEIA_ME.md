# Base viva com a capitalização única

A base viva vigente é a `viva_20261125_rodada3` (release `rodada3_base`, `latest` desde 03/12/2026). Ela leu o valor de mercado da capitalização da auditoria de 28/11/2026. Esta pasta refaz essa base trocando só a capitalização pela única (`data/research/ff3_capitalizacao_unica_20261203`, partes A, B e C). O painel, as camadas, as correções da v17, o universo e o mercado continuam os da `rodada3_base`, e as regras também.

Os scripts ainda não rodaram. Neste container só foram conferidos a sintaxe, o `ruff check --select E9,F` e testes sintéticos das provas da trava e da camada de marcas. A cadeia roda no computador do pesquisador.

## O mecanismo

A capitalização é uma tabela mensal com o valor de mercado documental (`me_documental`) de cada companhia. A única parte da tabela da auditoria e muda só `me_documental` das linhas que o pesquisador decidiu. Cada linha decidida traz a causa em `correcao_unica` e o valor anterior em `me_documental_antes_unica`:

| `correcao_unica` | o que faz | linhas mensais | lidas pela formação (fim de trimestre) |
|---|---|---|---|
| `A:erro_provado` | troca a quantidade de ações por um documento que prova o erro | 126 | 119 trocam o valor, 5 ganham valor, 2 continuam vazias |
| `B:recuo_fre` | dá valor a linhas vazias de 2011 e 2012 pelo FRE entregue até a data | 107 | 107 ganham valor (36 companhias; 2011-06 a 2012-03) |
| `B:NA:<causa>` | confirma o vazio, com a causa | 124 | nenhuma muda |
| `C:NA:escala_contradiz_capital` | esvazia o valor quando a escala de preço contradiz o capital | 6 | 2 perdem valor (BR_CVM_015369, 06/2016 e 09/2016); as outras 4 não são de fim de trimestre |

Contra a capitalização da auditoria, 237 células de `me_documental` mudam, e todas têm `correcao_unica`. Nenhuma outra coluna antiga muda. O `preflight.py` confere isso célula a célula.

Da capitalização, a formação lê só `me_documental` do mês da data de formação, que vira `market_value` (`marketdata/services/market_signals.py`). A formação não tem quebra por tamanho, carteira nem ranque. Por isso nenhuma outra célula muda nela.

A preparação da base deriva de `market_value` estas colunas:
- `ln_me`, `bm`, `ln_bm` e `bm_pl_total`;
- as marcas de cada uma: `_available_from`, `_known_at_signal`, `_admissible` e afins;
- os conjuntos `complete_mercado` e `complete_mercado_anterior`.

Há três efeitos indiretos:
1. **Limites por data.** `bm`, `ln_bm` e `bm_pl_total` são winsorizados nos percentis de cada data, tirados da população elegível. Uma linha que ganha, perde ou troca de valor pode mover o limite da data. Com o limite, muda a cópia winsorizada de outras companhias da mesma data. `ln_me` não é winsorizado.
2. **Cenários.** A contagem de um cenário só muda se o cenário exigir uma coluna que lê o valor de mercado.
3. **Amostra principal.** Na configuração da v17, `ln_me`, `bm` e afins são opcionais. Por isso a amostra principal (11.771 observações) não pode mudar.

### As marcas e a decisão do pesquisador

As camadas da `rodada3` (linhagem, revisões, catálogo B3) são reaproveitadas sem mudança. Das colunas da formação, elas e as marcas leem só a data do valor de mercado (`market_value_date`), que não muda; o valor em si nenhuma lê. A comparação da formação prova isso.

A exceção é a marca `capitalizacao_viva_corrigida`. Ela diz que o valor de mercado da linha veio de uma correção da curadoria viva da capitalização. `marketdata/live/base.row_flags` a liga em toda linha cujo mês de `market_value_date` está num log de `live_capitalization`, e nenhuma outra marca lê esses logs. Ela não tira a linha da amostra. Os leitores dela, em `prepare-estimation` (`join_row_flags`), são:
- a coluna em `base_principal` e em `observacoes_auditadas`;
- os cenários que a usam como marca de exclusão (`scenario_flags`; na configuração da v17 nenhum usa, mas a trava confere qualquer um);
- a exportação: a coluna em `base_gretl.parquet` e a contagem em `summary.row_flags` do manifest.

As duas regras possíveis, iguais para todas as companhias, são:
- **(a) A marca cobre só as correções da auditoria.** As camadas ficam as da `rodada3`: a marca continua nas 22 linhas da auditoria (mais as 3 do Bloco 8).
- **(b) A marca cobre também toda linha da formação cujo mês tem `correcao_unica` que mudou o valor** (ganha, perde ou troca de valor; o vazio que continua vazio e os `B:NA` não mudam e não ganham a marca).

**O pesquisador decidiu pela regra (b) em 05/12/2026: a marca cobre também as linhas corrigidas pela única. É a que a cadeia usa (`REGRA_MARCA = "b"` em [comum.py](comum.py)).** Com ela, quem filtra pelas correções da curadoria viva acha também as da única; com (a), uma linha cujo valor de mercado mudou pela única ficaria sem a marca, ao contrário das 22 da auditoria. A regra (a), recusada, continua implementada: com a constante em `"a"`, o passo `marcas.py` não roda, `row_flags` fica o da `rodada3` e a trava reprova qualquer mudança na marca. Mudar a constante depois muda `comum.py`, e a cadeia recomeça do `preflight.py`.

Na regra (b), [marcas.py](marcas.py) faz a camada nova como `data/research/base_viva_auditoria_20261128/montar.py` fez com a auditoria. O log da marca (`log_marca.csv`, de `comum.mark_log`) tem as linhas mensais com `correcao_unica` cujo `me_documental` difere de `me_documental_antes_unica` (237) e as 22 da auditoria. A camada é o `marcas.csv` da `rodada3` com a marca ligada, pela mesma regra de `row_flags` (`base._flag`, pelo mês de `market_value_date`), nas linhas que esse log acerta. Ela vai para uma pasta nova do staging, `C:/motor_execucoes/vivo_capunica/marcas`, com o sha256 de cada arquivo em `marcas/camada.json`.

## A cadeia

Rode da raiz, no Windows (PowerShell), uma etapa de cada vez e sem testes durante as rodadas. Cada script para e explica o motivo quando algo foge do esperado.

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$env:MKL_CBWR = "COMPATIBLE"
$env:PYTHONUTF8 = "1"
$env:PYTHONHASHSEED = "0"
$env:POLARS_MAX_THREADS = "2"
$py = "C:/Users/hcarr/anaconda3/envs/P314/python.exe"

& $py data/audits/base_capunica_20261204/preflight.py
& $py data/audits/base_capunica_20261204/configurar_formacao.py
& $py -m marketdata formation C:/motor_execucoes/vivo_capunica/formacao/A/formacao.json
& $py -m marketdata formation C:/motor_execucoes/vivo_capunica/formacao/B/formacao.json
& $py data/audits/base_capunica_20261204/comparar_formacao.py
& $py data/audits/base_capunica_20261204/marcas.py              # só na regra b
& $py data/audits/base_capunica_20261204/configurar_base.py
& $py -m marketdata prepare-estimation C:/motor_execucoes/vivo_capunica/base/base.json
& $py data/audits/base_capunica_20261204/trava.py
& $py data/audits/base_capunica_20261204/copiar.py
& $py data/audits/instrumento_20261031/conferir_kit.py --base data/live/bases/viva_20261125_capunica --release rodada3 --so-colunas --saida data/audits/base_capunica_20261204/conferencia_kit.json
& $py -m marketdata atualizar base capunica_base --base data/live/bases/viva_20261125_capunica --anterior rodada3_base --so-montar
```

A última linha monta o release e roda as conferências da leitura e do catálogo em `C:/motor_execucoes/vivo_capunica_base/publicacao`. Ela **não registra nada**: `data/live` e o catálogo não mudam.

### Registro no catálogo, só depois da aprovação do pesquisador

Não faz parte da cadeia. Rode só depois que o pesquisador aprovar `trava.json`, `conferencia_kit.json` e as conferências do passo `--so-montar`:

```powershell
& $py -m marketdata atualizar base capunica_base --base data/live/bases/viva_20261125_capunica --anterior rodada3_base
```

Esse comando copia o release para `data/live/capunica_base` e o registra como `latest`. Antes, guarde uma cópia de `data/live/catalogo_live.json`, como na execução da rodada3. Depois do registro, nenhum script desta pasta roda de novo.

### Pastas

O que os scripts **só leem**:
- protegidas: `data/live/bloco8_3`, `data/live/bases/viva_20261125_auditoria`, `data/live/rodada3`, `data/live/bases/viva_20261125_rodada3` e `C:/motor_execucoes/vivo_rodada3`;
- e também: `C:/motor_execucoes/rodada3_formacao`, `C:/motor_execucoes/rodada3_base` (o CSV de correções que a configuração cita), `data/research/base_viva_rodada3_20261201` (as camadas, inclusive o `marcas.csv` de que a camada nova parte), `data/live/rodada3_base` e as duas pastas de capitalização (inclusive o log da auditoria, `correcoes_capitalizacao_auditoria.csv`).

`comum.assert_writable` recusa escrita em qualquer uma delas. O preflight tira um retrato de todas, com o tamanho e a data de cada arquivo, sem seguir junction e sem `__pycache__`. A trava confere o retrato no início e no fim, e a cópia também.

O que os scripts **gravam**:
- `C:/motor_execucoes/vivo_capunica/formacao/{A,B}`;
- `C:/motor_execucoes/vivo_capunica/marcas` (só na regra b);
- `C:/motor_execucoes/vivo_capunica/base`;
- `data/live/bases/viva_20261125_capunica`;
- esta pasta.

Nenhum script apaga staging: se uma pasta já existe, o script para.

### O que cada passo faz e grava

1. **[preflight.py](preflight.py)**: grava `preflight.json`, `preflight/protegidos.json` (o retrato) e `preflight/` (a previsão). Confere:
   - **a capitalização**:
     - o sha256 do parquet é lido do `manifest.json` da curadoria **na hora**, sem ficar fixado. As duas decisões que podiam mudar 4 + 3 linhas foram tomadas em 05/12/2026 (a outra posição da mesma data para a posição só aumento, que deu valor às 4 linhas da 022454, e a janela de 30 dias, que mantém as 3), mas a leitura na hora continua: qualquer regravação da capitalização recomeça a cadeia;
     - as partes são A, B e C;
     - a origem é a capitalização da auditoria (`2b6d4b36…`);
     - célula a célula, ela difere da origem só como descrito acima.
   - **a base vigente**: cada um dos 77 arquivos de `viva_20261125_rodada3` tem o sha256 da lista versionada da execução de 03/12/2026.
   - **o catálogo**: `rodada3_base` é o `latest` e cita esta base, e `capunica_base` está livre.
   - **as formações da rodada3**: leram a capitalização da auditoria, e o painel da B é o que a base leu.
   - **os insumos mantidos**: todos existem com o sha256 do manifest da base.

   Todo passo seguinte para se a capitalização não for mais a que o preflight aprovou.
2. **[configurar_formacao.py](configurar_formacao.py)**: grava `formacao/configuracao.json`. Copia as configurações A e B da rodada3 e troca só `inputs.market_capitalization` e `output`. Cada insumo mantido precisa ter o sha256 do manifest da formação da rodada3.
3. **Formações A e B**, com `python -m marketdata formation`, cerca de 30 s cada.
4. **[comparar_formacao.py](comparar_formacao.py)**: grava `formacao/comparacao.json`, `celulas_A.csv` e `celulas_B.csv`. Compara cada formação com a da rodada3, arquivo por arquivo e sem tolerância:
   - Fora de `painel_formacao.parquet` e `manifest.json`, os arquivos têm de ser iguais byte a byte.
   - No painel, só pode mudar `market_value`, e só numa linha cujo mês tem `correcao_unica`. O valor anterior tem de ser `me_documental_antes_unica` e o novo, `me_documental` (vazio só com vazio, 1e-12 relativo). A classe da célula é `capitalizacao_unica:<correcao_unica>`.
   - Toda linha esperada tem a sua célula, e toda linha da formação nova lê o valor novo.
   - No manifesto mudam só a capitalização, a saída e `market_signals.filled.market_value`. Essa contagem é recontada nos dois painéis e tem de ser igual à antiga mais as linhas que ganham valor menos as que perdem.
   - A identidade do código tem de ser igual. Nada mudou em `marketdata/` desde o commit da rodada3, `3efd4b2`.
   - Um ruído reprova.
5. **[marcas.py](marcas.py)** (só na regra b): grava `C:/motor_execucoes/vivo_capunica/marcas/{marcas.csv, log_marca.csv, marcas_novas.csv}` e, nesta pasta, `marcas/camada.json` (contagens, fontes e sha256) com cópias do log e das linhas novas. Confere:
   - o `marcas.csv` da `rodada3` é o que a `viva_20261125_rodada3` leu, e regravado dá o mesmo texto;
   - as chaves dele são as linhas da formação B nova, e o log acerta as mesmas linhas em A e em B;
   - as linhas acertadas pela única são exatamente as que têm célula de `market_value` em `formacao/celulas_B.csv`: toda linha que mudou de valor ganha a marca, e nenhuma outra. Um desencontro (`market_value_date` noutro mês que a data de formação, ou vazio) para o passo;
   - as 22 da auditoria já estavam marcadas;
   - contra a camada da `rodada3`, só `capitalizacao_viva_corrigida` muda, de false para true, exatamente nas linhas novas.
6. **[configurar_base.py](configurar_base.py)**: grava `C:/motor_execucoes/vivo_capunica/base/base.json` e `base/configuracao.json`. Parte de `base_rodada.json` da base vigente e troca só os três arquivos da formação B (`panel`, `returns`, `fallback_panel`), na regra b também `row_flags` (para a camada aprovada por `marcas.py`), e a saída. Todo outro insumo precisa ter o sha256 do manifest da `viva_20261125_rodada3`.
7. **Preparação**, com `python -m marketdata prepare-estimation`.
8. **[trava.py](trava.py)**: grava `trava.json` e `trava/` (a configuração, `trava/mestra` e `trava/causas`). É a trava-mestra contra a `viva_20261125_rodada3`, com as provas descritas na seção seguinte.
9. **[copiar.py](copiar.py)**: copia a base aprovada para `data/live/bases/viva_20261125_capunica`, passando por uma pasta `.partial`. Cada arquivo precisa ter o sha256 que a trava registrou. Vão junto `base_rodada.json`, o CSV de correções que a configuração cita (`correcoes_valor_rodada3.csv`, o mesmo da `rodada3_base`) e, na regra b, a camada de marcas que a base leu (`marcas.csv`, com o sha256 aprovado por `marcas.py`), para a base publicada não depender do staging.
10. **`conferir_kit --so-colunas`** e **`atualizar base … --so-montar`**: conferências sem registro.

## O que a trava aceita

Toda célula de `base_principal` que muda precisa de causa lida fora das bases. **Qualquer outra diferença reprova.**

**Causa direta.** É uma causa por `correcao_unica`, com o nome `capitalizacao_unica:<correcao_unica>`. Ela cobre as células de `market_value` da formação B classificadas por `comparar_formacao.py`. Pelo `column_map` da v17 (o do Bloco 8), cada uma cobre, na própria linha, as colunas que leem `market_value`:
- `market_value`, `ln_me`, `bm`, `ln_bm` e `bm_pl_total`;
- as marcas de cada uma;
- `complete_mercado` e `complete_mercado_anterior`.

O limite é 2,0 relativo, porque `ln_bm` pode trocar de sinal. Ganhar ou perder valor não tem magnitude.

**Efeitos indiretos.** Todos têm a causa `propagacao:capitalizacao_unica` e uma prova em `trava/causas/`, nunca uma exceção genérica:

| efeito | quando passa | arquivo |
|---|---|---|
| limite por data (`limites_winsorizacao*.parquet`) que muda | Três condições: (1) a variável lê `market_value`; (2) os percentis recalculados sobre a população elegível de A e de B (`observacoes_auditadas` com `formation_eligible`, só valores admissíveis, pela função `admissible` e o `quantile` da preparação) são os gravados; (3) a população da data só difere entre A e B em linhas com causa direta. Então, pondo em B os valores de A nessas linhas, volta-se à população de A: a mudança do limite vem toda da capitalização. Cada limite provado entra como exceção nominal da trava-mestra, com o motivo que nomeia as linhas, e passa mesmo acima de 10%. Um limite que muda sem prova reprova, qualquer que seja o tamanho. | `propagacao_limites.csv` |
| cópia winsorizada (`_winsor`, `_winsor_w25`) de outra linha | A trava-mestra recalcula toda cópia de B com os limites de B. A cópia que muda fora das linhas com causa direta precisa de um limite provado na data dela. | `propagacao_copias_winsor.csv` |
| contagem de um cenário | O cenário exige uma regressora obrigatória, um denominador positivo ou uma marca de exclusão que lê `market_value`, e a mudança cabe no número de linhas e de companhias da base com causa direta. `main` nunca muda. | `propagacao_cenarios.csv` |
| linha nova ou retirada | Só com causa direta numa coluna que decide a amostra e lê `market_value`. Na configuração da v17 nenhuma lê, então a amostra principal não pode mudar. | `linhas_base_*.csv` |

**A marca (só na regra b).** A causa `marca:capitalizacao_unica` é lida de `C:/motor_execucoes/vivo_capunica/marcas/marcas_novas.csv` e cobre só a coluna `capitalizacao_viva_corrigida`. Ela passa só com as linhas previstas e reprova qualquer outra:

| efeito | quando passa | onde |
|---|---|---|
| célula da marca em `base_principal` | Toda célula da coluna tem a causa da marca, vai de false para true e cai numa linha de `marcas_novas.csv`. Toda linha prevista que está na base tem a sua célula. | `trava.json`, `depois_da_mestra.marca` |
| célula da marca em `observacoes_auditadas` | A mesma regra, nas linhas da tabela. | `trava.json`, `observacoes_auditadas.marca` |
| contagem de um cenário que usa a marca | A marca só tira linhas: o cenário não pode ganhar observação, e a mudança cabe nas linhas e companhias da base com marca nova (mais as com causa direta, se o cenário também ler `market_value`). `main` nunca muda. | `propagacao_cenarios.csv` |
| exportação | Em `base_gretl.parquet`, a coluna da marca muda só nas linhas previstas, de 0 para 1, com as mesmas linhas. Em `summary.row_flags`, a contagem da marca sobe exatamente o número de linhas da base com marca nova. | `marca_exportacao.json` |

Na regra a não há essa causa: qualquer mudança na marca, num cenário que a usa ou na exportação dela reprova. O manifest da base B tem de citar a camada aprovada (regra b) ou a da `rodada3` (regra a).

Além disso:
- As colunas de histórico são recontadas. Elas não leem `market_value`, então se uma mudar, a trava reprova.
- A configuração usada só pode diferir da `rodada3_base` nos insumos e na saída.
- Nas linhas com correção, em `base_principal` e em `observacoes_auditadas`:
  - `market_value` de A é `me_documental_antes_unica`, e o de B é `me_documental`;
  - em B, `ln_me` = ln(`market_value`).
- `observacoes_auditadas`, o arquivo que o release publica como `formation_rows`, é comparado célula a célula:
  - só passa uma célula com causa direta numa coluna que lê `market_value`, ou uma cópia winsorizada com limite provado;
  - nenhuma linha pode ficar só num lado;
  - o esquema tem de ser o mesmo.
- O manifest da base cita a formação B aprovada, e o da formação cita a capitalização aprovada.
- A identidade do código tem de ser a mesma da `rodada3_base`.

## A previsão

Contra a v17, a curadoria já mediu a mudança (`efeito_v17` em [manifest.json](../../research/ff3_capitalizacao_unica_20261203/manifest.json)).

No painel de formação da v17:

| | A | B:NA | B:recuo_fre | C |
|---|---|---|---|---|
| linhas lidas | 126 | 113 | 104 | 2 |
| ganham valor | 5 (uma em cada data: 2012-03, 2016-09, 2017-06, 2017-09, 2019-03) | — | 104 (26 em 2011-06, 27 em 2011-09, 25 em 2011-12, 26 em 2012-03) | — |
| perdem valor | — | — | — | 2 |

Na `base_principal` da v17:

| | A | B:NA | B:recuo_fre |
|---|---|---|---|
| linhas lidas | 126 | 10 | 21 |
| ganham valor | 5 (nas mesmas datas) | — | 21 (3 em 2011-06, 1 em 2011-09, 17 em 2012-03) |
| perdem valor | — | — | 0 |

As linhas de A que não ganham valor só trocam de valor.

**Para a rodada3**, o `preflight.py` mede o mesmo sobre a formação B e a base que a `rodada3_base` leu. Ele grava em `preflight/previsao.json`, `previsao_formacao_B.csv` e `previsao_base_principal.csv`:
- as linhas lidas por `correcao_unica` e por tipo de mudança;
- as datas com mudança;
- as datas de winsorização cujos limites de `bm`, `ln_bm` e `bm_pl_total` podem andar;
- uma estimativa das linhas que entram em `complete_mercado` ou saem dele.

A formação e a base da rodada3 têm as datas e o universo da auditoria. Por isso a previsão deve ficar perto da da v17. Os números que valem são os de `comparar_formacao.py` e `trava.py`.

### A previsão da marca

O log da regra b tem 259 linhas mensais: 237 da única (124 `A:erro_provado`, 107 `B:recuo_fre`, 6 `C`) e 22 da auditoria. São 255 de fim de trimestre (233 da única), sem sobreposição entre as duas origens. Medido neste container sobre o painel de formação e a `base_principal` da v17 (os mesmos de `efeito_v17`), com a regra de `row_flags` (mês de `market_value_date`):

| | formação | `base_principal` |
|---|---|---|
| `A:erro_provado` | 124 (as 2 vazias não ganham) | 124 |
| `B:recuo_fre` | 104 | 21 |
| `C` | 2 | 0 |
| **ganham a marca na regra b** | **230** | **145** |
| da auditoria (já marcadas na rodada3) | 22 | 22 |

Na v17, o casamento pelo mês de `market_value_date` e pelo da data de formação dão as mesmas 230 linhas, sem desencontro (recontado em 05/12/2026 sobre a capitalização decidida). Na regra a, nenhuma linha ganha a marca.

Para a rodada3, o `preflight.py` mede o mesmo, para as duas regras, em `preflight/previsao.json` (chave `marca`), `previsao_marca.csv` e `log_marca.csv`:
- na formação B da rodada3, contra o `marcas.csv` que a `rodada3_base` leu (deve ter 25 linhas marcadas: as 22 da auditoria e as 3 do Bloco 8);
- em `base_principal` e `observacoes_auditadas` da `viva_20261125_rodada3`, contra a coluna da marca;
- por origem e por data, e o desencontro entre os dois casamentos por mês.

Espera-se perto de 230 linhas novas na formação (255 marcadas ao todo) e de 145 na `base_principal`. Os números que valem são os de `marcas/camada.json` e `trava.json`.

Pela tabela da capitalização, as datas que podem mudar são as 49 com alguma linha de fim de trimestre que muda. Algumas datas aparecem em mais de uma parte:
- as 4 datas de 2011-06 a 2012-03, por B;
- 46 datas por A, de 2012-03 a 2025-12;
- 2016-06 e 2016-09, por C.

Nessas datas, os limites de `bm`, `ln_bm` e `bm_pl_total` podem andar.

## Quando a cadeia para

- **"a capitalização única mudou depois do preflight".** O parquet foi regravado (as decisões de 05/12/2026 já estão nele; outra mudança da curadoria regravaria de novo). Recomece do `preflight.py`, depois de apagar as pastas de staging (com autorização).
- **Um limite sem prova.** Confira `trava/causas/propagacao_limites.csv`:
  - `recalculado_igual_a` ou `recalculado_igual_b` falso: a população reconstruída não é a da preparação. Confira as colunas de admissibilidade em `observacoes_auditadas` antes de mexer na regra;
  - `linhas_sem_causa` preenchido: outra linha da população mudou. Isso é defeito, não efeito da capitalização.
- **Um cenário sem prova.** O cenário mudou sem exigir coluna que leia `market_value` nem a marca, ou um cenário que só lê a marca ganhou observação. Confira caso a caso antes de concluir que o defeito é do código.
- **`marcas.py` para com "as linhas da única acertadas pelo log não são as de celulas_B.csv".** A marca casa pelo mês de `market_value_date`, e a comparação da formação, pelo da data de formação. Confira as linhas citadas: uma data do valor de mercado vazia ou noutro mês é um caso para decidir, não um defeito a contornar.
- **Uma célula da marca fora das previstas.** A marca mudou numa linha que o log não acerta (ou na regra a). Isso é defeito, não efeito da capitalização.

## Como refazer

Cada passo grava saídas que o passo seguinte confere pelo sha256. Para refazer a partir de um passo, refaça todos os seguintes. Para refazer as formações, as marcas ou a base, apague `C:/motor_execucoes/vivo_capunica` (ou só a subpasta do passo) (com autorização do pesquisador: é staging) e recomece do passo que a cria.

## Versionar

A pasta `data/` é ignorada pelo git: versione com `git add -f`, um arquivo de cada vez, depois de apagar `__pycache__`:
- os scripts e este LEIA_ME;
- `preflight.json` e `preflight/` (menos `protegidos.json`, que é grande e só vale no PC);
- `formacao/`, `marcas/` (na regra b), `base/configuracao.json`, `trava.json`, `trava/` e `conferencia_kit.json`.

Adicione-os antes de rodar a suíte, porque `test_docs_links.py` confere os links contra `git ls-files`.

## Resultado

### Cadeia (05/12/2026, 01:23 a 01:29 UTC, no commit e3fbcab)

Todos os passos saíram com código 0. Os logs estão em `execucao/`.

- `comparar_formacao`: 230 células de `market_value` em A e em B, todas com causa.
- `marcas.py`: 230 marcas novas (255 ao todo).
- `trava.py`: `tudo_ok`. Os 76 limites que mudaram têm prova, 0 cenários mudaram e 145 marcas novas entram na base.
- Na `base_principal`, a previsão se confirmou: 26 linhas ganham valor de mercado, 119 trocam e 0 perdem.
- `complete_mercado`: 14 linhas entram e nenhuma sai (de 9.522 para 9.536).
- `conferir_kit --so-colunas` deu `tudo_ok`, e no `--so-montar` as conferências da leitura e do catálogo deram ok.

### Registro no catálogo (05/12/2026, 02:03 a 02:04 UTC, no commit 65089b02)

O pesquisador confirmou por escrito, às 02:03 UTC: "Confirmo registrar capunica_base como latest".

**O que foi feito:**
- Antes do registro, guardei uma cópia do catálogo em `data/live/catalogo_live_antes_capunica_20261205.json`. Há outra cópia em `execucao/catalogo_live_antes_registro.json`. O sha256 das duas é `cb39ca084ab6ae0a641d3979ba3257d8dc32187cfc0452fbbd3aae1e88feadc5`, igual ao do catálogo antes.
- O comando foi `atualizar base capunica_base --base data/live/bases/viva_20261125_capunica --anterior rodada3_base`. Ele saiu com código 0, em 1,3 min, com pico de 2,7 GB. O log está em `execucao/registro.log`.

**Resultado:**
- O catálogo depois tem sha256 `43062bc90d766248c465a7e5b3ee1c381035f84e844d98eb0aa626932e129a09`.
- O `latest` passou de `rodada3_base` para `capunica_base`. As 6 entradas antigas continuam no catálogo, sem nenhuma mudança: `bloco7_1`, `bloco8_1`, `bloco8_2`, `bloco8_3`, `rodada3` e `rodada3_base`.
- `Fundamentals("latest")` lê `capunica_base`.
- `data/live/capunica_base` tem 45 arquivos (527 MB). O painel é o mesmo da `rodada3_base`, com sha256 `c4dabc66…`.
- As conferências do registro (`conferir_leitura` e `conferir_catalogo`) deram ok.

**sha256 da base** (`data/live/bases/viva_20261125_capunica`):
- `base_principal.parquet`: `1afb9d43c0a63f1cd11f1e8372b02aebeeae12eeeb82247f45ef8c846b277080`
- `observacoes_auditadas.parquet`: `e434999885fd5193df70cf85487f9d024a815fa42186b0b78ce43f97ac549c16`
- `config_used.json`: `1f7067a6db489f81601acc44d148920decd5742b1072ce64742f06de24c69230`

**Os protegidos ficaram iguais:**
- `bloco8_3/painel_fundamentos.parquet`: `47b3e2b6…`
- `viva_20261125_auditoria/base_principal.parquet`: `02b74ab3…`
- `viva_20261125_rodada3/base_principal.parquet`: `8bed6539…`

Os arquivos de `data/live` não são versionados.
