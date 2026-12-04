# Base viva com a capitalização única

A base viva vigente é a `viva_20261125_rodada3` (release `rodada3_base`, `latest` desde 03/12/2026). Ela leu o valor de mercado da capitalização da auditoria de 28/11/2026. Esta pasta refaz essa base trocando só a capitalização pela única (`data/research/ff3_capitalizacao_unica_20261203`, partes A, B e C). O painel, as camadas, as correções da v17, o universo e o mercado continuam os da `rodada3_base`, e as regras também.

Os scripts ainda não rodaram. Neste container só foram conferidos a sintaxe, o `ruff check --select E9,F` e testes sintéticos das provas da trava. A cadeia roda no computador do pesquisador.

## O mecanismo

A capitalização é uma tabela mensal com o valor de mercado documental (`me_documental`) de cada companhia. A única parte da tabela da auditoria e muda só `me_documental` das linhas que o pesquisador decidiu. Cada linha decidida traz a causa em `correcao_unica` e o valor anterior em `me_documental_antes_unica`:

| `correcao_unica` | o que faz | linhas mensais | lidas pela formação (fim de trimestre) |
|---|---|---|---|
| `A:erro_provado` | troca a quantidade de ações por um documento que prova o erro | 126 | 119 trocam o valor, 5 ganham valor, 2 continuam vazias |
| `B:recuo_fre` | dá valor a linhas vazias de 2011 e 2012 pelo FRE entregue até a data | 103 | 103 ganham valor (35 companhias; 2011-06 a 2012-03) |
| `B:NA:<causa>` | confirma o vazio, com a causa | 128 | nenhuma muda |
| `C:NA:escala_contradiz_capital` | esvazia o valor quando a escala de preço contradiz o capital | 6 | 2 perdem valor (BR_CVM_015369, 06/2016 e 09/2016); as outras 4 não são de fim de trimestre |

Contra a capitalização da auditoria, 233 células de `me_documental` mudam, e todas têm `correcao_unica`. Nenhuma outra coluna antiga muda. O `preflight.py` confere isso célula a célula.

Da capitalização, a formação lê só `me_documental` do mês da data de formação, que vira `market_value` (`marketdata/services/market_signals.py`). A formação não tem quebra por tamanho, carteira nem ranque. Por isso nenhuma outra célula muda nela.

A preparação da base deriva de `market_value` estas colunas:
- `ln_me`, `bm`, `ln_bm` e `bm_pl_total`;
- as marcas de cada uma: `_available_from`, `_known_at_signal`, `_admissible` e afins;
- os conjuntos `complete_mercado` e `complete_mercado_anterior`.

Há três efeitos indiretos:
1. **Limites por data.** `bm`, `ln_bm` e `bm_pl_total` são winsorizados nos percentis de cada data, tirados da população elegível. Uma linha que ganha, perde ou troca de valor pode mover o limite da data. Com o limite, muda a cópia winsorizada de outras companhias da mesma data. `ln_me` não é winsorizado.
2. **Cenários.** A contagem de um cenário só muda se o cenário exigir uma coluna que lê o valor de mercado.
3. **Amostra principal.** Na configuração da v17, `ln_me`, `bm` e afins são opcionais. Por isso a amostra principal (11.771 observações) não pode mudar.

### As marcas e uma decisão para o pesquisador

As camadas da `rodada3` (linhagem, catálogo B3 e marcas) são reaproveitadas sem mudança. Das colunas da formação, as marcas leem só a data do valor de mercado (`market_value_date`), que não muda; o valor em si elas não leem. A comparação da formação prova isso.

Há uma consequência. A marca `capitalizacao_viva_corrigida` continua a valer só nas 22 linhas da auditoria. Ela alimenta só cenários e a exportação, e não entra na amostra. As duas regras possíveis, iguais para todas as companhias, são:
- **(a) A marca cobre só as correções da auditoria.** É o padrão desta cadeia: as camadas ficam as da `rodada3`.
- **(b) A marca cobre também as linhas da formação com `correcao_unica` que mudou o valor.** É preciso refazer `marcas.csv` com o log da única em `live_capitalization`, como `data/research/base_viva_auditoria_20261128/montar.py` fez com a auditoria. Isso exige uma camada nova e uma causa de marca na trava. Esta cadeia ainda não faz isso.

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
- e também: `C:/motor_execucoes/rodada3_formacao`, `C:/motor_execucoes/rodada3_base` (o CSV de correções que a configuração cita), `data/research/base_viva_rodada3_20261201` (as camadas), `data/live/rodada3_base` e as duas pastas de capitalização.

`comum.assert_writable` recusa escrita em qualquer uma delas. O preflight tira um retrato de todas, com o tamanho e a data de cada arquivo, sem seguir junction e sem `__pycache__`. A trava confere o retrato no início e no fim, e a cópia também.

O que os scripts **gravam**:
- `C:/motor_execucoes/vivo_capunica/formacao/{A,B}`;
- `C:/motor_execucoes/vivo_capunica/base`;
- `data/live/bases/viva_20261125_capunica`;
- esta pasta.

Nenhum script apaga staging: se uma pasta já existe, o script para.

