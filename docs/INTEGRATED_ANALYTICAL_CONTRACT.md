# Integração de indicadores com definições explícitas

A regeneração local aceita `integration.dependency_contract` no JSON passado a
`python -m marketdata regenerate-derived CONFIG.json`. Esse arquivo versionado
declara as dependências do produto final. Ele não seleciona empresas, contas ou
hipóteses tributárias e não completa lacunas com observações antigas.

O contrato usa `schema_version: 1`, `version`, `recipes` e `identities`.
Cada receita identifica `variable`, `components`, `operation` (`ratio`, `mean` ou
`alias`) e `formula`. `mean` exige os dois extremos; não substitui um extremo
ausente pelo outro. As receitas são declaradas em ordem de dependência: médias
antes das razões que as utilizam. Os componentes precisam pertencer à mesma observação,
documento, data de conhecimento, escopo e política. Denominador ausente ou não
positivo restringe a razão. Valores negativos no numerador permanecem negativos.
As identidades verificam as somas/aliases declarados e interrompem a exportação
quando os componentes necessários não sustentam um valor preenchido.

`positive_components: true` mantém uma restrição explícita da configuração
sobre os operandos; não é padrão universal de média. A configuração da entrega
preserva a exigência preexistente de extremos positivos nas médias patrimoniais,
sem usar esta correção para ampliar a metodologia a patrimônio não positivo.

A receita é aplicada também a valores anteriormente preenchidos. Essa etapa
impede que uma razão antiga sobreviva à atualização de seu numerador ou
denominador. Motivos, documentos, hipóteses e componentes provêm das entradas
efetivamente selecionadas. A receita anterior permanece na linhagem como
alternativa substituída, sem participar do novo resultado.

## Execução e retomada

O serviço executa as camadas configuradas na ordem declarada. `preserve_stage`
aponta para uma camada calculada nesta execução. Checkpoints são vinculados aos
hashes do código, entradas, políticas, configurações e arquivos produzidos.
Alteração desses elementos exige uma nova pasta. Datas de modificação dos
arquivos não comprovam validade de cache. `workers` permite de 1 a 8 processos;
use concorrência moderada compatível com a memória disponível.

## Mapeamento de descrições

Uma regra externa pode optar por
`description_normalization: "nfc_lower_whitespace_v1"`. Isso normaliza apenas
Unicode, caixa e espaços para comparar com os rótulos explicitamente aprovados.
Não remove acentos, procura palavras parecidas, muda códigos ou dispensa
hierarquia, período, identidade, regime e qualidade. A descrição original e o
modo de comparação são preservados na linhagem.

## Escopo e precisão

A política de comparabilidade B não autoriza substituir consolidado por
individual. Um fallback deve ser solicitado explicitamente e o resultado deve
identificar o escopo realmente usado. A escala monetária, sozinha, também não
comprova um erro de arredondamento. Evidências de precisão continuam delimitadas
por fonte, disponibilidade e componentes. Conflitos entre rotas válidas não são
apagados pela preferência por um valor reportado. Valores negativos não são
proibidos apenas por seu sinal.

## Consulta e exportação

`python -m marketdata.services.analytical_export ORIGEM.parquet DESTINO.parquet`
consulta a camada longa; `--variable`, `--company` e `--policy` delimitam a
consulta. A interface usa o mesmo serviço. A página de exportação documentada
recebe a configuração JSON, oferece prévia e gera Excel pelo mesmo exportador
usado em `python -m marketdata.exporting.documented CONFIG.json`.

Os dados reportados, derivados e variantes de pesquisa permanecem distintos.
Ausência de EBITDA calculado não apaga D&A reportada nem autoriza substituir
EBITDA divulgado. O múltiplo genérico deve ser um alias documentado de uma
variante definida; o contrato não decide a variante silenciosamente.
