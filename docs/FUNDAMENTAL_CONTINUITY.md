# Continuidade de fundamentos sem preenchimento automático

`marketdata.services.fundamental_continuity` confere uma grade de expectativas fornecida externamente contra valores que já foram selecionados pelo serviço contábil. Ele não cria uma obrigação de divulgação para toda companhia em todo trimestre, não decide a política de comparabilidade e não altera os valores.

## Utilização pela CLI e interface

```powershell
python -m marketdata audit-continuity configuracao.json nova_pasta_de_saida
```

Na interface, abra **Ferramentas da pesquisa → Cenários de comparabilidade → Continuidade dos fundamentos**. Informe o JSON e a pasta de saída. **Conferir e exportar continuidade** usa exatamente `run_configured`, também chamado pela CLI. O resumo visível é uma prévia identificada; cada tabela completa pode ser baixada em Parquet/CSV. Alterar a configuração ou a pasta de saída invalida a prévia anterior.

Exemplo de configuração, independente da seleção do mestrado:

```json
{
  "expected": "periodos_esperados.parquet",
  "values": "valores_selecionados.parquet",
  "service": {
    "aliases": {"profit_alias": "net_income_total"},
    "revenue_concept": "revenue",
    "net_income_concept": "net_income_total",
    "recurring_q4_minimum": 2
  },
  "csv_tables": ["summary"],
  "baseline": {
    "expected": "antes/periodos_esperados.parquet",
    "values": "antes/valores_selecionados.parquet"
  },
  "families": "casos_da_familia.parquet",
  "fail_on_acceptance_errors": true
}
```

`baseline` e `families` são opcionais; `families` exige `baseline`. Caminhos de entradas são resolvidos relativamente ao JSON. Uma saída existente só é reutilizada se assinatura de código, configuração e entradas e hashes dos arquivos exportados coincidirem. Caso contrário, é preservada e a execução exige uma nova pasta. Checkpoints parciais só reutilizam arquivos com recibos e hashes válidos. Um arquivo sem recibo não é aceito como completo.

## Contrato de entrada

As duas tabelas usam a chave:

`company_id + series_id + reference_date + concept + window + scope + period_start + period_end + knowledge_date`.

Não há seleção de uma linha arbitrária quando a chave é duplicada. O adaptador que produz a tabela de valores precisa resolver documentos/versões pelo serviço correspondente; os CSVs de contas completos não são uma tabela de valores selecionados.

| Campo | Contrato |
|---|---|
| `company_id` | Identificador textual da entidade; não é ticker. |
| `series_id` | Segmento externo de identidade/apresentação, quando necessário; padrão `default`. Não é deduzido de mudança de ticker. |
| `reference_date` | Data da observação. |
| `concept` | Conceito raiz ou alias explicitamente identificado na configuração. |
| `window` | `position`, `reported`, `ytd`, `quarter` ou `ttm`; não se combinam entre si. |
| `scope` | `consolidated` ou `individual`; não há substituição entre escopos. |
| `period_start`, `period_end` | Janela exata; posição pode ter início nulo. Fim padrão é a referência. |
| `knowledge_date` | Corte da observação; integra a chave e não é confundido com data de referência. |
| `expected` | Obrigatório na grade: verdadeiro, falso ou nulo. Nulo significa expectativa ainda não estabelecida, não ausência comprovada. |
| `is_basic` | Obrigatório na grade: distingue totais/componentes básicos de indicadores dependentes. |
| `delivery_expected` | Opcional na grade; distingue produto que deve expor um reportado de um conceito fora de seu escopo. |
| `expectation_evidence` | Localizador/justificativa externa da expectativa. |
| `quarter_number` | Número fiscal fornecido externamente; sem ele somente encerramentos civis exatos recebem classificação de trimestre. |
| `value` | Obrigatório nos valores: numérico, preservando zero, negativos e nulo. Não finitos são indisponíveis, sem substituição. |
| `reason_code`, `explanation`, `evidence_locator`, `required_evidence` | Diagnóstico específico ou documento concreto que falta. Um texto genérico sem localização não fecha o teste de cobertura. |
| `cause_family` | Família investigada externamente. O serviço não atribui causalidade econômica a um padrão estatístico. |

