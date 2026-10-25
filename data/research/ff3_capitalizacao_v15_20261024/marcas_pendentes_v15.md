# Marcas pendentes para a base v15: capitalização da Azul

Este arquivo descreve o que o passo de marcas da base v15 precisa fazer para registrar a correção de capitalização da Azul. Ele é o clone de `data/audits/didatico_v14_1_20261019/montar_marcas_v14_1.py`. A base ainda não foi montada.

Sem esse passo, a linha de 2018-03-31 recebe o valor de mercado calculado com a razão de 75, mas fica sem a marca. Por isso ela também fica fora do cenário `sem_direitos_economicos`. Isso corresponde à correção 1 do verificador.

## O que o passo deve fazer

| Item | Valor |
|---|---|
| CSV de origem | `data/research/ff3_capitalizacao_v15_20261024/correcoes_capitalizacao_v15.csv` |
| Coluna `capitalizacao_direitos_economicos` (já existe) | Tipo de correção: `direitos_economicos_classe` |
| Coluna `capitalizacao_quantidade_documental` (nova) | Tipo de correção: `quantidade_documental_fora_do_ff3`. Depende do aceite do pesquisador |
| Chave da junção | Companhia e mês do valor de mercado: `company_id` e `ano_mes` = os 7 primeiros caracteres de `market_value_date` da formação. É a convenção da marca `capitalizacao_unit` da v14.1. A v12.3 usava o mês de `formation_date`, e nas duas linhas abaixo os dois meses coincidem |
| Como aplicar | OU lógico sobre a marca que já existe: `true` se a marca já vinha `true` ou se a chave está no CSV v15. A coluna nova é `false` fora das chaves |

O CSV v15 complementa o `correcoes_capitalizacao.csv` da v12.3 e o `correcoes_capitalizacao_v12_4.csv`; não substitui nenhum dos dois:

- **CSV da v12.3:** as linhas dele já entraram em `capitalizacao_direitos_economicos`, `capitalizacao_corrigida` e `capitalizacao_restrita` pela tabela congelada `data/audits/didatico_v12_4_20261018/marcas_v12_4.csv`. O `montar_marcas_v14.py`, chamado pelo `montar_marcas_v14_1.py`, lê essa tabela.
- **CSV da v12.4:** ele continua sendo a fonte de `capitalizacao_unit` e `capitalizacao_unit_alupar`. O CSV v15 não tem as linhas `classes_pela_unit`.

### Mapeamento dos tipos

O mapeamento segue a tabela `TYPES` da v12.3 (`git show 2b2b7c3:data/audits/didatico_v12_3_20261018/montar_marcas_v12_3.py`):

```python
TYPES_V15 = {"capitalizacao_direitos_economicos": ["direitos_economicos_classe"],
             "capitalizacao_quantidade_documental": ["quantidade_documental_fora_do_ff3"]}
```

### Resultado esperado

O resultado é o mesmo com as duas chaves de junção.

| company_id | formation_date | market_value_date | capitalizacao_direitos_economicos | capitalizacao_quantidade_documental |
|---|---|---|---|---|
| BR_CVM_024112 | 2018-03-31 | 2018-03-29 | true (em `marcas_v14_1.csv` está `false`) | true |
| BR_CVM_024112 | 2026-03-31 | 2026-03-31 | false (não há PN; a regra 0 não se aplica) | true |

Nenhuma outra linha da base muda de marca. Ficam:

- `capitalizacao_direitos_economicos` = `true` em +1 linha;
- `capitalizacao_quantidade_documental` = `true` em 2 linhas.

Uma trava útil para o passo de marcas: as chaves do CSV v15 com os dois tipos acima precisam encontrar exatamente essas 2 linhas da formação v15, e nenhuma pode ficar sem par. Esta conta supõe que a formação v15 mantenha a Azul nas duas datas, como na v14.1.

## Linhas a mudar quando a base for montada

1. **`data/audits/didatico_v14_1_20261019/montar_marcas_v14_1.py`, linha 28:**

   ```python
   UNITS = ROOT / "data/research/ff3_capitalizacao_v12_4_20261018/correcoes_capitalizacao_v12_4.csv"
   ```

   - É o único caminho de CSV de correções que a cadeia de marcas lê. A linha 26 do `data/audits/didatico_v14_20261019/montar_marcas_v14.py` lê a tabela congelada `marcas_v12_4.csv`, não um CSV de correções.
   - No clone v15, a linha 28 **fica como está**. Trocá-la pelo CSV v15 apagaria as 58 marcas de `capitalizacao_unit` da v14.1.
   - Acrescente ao lado dela:

     ```python
     CAP_V15 = ROOT / "data/research/ff3_capitalizacao_v15_20261024/correcoes_capitalizacao_v15.csv"
     ```

   - Acrescente também, depois das linhas 51 e 52 (o `out = marks.join(flags, ...)` das units), um bloco com a mesma junção pelo mês de `market_value_date` e o mapeamento `TYPES_V15`. Para `capitalizacao_direitos_economicos`, o bloco faz o OU lógico com a coluna que já existe. Para `capitalizacao_quantidade_documental`, cria a coluna nova.
   - Inclua o CAP_V15 na lista `inputs` do resumo. Hoje essa lista está na linha 63, com `[FORMATION, PIT, UNITS, AUDIT]`.
   - O clone deve repontar também FORMATION e PIT para a formação e a trilha PIT da v15.

2. **`data/audits/didatico_v14_1_20261019/gerar_config_v14_1.py`:** só se a marca nova for aceita. No clone v15, acrescente `capitalizacao_quantidade_documental` em três lugares:
   - em `FLAGS` (linha 40), com o cenário `sem_capitalizacao_quantidade_documental`;
   - em `NEW_DICTIONARY` (linha 44), com a definição: "Valor de mercado com quantidade de ações de documento da CVM fora do acervo do FF3 (DFP 72141 em 2018-03; atas IPE 1003825/1019989 em 2026-03; v15)";
   - em `GRETL` (linha 52), com um nome curto, por exemplo `cap_qtd_doc`.

3. **`data/audits/didatico_v14_1_20261019/gerar_excel_estudo_v14_1.py`, linha 88 (lista de colunas da aba Base):** só se a marca nova for aceita. No clone v15, acrescente a descrição de `capitalizacao_quantidade_documental`.

## Observação sobre a estimação

A variante `convencao_ff3` da estimação foi herdada de `data/audits/estimacao_v12_3_20261018/estimar_v12_3.py`, pela cadeia v14.1 → v14 → … → v12.3. Nas linhas com `capitalizacao_direitos_economicos`, ela troca ln_me e B/M pelos da base v12.2. Na v12.2, a linha de 2018-03-31 não tem valor de mercado.

Isso não muda nenhum resultado: a linha não entra em `complete_mercado`, porque `mom_pct` e `beta_capm` são nulos. Se algum dia for preciso, o valor pela convenção do FF3 está no CSV v15: `me_antes_mes` = 47.769.588.119,60 na linha `direitos_economicos_classe`.
