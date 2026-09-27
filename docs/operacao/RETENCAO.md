# Retenção e encerramento de trabalhos

## Preservar

- Fontes brutas e documentos oficiais, identificação e hashes.
- Entrega atual, entradas assinadas, contas tratadas, linhagem e configurações metodológicas.
- Comparadores necessários, decisões, relatórios e registros das exclusões.
- Código, testes, dependências declaradas, Git e ambiente utilizado.

## Avaliar antes de retirar

- Tentativas substituídas e seus checkpoints: documentar a aposentadoria, manter resultados consolidados e evidências necessárias.
- CSV redundante: comprovar reprodução a partir do formato canônico; registrar a receita.
- Payloads de Excel e inspeções: preservar workbook, configuração e fontes; confirmar que não são uma entrada única.
- Diretórios gerados por build/testes: confirmar que não são o ambiente instalado ou a geração ativa.

## Rotina de encerramento

1. Definir a saída canônica, estado e limitações.
2. Registrar configuração, versão, entradas, hashes e comandos.
3. Validar o produto antes de atualizar `ENTREGA_FINAL/catalogo.json`.
4. Classificar auxiliares como ativos, arquivados ou removíveis.
5. Mover somente com inventário de origem/destino e hashes; nunca sobrescrever destino.
6. Registrar qualquer retirada em `data/maintenance/<tarefa>/`, incluindo impacto sobre retomada.

Não apagar com base apenas na idade, nome da rodada ou extensão. Relatório de teste aprovado não equivale a validação econômica. Nenhuma regra aqui autoriza exclusão automática ou poda do Git.
