# Políticas explícitas de comparabilidade e valores divulgados

As contas reportadas, as derivações temporais e os indicadores são produtos diferentes. O extrator CVM/B3/Yahoo não depende desta opção. A política incide no motor de derivados locais (`KnowledgeQuarters`) e nos serviços básico, avançado e de convenções que o utilizam. Não muda fórmulas, mapeamentos, fontes ou preços.

## A e B

Sem configuração, permanece A, versão `strict-1`, que exige ligação estruturada reconciliada ou evidência documental específica para combinações entre documentos. B é opcional e experimental. Sua única dispensa é a falta de ligação positiva entre documentos quando todos os componentes e metadados essenciais existem e os demais controles passam.

Exemplo de arquivo externo, sem seleção de empresas embutida:

```json
{
  "schema_version": 1,
  "id": "B",
  "version": "continuity-experiment-1",
  "mode": "continuity_hypothesis",
  "conflict_search": "local_structured_and_scoped_catalog",
  "notes_review": "only_explicit_catalog_scopes"
}
```

Para A, usar `id: A`, `version: strict-1` e `mode: positive_evidence`. A configuração da execução aponta para o arquivo em `comparability_policy`. Ela deve ser mantida e versionada junto às entradas. O identificador é informativo; são o modo e o hash completo que definem a execução.

| Situação | Resultado |
|---|---|
| Reportado válido para período exato | Usado em ambas, independentemente de um Q4 derivado indisponível |
| Componentes reconciliados por evidência estruturada/documental | Derivação com identificação da evidência |
| Apenas ligação positiva ausente | A restringe; B pode calcular sob hipótese explicitamente herdada pelos dependentes |
| Origem, versão, período, regime ou moeda/unidade essenciais ausentes | B não autoriza o cálculo |
| Conflito, reapresentação não reconciliada ou componente restrito | Bloqueio preservado |
| Conferência inconclusiva da mesma companhia/conceito/documento/janela | B não contorna o achado trocando soma de trimestres por acumulados, ou vice-versa |
| Falta de componente ou abrangência insuficiente de D&A | Bloqueio preservado; B não muda a definição de EBITDA |
| Informação posterior ao corte | Não utilizada |

A busca de conflitos cobre histórico estruturado local conhecido no corte e o catálogo documental delimitado. **Notas não consultadas não são notas consultadas sem achados.** Fora dos escopos aprovados, a investigação exaustiva de notas, perímetro e operações descontinuadas continua pendente. Aquisição e valor negativo, isoladamente, não provam incompatibilidade nem erro.

Uma ligação estruturada significa compatibilidade segundo os controles implementados, não certificação econômica integral. Aritmética correta também não demonstra comparabilidade. B pode ser comparada como cenário, mas não é aprovada como metodologia principal pelo programa.

## Linhagem e consumo

Cada resultado longo inclui `comparability_policy`, `comparability_policy_version`, `comparability_policy_sha256`, `calculation_route`, `evidence_class`, `component_documents`, `hypotheses_json`, `hypothesis_dependent`, `pending_checks`, `conflict_search_scope` e `notes_review_scope`. `canonical_components` e `calculation_json` preservam as origens e as alternativas.

Classes: `reported` (reportado), `externally_reported` (divulgado em documento importado), `documentary_supported_derivation` (conferência documental positiva), `derived_with_component_evidence` (derivação sustentada pelos componentes/controles), `continuity_hypothesis` (depende da hipótese), `unavailable` (indisponível). Razões técnicas e definições são campos separados.

A hipótese acompanha somente as dependências efetivamente usadas. Uma alternativa descartada não transforma um anual reportado em resultado hipotético. Uma saída indisponível pode reter hipóteses dos componentes tentados; isso não significa autorização de seu valor. Restrição se propaga pelos cálculos dependentes.

Entre derivações válidas para o mesmo conceito, dimensões e janela exata, o seletor de TTM prioriza a rota sem hipótese de continuidade. Só depois utiliza a preferência estável entre soma de quatro trimestres e anual anterior + acumulado atual − comparativo. Os controles de abrangência e divergência permanecem: igualdade numérica não comprova equivalência. As alternativas completas continuam em `calculation_json`; a classe de evidência e as origens dos dependentes seguem somente a rota selecionada. O total anual reportado continua prioritário e não libera Q4 automaticamente.

