# Busca de erros de conta no pacote (25/12/2026)

As buscas de 24 e 25/12/2026 acharam contas que o próprio documento desmente, e foram feitas por programas de uso único. `marketdata/live/erros_de_conta.py` junta os critérios delas num lugar só, para que toda safra nova passe por eles (`scripts/gerar_regras_de_conta.py`; uso em [ATUALIZACAO](../../../docs/operacao/ATUALIZACAO.md#da-fila-à-regra)). O programa só propõe: nenhuma regra entra no catálogo sem leitura e revisão.

## A prova: o catálogo atual sai de novo?

Entrada: todas as DFP e ITR dos dados abertos da CVM, de 2010 a 2026, baixadas em 25/12/2026 (9.124.880 linhas dos quadros lidos). As regras dessas famílias saíram do catálogo, e o programa as procurou de novo. São 11.005 regras curadas (`regras_curadas.json` do cc16b078).

| Situação | Regras |
|---|---:|
| Igual ao catálogo (a mesma linha, com o mesmo valor ou vazia) | 7.384 |
| Acusada, mas mandada para a leitura | 1.234 |
| O critério corrige onde o catálogo deixou vazio | 51 |
| O critério esvazia onde o catálogo corrigiu, ou dá outro valor | 9 |
| Não achada | 409 |
| Versão que os dados abertos já não guardam | 1.918 |

Os dados abertos só guardam a última versão de cada documento. Das 9.087 regras que dá para comparar, 81% saem iguais e 95% são ao menos acusadas. Por família: `reproducao.csv`. Uma a uma, as 175 janelas que não saem iguais, com o motivo: `nao_reproduzidas.csv`. As que faltam vieram quase todas de leitura à mão: diferença abaixo de 1%, erro de digitação e coluna que nenhuma outra janela repete.

A comparação tem duas passadas. Na primeira, tudo é procurado do zero. Na segunda, o que só a leitura decide já está no catálogo, porque uma correção do acumulado muda o que se prova no trimestre. As famílias de leitura (`WRONG_PERIOD_`, `DFC_CONTRADICTS_`, `DVA_CONTRADICTS_`) são medidas na primeira.

**O limite.** Sete janelas de três companhias (001562, 009040 e 021636) saem sem investigação completa do motivo, e a tabela diz quais. A leitura inteira da v17 com a safra, no formato do PC, ainda não foi rodada: aqui as linhas vieram direto dos dados abertos.

## O aviso de nota vencida

Medido sobre as ITR de 2025 e 2026 e a DFP de 2025. O motor só troca o caixa do balanço pelo do fluxo de caixa, ou soma certas obrigações à dívida, quando a nota explicativa daquela data foi lida. As leituras do caixa saíram das linhas da base v17, que vão até os documentos de 03/2026.

- **Caixa:** dez companhias ainda atendem à regra do motor em 06 ou 09/2026 e não têm leitura: 002100, 004537, 005762, 007595, 013366, 014664, 020630, 020931, 023272 e 027626. Os 29 documentos a ler, também os de 2025, estão em [documentos_so_no_rad](../../../docs/pesquisa/pendencias/documentos_so_no_rad.md).
- **Dívida:** a 020451 tem leitura até 06/2025, e a conta "Cessão de recebíveis" segue no passivo até 09/2026.
