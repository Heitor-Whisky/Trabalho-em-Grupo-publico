# Evidência externa delimitada de compatibilidade contábil

O mecanismo é opcional. Sem catálogo, continuam vigentes os controles de ligação por períodos reportados, conflitos, dimensões, qualidade e corte temporal. Um catálogo representa uma **conferência documental externa**, não uma detecção automática de continuidade.

## Uso nos serviços

Adicione à configuração JSON de `QuarterlyResearch`, `AdvancedResearch` ou `ResearchConventions`:

```json
{"documentary_evidence": "config/minha_evidencia_versionada.json"}
```

Os demais parâmetros da configuração continuam necessários. Use um destino novo e mantenha dicionários e entradas versionados. Caminhos seguem a convenção existente, relativa ao diretório de execução. Exemplos de entrada pública:

```powershell
python -m marketdata.services.quarterly_research config/minha_execucao.json --companies ID_INTERNO
python -m marketdata.services.advanced_research config/minha_execucao_avancada.json --companies ID_INTERNO
python -m marketdata.services.research_conventions config/minhas_convencoes.json --companies ID_INTERNO
```

Esses comandos executam as observações das companhias solicitadas conforme suas entradas; não limitam automaticamente o período ao de uma aprovação. O piloto documental possui um comando próprio com seleção de observações congelada. Na orquestração em três etapas, `preserve_from` deve apontar para a etapa anterior **recém-recalculada**, nunca servir de preenchimento com valores antigos.

## Contrato do catálogo (schema_version 1)

Raiz: `schema_version`, `version`, `findings` (lista). Cada conclusão contém:

| Campo | Significado |
|---|---|
| `id` | Identificador único da conferência |
| `company_id`, `concept` | Companhia interna e conceito; sem curingas |
| `observation_document` | Documento/versão que determina o corte da observação |
| `operation` | Operação exata aprovada |
| `period_start`, `period_end` | Janela exata do resultado |
| `operands` | Identidades e valores exatos das linhas utilizadas |
| `conclusion` | `supported`, `incompatible` ou `inconclusive` |
| `nature`, `rationale`, `limits` | Natureza, fundamentação e limites explícitos |
| `available_date` | Primeira data sustentada de disponibilidade de todas as informações utilizadas |
| `reviewed_at` | Data da curadoria, que pode ser retrospectiva |
| `sources` | Fontes com URI, página/nota/trecho, data e fundamento da disponibilidade |
| `conflicts` | Conflitos não resolvidos; uma lista não vazia impede aprovação |
| `reconciled_revisions` | Opcional; reconciliações individuais de reapresentações detectadas |

Cada operando fixa `canonical_id`, `document_key`, `filing_version`, `filing_date`, `start_date`, `end_date`, `statement_type`, `account_code`, `account_name`, `consolidated`, `currency`, `analytical_scale` e `value`. `value` é o valor analítico normalizado, em texto decimal exato; não é um novo valor a inserir no banco. O fator original e os valores reportados continuam nos registros de origem. `source_identity(row)` serializa esse descritor sem perder os códigos.

Cada fonte exige `uri`, `locator`, `available_date`, `availability_basis`. Recomenda-se também preservar cópia, hash e metadados do download; o piloto faz isso. Uma data no caminho da URL, data de assinatura ou autorização do conselho não comprova, isoladamente, publicação pública. O motor confere as datas declaradas; a veracidade documental da declaração depende da curadoria.

`reconciled_revisions` não é uma flag geral: cada entrada identifica o objeto de revisão exato (`period`, documentos antigo/novo, valores antigo/novo e linhas de evidência), `rationale` e `source_indices` válidos. Todas as revisões relevantes devem estar individualmente tratadas. Isso permite representar uma base anual já reapresentada sem exigir um período que a DFP não publica. **Uma contradição direta entre os operandos selecionados continua bloqueadora**, mesmo com uma aprovação externa. A reconciliação não cria números substitutos.

## Operação validada nesta entrega

`prior_annual_plus_current_ytd_minus_prior_ytd`: anual anterior + acumulado atual − acumulado comparativo anterior. A seleção dos operandos, suas datas exatas, versões disponíveis, períodos, moeda, escala, conceito e controles de qualidade continuam no motor existente. A evidência externa trata apenas a ligação documental que faltava.

Não há liberação por companhia, por quantidade de anos ou por ausência de revisão. Uma conclusão para receita não libera EBIT. Uma aprovação do TTM não aprova Q4 nem o crescimento contra outro TTM. Esta entrega não adiciona aprovação documental externa para a abrangência da D&A; esse controle continua no mecanismo e definição existentes.

Não se exige igualdade de valores referentes a períodos diferentes. São verificáveis: igualdade de um mesmo comparativo entre versões, identidade de conceitos/dimensões, reconciliações da demonstração, explicação das mudanças de apresentação e tratamento das aquisições/descontinuações. A interpretação da base anual versus comparativo deve ser fundamentada nas notas pertinentes, além de afirmações gerais sobre políticas.

## Precedência e diagnóstico

1. Evidência posterior ao corte, versão/dimensão/valor/período diferente: ignorada, com motivo na linhagem.
2. Incompatibilidade ou conflito entre conclusões do mesmo escopo: restrição explícita.
3. Conclusão inconclusiva: não libera a derivação; também não invalida uma rota já comprovada independentemente pelos controles estruturados.
4. Aprovação sustentada: remove apenas a insuficiência da ligação documental desse escopo, desde que componentes válidos e demais controles satisfeitos.

Aprovação não prevalece sobre conflito de conta, componente nulo, unidade/regime incompatível, quebra configurada, documento futuro ou divergência entre rotas válidas. Dados reportados permanecem exportáveis. As restrições continuam propagando-se pelos componentes dos indicadores.

Em `calculation_json`, a rota contém `accounting_basis.external_documentary_evidence`, com versão/hash do catálogo, correspondências, rejeições e resultado estruturado anterior. As explicações legíveis estão em `rationale`, `limits` e `sources[].locator`. As colunas de origem e fórmula permanecem separadas. As saídas Parquet dos três serviços preservam essa linhagem.

Código e hash do catálogo entram na assinatura dos serviços. Alteração do catálogo invalida a assinatura dos checkpoints; reexecutar com entradas iguais não aplica fatores nem soma resultados novamente. Uma nova versão do catálogo deve ter novo arquivo/versionamento para manter a possibilidade de reproduzir a anterior.

## Limites

O suporte não certifica a contabilidade, a completude histórica das versões, nem a curadoria. A resolução temporal existente é diária; não há inferência do horário de divulgação. Valores posteriormente reapresentados nunca podem ser antecipados. Uma interpretação baseada apenas na hipótese de continuidade deve permanecer proposta metodológica separada, sem `supported` documental.