`calculation_warnings` também acompanha os dependentes. Uma subtração hipotética contradita por conciliação observável não é liberada. Uma soma hipotética divergente de um total válido diretamente reportado não invalida esse total: a alternativa e seus valores ficam rejeitados na linhagem, com alerta. Divergência entre rotas sustentadas por evidência positiva mantém o bloqueio anterior. Não foi adotada tolerância universal de mil reais nem correção de valores por aproximação.

Cache/checkpoints incluem política, código, dicionários, controles, evidências e entradas. Alterar política ou conteúdo requer saída nova. A integração recusa misturar políticas/versões entre camadas. Não se preenche A com B ou uma nova lacuna com resultados antigos.

```powershell
python -m marketdata regenerate-derived minha_execucao.json --policy politica_B.json
python -m marketdata.services.analytical_export saida/analytical_long.parquet consulta.parquet --policy B --format parquet
python -m marketdata.services.analytical_export saida/analytical_long.parquet consulta.csv --policy B --format csv
```

Na interface, **Ferramentas da pesquisa → Cenários de comparabilidade** usa a mesma função de regeneração da CLI. Informe o JSON da execução e opcionalmente a política externa; confira a política e a saída antes de executar. Na **Central de Exportação**, escolha a base analítica, arquivo da execução, política e variáveis. Trocar filtros invalida a exportação preparada. Resultados A e B devem permanecer em arquivos separados. A tela não lança downloads nem promove painéis.

Para cobertura, dicionário e restrições, escolha **Base documentada (Excel)** na página **Exportação de dados** (Ferramentas da pesquisa) e informe a configuração de compartilhamento da entrega. É possível consultar cada tabela e gerar uma nova saída, sem sobrescrever um Excel existente. A CLI equivalente é `python -m marketdata.exporting.documented compartilhamento_config.json --output nova_consulta.xlsx`. Ambos usam `export_documented`. O extrator genérico continua independente dessas configurações de pesquisa.

## Importação de medidas divulgadas

`disclosed_values` na configuração aponta para catálogo JSON com `schema_version: 1`, `version` e `records`. Cada registro exige:

- `id`, `company_id`, `document_key`, `filing_version`, `filing_date`;
- `period_start`, `period_end`, `consolidated`, `currency`, `scale`;
- `measure` com sufixo `_disclosed`, `definition`, `value_original`, `factor_to_brl`;
- `available_date`, `reviewed_at`, `status`, `limitations`;
- `source`: `uri`, `locator`, `local_file`, `sha256`, `availability_basis`.

O importador confere hash do documento, tipos, escala e disponibilidade. Nesta versão, aceita BRL em MIL ou UNIDADE, sem conversão implícita de moeda. Medida, período exato, documento/versão, regime e data devem coincidir com a observação. Confirmação `validated` é necessária; candidatos conflitantes ficam nulos. IDs duplicados são rejeitados. A mesma execução não multiplica linhas nem aplica fator novamente.

Um anual de doze meses sustenta apenas seu próprio campo TTM divulgado. Não deriva automaticamente Q4, outros TTM, margens ou múltiplos. `ebitda_disclosed_ttm`, `ebitda_adjusted_disclosed_ttm` e `ebitda_ttm` calculado são distintos. O importador não sobrescreve calculados nem transforma reconciliação de EBITDA divulgado em aprovação do componente D&A do motor. A exceção é o último recurso, ligado pela chave `disclosed_ebitda_last_resort` do dicionário ([ATUALIZACAO.md](operacao/ATUALIZACAO.md)): ele preenche o `ebitda_*` que o cálculo deixa vazio com o divulgado sem ajuste, nunca sobrescreve um calculado e marca a origem por célula.

O exemplo real delimitado e o catálogo estão na entrega experimental. Não ampliar sua abrangência temporal sem nova evidência. A data da revisão retrospectiva é diferente da disponibilidade histórica e não a antecipa.
