# Extrator CVM, B3 e Yahoo opcional

## Instalação isolada

Python 3.12 ou superior. Execute na pasta do projeto, usando um Python já instalado:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[yahoo]"
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m marketdata gui
```

Sem Yahoo: `pip install -e .`. Não é necessário instalar o extra para ler snapshots
Yahoo já obtidos. Não execute com outro Python depois da instalação. O atalho
`abrir_interface.cmd` prefere `.venv`; `MARKETDATA_PYTHON` permite escolher outro
ambiente. Sem `.venv` nem `MARKETDATA_PYTHON`, o atalho usa o Anaconda P314
(`%USERPROFILE%\anaconda3\envs\P314\python.exe`), o ambiente de referência do
projeto nesta máquina. Para mudar a porta:
`python -m marketdata gui --port 8511`. O `gui` roda a partir da raiz do projeto, em
127.0.0.1, e aplica `.streamlit/config.toml` (tema claro ou escuro pelo sistema, fontes do
sistema, limite de upload); nada é carregado da internet.

No Linux/macOS, use `.venv/bin/python`. Não são necessários Excel de pesquisa,
execuções da pesquisa ou banco previamente preenchido para a página **Extrair e exportar**.
Sem o catálogo da pesquisa (`ENTREGA_FINAL/catalogo.json`), a página inicial é a entrada do
extrator, o grupo **Extrator de dados** vem primeiro no menu e as páginas de
pesquisa ficam ocultas.
As páginas do grupo **Dados locais** dependem de uma geração local construída.

## Interface

As páginas do extrator ficam no grupo **Extrator de dados**: **Extrair e
exportar** e **Consistência das contas CVM**. A geração local fica em **Dados locais**.

1. Abra **Extrair e exportar**, escolha fundamentos ou cotações e a fonte.
2. CVM: códigos CVM, datas de referência, documentos, demonstrações, regime e versões.
   B3: tickers exatos, datas, mercado e BDI. Yahoo: símbolos explícitos do provedor.
3. Em **Armazenamento e rede**, informe diretórios relativos ou absolutos de entrada
   e resultado. Por segurança operacional, a opção inicial usa somente arquivos locais;
   desmarque-a para baixar. Não há download antes de **Executar consulta**.
4. Confira cobertura, avisos, amostra e manifesto. Os filtros persistem nos reruns da
   sessão; alterar filtros invalida o botão de exportação até executar novamente.
5. Exporte ZIP com tabelas CSV, Parquet ou Excel e manifesto. Excel não é truncado:
   acima de 1.048.575 linhas de dados por tabela, escolha Parquet/CSV.

**Snapshot local** abre o diretório indicado pela execução (contém `manifest.json`),
escolhido na lista dos snapshots do projeto ou informado em **Outro caminho**, e permite
exportar novamente sem acesso à rede. Os hashes das tabelas são verificados.
Yahoo inclui as respostas públicas originais na exportação; o cache de cookies da
biblioteca não é exportado. Não altere os snapshots manualmente.

## CLI: o mesmo serviço da interface

A [referência da CLI](operacao/CLI.md) lista todos os comandos e argumentos, inclusive os da pesquisa (`estimate`, `formation`, `release-panel`, `quality-gate`, `reintegrate`, `regenerate-derived` e `prepare-estimation`).

Os arquivos de `examples/` são consultas genéricas editáveis; não são uma seleção
de pesquisa. As datas finais são inclusivas para o usuário. Os comandos abaixo usam a
instalação isolada; no ambiente do projeto, troque `.venv\Scripts\python.exe` por
`C:/Users/hcarr/anaconda3/envs/P314/python.exe`.

```powershell
# Todas as contas disponíveis de ITR/DFP, ambos os regimes, todas as versões.
.venv\Scripts\python.exe -m marketdata extract examples/extract_cvm.json --output ambev_2022.zip

# COTAHIST: preços sem ajuste, quantidade, volume financeiro e negócios distintos.
.venv\Scripts\python.exe -m marketdata extract examples/extract_b3.json --raw-dir data/raw --output b3.zip

# Yahoo: nenhuma associação histórica é inferida pelo sufixo .SA.
.venv\Scripts\python.exe -m marketdata extract examples/extract_yahoo.json --output yahoo.zip

