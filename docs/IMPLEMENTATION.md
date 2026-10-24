# Correções e validação — MarketData

> Atualização de 13/09/2026: o motor de preços ajustados e a nova exportação estão descritos em [PRICE_ADJUSTMENTS.md](PRICE_ADJUSTMENTS.md). As limitações e os 64 testes abaixo correspondem à auditoria anterior; o cadastro de eventos agora contém três componentes documentados de PETR4, com cobertura parcial.

## Resultado

Implementadas as correções de seleção contábil, identidade, derivação trimestral, exportação, downloads, publicação, consultas e UI. A base local foi reconstruída a partir dos arquivos brutos existentes, sem baixar novos períodos ou substituir números oficiais manualmente.

As alterações locais anteriores foram preservadas antes do trabalho em `backups/before_fixes_20260912_122737/`. Não foi criado commit, enviado código a terceiros ou atualizado o ambiente Anaconda.

## Alterações principais

| Área | Correção aplicada | Evidência |
|---|---|---|
| CVM / versões | Seleção da versão por documento antes do regime; comparativos separados; contas/demonstrações removidas não reaparecem | Testes de versão e corte temporal |
| Trimestres | Motor compartilhado para API, Gold, GUI e exportações; trimestre reportado ou diferença com predecessor compatível; Q4 incluído | Reconstrução Petrobras 2023 |
| Unidades | Valores por ação sem multiplicação por mil; nulos não viram zero | EPS Itaú 3,38 e testes de nulos |
| Regime | Consolidados e individuais preservados, preferência explícita e opção na GUI | Assaí 2023 individual disponível |
| Fundamentos | Código e descrição das contas, tratamento bancário conservador, CAPEX por natureza, fórmulas configuráveis com propagação de nulos | Reconciliação das cinco companhias |
| Identidade | Código CVM do documento FCA, intervalos de alias, ISIN e rejeição de vínculos ambíguos | Itaú associado a `BR_CVM_019348`; teste de reutilização temporal de ticker |
| Ações | Código CVM recuperado do documento; ações emitidas e em circulação separadas, descontando tesouraria quando conhecida | Parser/testes e base reconstruída |
| Preços | Campos fixos, datas, tamanho, fator de cotação, PTOEXE, quantidade e origem preservados | Quatro registros B3 confrontados diretamente com TXT |
| Download | Streaming, validação antes de substituição, retenção de snapshots, revalidação HTTP, retry/backoff, limpeza de parciais | Testes de 429/503, ZIP inválido, corpo vazio e conexão interrompida |
| Publicação | Geração isolada, manifesto com hashes, lock e troca do ponteiro só após verificações | Teste de falha preservando a geração anterior; hashes conferidos |
| Banco / consultas | Parâmetros SQL, SELECT único, catálogo de leitura em memória, paths absolutos e registros de fontes/ingestão | Testes de injeção e consulta vazia |
| Exportação | Seleção vazia distinta de “todas”, intervalos e datas respeitados, aliases secundários, números no Excel, proteção de células de texto | Testes de exportação e comparação com API |
| UI | Busca sem limite arbitrário de 500, regime/corte temporal, tabela de origem, exportação persistente, sem erro ao ocultar volume, rótulos de frequência e N/D corretos | AppTest isolado e com base real |
| Performance | CVM com joins/expressões vetorizadas, COTAHIST em lotes, Silver/Gold com scans e projeção de contas, contagens/validação de preço por agregação | Reconstrução de 4,88 milhões de linhas contábeis concluída |
| Dependências | UI e mapeamento incluídos na distribuição, dependências explícitas e 57 versões fixadas | Wheel construído e conteúdo inspecionado |
| Documentação | Instalação, geração, método, fontes, cobertura e limitações reescritos | README atualizado |

## Conferência de dados reais

Valores abaixo em **R$ milhões**, exercício encerrado em 31/12/2023:

| Ticker | Receita | EBIT | Lucro líquido | Patrimônio líquido | Regime |
|---|---:|---:|---:|---:|---|
| PETR4 | 511.994 | 189.342 | 125.166 | 382.340 | Consolidado |
| VALE3 | 208.066 | 65.272 | 40.554 | 198.325 | Consolidado |
| ITUB4 | 313.221 | N/D | 33.877 | 199.050 | Consolidado |
| RADL3 | 33.973,790 | 2.080,489 | 1.087,143 | 6.028,301 | Consolidado |
| ASAI3 | 66.503 | 3.285 | 710 | 4.630 | Individual |

Para Itaú, a receita é de intermediação financeira. O resultado antes dos tributos não é apresentado como EBIT. EBITDA continua indisponível quando faltam os insumos para calculá-lo corretamente.

Foram reconciliadas **15 observações da DRE** desde `VL_CONTA`, escala, versão, CSV e linha até valor normalizado, seleção da API e matriz usada pela GUI. Também foi verificada a igualdade entre exportação e API. A origem detalhada, incluindo hashes, está em [validation_results.json](validation_results.json).

Petrobras, receita 2023, R$ milhões:

