# Fundamentos em corte de conhecimento

Serviço opcional separado dos fluxos de extração e exportação existentes. Não altera a geração ativa, preços ou modos `all/latest/as_of`.

```powershell
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata.services.quarterly_research CAMINHO_CONFIG.json
# Subconjunto explícito para piloto, sem downloads:
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -B -m marketdata.services.quarterly_research CAMINHO_CONFIG.json --companies IDENTIFICADOR_INTERNO
```

Na regeneração completa, o serviço é a etapa de motor `basic` (ver [DOCUMENTED_DELIVERY.md](DOCUMENTED_DELIVERY.md)); a configuração vigente dessa etapa é `data/audits/v15_20261024/basic_config_v15.json`.

Configuração: `input` aponta para uma camada tratada com `accounting_released/*.parquet`, `included_companies.parquet` e manifesto de entrega; `output` é uma pasta separada; `dictionary` contém contas exatas e fórmulas; `consolidated` escolhe o regime sem fallback; `tolerance_brl` define a tolerância documentada de reconciliação. `accounting_breaks` é JSON externo opcional com `company_id`, `date`, `event_id` e proveniência. Não descobre sucessões.

O motor `KnowledgeQuarters` recebe candidatos canônicos, metadados dos documentos e uma observação de divulgação. Seleciona documentos conhecidos no corte, fixa o documento corrente, permite comparativos conhecidos e não reaproveita uma conta removida de uma versão posterior. Trimestres têm datas exatas; incompatibilidades, lacunas e restrições propagam NULL. TTM requer quatro trimestres consecutivos; divergência reportado/derivado não tem vencedor arbitrário.

O serviço escolhe uma divulgação original armazenada por companhia/data de referência. Se a primeira versão estiver ausente, registra a versão recuperada e sua própria data. Tipos distintos de documento na mesma data sem ordenação temporal ficam ambíguos. Datas de recebimento não demonstram horário intradiário nem completude das versões históricas.

Contas e razões financeiras estão no dicionário externo; não há nomes de emissores/tickers no motor. Os mapeamentos da pesquisa são consolidados e restritos a descrições verificadas, não um mapeamento universal de demonstrações setoriais.

Saídas: documentos, candidatos selecionados, partições por companhia, fundamentos longos, restrições e coberturas. A chave de `full_fundamentals` é companhia + referência + variável; `knowledge_date` e documento identificam a observação escolhida. `value_decimal` preserva o cálculo decimal e `value` facilita análises numéricas. `calculation_json` guarda árvore de fórmula e coeficientes; `canonical_components` liga às contas e daí às linhas originais.

Checkpoint completo exige hash de saída, código, configuração, dicionário e entradas compatíveis. Arquivo parcial nunca é checkpoint. Alterações invalidam os resultados afetados pela assinatura; repetição sem mudanças reutiliza as partições, sem append. Para versionar uma pesquisa, usar nova pasta de saída e guardar configuração/manifestações anteriores.

O histórico atualmente reconstruído é o último comparativo disponível **no corte de cada observação**, não uma série global da última versão. Não usar retrospectivamente a coluna original quando sua data for posterior ao corte em análise.