Identificadores não são convertidos de números. Booleanos textuais não vazios não viram verdadeiro. Datas devem estar explicitamente normalizadas em formato diário; o serviço não infere fuso de um timestamp.

## Padrões e denominadores

- Lacuna interna: célula aplicável sem valor entre a primeira e a última disponibilidade da mesma série/conceito/janela/escopo.
- Interrupção final: célula aplicável sem valor após a última disponibilidade até o fim da grade esperada.
- Início sem valor e série nunca disponível são padrões separados.
- Período sem fundamentos básicos exige pelo menos um conceito básico esperado e nenhum disponível naquele produto/escopo.
- Q4 recorrente requer pelo menos duas ausências; uma posição fiscal fora do encerramento civil não vira Q4.
- Anual reportado sem trimestre verifica doze meses exatos. Não libera Q4 nem mistura um exercício curto com doze meses.
- Receita sem lucro compara a mesma janela, escopo e corte. Não compara receita trimestral com lucro TTM.
- Individual sem consolidado é uma constatação, não uma autorização para preencher consolidado.

`patterns` pode conter vários alertas para uma mesma célula. Não some suas linhas como problemas independentes. `cells` é a chave única; `summary` conta expectativas por conceito raiz e produto. Aliases explicitamente mapeados ficam em `aliases` e não preenchem o conceito raiz. Indicadores dependentes podem ser diagnosticados, mas não representam novos erros na fonte a cada propagação.

## Fonte publicada versus valor utilizável

Uma linha numérica no CSV não se torna uma validação documental automática. O alerta `published_missing_from_product` exige as afirmações externas:

1. `published_valid=True`, sustentado pela conferência;
2. `published_same_window=True`;
3. `published_evidence` com fonte localizável;
4. `published_available_at <= knowledge_date` ou, quando a data exata está ausente, `published_available_by_cut=True` explicitamente comprovado.

Uma data de publicação conhecida posterior ao corte bloqueia o alerta de perda histórica, mesmo que outra flag esteja preenchida. Essas afirmações não liberam derivações; servem para exigir investigação da perda de um reportado válido. Ausência dessas provas permanece desconhecida.

## Comparação e testes de aceitação

`FundamentalContinuity.compare(before, after, family_expectations)` produz uma tabela de falhas de cobertura. `assert_acceptance` falha quando:

- uma chave esperada desaparece;
- um valor disponível desaparece sem diagnóstico específico;
- surge uma nova lacuna interna/final sem diagnóstico específico;
- um reportado comprovadamente utilizável não chega ao produto;
- uma família enumerada não recebe o resultado esperado em todos os seus casos.

Uma restrição nova demonstrada não obriga restaurar um valor antigo incorreto. Para uma família, forneça a chave completa, `family_id` e `expected_outcome`: `available`, `restricted_with_evidence` ou `investigation_documented`. Isso verifica aplicação integral da solução à lista de membros fornecida; não prova que essa lista esgote todos os possíveis membros. Uma pendência específica continua pendência, ainda que esteja documentada.

`execution_signature` incorpora contrato, configuração, hashes SHA-256 do código e entradas. `assert_checkpoint_signature` rejeita recibos antigos; o nome de um arquivo não substitui seu hash.

## Saídas

`cells.parquet`, `summary.parquet`/CSV, `patterns.parquet`, `aliases.parquet`, `outside_expected_grid.parquet`, `acceptance.parquet` quando há baseline, e `manifest.json`. Linhas dos valores fora da grade são preservadas em tabela própria. Falhas de aceitação são exportadas antes de a CLI retornar erro. Dados brutos e painéis não são modificados.

Os testes sintéticos verificam zero/prejuízo, aplicabilidade desconhecida, identidade segmentada, aliases, duplicações, janela/corte, anual/Q4, fontes posteriores, aplicação por família e retomada. Há teste da CLI e AppTest navegando pela interface real. AppTest não equivale a inspeção visual em navegador nem a validação independente de documentos CVM.
