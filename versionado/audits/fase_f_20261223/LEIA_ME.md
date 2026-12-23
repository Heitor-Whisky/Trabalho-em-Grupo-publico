# Fase F, bloqueio B10: o que se lê sem as séries da B3 (23/12/2026)

A pergunta é quantas janelas com preço direto da B3 mudam mais de 0,1 ponto percentual quando o dia-ex passa da fórmula antiga, P / (P anterior − D), à decidida em B4, (P + D) / P anterior. A conta exata pede as séries canônicas, que estão no PC. O teto sai da própria v17, que grava na janela o fechamento e o preço ajustado das duas pontas.

| Janelas da v17 com preço direto da B3 e retorno sem correção | n |
|---|---:|
| total | 2.402 |
| sem evento na janela: as duas fórmulas dão o mesmo retorno | 1.774 |
| com provento | 618 |
| com grupamento ou desdobramento (provento não separado aqui) | 10 |

Nas 618, a diferença é a fração do provento vezes o retorno do dia-ex (vezes o retorno bruto da janela). Ela só passa de 0,1 ponto se a ação andou o bastante naquele dia:

| Movimento do dia-ex que já basta | janelas |
|---|---:|
| até 1% | 22 |
| até 2% | 61 |
| até 5% | 216 |
| até 10% | 364 |

Estas contagens dizem onde a diferença é possível, não onde ela existe. Uma janela com vários proventos foi tratada como se tivesse um só. O retorno do dia-ex não está na v17: a contagem que vale é a de `configurar-retornos` no PC (`retornos/janelas_formula_antiga_B.csv`).

As 116 janelas já corrigidas pela série da B3 ficaram fora: o fechamento gravado nelas é o do Yahoo, que tem ajuste próprio.

- [medir_b10_v17.py](medir_b10_v17.py): a conta.
- [b10_janelas_diretas_v17.csv](b10_janelas_diretas_v17.csv): as 628 janelas com evento.
