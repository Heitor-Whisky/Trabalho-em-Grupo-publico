# Pendência: Fictor/Atom (BR_CVM_015423), IR/CS diferido do 1T24

Formação v12, 17/10/2026. Nada fora desta pasta foi alterado.

## Origem

- **E12 da revisão v11** ([LEIA_ME](../../../revisao_v11_20261004/evidencias/E12_fictor_atom/LEIA_ME.md), "Limitações e pendências"): "Lucro do 1T24: inclui IR/CS diferido de 20.049 mil, revertido na DFP 2024. A linha de 30/06/2024 precisa de alerta ou de sensibilidade."
- Repetida em `docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md` (seção 2 e decisão 4 da v12).

## O que os documentos mostram

**ITR 1T24** (doc 137504, entregue em 15/05/2024; dados abertos, `round5/canonical/itr_2024.parquet`, consolidado, em R$ mil):

| Conta | Valor |
|---|---|
| 3.07 lucro antes do IR/CS | 3.495 |
| 3.08.01 IR/CS corrente | −610 |
| 3.08.02 IR/CS diferido | **20.049** |
| 3.08 IR/CS | 19.439 |
| 3.11 lucro do período | 22.934 |
| 1.02.01.07 ativo fiscal diferido | 20.049 |
| 1 ativo total | 52.873 (25.946 em 31/12/2023) |

O diferido continua em 20.049 no acumulado do 2T24 e do 3T24; os trimestres isolados 2T24 e 3T24 não têm diferido.

**Os documentos**:
- **ITR 3T24, nota 29** (doc 142822, sha256 `329fe12acca5f430…`, entregue em 08/11/2024): o crédito é sobre prejuízo fiscal e base negativa de anos anteriores. Foi registrado em 31/03/2024 porque, em 30/03/2024, os controladores assinaram o memorando de venda do veículo listado, e os compradores pretendiam usar o prejuízo fiscal. Trecho: "O valor recuperável registrado no montante de R$ 20.049 refere-se às alíquotas efetivas…".
- **DFP 2024** (doc 147424 v4, sha256 `be416eec66ed66f5…`, entregue em 12/05/2025; a v1 é de 24/03/2025): a administração "reconheceu, em 30 de março de 2024, um crédito tributário diferido resultante de prejuízo fiscal". Com a mudança do objeto social para alimentos, "promoveu sua reversão". A DFP 2024 só tem demonstração individual, e o painel usa `Individual herdado`. Nela o IR/CS do ano é zero (3.08 = 3.08.02 = 0), e o lucro é de −1.419, com −1.053 de operação descontinuada (canonical `dfp_2024.parquet`). O 4T24 derivado pelo painel (rota `continuity_hypothesis`, DFP menos 9M24) leva −20.049 de IR/CS, e o `income_tax_ttm` das referências 1T25 a 3T25 é −20.049.
- Os dois arquivos estão em `E12_fictor_atom/fontes/`, com os textos em `textos/`.

Sem o diferido, o 1T24 tem lucro de 2.885 (3.495 − 610), e o TTM fica negativo.

## Observações afetadas

[quantificacao.csv](quantificacao.csv) traz a medição no painel de fundamentos v11.2. O ROA do painel é o lucro TTM sobre o ativo médio (média do atual e do ano anterior), conferido linha a linha. Valores em R$ mil.

| Formação | Referência | Efeito no TTM | Lucro TTM | Sem o efeito | ROA | ROA sem (mesmo ativo) | ROA sem (ativo sem o diferido) | Base v11.4 |
|---|---|---|---:|---:|---:|---:|---:|---|
| **2024-06-30** | 1T24 | +20.049 | 19.921 | −128 | 0,4390 | −0,0028 | −0,0036 | **principal** |
| 2024-09-30 | 2T24 | +20.049 | 19.762 | −287 | 0,4976 | −0,0072 | −0,0097 | fora (período da companhia) |
| 2024-12-31 | 3T24 | +20.049 | 20.355 | 306 | 0,5106 | 0,0077 | 0,0103 | fora (período) |
| 2025-03-31 | 3T24 | +20.049 | 20.355 | 306 | 0,5106 | 0,0077 | 0,0103 | fora (período) |
| 2025-06-30 | 1T25 | −20.049 | −24.427 | −4.378 | −0,9409 | −0,1686 | igual | fora (período) |
| 2025-09-30 | 2T25 | −20.049 | −23.894 | −3.845 | −0,9296 | −0,1496 | igual | fora (período) |
| 2025-12-31 | 3T25 | −20.049 | −25.162 | −5.113 | −0,3553 | −0,0722 | igual | fora (período) |
| 2026-03-31 | 3T25 | −20.049 | −25.162 | −5.113 | −0,3553 | −0,0722 | igual | fora (período) |

