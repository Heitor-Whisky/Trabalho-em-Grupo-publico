# Terceira rodada — extração real e cobertura efetiva

## Atualização após retomada — 15/09/2026

A retomada concluiu os 45 arquivos e as 45 partições integrais, sem lacunas de arquivos. O relatório foi regenerado com limite de memória e verificação de duplicidades por partição anual, sem novos downloads ou extração.

- 337 companhias com demonstrações; 17.333 combinações distintas companhia/data de referência/tipo de documento; 33.833.402 registros financeiros.
- 955.492 cotações em 715 intervalos selecionados.
- 336 companhias atendem ao mínimo observado de cinco exercícios distintos com ITR e DFP. Isso não comprova consecutividade ou vinte trimestres completos.
- PRIO Forte S.A. (CVM027740): ITR 2024–2025 e DFP 2023–2025, contra dez arquivos de cada tipo informados pela referência. Requer revisão de identidade/histórico; não houve emenda automática nem exclusão.
- 2673 grupos de duplicidades contábeis na origem, 32 com valores divergentes: preservados em `full/duplicidades_contabeis_origem.csv`.
- 83 arquivos de partições conferidos por hash; todos correspondem: True.
- Nove testes direcionados passaram após o ajuste do relatório.

Saída atual: `data/research/round3/full`. Consulte `summary.json`, `elegibilidade_observada.csv` e `cobertura_financeira_periodos.csv`. A extração concluída não comprova versões ausentes nas fontes nem torna os preços adequados para retornos ajustados.

## Histórico anterior à retomada

As contagens parciais e falhas de conexão abaixo descrevem a execução anterior e foram superadas pela atualização acima.

## Resultado e limites

A etapa B3 foi executada para todo o universo selecionado. A etapa CVM permanece
parcial por falha de conectividade com `dados.cvm.gov.br`: WinError 10051, antes
de qualquer resposta HTTP. Foram feitas três tentativas por arquivo faltante.
Não houve resposta 404 que permitisse classificar esses arquivos como inexistentes.
A consulta por navegador de pesquisa também falhou por timeout/gateway.

O piloto não apresentou falha sistêmica de identidade, integridade, atribuição
temporal ou multiplicação por ticker nos dados disponíveis. A ampliação prosseguiu
com as lacunas de fonte registradas. Os períodos financeiros não obtidos não foram
considerados testados nem aprovados.

| Medida | Resultado |
|---|---:|
| Companhias selecionadas | 337 |
| Pares companhia–ticker selecionados | 587 |
| Intervalos selecionados com cotações encontradas | 715 de 715 |
| Companhias com cotações encontradas | 337 |
| Cotações atribuídas aos intervalos | 955.492 |
| Registros sem vínculo exato com intervalo selecionado, preservados à parte | 64.211 |
| Companhias com demonstrações recuperadas | 317 |
| Companhias sem demonstrações nos arquivos disponíveis | 20 |
| Registros financeiros, incluindo comparativos e linhas originais | 4.921.384 |
| Documentos/períodos distintos com exercício atual presente | 2.443 |
| Períodos ITR / DFP distintos | 1.835 / 608 |
| Propostas de elegibilidade inconclusivas por falta de fontes | 337 |

A cobertura de preços não representa série ajustada, retorno total ou painel
econométrico pronto. Nenhuma companhia foi excluída da seleção.

## Arquivos e fontes

Foram consultados 45 arquivos anuais: 15 COTAHIST, 15 ITR e 15 DFP.

- **14 arquivos B3 baixados**, somando 456.011.314 bytes; COTAHIST 2023 foi reutilizado.
- **Cinco arquivos locais reutilizados**: COTAHIST 2023, ITR/DFP 2020 e ITR/DFP 2023.
- **26 downloads CVM falharam por conectividade**: ITR e DFP de 2011–2019,
  2021–2022 e 2024–2025. O problema não foi convertido em ausência da companhia
  ou indisponibilidade permanente do arquivo.
- O COTAHIST de 2025 foi consultado, baixado e processado. A DFP/ITR de 2025
  foi novamente consultada, mas não pôde ser obtida.

Os URLs oficiais usados estão no manifesto. Os arquivos existentes válidos foram
reutilizados sem sobrescrita. Downloads novos ficaram em pasta própria, passaram
por verificação de ZIP/CRC e receberam hash, tamanho e data de obtenção.
O downloader existente usa arquivo temporário, timeout, tentativas limitadas e
espera progressiva; resposta HTML, vazia ou ZIP corrompido não é promovida como ZIP
válido. A concorrência desta execução foi de dois downloads.

## Implementação

- `marketdata/services/research_run.py`: execução separada, inventário, downloads,
  checkpoints por arquivo/seleção/código, piloto parametrizável, Parquet por fonte
  anual e relatórios efetivos. O comando não publica uma geração ativa.
- `marketdata/services/reference_service.py`: distingue interseção solicitada,
  histórico completo e intervalo não aplicável. O intervalo antigo de JSLG3 deixa
  de gerar arquivos faltantes numa consulta exclusivamente de 2023.
