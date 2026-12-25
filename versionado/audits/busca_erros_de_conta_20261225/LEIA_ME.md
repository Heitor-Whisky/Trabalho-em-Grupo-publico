# Busca de erros de conta no pacote (25/12/2026)

As buscas de 24 e 25/12/2026 acharam contas que o próprio documento desmente, e foram feitas por programas de uso único. `marketdata/live/erros_de_conta.py` junta os critérios delas num lugar só, para que toda safra nova passe por eles (`scripts/gerar_regras_de_conta.py`; uso em [ATUALIZACAO](../../../docs/operacao/ATUALIZACAO.md#da-fila-à-regra)). O programa só propõe: nenhuma regra entra no catálogo sem leitura e revisão.

## A prova: o catálogo atual sai de novo?

Entrada: todas as DFP e ITR dos dados abertos da CVM, de 2010 a 2026, baixadas em 25/12/2026 (9.124.880 linhas dos quadros lidos). As regras dessas famílias saíram do catálogo, e o programa as procurou de novo. São 11.005 regras curadas (`regras_curadas.json` do cc16b078).

| Situação | Regras |
|---|---:|
| Igual ao catálogo (a mesma linha, com o mesmo valor ou vazia) | 7.241 |
| Acusada, mas mandada para a leitura | 1.321 |
| O critério corrige onde o catálogo deixou vazio | 48 |
| O critério esvazia onde o catálogo corrigiu, ou dá outro valor | 9 |
| Não achada | 468 |
| Versão que os dados abertos já não guardam | 1.918 |

Os dados abertos só guardam a última versão de cada documento. Das 9.087 regras que dá para comparar, 80% saem iguais e 95% são ao menos acusadas. Por família: `reproducao.csv`. Uma a uma, as 187 janelas que não saem iguais, com o motivo: `nao_reproduzidas.csv`. As que faltam vieram quase todas de leitura à mão: diferença abaixo de 1%, erro de digitação e coluna que nenhuma outra janela repete.

A comparação tem duas passadas. Na primeira, tudo é procurado do zero. Na segunda, o que só a leitura decide já está no catálogo, porque uma correção do acumulado muda o que se prova no trimestre. As famílias de leitura (`WRONG_PERIOD_`, `DFC_CONTRADICTS_`, `DVA_CONTRADICTS_`) são medidas na primeira.

**O limite.** Sete janelas de três companhias (001562, 009040 e 021636) saem sem investigação completa do motivo, e a tabela diz quais. A leitura inteira da v17 com a safra, no formato do PC, ainda não foi rodada: aqui as linhas vieram direto dos dados abertos.

**Como refazer.** `medir.py`, nesta pasta, converte os zips da CVM e mede as duas coisas: `converter`, `reproduzir` e `catalogo`. Roda fora do PC, em cerca de dois minutos depois de convertidos os zips.

**O que a revisão mudou (25/12/2026).** Duas travas novas mandam para a leitura o que antes virava proposta. A primeira: o trimestre publicado fecha com outra versão, reapresentada, do acumulado anterior; então quem mudou foi o acumulado, e o trimestre pode estar certo (014460 2T13, 018724 2T11 e 020524 2T24). A segunda: a individual fecha dos dois lados e só a parte dos minoritários sustenta a diferença. Além disso, a janela que alguém já leu e manteve não volta como proposta. Com isso, 143 regras a menos saem iguais que na primeira medição, e 90 delas são de três janelas de trimestre em branco (003549 e 011207) em que a medição passou a contar as correções da v17.

## O que sobra com o catálogo inteiro

Medido com as regras curadas e com as da v17 que o repositório guarda (`pr_contra_controles.csv`, da conferência de 09/12/2026). A busca ainda propõe 314 regras em 136 janelas (`alem_do_catalogo.csv`), manda 84 janelas para a leitura e deixa de fora 77 já lidas e mantidas. **Nenhuma das 136 foi lida.** São propostas, e não erros provados.

| Família | Janelas | O que propõe |
|---|---:|---|
| `OWNERS_PROVEN_BY_OTHER_DOCUMENT_` | 56 | divisão do lucro entre os sócios; em 45 a parte dos controladores veio zerada |
| `OWNERS_CONFIRMED_BY_DOCUMENT_` | 50 | o mesmo, com a prova no próprio documento; em 48 veio zerada |
| `ISOLATED_QUARTER_` | 14 | trimestre diferente da diferença dos acumulados |
| `STATEMENT_PROOF_` | 13 | lucro que os outros quadros desmentem |
| `OWNERS_REPEAT_TOTAL_` | 2 | parte dos controladores que só repete o total |
| `BLANK_QUARTER_` | 1 | trimestre todo em zero |

Parte da lista vem da medição, e não do documento: a lista da v17 no repositório é parcial, e sem todas as correções de escala dela um documento em reais parece desmentir outro em milhares (003549, 010596). A lista definitiva sai no PC, com as linhas da v17.

As 38 janelas de trimestre em branco que a revisão levantou (011398, 011762, 011975, 014451, 019305 e 020036) não aparecem aqui: a v17 já as marca como não informadas.

## O aviso de nota vencida

Medido sobre as ITR de 2025 e 2026 e a DFP de 2025. O motor só troca o caixa do balanço pelo do fluxo de caixa, ou soma certas obrigações à dívida, quando a nota explicativa daquela data foi lida. As leituras do caixa saíram das linhas da base v17, que vão até os documentos de 03/2026.

- **Caixa:** dez companhias ainda atendem à regra do motor em 06 ou 09/2026 e não têm leitura: 002100, 004537, 005762, 007595, 013366, 014664, 020630, 020931, 023272 e 027626. Os 29 documentos, também os de 2025 e os da 020451, foram lidos em 25/12/2026 ([caixa](../caixa_divida_20261223/LEIA_ME.md), [dívida](../divida_pela_nota_20261224/LEIA_ME.md)).
- **Dívida:** a 020451 tem leitura até 06/2025, e a conta "Cessão de recebíveis" segue no passivo até 09/2026.
