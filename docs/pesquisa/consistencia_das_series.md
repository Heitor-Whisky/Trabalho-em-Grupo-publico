# Consistência das séries e rota de trimestres aceitos

O extrator continua preservando contas reportadas, origens, versões e escopos. Os controles abaixo pertencem à integração analítica e são ativados por configuração externa, sem seleção de empresas embutida no serviço.

## Comparabilidade e revisões fora dos operandos

Uma política B pode definir `non_operand_revision_action: "warn"`. Nesse cenário, a magnitude de uma revisão de outro período não é, isoladamente, bloqueadora. Permanecem as verificações de identidade, período, unidade, qualidade, disponibilidade, revisões dos operandos e evidências documentais delimitadas. O comportamento anterior, `block_above_threshold`, permanece como padrão quando a opção não é fornecida.

A aprovação desta opção não equivale a uma declaração de continuidade baseada em notas. A abrangência da busca e as verificações não realizadas continuam na linhagem. Mudança de perímetro comprovada deve constar do catálogo documental, com conceito, operação, operandos, documentos e disponibilidade próprios.

## Soma dos trimestres já aceitos

O contrato do integrador admite uma seção `accepted_quarters` com `schema_version: 1`, versão própria, modo `accepted_observation_quarters` e lista explícita de pares `quarter`/`ttm`, todos de tipo `additive_flow`.