- `marketdata/sources/cvm/parser_statements.py`: acrescenta DRA, DMPL e DVA;
  preserva a coluna patrimonial da DMPL, flag de conta fixa e texto do valor original.
- `marketdata/cli.py`: novo comando `research`, com especificação externa de piloto.
- `tests/test_research_run.py`: nove testes direcionados. Ajustada a expectativa
  de não aplicabilidade em `tests/test_reference_occurrences.py`.

Os períodos financeiros são filtrados por `DT_REFER`, não pela data de entrega.
Uma DFP de referência 2025 entregue em 2026 é aceita; isso foi testado
sinteticamente, mas não com a DFP real de 2025, ainda indisponível no ambiente.
Não há substituição entre consolidado e individual, emenda de séries, indicadores,
ajustes de preços ou diferenciação de fluxos acumulados.

## Piloto real

O piloto usou nove companhias e os arquivos anuais compartilhados. As verificações
de transição examinaram 14 dias corridos antes e depois do efeito, sem restringir
a leitura aos limites declarados do intervalo. Dados sem associação exata ficaram
em arquivos separados. `pilot_validation.json` contém os registros de cada caso.

| Caso | Cotações/transição efetivamente verificadas | Financeiro do período solicitado |
|---|---|---|
| Petrobras 2023 | PETR3 e PETR4 separados; fundamentos sem join com classes | ITR e DFP recuperados |
| JSL/Simpar 2020 | JSLG3 até 17/09; SIMH3 desde 18/09; JSLG11 até 10/11; JSLG3 desde 11/11 | ITR e DFP recuperados |
| Natura 2019 | NATU3 até 17/12; NTCO3 desde 18/12 | Não verificado: falha de download CVM |
| Natura 2025 | NTCO3 até 01/07; NATU3 desde 02/07 | Não verificado: falha de download CVM |
| Vale 2017 | VALE5 até 24/11; VALE3 já existente e negociado em 27/11 | Não verificado: falha de download CVM |
| Telefônica 2020 | VIVT4 até 20/11; VIVT3 continua em 23/11 | ITR e DFP recuperados |
| Americanas 2021 | BTOW3 até 16/07; AMER3 desde 19/07; LAME3/LAME4 continuam | Não verificado: falha de download CVM |
| Americanas 2022 | LAME3/LAME4 até 21/01; AMER3 continua em 24/01 | Não verificado: falha de download CVM |

As 19 ocorrências dos eventos revisados tiveram suas janelas inspecionadas. Não
foram encontradas divergências de ticker/ISIN ou limites nessas janelas. Isso não
autoriza continuidade contábil ou concatenação de preços entre companhias.

## Cobertura contábil, versões e anomalias da fonte

Somente os arquivos CVM de 2020 e 2023 puderam ser processados. Foram encontrados
BPA (616.234 linhas), BPP (1.063.260), DRE (467.908), DRA (80.330), DFC_MI
(446.310), DFC_MD (2.092), DMPL (1.860.882) e DVA (384.368). Os metadados de
recebimento estão presentes nos registros financeiros recuperados.

O modo é `all`: todas as versões efetivamente presentes nesses arquivos. Não se
reconstruíram versões anteriores ausentes. `latest` e `as_of` continuam disponíveis
no fluxo de exportação existente. A nova execução preserva os insumos em Parquet.

A contagem de períodos agrupa companhia, data de referência e tipo de documento;
contas, versões, demonstrações e regimes não multiplicam essa contagem. Linhas
comparativas não estabelecem documentos de seus exercícios anteriores. As colunas
`statement_regimes` registram qual demonstração está presente em cada regime.

Foram encontradas **2.566 chaves contábeis repetidas na própria fonte**, não criadas
por join de tickers:

- 2.564 grupos na DFP 2023 de `CVM020125`; 12 têm valores divergentes.
- Dois grupos idênticos no ITR de 30/06/2020 de `CVM020540`.

Exemplo real: CSV `dfp_cia_aberta_DRE_con_2023.csv`, linhas 26056 e 26057,
`CVM020125`, conta 3.05, exercício atual de 2023: valores originais 646051 e zero,
ambos em MIL, na mesma versão 1. A referência denomina a companhia Odontoprev;
o CSV a denomina Bradsaúde, com o mesmo CVM/CNPJ. Não foi inferida sucessão pelo nome.

As linhas originais foram preservadas. `duplicidades_contabeis_origem` identifica
chaves, valores, arquivos, linhas e hashes; não se deve somar esses grupos nem
selecionar um valor sem revisão. Essa anomalia isolada da fonte não foi tratada
como duplicação sistêmica do extrator.

## Crivo mínimo de histórico

O Excel seleciona 337 companhias pelo crivo de pelo menos cinco arquivos anuais
ITR e cinco DFP. Os arquivos efetivamente disponíveis nesta execução cobrem no
máximo dois anos por tipo. Portanto, **não foi possível reconfirmar o crivo para
nenhuma das 337**, nem concluir que elas o descumprem.