# Reutilizar arquivos locais; nenhum download. Diretórios podem ser repetidos.
.venv\Scripts\python.exe -m marketdata extract examples/extract_cvm.json --raw-dir data/raw --offline --output contas.csv.zip --format csv

# Reexportar um resultado. Substitua CAMINHO pelo snapshot impresso pelo comando.
.venv\Scripts\python.exe -m marketdata export-snapshot CAMINHO dados.zip --format parquet

# Consultar indicadores já produzidos, preservando variantes e restrições.
.venv\Scripts\python.exe -m marketdata.services.analytical_export indicadores.parquet selecao.parquet --variable roic_research --tax-method effective_total
```

`--workspace` muda o diretório de snapshots/downloads (padrão `data/extractions`).
`--refresh` obtém um novo snapshot Yahoo; o anterior permanece. Sem essa opção,
reutiliza a última resposta válida da mesma consulta, com sua data de obtenção.
Respostas com falha não se tornam cache de sucesso. Executar novamente não anexa
linhas à tabela anterior: cada resultado contém apenas sua consulta. Exportações
pela CLI não substituem arquivos existentes. Os arquivos anuais oficiais são
reutilizados uma vez por tarefa, não por companhia. Na CVM, além de ZIP/CRC,
há validação semântica dos CSVs, tipo documental e ano. Pacote inválido não é
ausência de companhia. Conteúdo local parcial mantém somente membros válidos,
com diagnóstico; download parcial não substitui cache válido.
Confira os estados de cobertura mesmo quando o processo termina sem exceção:
uma falha parcial de uma fonte não elimina os resultados independentes.

## Contrato da consulta

Obrigatórios: `source` (`cvm`, `b3`, `yahoo`), `identifiers` não vazios,
`start`, `end` em ISO. Identificadores CVM são texto normalizado a seis dígitos.
Sem mistura de fontes na mesma tabela. Não há substituição automática de símbolo.

CVM: `documents` (`itr`, `dfp`), `statements` (vazio=todas),
`regime` (`both`, `consolidated`, `individual`), `versions` (`all`, `latest`, `as_of`).
Somente `as_of` recebe `as_of_date`. A seleção de versão precede o filtro de conta
e regime; não substitui consolidado por individual. O corte usa **DT_RECEB** quando
disponível; não usa DT_REFER como data de divulgação. Não reconstrói versões que
os arquivos consultados não contêm, nem garante horário de disponibilidade pública.

B3: `market_types` (padrão `010`, vazio=todos), `bdi_codes` (vazio=todos).
O COTAHIST permanece sem ajuste. `close_raw`, `quote_factor`, `close_per_unit`,
`quantity`, `volume` financeiro e `trades_count` preservam a semântica do parser B3.

`bindings`: associação explícita opcional, por exemplo
`{"PETR4.SA":{"instrument_id":"meu-instrumento","isin":"BRPETRACNPR6"}}`.
No Yahoo ela é **fornecida pelo usuário, não verificada independentemente**.
Sem associação, o estado é `unlinked_provider_symbol`. Na B3, um ISIN informado
filtra o ticker correspondente; não emenda ocorrências, não deduz companhia/sucessora.

## Contas e valores derivados

A extração CVM não se restringe aos códigos de indicadores: inclui BPA, BPP, DRE,
DRA, DFC_MI, DFC_MD, DMPL e DVA quando presentes. Não cria uma DFC de método ausente.
Conserva contas customizadas, coluna DMPL, versão, ordem do exercício, períodos,
moeda/escala, valor original, valor normalizado e linhas/arquivos de origem.
Contas reportadas têm `value_kind=reported_account`. Comparativos continuam
identificados; não são novos documentos originais.

Na DRE consolidada, 3.11 e 3.11.01 permanecem separados: resultado total e resultado
atribuível aos controladores, conforme descrição reportada. Trimestre isolado, TTM,
margem líquida e indicadores ficam nas páginas analíticas e nas suas
exportações, não são rotulados como contas originais.
As exportações analíticas preservam `variable`, `definition_id`, `definition_kind`,
`research_tax_method`, status e restrições, quando presentes no arquivo. Não combine
automaticamente ROIC estrito, proxy e pesquisa ou variantes de dívida.

## Semântica e limitações Yahoo

Integração opcional fixada em **yfinance 1.8.0**, biblioteca independente, sem contrato
ou endosso do Yahoo. Consulte [o projeto](https://pypi.org/project/yfinance/1.8.0/)
e as condições de uso indicadas pelo provedor antes de redistribuir dados. A versão entra
na identidade de cada snapshot: um snapshot feito com a 1.7.0 não é reaproveitado no modo
offline com a 1.8.0. A troca de 1.7.0 para 1.8.0 foi validada em 07/11/2026
([dependências do P314](operacao/DEPENDENCIAS_P314.md#yfinance)).

Opções explícitas: intervalo diário, `auto_adjust=False`, `back_adjust=False`,
`repair=False`, `actions=True`, `keepna=True`, `rounding=False`, `prepost=False`,
timeout de 20 segundos e até duas tentativas. O endpoint pode fazer sua própria
negociação de sessão pela biblioteca. Não há mecanismo para contornar bloqueios.
`end` da biblioteca é exclusivo: o serviço envia o dia seguinte ao final solicitado.

- `close`: Close do chart Yahoo, cujo histórico pode já refletir splits. Não é
  o bruto da B3, ainda que números coincidam em uma janela.
- `adjusted_close`: campo ajustado do provedor para splits/distribuições. Não é
  reconstrução própria nem garantia de completude de eventos.
- `volume`: quantidade do provedor; não estimamos volume financeiro por preço×volume.
- `date`: data na timezone da bolsa informada no chart; `timestamp_utc` preservado.
  Moeda e fuso acompanham as linhas. Não há conversão para reais implícita.
- Eventos preservam tipo, valor/fator, data, ID e JSON original. A categoria Yahoo
  `dividends` não identifica automaticamente JCP, tributação ou pagamento.

A biblioteca pode substituir Adj Close ausente por Close, converter nulos de volume
em zero e tratar eventos. Por isso as tabelas canônicas são normalizadas diretamente
das respostas chart capturadas; o retorno da biblioteca fica separado como evidência.
Não se preenche campo ausente, não se reaplicam splits/proventos e não se calcula retorno.
O adaptador usa um ponto interno de captura por objeto, com versão fixada e testes;
atualizar yfinance exige revalidar esse contrato.

Estados distinguem ausência local, falha de acesso, símbolo não encontrado, ausência
de histórico e registros observados. Uma lacuna de borda superior a sete dias é
um **aviso heurístico**, não um calendário de pregões. Não certificamos completude
por contagem de dias úteis, resposta vazia, CRC ou simples existência de arquivo.
Símbolos antigos/deslistados podem deixar de ser atendidos. Não fazemos substituição
por ticker atual, outra classe, B3 ou sucessora.

## Reprodutibilidade

### Diagnósticos compartilhados e contratos

Interface e CLI exportam `price_diagnostics` e `price_quality_summary` para Yahoo.
A primeira tabela identifica registro/campo, valor original, classificação e motivo;
a segunda resume cobertura técnica, inclusive de Adjusted Close. As contagens de
ausência, suspeita e falha podem se sobrepor na mesma linha. Volume zero é válido;
preço zero/não finito não é. Divergência do Close em relação ao intervalo High/Low
é suspeita, sem reparação. Saltos entre datas não geram fatores ou correções.

Em **Snapshot local**, snapshots Yahoo antigos são verificados por hash e recebem
esses diagnósticos em memória, sem reescrever o original. A nova exportação inclui
os diagnósticos e hashes próprios. Na CLI, o mesmo ocorre em `export-snapshot`.
A interface apresenta o resumo e permite escolher a tabela de diagnósticos.

Consulte [DATA_CONTRACTS.md](DATA_CONTRACTS.md) para os estados CVM, regras de
contexto contábil, versões, restrições e distinção entre fórmulas legadas e pesquisa.

Cada execução tem query hash, ID/data UTC, parâmetros, versão do programa, hashes do
adaptador/tabelas, esquema, fontes e diagnósticos. Manifesto é escrito por último;
pastas de execução interrompida sem manifesto não são resultados válidos.
Snapshots diferentes não devem ser concatenados sem escolher uma revisão explicitamente.
