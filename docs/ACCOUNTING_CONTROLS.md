# Consistência de contas e correções documentadas

Abra **Extrator de dados → Consistência das contas CVM**. Carregue uma exportação Parquet de contas CVM e, opcionalmente, regras documentadas JSON e indicadores com `canonical_components`. Não é necessária a planilha da pesquisa. A tela e a CLI usam `AccountingControls`.

```powershell
python -m marketdata.services.accounting_controls contas.parquet saida_controles --mode all
python -m marketdata.services.accounting_controls contas.parquet saida_controles --rules regras.json --mode as_of --as-of 2021-08-15 --analytics indicadores.parquet
```

Modos: `all` preserva versões; `latest` seleciona a maior versão armazenada por companhia/tipo/data; `as_of` exige data e elimina documentos recebidos depois dela. Não reconstrói versões ausentes. Data de referência não substitui recebimento.

## Contrato e conciliações

Entradas canônicas de `AccountingTreatment` ou contas brutas compatíveis com esse serviço. Mantêm-se valor original, moeda e escala originais, fator de normalização, valor analítico anterior, valor tratado, ID canônico e origens. A tabela original é exportada separadamente.

As conciliações usam documento, versão, companhia, regime, moeda, escala, início/fim e ordem do exercício exatos. Incluem balanço, atribuição do lucro, tributos assinados e operações descontinuadas, resultado continuado e lucro bruto. Termos são explícitos: nunca somar um total e seus filhos. Falta de componente ou ambiguidade produz `not_verifiable`, não aprovação nem nulidade de todo o documento. Uma divergência restringe somente seus participantes, pois a equação não revela sozinha qual conta está errada.

Tolerância: máximo entre um centavo e soma das meias unidades decimais dos componentes originais normalizados. Evidência de arredondamento pode fornecer `quantum_brl`, `precision_source_sha256` e `precision_available_date`. MIL não implica tolerância universal de mil reais. Os valores canônicos com dez casas decimais não ganham automaticamente precisão menor.

Alertas de escala comparam de 1 a 400 dias e ao menos três contas sem sobreposição pai/filho, com razão de magnitude entre 500 e 2000 (ou inversa). Parâmetros são configuráveis por `--policy`. Alertas não corrigem valores nem restringem empresas: mudanças econômicas reais podem dispará-los.

## Regras externas

JSON `{ "version": "identificador", "rules": [...] }`. Cada regra requer `rule_id`, `match`, `review_status`, `reason`, `source_url`, `source_sha256`, `source_location`, `review_date`, `evidence_available_date`, `category`, `expected_normalized_value`. `match` exige companhia, documento, versão, demonstração, conta, regime, início/fim, moeda, escala, coluna DMPL e ordem do exercício. Identificadores são texto. Regra aprovada usa `action=correct` com apenas `corrected_value` ou `factor`; `action=restrict` preserva o original e torna o analítico indisponível. `corrected_scale` só identifica a escala analítica documentada, sem substituir o metadado original.

IDs repetidos são rejeitados. Múltiplas regras correspondentes geram conflito explícito; precondição diferente do valor original também. A aplicação parte sempre do original e é idempotente. Curadoria retrospectiva não antecipa disponibilidade da evidência. `treatment_timeline` conserva estados, e `KnowledgeQuarters` escolhe o estado conhecido no corte. Correção de transcrição sustentada no anexo do mesmo protocolo usa a disponibilidade daquele documento; informação nova posterior conserva sua data posterior.

Configurações analíticas podem informar `account_controls` com a tabela de tratamento. Apenas IDs canônicos correspondentes são sobrepostos; fórmulas e variantes não mudam. Trimestres diretamente reportados válidos podem continuar disponíveis quando somente a alternativa acumulada foi invalidada. Restrições e linhagem propagam-se às dependências. O hash da tabela participa da identidade da execução/cache.

As razões do motor trimestral também propagam as assinaturas dos componentes e verificam regime, moeda e escala analítica. Componentes incompatíveis produzem `incompatible_units_or_regime`, sem conversão inferida pelo tamanho dos números. Corrigir uma conta não libera outra conta do documento: esta exige evidência própria ou permanece restrita. Uma evidência arredondada pode confirmar conflito sem permitir determinar um valor corrigido exato.

## Saídas e limites

`accounts`, `raw_accounts`, `controls`, `corrections`, `scale_alerts` e, se fornecidos indicadores, `affected_indicators`, mais manifesto. A última tabela indica dependências que precisam ser recalculadas no corte; não inventa cálculos. A interface exporta as mesmas tabelas em ZIP. Arquivos brutos continuam consultáveis mesmo se o uso analítico foi restringido.

Uma conciliação aprovada não certifica a escala, identidade econômica ou todo o documento. Ausência de alerta também não equivale a auditoria documental integral. Correções de pesquisa ficam em configuração externa, nunca em condicionais por companhia no motor.