- Nas linhas de 2024 o efeito foi conferido contra as contas do ITR (asserções do script). Nas de 2025 e 2026, ele vem da regra de datas do script, e uma asserção confere que o `income_tax_ttm` do painel é exatamente −20.049 nas três referências. Não foi medido conta a conta.
- **Na amostra principal da v11.4, só uma linha: (BR_CVM_015423, 2024-06-30).** É a linha da pendência. O ROA de 0,439 é inflado pelo diferido; sem ele, fica perto de zero.
- As outras sete estão fora pelo `company_periods` do E12 (fim em 10/12/2024). As de 2024-12-31 em diante também não têm instrumento (`no_instrument`); a de 2024-09-30 tem `adjusted_close_missing_at_endpoint`.
- Mesmo assim, ficam na tabela de marcas: se a v12 mudar o período ou a regra de universo, a marca já as cobre. Nas quatro de 2025 e 2026, o efeito é o inverso: a reversão entra sem o reconhecimento.
- **Na v12:** o requisito de 5 anos mudou, mas o `company_periods` da 015423 é decisão de identidade (E12), não do requisito. Espera-se a mesma única linha na principal; confirmar na rodada.

## Decisão

**Marcar, sem excluir e sem corrigir valor.**
- O lucro de 30/06/2024 é o que estava publicado na formação (PIT). A reversão só foi conhecida em 2025.
- Excluir ou trocar o valor olharia para frente. A marca permite o cenário sem a linha.

## Arquivos para a fase 5

| Arquivo | Uso |
|---|---|
| [marca_fictor.csv](marca_fictor.csv) | Chave pedida: `company_id`, `formation_date`, `motivo`, `evidencia`, com 8 linhas. Para documentação e auditoria |
| [marca_fictor_row_flags.csv](marca_fictor_row_flags.csv) | As mesmas 8 chaves com a coluna booleana `ir_diferido_revertido` (true), no formato aceito por `inputs.row_flags` |

## Mecanismo de configuração que serve

A marca entra pelas **marcas por linha (`inputs.row_flags`) e pelos cenários `scenario_flags`**. Não entra pelas `quality_flags`. A configuração não foi editada aqui.

**Por que `row_flags`.**
- `marketdata/services/estimation_preparation.py`, `join_row_flags`: é uma tabela booleana por (`company_id`, `formation_date`), e as linhas ausentes ficam false.
- A marca nunca exclui da principal. Só alimenta `scenario_flags` e a exportação para o Gretl.
- É o mecanismo da marca de janela da Smiles (`janela_apos_cancelamento_registro`) e das hipóteses contábeis da v11.1/v11.2.

**Por que não `quality_flags.flags`** (`gerar_config_v11_4.py`, `marketdata/services/quality_flags.py`): as regras de lá são `below`, `scale`, `ratio_jump`, `age_above` e `column`, todas calculadas sobre colunas do painel. Nenhuma lê uma lista de chaves.

**Por que não `value_corrections`**: só admite `action = na`. Isso apagaria o lucro e tiraria a linha, em vez de marcá-la.

**Passos na fase 5:**
1. **Juntar as tabelas.** `inputs.row_flags` aceita um arquivo só, e a v11.4 o herda da v11.3.1 (`data/audits/revisao_v11_2_20261005/hipoteses/marcas_hipoteses_v11_2.csv`). A tabela da v12 precisa juntar as marcas atuais com a coluna `ir_diferido_revertido`: junção externa por (`company_id`, `formation_date`), com false onde faltar.
   - `join_window_alerts` recusa chave sem linha no painel. Antes de juntar, filtrar `marca_fictor_row_flags.csv` às chaves que existem no painel da v12.
2. **Criar o cenário.** Acrescentar a `scenario_flags`: `["sem_ir_diferido_revertido", "ir_diferido_revertido", "Sem as linhas cujo lucro TTM soma o IR/CS diferido do 1T24 da Fictor/Atom, revertido na DFP 2024 (ou a sua reversão sem o reconhecimento)"]`.
3. **Descrever a coluna.** Acrescentar ao dicionário a entrada `ir_diferido_revertido`, no estilo das outras marcas: "Marca por linha (inputs.row_flags); não exclui. Cenário sem_ir_diferido_revertido".

**Efeito esperado:** −1 linha só no cenário `sem_ir_diferido_revertido`. Nenhuma linha muda na principal.

## Como rodar (da raiz)

```
python data/audits/formacao_v12_20261017/pendencias/fictor_20240630/analisar.py
```

O script confere os valores do ITR 1T24 (asserções), relê os trechos dos dois documentos e grava [resultado.json](resultado.json), com os trechos e o sha256 das entradas:
- `painel_fundamentos.parquet` v11.2;
- `itr_2024.parquet`;
- `observacoes_auditadas.parquet` v11.4;
- textos e `fontes.json` do E12.

Não houve download.

## Limitações

- **Ativo de 30/06/2024.** No 2T24, os dados abertos não separam o ativo fiscal diferido (1.02.01.07 = 0). O realizável a longo prazo (1.02.01) é de 20.619. A coluna "ativo sem o diferido" do 2T24 supõe o saldo de 20.049, que a nota 9 do 3T24 mostra; não muda a leitura.
- **Versão da DFP 2024.** O painel usa a v4, de 12/05/2025, que é a versão sobrevivente nos dados abertos. A v1 é de 24/03/2025. O efeito nas linhas de 2025 não depende da versão.
