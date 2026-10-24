# Convenções analíticas e equivalência temporal

O extrator continua preservando todas as contas CVM. O serviço
`marketdata.services.research_conventions.ResearchConventions` cria uma camada
analítica separada; não modifica os registros contábeis nem o cadastro.

## Configuração externa

O JSON de execução aponta `input`, `output`, `documents`, `dictionary`,
`accounting_breaks`, `consolidated`, `tolerance_brl` e, opcionalmente,
`preserve_from`/`preserve_variables`. A seleção vem de `included_companies.parquet`
da entrada. `--companies` limita um piloto. Não há universo fixo no motor.

O dicionário contém `components`, `semantic_mappings`, `features` e
`research_tax_policy`. Cada mapeamento semântico identifica companhia, regime,
conceito, demonstração, código, descrição exata, datas de aplicação, fonte,
justificativa, status, versão, sinal e composição. `single_total` significa uma
linha por documento/período para aquele conceito, não um total a somar com filhos.
Sobreposições ficam indisponíveis. Equivalência entre códigos não autoriza misturar
moeda, escala, regime, método DFC, versões indisponíveis ou conceitos diferentes.
Os identificadores originais e `mapping_id` acompanham a linhagem.
O motor lê o dicionário JSON indicado pela configuração. O CSV de mapeamentos da
pesquisa é uma cópia para auditoria; editá-lo isoladamente não altera a execução.
Para outra convenção, copie configuração/dicionário e escolha outra pasta de saída,
preservando a execução anterior como cenário comparável.

`dda_scope_validations` permite curadoria documental de abrangência: exige
companhia, documento/versão, período, regime, trimestral/TTM, valores de EBIT e
D&A coincidentes, fonte, justificativa e status validado. Isso valida somente a
abrangência; não preenche valores, não elimina conflitos DFC/DVA e não transfere
a evidência a outro trimestre. Curadoria retrospectiva é identificada.

## Produtos distintos

- `roic` e `roic_proxy`: podem ser preservados integralmente de uma execução
  anterior, com sua definição e restrições. Não recebem valores de outra variante.
- `roic_research`: estimativa com método tributário único configurado. No cenário
  `effective_total`, taxa = -IR/CS TTM / resultado antes dos tributos TTM;
  exige resultado positivo e taxa entre 0 e 1, sem truncar nem substituir casos
  inválidos. NOPAT estimado = EBIT TTM × (1 − taxa). O denominador é a média do
  capital atual e de doze meses antes, ambos positivos. Não equivale a tributo
  operacional reportado nem necessariamente ao ROIC divulgado pela companhia.
- `financial_debt_identified`: pais financeiros CP + LP; não exige todos os filhos
  e não os soma novamente. `net_debt_identified` subtrai disponibilidades elegíveis.
  A abrangência de arrendamentos pode permanecer desconhecida. Variantes
  `with_leases` e `without_leases` exigem a evidência correspondente separadamente.
- EBITDA: EBIT + D&A de abrangência sustentada. DVA primária requer reconciliação
  interna, operações continuadas compatíveis e controle de construção própria.
  Ausência de confirmação DFC não é, isoladamente, um veto; divergência conhecida
  permanece restritiva. Não equivale a EBITDA ajustado divulgado.
- Capex: total explícito de aquisição de imobilizado e intangível, ou componentes
  disjuntos. Uma parte ausente não vira zero. `capex_partial_ppe_*` é apenas uma
  parte. FCF após Capex = FCO − Capex de caixa; não é automaticamente FCFF/FCFE.

A base principal usa consolidado. Estoques não são diferenciados. Fluxos e TTM
reutilizam o motor de disponibilidade temporal. Não há reconstrução pré-IFRS16,
acréscimo duplicado de direito de uso ao capital por financiamento, interpolação
de lacunas, uso de retornos ou escolha automática da variante mais favorável.

## Uso e exportação

```powershell
$py = 'C:/Users/hcarr/anaconda3/envs/P314/python.exe'
& $py -B -m marketdata.services.research_conventions CAMINHO_CONFIG.json
& $py -B -m marketdata.services.research_conventions CAMINHO_CONFIG.json --companies ID_INTERNO
& $py -B -m marketdata.services.analytical_export ENTRADA.parquet SAIDA.parquet --variable roic_research --tax-method effective_total
```

Na regeneração completa, o serviço é a etapa de motor `conventions` (ver [DOCUMENTED_DELIVERY.md](DOCUMENTED_DELIVERY.md)); a configuração vigente dessa etapa é `data/audits/v15_20261024/current_config_v15.json`.

Na página **Ferramentas da pesquisa → Exportação de dados**, selecione **Pesquisa: indicadores e componentes**,
informe o Parquet longo e escolha variáveis, companhias, datas, natureza da definição
e método tributário. UI e CLI chamam o mesmo serviço. Filtros de método selecionam
somente linhas com esse método; não carregam automaticamente todos os componentes.

O formato longo conserva precisão decimal textual, motivo dos nulos, fórmula,
componentes canônicos e metadados. A tabela larga serve para análise numérica;
consulte o longo para proveniência. `integrate_analytical` verifica companhia,
período, corte, documento e regime antes de unir indicadores anteriores; colisões
ganham prefixo de cenário, sem preencher nulos entre definições. A retomada valida
assinaturas de configuração/código/entradas e hashes de partições, não só arquivos
existentes. Os modos genéricos de exportação contábil `all/latest/as_of` permanecem
separados deste produto de pesquisa.
