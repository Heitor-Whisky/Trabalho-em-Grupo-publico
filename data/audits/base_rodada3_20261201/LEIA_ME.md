# Base viva sobre o painel da rodada3

O release `rodada3` (01/12/2026, anterior `bloco8_3`) publicou um painel contábil novo, mas a base viva ainda é a `viva_20261125_auditoria`, preparada sobre o painel do `bloco8_1`, igual byte a byte ao do `bloco8_3`. Esta pasta refaz a base viva sobre o painel novo. Ela muda só o que decorre do painel e publica a base como release `rodada3_base`.

## O mecanismo

A base não lê o painel contábil direto. Ela segue três passos:

1. **Formação.** Em cada fim de trimestre, a formação escolhe para cada companhia a demonstração mais recente já entregue (pela `knowledge_date`) e com até 200 dias. Os valores contábeis dessa demonstração são copiados para a linha da companhia naquela data. O mercado (preços, candidatos, capitalização) não vem do painel e não muda.
2. **Camadas.** Fazem a trilha de cada valor: a linhagem (de que conta e documento ele veio), a regra B3 de escopo e as marcas por linha.
3. **Preparação.** Deriva as razões da base, confere cada valor contra a linhagem, aplica as correções de valor da v17 e winsoriza por data.

O painel da rodada3 difere do antigo só por quatro coisas:

- **Três regras do pesquisador**, iguais para todas as companhias (`data/live/regras_release`):
  - `quebras_receita_20261130`: o TTM de receita que atravessa uma quebra de apresentação passa à rota do acumulado ou fica vazio, com causa.
  - `ebitda_dfc_20261129`: EBITDA e D&A passam a ser lidos da DFC.
  - `caixa_aplicacoes_20261130`: as aplicações financeiras entram em variáveis novas.
- **A Smart Fit (BR_CVM_024260)**, a única companhia com entrada nova. Duas primeiras versões com erro provado saíram (`data/live/versoes_fora.json`). A reapresentação vale a partir da data em que foi entregue. Por isso, em algumas datas, a formação escolhe outra demonstração da Smart Fit ou nenhuma.

Uma célula da base pode mudar só se for cópia de uma célula do painel que mudou, e essa célula do painel precisa ter uma causa. As causas aceitas são:

- **A regra do release que a cobre.** É recalculada com `marketdata/live/rules.py`, como o release faz.
- **A Smart Fit.**
- **O resumo**, que acompanha as regras.
- **O ruído** abaixo de 1e-9 relativo que o próprio release aceitou ao travar o painel (`rules.differs`).

Qualquer outra mudança reprova a cadeia.

## As duas decisões (pesquisador, 01/12/2026)

As duas ficam em `comum.py`. As duas alternativas estão implementadas.

- **`CORRECOES_V17`.** As correções de valor da v17 (`correcoes_valor_v17.csv`) põem NA ou um valor documentado numa célula (companhia, referência, variável) sem olhar o valor que o painel traz. Algumas tratam o mesmo defeito que a regra das quebras agora trata no próprio painel: o TTM de receita que mistura bases.
  - `"so_sobre_valor_corrigido"` (padrão): a correção só vale sobre o valor que ela corrigiu. Quando a célula do painel da rodada3 difere da do `bloco8_3` (comparação exata, e nulo conta como valor), a correção é retirada. Cada correção retirada precisa ter mudado por uma regra do release; se não, a cadeia para. As retiradas ficam em `base/correcoes_valor_retiradas.csv`, com o valor antigo, o novo e a regra.
  - `"sempre"`: o arquivo da v17 fica como está.
- **`MARCAS_5C`.**
  - `True` (padrão): as marcas ganham três colunas da frente 5c: `ttm_perimetro_misto`, `exercicio_nao_civil` e `ttm_quebra_apresentacao`. Marcas alimentam só cenários e a exportação, nunca a amostra principal. A trava e a comparação das camadas declaram essas colunas como novas, e os cenários não mudam.
  - `False`: as marcas ficam como estão.

Mudar uma decisão invalida o `preflight.json`, e a cadeia recomeça do passo 1.

## A cadeia

Rode da raiz, no Windows (PowerShell), uma etapa de cada vez e sem testes durante as rodadas. Cada script para e explica o motivo quando algo foge do esperado.

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$env:MKL_CBWR = "COMPATIBLE"
$env:PYTHONUTF8 = "1"
$env:PYTHONHASHSEED = "0"
$env:POLARS_MAX_THREADS = "2"
$py = "C:/Users/hcarr/anaconda3/envs/P314/python.exe"

