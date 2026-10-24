# Retenção e encerramento de trabalhos

## Preservar

- Fontes brutas e documentos oficiais, identificação e hashes.
- Entrega atual, entradas assinadas, contas tratadas, linhagem e configurações metodológicas.
- Comparadores necessários, decisões e evidências das exclusões.
- Código, testes, dependências declaradas, Git e ambiente utilizado.
- **Rodadas com trilha por referência** (contratos com `lineage_mode: "reference"`, como `data/audits/desempenho_20261003/contratos/dependency_contract_integracao_ref.json`): a trilha das receitas reintegradas aponta, por sha256, para linhas das partições da integração (`regeneracao/integration_partitions`): as receitas substituídas e as não recalculadas na reintegração. O recorte de cópia para o projeto (`data/audits/v12_20261016/copiar_para_o_projeto.py`, usado também pela v15) não guarda essas partições, para manter o projeto leve. Por isso essa parte da trilha só se resolve enquanto a pasta de execução existe, ou refazendo a rodada, que é determinística. Guarde as partições na cópia quando a trilha completa for exigida. Os estágios `basic`, `legacy` e `current` continuam dispensáveis, porque a integração mantém embutida a trilha que deles vem.

## Avaliar antes de retirar

- Tentativas substituídas e seus checkpoints: manter resultados consolidados e evidências necessárias.
- CSV redundante: comprovar reprodução a partir do formato canônico; registrar a receita.
- Payloads de Excel e inspeções: preservar workbook, configuração e fontes; confirmar que não são uma entrada única.
- Diretórios gerados por build/testes: confirmar que não são o ambiente instalado ou a geração ativa.
- Pasta de rodada antiga: procurar o nome dela nas configurações e scripts da cadeia vigente e nos manifestos antes de mover ou apagar.

## Rotina de encerramento

1. Definir a saída canônica, estado e limitações.
2. Registrar configuração, versão, entradas, hashes e comandos.
3. Validar o produto antes de atualizar `ENTREGA_FINAL/catalogo.json`.
4. Classificar auxiliares como ativos ou removíveis.
5. Mover somente com inventário de origem/destino e hashes; nunca sobrescrever destino.
6. Descrever qualquer retirada na mensagem do commit, incluindo o impacto sobre a retomada.

Não apagar com base apenas na idade, nome da rodada ou extensão. Relatório de teste aprovado não equivale a validação econômica. Nenhuma regra aqui autoriza exclusão automática ou poda do Git.
