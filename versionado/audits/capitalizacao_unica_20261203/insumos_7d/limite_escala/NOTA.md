# Limite da regra de escala do preço (29/11/2026)

Só medição; nada foi aplicado. A regra foi decidida pelo Heitor (7d, item 2, opção a), mas o limite não. A capitalização nova será feita no tópico do plano.

## Como foi medido

`medir_limite.py` lê as linhas de `ff3_capitalizacao_auditoria_20261128` com `me_documental` maior que zero (mensal e dezembro, então uma companhia pode ter duas linhas no mesmo mês) e calcula duas razões:

- **Valor de mercado / capital social:** a última posição com valor do último FRE com tabela (dados abertos de 2010 a 2020) entregue até a data `a`. O capital autorizado fica fora. Aprovação depois da entrega é descartada (há uma com ano 3013).
- **Valor de mercado / patrimônio líquido:** `equity_total` do painel `bloco8_3` com `knowledge_date` até `a`. Só entra se for maior que zero.

As linhas sem uma das razões ficam fora do teste conjunto. De 2021 em diante, o capital pode estar velho, porque os ZIPs usados vão até 2020. O programa não compara a mesma data: usa a informação mais recente conhecida. Percentis em `distribuicao.csv`.

## Resultado

| Limite (nas duas razões) | Acima | Abaixo do inverso |
|---:|---|---|
| 100 | 24 linhas, 3 companhias | 37 linhas, 5 companhias |
| 300 | 14 linhas, 3 companhias | 30 linhas, 2 companhias |
| 1.000 | **7 linhas, 1 companhia (Centro-Atlântica, 015369)** | 4 linhas, 1 companhia |
| 3.000 a 10.000 | 7 linhas, 1 companhia | 0 |
| 100.000 | 6 linhas, 1 companhia | 0 |

- **Uma razão só não serve.** Com limite 1.000, o capital sozinho aponta 7 companhias. Em cinco delas (023035, 019887, 016705, 020087 e 019917), o valor de mercado sobre o patrimônio vai de 1 a 5,3. Isso sugere, mas não prova, que o capital do FRE esteja em outra escala. O patrimônio sozinho aponta 9 companhias; patrimônio perto de zero também gera razões altas (024252 e 025640 passam de 10 milhões).
- **Na revisão, sem corte automático** (nas duas razões acima de 100 ou abaixo de 1/100, fora a Centro-Atlântica):
  - acima: 016195 (14 linhas, 12/2010 a 04/2012, razões de 179 a 1.245) e 020184 (3 linhas, 05 a 07/2012; patrimônio de só R$ 88 mil);
  - abaixo: 011975 (25 linhas, 05/2011 a 04/2013), 024260 (8 linhas, 07/2021 a 02/2022), 025763 (2), 012319 (1) e 016101 (1).
  
  Pode haver preço, quantidade, capital ou patrimônio em outra escala, ou um caso real, como companhia em crise ou recém-listada. Nenhum foi aberto.

## Proposta para o tópico do plano

1. **Vazio com causa:** quando as duas razões passam de 1.000 e não há documento que prove o fator de cotação. Hoje isso pega só a Centro-Atlântica. Entre 1.000 e 10.000, o resultado é o mesmo, então o limite não depende de ajuste fino. O vazio cai sobre as linhas acima do limite, não sobre a companhia inteira.
2. **Fila de revisão:** as duas razões acima de 100 ou abaixo de 1/100, e toda mudança de fator de cotação no COTAHIST. Não apaga nada. O lado baixo não é prova de preço errado.
3. **Sem patrimônio positivo ou sem capital:** não há teste automático, e a linha é contada como não testada.

Pendente: atualizar o capital de 2021 em diante com os ZIPs mais novos, conferir as sete companhias da fila e repetir a medição depois que entrarem as quantidades de 12/2010 a 03/2012.

Arquivos: `medir_limite.py`, `distribuicao.csv`, `linhas_por_limite.csv`, `casos_extremos.csv` (qualquer das duas razões acima de 100 ou abaixo de 1/100).