& $py data/audits/base_rodada3_20261201/preflight.py
& $py data/audits/base_rodada3_20261201/configurar_formacao.py
& $py -m marketdata formation C:/motor_execucoes/rodada3_formacao/A/formacao.json
& $py -m marketdata formation C:/motor_execucoes/rodada3_formacao/B/formacao.json
& $py data/audits/base_rodada3_20261201/comparar_formacao.py
& $py data/research/base_viva_rodada3_20261201/montar.py
& $py data/audits/base_rodada3_20261201/configurar_base.py
& $py -m marketdata prepare-estimation C:/motor_execucoes/rodada3_base/base.json
& $py data/audits/base_rodada3_20261201/trava.py
& $py data/audits/base_rodada3_20261201/copiar.py
& $py -m marketdata atualizar base rodada3_base --base data/live/bases/viva_20261125_rodada3 --anterior rodada3 --so-montar
& $py -m marketdata atualizar base rodada3_base --base data/live/bases/viva_20261125_rodada3 --anterior rodada3
& $py data/audits/instrumento_20261031/conferir_kit.py --base data/live/bases/viva_20261125_rodada3 --release rodada3 --so-colunas --saida data/audits/base_rodada3_20261201/conferencia_kit.json
```

Os scripts só leem as pastas protegidas:

- `data/live/bloco8_3`
- `data/live/rodada3`
- `data/live/bases/viva_20261125_auditoria`
- `C:/motor_execucoes/auditoria_20261128_formacao`
- `C:/motor_execucoes/auditoria_20261128_base`
- `C:/motor_execucoes/vivo_rodada3`
- `C:/motor_execucoes/ebitda_divulgado_20261129`
- `data/audits/ebitda_divulgado_calibracao_20261129`

O staging fica em `C:/motor_execucoes/rodada3_formacao/{A,B}` e `C:/motor_execucoes/rodada3_base`. Nenhum script apaga staging: se uma pasta já existe, o script para.

### O que cada passo faz

1. **[preflight.py](preflight.py)**
   - Confere as decisões e o recibo da rodada3: anterior `bloco8_3`, sha256 do painel, dos documentos, da linhagem e das mudanças, as três regras com o sha256 do recibo, as versões retiradas, a Smart Fit como única entrada nova, o mercado igual ao do `bloco8_3`.
   - Confere o catálogo (`rodada3` é o `latest` e `rodada3_base` está livre), a pasta da rodada `vivo_rodada3` com o portão PIT aprovado contra o `bloco8_3`, e os arquivos protegidos.
   - Grava `preflight.json`. Os passos seguintes exigem que ele esteja aprovado e atual.
2. **[configurar_formacao.py](configurar_formacao.py)**
   - Copia as configurações das formações A e B da auditoria e troca só `inputs.panel` e a saída.
   - O painel antigo precisa ser o do `bloco8_1`, com o sha256 do painel do `bloco8_3`.
   - Cada insumo mantido precisa ter o sha256 do manifesto da auditoria.
3. **Formações A e B**, com `python -m marketdata formation`.
4. **[comparar_formacao.py](comparar_formacao.py)**
   - Compara o painel antigo com o novo, célula a célula, e classifica cada célula que mudou: regra, resumo, ruído, Smart Fit (versão retirada ou entrada nova) ou sem causa. Grava `formacao/celulas_painel.csv`.
   - Confere essa classificação contra o `mudancas_vs_bloco8_3.parquet` e as contagens por regra do recibo.
   - Compara cada formação com a da auditoria, arquivo por arquivo e sem tolerância. Uma célula da formação só passa se for cópia fiel de uma célula classificada do painel.
   - Uma troca de demonstração só passa na Smart Fit. Para passar, o seletor da formação precisa reproduzir as duas referências, a observação antiga precisa ser da versão retirada e a nova precisa ser a reapresentação, com a data de entrega dela.
   - Grava `formacao/` e `formacao/comparacao.json`.
5. **[montar.py](../../../research/base_viva_rodada3_20261201/montar.py)**
   - Refaz as camadas com as funções do Bloco 8 (`marketdata/live/base.py`): metadados, revisões conhecidas, catálogo B3 de escopo e marcas.
   - Compara cada camada com a antiga. Cada diferença recebe uma classe: regra, metadado da regra, herdada, Smart Fit ou marca 5c declarada.
   - Grava `diferencas_camadas.csv`, `relatorio.json` e `manifest.json`.
6. **[configurar_base.py](configurar_base.py)**
   - Copia a configuração da base da auditoria e troca só o que decorre do painel novo: a formação B, as camadas, os documentos e o painel de escala da rodada3, e (no padrão) as correções da v17.
   - Cada insumo mantido precisa ter o sha256 do manifesto da `viva_20261125_auditoria`.
   - Grava `base/configuracao.json` e, no padrão, a cópia versionada das correções e as retiradas.
7. **Preparação**, com `python -m marketdata prepare-estimation`.
8. **[trava.py](trava.py)**
   - Roda a trava-mestra (`marketdata/validation/delivery_lock.py`) da `viva_20261125_auditoria` contra a base nova. As causas são lidas fora das bases:
     - as células classificadas da formação B, uma causa por classe e por regra;
     - as trocas de demonstração da Smart Fit;
     - as diferenças aceitas das camadas;
     - as correções retiradas;
     - o período comparado da receita que muda com os documentos da rodada3, só na Smart Fit.
   - Linhas novas ou retiradas só passam se a linha tiver uma dessas causas.
   - As cópias winsorizadas são recalculadas. Um limite por data que anda mais de 10% só passa com exceção nominal e motivo em `WINSOR_EXCEPTIONS`. Na primeira passada essa lista está vazia, e `trava/limites_acima_de_10pct.csv` lista os candidatos, com as células classificadas da mesma data, para conferência caso a caso.
   - Depois compara `observacoes_auditadas` célula a célula e prova o painel de origem: os manifestos da base e da formação B citam o painel e os documentos da rodada3 com o sha256 do recibo.
   - Grava `trava/` e `trava.json`.
9. **[copiar.py](copiar.py)**
   - Copia a base aprovada para `data/live/bases/viva_20261125_rodada3`, passando por uma pasta `.partial`. Cada arquivo precisa ter o sha256 que a trava registrou.
   - Leva junto a configuração (`base_rodada.json`) e o CSV de correções que ela cita.
10. **Release `rodada3_base`**, com `atualizar base`: primeiro com `--so-montar` (monta e confere sem registrar), depois sem. Por fim, `conferir_kit --so-colunas`.

A pasta `data/` é ignorada pelo git: para versionar estes arquivos e as saídas aprovadas, use `git add -f`.

## Resultado

A preencher após a rodada no PC.