`elegibilidade_observada` separa as contagens da referência, os anos dos arquivos
processados e os anos contábeis observados por `DT_REFER`. Todas as propostas são
`inconclusive_missing_sources`. Cinco anos distintos não significam cinco anos
consecutivos ou vinte trimestres completos.

As 20 companhias sem dados financeiros nos arquivos disponíveis são listadas em
`full/companhias_sem_dados_financeiros.csv`; isso não demonstra ausência de dados
nos anos que não puderam ser baixados.

## Cobertura de preços e comparação com o Excel

Os extremos observados coincidem com os limites dos 715 intervalos. Todos os
arquivos anuais necessários à interseção da consulta foram processados. Isso não
prova que houve negociação todos os dias; não se calculou calendário ou liquidez.

Há 21 intervalos com contagens diferentes das estatísticas preenchidas no Excel
quando se incluem todos os BDI encontrados. Separando **BDI=02**, todos os valores
preenchidos de dias, negócios e volume coincidem com a referência. A diferença é
de definição: os dados brutos também contêm BDI 05, 07 e 58. `estatisticas_por_bdi`
e `comparacao_referencia` preservam ambas as evidências, sem alterar o Excel.

JSLG3 passou a ter estatísticas observadas completas em saída separada:

| Intervalo | Pregões com negócios | Negócios | Volume bruto BRL |
|---|---:|---:|---:|
| 03/01/2011–17/09/2020 | 2.404 | 1.912.410 | 10.740.088.628 |
| 11/11/2020–30/12/2025 | 1.280 | 2.302.358 | 5.373.227.251 |

Os valores originais nulos permanecem nulos na tabela Instrumentos. Nada foi
rateado a partir dos totais antigos. As 64.211 observações não associadas foram
preservadas em `cotacoes_fora_intervalo`; podem decorrer de limites, ISIN ou outro
vínculo histórico não selecionado e não integram a série principal.

Os 34 eventos relevantes sem vínculos explícitos permanecem pendentes e não
bloquearam a coleta por identidades/intervalos válidos.

## Saídas e retomada

Diretório: `data/research/round3/`. A geração atual continua separada.

- `manifest.json`: parâmetros, referência, fontes, erros, hashes, código e checkpoints.
- `pilot_validation.json`: resultados dos casos e janelas ao redor das transições.
- `full/demonstracoes/*.parquet`: demonstrações por arquivo anual processado.
- `full/cotacoes/*.parquet`: cotações atribuídas por ticker/ISIN/intervalo.
- `full/cotacoes_fora_intervalo/*.parquet`: observações não atribuídas.
- `full/cobertura_financeira_periodos`, `cobertura_financeira_anos`, `cobertura_precos`,
  `cobertura_arquivos`, `elegibilidade_observada`, `estatisticas_por_bdi`,
  `comparacao_referencia`, `duplicidades_contabeis_origem`: Parquet e CSV.
- Companhias, instrumentos, eventos, vínculos, fontes, dicionário, revisão e
  reconciliação: tabelas separadas em Parquet e CSV.
- `resume_verification.json`, `integrity_verification.json`: verificações finais.

Para retomar quando a conectividade CVM estiver disponível:

```powershell
& C:/Users/hcarr/anaconda3/python.exe -B -m marketdata research `
  "Base_Referencia_B3_CVM_2011_2025_revisada.xlsx" `
  --start 2011-01-01 --end 2025-12-31 `
  --output data/research/round3 --pilot docs/round3_pilot.json
```

Acrescente `--no-download` para executar somente com arquivos existentes. A mesma
saída exige os mesmos parâmetros e hash da referência. Referência/período novo
exige outro diretório. O piloto vem de JSON externo: seus casos não estão fixados
no serviço. Arquivos válidos são reutilizados e partições íntegras com o mesmo
processamento são retomadas sem append. Consulte os caminhos das partições
`complete` no manifesto; não inclua resultados antigos de tentativas falhas por
um glob indiscriminado. Não execute duas instâncias sobre a mesma pasta de saída.

## Testes e preservação

Foram executados os testes automatizados existentes e nove novos testes de
interseção, retomada, corrupção de checkpoint, observações fora da referência,
novas demonstrações/DMPL, entrega no ano seguinte, parâmetros incompatíveis,
bloqueio do piloto e anomalias da fonte. A suíte final totaliza 144 testes.

A retomada real das 19 partições completas reutilizou os checkpoints e manteve
os hashes das saídas idênticos. Os dois Excel foram preservados. Os arquivos
originais da geração foram conferidos contra seu manifesto; as verificações
detalhadas constam em `integrity_verification.json`. Não houve commits, instalação
de dependências, publicação de geração, emenda de séries ou cálculo de retornos.

A próxima ação necessária é restabelecer o acesso à CVM e retomar os 26 arquivos
faltantes; depois revisar os conflitos contábeis de origem. A base financeira
não está completa, e a saída não está pronta para análise de retornos.