### O que cada passo faz e grava

1. **[preflight.py](preflight.py)**: grava `preflight.json`, `preflight/protegidos.json` (o retrato) e `preflight/` (a previsão). Confere:
   - **a capitalização**:
     - o sha256 do parquet é lido do `manifest.json` da curadoria **na hora**, sem ficar fixado, porque duas decisões pendentes ainda podem mudar até 4 + 3 linhas;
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
5. **[configurar_base.py](configurar_base.py)**: grava `C:/motor_execucoes/vivo_capunica/base/base.json` e `base/configuracao.json`. Parte de `base_rodada.json` da base vigente e troca só os três arquivos da formação B (`panel`, `returns`, `fallback_panel`) e a saída. Todo outro insumo precisa ter o sha256 do manifest da `viva_20261125_rodada3`.
6. **Preparação**, com `python -m marketdata prepare-estimation`.
7. **[trava.py](trava.py)**: grava `trava.json` e `trava/` (a configuração, `trava/mestra` e `trava/causas`). É a trava-mestra contra a `viva_20261125_rodada3`, com as provas descritas na seção seguinte.
8. **[copiar.py](copiar.py)**: copia a base aprovada para `data/live/bases/viva_20261125_capunica`, passando por uma pasta `.partial`. Cada arquivo precisa ter o sha256 que a trava registrou. Vão junto `base_rodada.json` e o CSV de correções que a configuração cita (`correcoes_valor_rodada3.csv`, o mesmo da `rodada3_base`).
9. **`conferir_kit --so-colunas`** e **`atualizar base … --so-montar`**: conferências sem registro.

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
| linhas lidas | 126 | 117 | 100 | 2 |
| ganham valor | 5 (uma em cada data: 2012-03, 2016-09, 2017-06, 2017-09, 2019-03) | — | 100 (25 em 2011-06, 26 em 2011-09, 24 em 2011-12, 25 em 2012-03) | — |
| perdem valor | — | — | — | 2 |

Na `base_principal` da v17:

| | A | B:NA | B:recuo_fre |
|---|---|---|---|
| linhas lidas | 126 | 11 | 20 |
| ganham valor | 5 (nas mesmas datas) | — | 20 (3 em 2011-06, 1 em 2011-09, 16 em 2012-03) |
| perdem valor | — | — | 0 |

As linhas de A que não ganham valor só trocam de valor.

**Para a rodada3**, o `preflight.py` mede o mesmo sobre a formação B e a base que a `rodada3_base` leu. Ele grava em `preflight/previsao.json`, `previsao_formacao_B.csv` e `previsao_base_principal.csv`:
- as linhas lidas por `correcao_unica` e por tipo de mudança;
- as datas com mudança;
- as datas de winsorização cujos limites de `bm`, `ln_bm` e `bm_pl_total` podem andar;
- uma estimativa das linhas que entram em `complete_mercado` ou saem dele.

A formação e a base da rodada3 têm as datas e o universo da auditoria. Por isso a previsão deve ficar perto da da v17. Os números que valem são os de `comparar_formacao.py` e `trava.py`.

Pela tabela da capitalização, as datas que podem mudar são as 49 com alguma linha de fim de trimestre que muda. Algumas datas aparecem em mais de uma parte:
- as 4 datas de 2011-06 a 2012-03, por B;
- 46 datas por A, de 2012-03 a 2025-12;
- 2016-06 e 2016-09, por C.

Nessas datas, os limites de `bm`, `ln_bm` e `bm_pl_total` podem andar.

## Quando a cadeia para

- **"a capitalização única mudou depois do preflight".** Uma das decisões pendentes regravou o parquet. Recomece do `preflight.py`, depois de apagar as pastas de staging (com autorização).
- **Um limite sem prova.** Confira `trava/causas/propagacao_limites.csv`:
  - `recalculado_igual_a` ou `recalculado_igual_b` falso: a população reconstruída não é a da preparação. Confira as colunas de admissibilidade em `observacoes_auditadas` antes de mexer na regra;
  - `linhas_sem_causa` preenchido: outra linha da população mudou. Isso é defeito, não efeito da capitalização.
- **Um cenário sem prova.** O cenário mudou sem exigir coluna que leia `market_value`. Confira caso a caso antes de concluir que o defeito é do código.

## Como refazer

Cada passo grava saídas que o passo seguinte confere pelo sha256. Para refazer a partir de um passo, refaça todos os seguintes. Para refazer as formações ou a base, apague `C:/motor_execucoes/vivo_capunica` (com autorização do pesquisador: é staging) e recomece do passo que a cria.

## Versionar

A pasta `data/` é ignorada pelo git: versione com `git add -f`, um arquivo de cada vez, depois de apagar `__pycache__`:
- os scripts e este LEIA_ME;
- `preflight.json` e `preflight/` (menos `protegidos.json`, que é grande e só vale no PC);
- `formacao/`, `base/configuracao.json`, `trava.json`, `trava/` e `conferencia_kit.json`.

Adicione-os antes de rodar a suíte, porque `test_docs_links.py` confere os links contra `git ls-files`.
