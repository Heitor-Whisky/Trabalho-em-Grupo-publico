# Cenário flexível de fundamentos — entrega v5

Esta execução preserva a v4, as 277 companhias, as chaves de 14.106 observações e os produtos de preços, retornos e liquidez. A presença anterior de 95% continua sendo o cenário solicitado. Resultados, verificações e limitações estão em RELATORIO_FLEXIBILIZACAO.md. O arquivo compartilhável é PAINEL_FUNDAMENTOS_MESTRADO_v5.xlsx, na raiz do projeto.

Na amostra de 95%, o conjunto de seis indicadores, lucro total e retorno de 12 meses passou de 441 observações/50 companhias para 539/51 na definição validada. A especificação com EBITDA estimado, margem estimada e múltiplo estimado tem 866 observações/67 companhias. Essas especificações não devem ser misturadas silenciosamente.

## Convenções autorizadas

- Tolerância adicional de até quatro unidades da escala monetária de origem, por comparação. Não corresponde a quatro reais em todas as fontes, nem à escala escolhida para formatar a planilha. As contas originais permanecem intactas.
- Normalização optativa de caixa, espaços e acentos, mantendo código, hierarquia, sinal, conceito e validade temporal. Não é associação por semelhança indiscriminada.
- EBITDA estimado separado. Usa EBIT e uma única fonte de D&A na mesma janela. Prefere o componente validado; quando a abrangência não estiver comprovada, registra a hipótese. Divergências conhecidas e incompatibilidades materiais continuam bloqueadas.
- Os campos validados, divulgados, ajustados divulgados e estimados não se substituem. ROIC estrito, proxy e research também não se substituem.
- TTM de fluxos usa quatro trimestres compatíveis no mesmo corte, total anual exato ou anual anterior mais acumulado atual menos comparativo. Não soma margens, ROIC ou posições patrimoniais.

## Executar ou retomar

Na raiz do projeto, no PowerShell, usando o ambiente já instalado:

```powershell
$env:POLARS_MAX_THREADS='2'
$env:PYTHONPATH='.'
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata regenerate-derived data/audits/flexibilidade_fundamentos_B_20260926/run.json
```

Não é necessário repetir a projeção das contas nem fazer downloads. O serviço verifica assinaturas e hashes dos checkpoints. Se código, configuração ou entradas mudarem, use uma pasta nova; não force reutilização de checkpoints antigos.

Depois da conclusão da regeneração:

```powershell
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 data/audits/flexibilidade_fundamentos_B_20260926/finish_tables.py
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 data/audits/flexibilidade_fundamentos_B_20260926/workbook_config.py
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata.exporting.documented data/audits/flexibilidade_fundamentos_B_20260926/exportacao_documentada.json
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 data/audits/flexibilidade_fundamentos_B_20260926/verify_workbook.py
```

A configuração de exportação aponta para um arquivo novo. Uma nova reprodução deve escolher outro destino, preservando o Excel já entregue. Os cálculos são feitos pelos serviços produtivos; os scripts desta pasta apenas preparam configurações externas, comparam e organizam os produtos.

Para retomar, repita o comando com a mesma grafia de caminho da configuração:
a assinatura atual diferencia caminho relativo e absoluto. Uma mudança de grafia
é rejeitada explicitamente, sem alterar partições. O comando completo acima usa
caminho relativo; o piloto iniciado pelo script usa caminho absoluto. O piloto
foi retomado com 24 partições reutilizadas e igualdade de valores, tipos e nulos.

## Verificações reproduzíveis

Após o processamento, `verify_full_resume.py` repete a invocação assinada e exige reutilização das 831 partições, ausência de duplicação e igualdade dos valores. `repeat_tests.py` repete a seleção registrada de 347 testes em diretório temporário novo. Execute esses scripts com o mesmo Python mostrado acima. `validate_data.py` confere as identidades na base inteira; `verify_route_conflicts.py` reproduz as rotas divergentes nos CSVs originais. Não execute a retomada em paralelo com outra gravação da mesma saída.

## Interface

Inicie a interface com o ambiente instalado:

```powershell
& .test_runs/round11_env/Scripts/python.exe -m streamlit run ui/app.py
```

Em **Cenários de comparabilidade**, informe o caminho de `run.json` acima. Deixe a política opcional vazia para usar a política versionada contida na configuração; não altere o controle percentual de revisões comparativas para reproduzir esta entrega. Execute ou retome o cenário local.

Na **Central de Exportação**, consulte o produto analítico em `regenerated_v4/analytical_long.parquet`. Selecione as variáveis estimadas explicitamente pelo nome. Para o Excel, selecione **Base documentada (Excel)** e informe `exportacao_documentada.json`. CLI e interface utilizam os mesmos serviços.

Exemplo de exportação local pela CLI, mantendo as duas definições identificadas:

```powershell
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata.services.analytical_export data/audits/flexibilidade_fundamentos_B_20260926/regenerated_v4/analytical_long.parquet consulta_ebitda.parquet --variable ebitda_ttm --variable ebitda_estimated_ttm --start 2023-01-01 --end 2023-12-31 --policy B
```

Escolha um destino novo. Para CSV, acrescente `--format csv` e use extensão `.csv`.

## Produtos canônicos

- `painel_fundamentos.parquet` e CSV: base completa, com campos novos estimados separados.
- `regenerated_v4/analytical_long.parquet`: valores, restrições, fórmulas, componentes, documentos, políticas e hipóteses.
- O nome interno `regenerated_v4` identifica a quarta tentativa de processamento desta pasta; seu produto final é o Excel **v5**. Não é o painel anterior v4. Tentativas `regenerated`, `regenerated_v2` e `regenerated_v3` são incompletas e não integram a entrega.
- `comparacao_celulas.parquet`: confronto integral com v4. Campos novos não são contabilizados como recuperações de campos antigos.
- `catalogo_ausencias.parquet`: motivos por observação e variável.
- `cobertura_conjunta.parquet`: especificações validadas e estimadas, com horizontes de retorno separados.
- `scale_comparison_diagnostics.parquet`: comparações e limites efetivamente avaliados; não altera dados.
- `estimated_scope_diagnostics.parquet` e `estimated_historical_diagnostic.parquet`: abrangência e evolução histórica, sem filtro de outliers.
- `sandwich_gap_resolution.parquet`, `remaining_four_quarter_blocks.parquet`: lacunas intermediárias e controles TTM no corte atual.

Disponibilidade não é certificação econômica integral, e presença de quatro valores em cortes históricos diferentes não autoriza misturar versões. Preços e retornos continuam sujeitos às limitações do Yahoo já documentadas. Nenhuma regressão, winsorização ou nova seleção de empresas é executada.