| Período | Acumulado original | Trimestre standalone |
|---|---:|---:|
| Q1 | 139.068 | 139.068 |
| Q2 | 252.908 | 113.840 |
| Q3 | 377.736 | 124.828 |
| Q4 / FY | 511.994 | 134.258 |

As identidades do balanço e de caixa foram verificadas nas cinco companhias conforme os dados disponíveis. EPS preferencial do Itaú permaneceu em **R$ 3,38 por ação**, sem multiplicação por 1.000. O FY2023 v2 da Petrobras não aparece em uma consulta com corte anterior à entrega em 25/03/2024; uma versão anterior ausente não é inventada.

Cotações: Open/High/Low/Close/Volume/Quantity de PETR4 em 02/01 e 30/06/2023, e VALE3 em 02/01 e 28/12/2023, confrontados diretamente com as posições do TXT. Os 1.488 registros da amostra passaram nas verificações de nulos, negativos, limites OHLC e duplicidade. O retorno bruto da Petrobras no intervalo local permaneceu idêntico nas visualizações diária, semanal e mensal.

## Testes e reprodução

- **64 testes aprovados**: suíte completa, com fixtures isoladas; a última execução registrada terminou em 6,31 segundos.
- Inclui oito casos de interface: seis páginas, exportação com persistência entre reruns e gráfico sem volume.
- As seis páginas também foram executadas via Streamlit AppTest sobre a base real. VALE3 foi selecionado com sucesso, inclusive além do antigo limite de 500 resultados.
- O script `scripts/validate_local_data.py` executa as reconciliações financeiras descritas acima e grava a evidência JSON.
- Wheel Python construído; `ui/app.py` e o YAML de mapeamento estão incluídos.
- Verificação estática de nomes indefinidos concluída sem erros.
- Manifesto e hashes dos 22 Parquets conferidos após reconstrução.

Comandos:

```powershell
python -m pytest
python scripts/validate_local_data.py
python -m marketdata status
```

**Revisão visual da UI (23/10/2026):** as 15 páginas foram inspecionadas em navegador real (Chrome sem janela), nos temas claro e escuro, com e sem o catálogo da pesquisa; capturas e correções em [data/maintenance/interface_20261023](../data/maintenance/interface_20261023/LEIA_ME.md). AppTest continua verificando renderização funcional, widgets e execução; telas estreitas não foram conferidas.

## Base publicada e conflitos de origem

A geração ativa está identificada em `data/current.json`. Ela inclui:

| Conjunto | Registros |
|---|---:|
| Companhias | 2.566 |
| Aliases / securities | 688 |
| Demonstrações em Silver | 4.881.800 |
| Quantidades de ações | 16.794 |
| Cotações da amostra | 1.488 |
| Eventos corporativos locais | 0 |

As contagens analíticas de Gold e a identificação exata da geração devem ser consultadas no manifesto, pois dependem da seleção de versões e períodos. Os arquivos originais utilizados continuam preservados.

Foram identificados **28 grupos de demonstrações/versões/ordens de exercício com valores de origem conflitantes**. Esses grupos não significam 28 companhias nem 28 valores. Silver preserva os registros com `value_conflict`; a tabela `financial_conflicts` e a página de saúde mostram o diagnóstico. A seleção analítica impede que uma linha corrente conflitante seja escolhida arbitrariamente. Isso corrige o tratamento do conflito, mas não resolve uma divergência contábil da própria fonte.

## Limitações que permanecem

Estas são restrições dos dados ou funcionalidades futuras, não números preenchidos por aproximação:

1. A base local contém CVM de 2020 e 2023 e cotações da amostra de 2023; não foi preenchido automaticamente o histórico ausente.
2. Snapshots anteriores à implementação não são recuperados. O corte por entrega CVM funciona sobre as versões disponíveis, sem certificar um universo histórico livre de viés de sobrevivência.
3. Ainda não há preços ajustados, total return, TTM, Market Cap/valuation histórico, EBITDA reconciliado ou ingestão legada completa. Esses resultados não são anunciados como disponíveis.
4. ROE/ROA/ROIC usam as definições simplificadas documentadas, com saldos de encerramento. CAPEX e dívida dependem da descrição e do escopo das contas; análises gerenciais podem exigir outras definições.
5. A reconciliação real é amostral. Não certifica todas as contas de todas as companhias, embora o processamento e a detecção de conflitos sejam aplicados à base inteira.
6. Downloads foram exercitados com respostas simuladas e falhas controladas; não foi forçada uma nova descarga de todos os endpoints oficiais. Não foi realizado benchmark formal de pico de RAM para décadas completas de COTAHIST.
7. Exportações muito grandes continuam exigindo memória; arquivos Excel têm limite de linhas. Gerações e snapshots retidos também aumentam o uso de disco.

A aplicação está mais confiável para consulta, exploração e exportação dos dados efetivamente disponíveis, com revisão das definições financeiras. As correções não a tornam automaticamente apta a backtesting, estratégias quantitativas ou produção financeira sem os dados históricos e validações adicionais descritos acima.