Essa rota usa quatro trimestres consecutivos que já têm valores aceitos em suas observações históricas. Os documentos podem ter versões e datas de publicação diferentes. No modo `accepted_observation_quarters`, todos os valores devem estar conhecidos até o corte da observação final, com mesma companhia, escopo, unidade normalizada e versão da política. O modo vigente, `accepted_series_complete`, afrouxa parte dessas exigências ([abaixo](#convenção-de-série-aceita-completa)). Nos dois modos, a ausência de um trimestre não é preenchida.

Um TTM válido já disponível tem prioridade, inclusive um anual diretamente reportado para exatamente doze meses. A alternativa de soma fica registrada, com eventual diferença. No modo `accepted_observation_quarters`, a rota adicional não elimina restrições documentais nem conflitos aplicáveis. Revisões fora de sua janela não são automaticamente atribuídas aos seus operandos.

Cada parcela exporta chave, valor, data de conhecimento, documento, componentes canônicos e hash da linhagem. A soma recebe a classe `accepted_vintages_continuity_hypothesis`; indicadores dependentes herdam a hipótese. O hash referencia a linhagem completa da parcela na mesma exportação longa e evita copiar árvores inteiras repetidamente.

Não se somam margens, múltiplos, ROIC ou posições patrimoniais. EBITDA calculado e estimado, Capex e FCF continuam com definições distintas. D&A validada por trimestre pode sustentar uma soma sem exigir novamente uma série TTM de controles auxiliares indisponíveis; uma divergência numérica efetiva desses controles permanece separada e não é dispensada.

## Dependências horizontais

### Convenção de série aceita completa

O modo externo `accepted_series_complete` incorpora na coluna principal a soma
de quatro trimestres consecutivos já aceitos quando falta TTM. Três bloqueios do
outro modo viram alertas, registrados em `calculation_warnings`:

- `existing_ttm_scope_or_conflict_requires_resolution`: restrição da rota documental
  anterior, inclusive **conflito entre rotas válidas do TTM**;
- `accepted_quarters_dimension_mismatch:consolidated`: mudança de escopo entre as parcelas;
- `accepted_quarter_not_available_at_final_cutoff`: parcela conhecida depois do corte.

Por decisão do pesquisador de 30/10/2026, a soma aceita preenche o TTM com rotas
divergentes (1.503 células), com a marca `ttm_rotas_divergentes` e cenário na base v17.
A B5, a rota do documento corrente, foi encerrada como não adotada
([pendências](PENDENCIAS_PROXIMA_VERSAO.md)). A parcela precisa ter valor e não ter
restrição própria; unidade, política e a guarda do método do DFC continuam bloqueando.
Uma parcela ausente não vira zero.

O texto no início de `marketdata/services/accepted_quarters.py` ainda diz que conflitos
conhecidos e informação futura não podem ser contornados. Isso vale só para
`accepted_observation_quarters`, e o comentário será corrigido depois da v17, porque
esse módulo compõe a identidade da rodada.

Essa opção implementa uma convenção da série histórica, não uma certificação de
que as apresentações documentais são uniformes. `result_available_from` registra
a maior data de disponibilidade dos componentes; `result_known_at_observation_cutoff`
informa se o agregado podia ser conhecido no corte original. Uma soma que incorpora
parcela selecionada posteriormente permanece preenchida, mas não é apresentada como
informação disponível antes de sua divulgação. Indicadores dependentes herdam esses
metadados. Datas das observações e retornos não são deslocados automaticamente.

Anual válido continua prioritário quando já resolve a janela. EBITDA, FCF e
razões são recalculados por suas dependências selecionadas; percentuais e posições
patrimoniais não são somados. A lista de fluxos é externa e versionada.

Para aplicar apenas a integração a partições analíticas congeladas, sem repetir
a extração nem reconstruir os trimestres:

```powershell
$env:MKL_THREADING_LAYER='sequential'
$env:PYTHONUTF8='1'
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata.services.reintegrate_panel caminho/reintegrar.json
```

O JSON declara `source_partitions`, `output`, `contract` e `workers` (1 a 4), com
caminhos relativos ao arquivo. A assinatura inclui entradas, código e contrato;
retomada não aceita mudanças silenciosas. A interface expõe o mesmo serviço em
**Cenários de comparabilidade → Atualizar TTM e dependências da base existente**.

### Fórmulas dependentes

O contrato externo declara operandos e operações em ordem de dependência. Médias, razões, aliases e composições são recalculados a partir dos componentes selecionados. Uma receita não positiva continua impedindo a margem cuja definição exige receita positiva. A falta de um extremo patrimonial não autoriza substituir a média pelo saldo final.

As variantes de dívida e de ROIC não são preenchidas entre si. A propagação tributária preserva a convenção da configuração: taxa efetiva sobre resultado antes dos tributos positivo, sem limitar artificialmente taxas nem substituir casos inválidos por alíquota normativa.

## Executar e exportar

```powershell
$env:MKL_THREADING_LAYER='sequential'
$env:PYTHONUTF8='1'
$env:POLARS_MAX_THREADS='2'
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata regenerate-derived caminho/execucao.json
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata.services.analytical_export caminho/analytical_long.parquet consulta.parquet --policy B
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata.exporting.documented caminho/exportacao_documentada.json
```

Rodadas do painel inteiro ficam fora do OneDrive (`C:\motor_execucoes`), com `REGEN_WORKERS=2` nesta máquina.

Na interface, use **Cenários de comparabilidade** com a mesma configuração. A tela identifica a política e a rota adicional. A página **Exportação de dados** utiliza os mesmos serviços. Não altere entradas ou código enquanto houver execução assinada em andamento; uma assinatura incompatível exige saída nova.

## Configuração vigente

- **Contrato de dependências com `accepted_quarters` e o modo `accepted_series_complete`:** `data/audits/desempenho_20261003/contratos/dependency_contract_v10d_ref.json`, lido pelas reintegrações da v14.1 e da v15 (`data/audits/v15_20261024/configs/reintegrar_pit_v15.json` e `data/audits/v15_20261024/configs/reintegrar_restated_v15.json`).
- **`non_operand_revision_action: "warn"`:** na política B da v15, `data/audits/v15_20261024/policy_B_v15.json`.
- **Rota acumulada do documento corrente no conflito entre rotas do TTM** (`route_disagreement_action`): existe no motor, mas fica desligada. A B5 foi encerrada como não adotada em 30/10/2026: o conflito é resolvido na reintegração pelos trimestres aceitos. A evidência está nas [pendências](PENDENCIAS_PROXIMA_VERSAO.md).
- **Herança do individual:** descrita em [Herança de escopo](heranca_de_escopo.md).

Consulte o LEIA_ME de cada entrega para distinguir disponibilidade, conferência aritmética e sustentação documental.
