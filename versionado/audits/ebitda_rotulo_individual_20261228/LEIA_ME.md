# EBITDA chamado de "consolidado" em companhia só com o balanço individual (28/12/2026)

Coelce, Ampla e Eletropaulo não têm controladas e publicam só o balanço individual, mas os relatórios chamam os números de consolidados. O motor compara o escopo do valor divulgado com o do balanço e deixava esses valores de fora.

**Decisão do pesquisador (28/12/2026, 18:42 UTC, "Aceitar com prova na conta"), igual para todas as companhias:** o valor entra se o divulgado menos o EBIT for igual, a 1%, à D&A do balanço individual, a da DVA ou a da DFC. Vale só onde o inventário da CVM não tem balanço consolidado e não há valor divulgado com o rótulo certo. Sem a prova, fica vazio, com a causa.

A chave é `disclosed_ebitda_individual_label` ([como ligar](../../../docs/operacao/ATUALIZACAO.md)). Está desligada até a próxima rodada, e **nada muda na Base 4.0**.

## O que muda

[`medir.py`](medir.py) chama o código do motor com as contas dos painéis da Base 4.0 e o catálogo das coletas 6a e 6b (300 registros), com a chave desligada e ligada. Das 238 células vazias da visão da época e das 211 da reapresentada que têm registro, só estas mudam ([`celulas.csv`](celulas.csv)):

| Visão | Ganham EBITDA | Ficam vazias, agora com a causa |
|---|---|---|
| Época | Coelce 2018, Ampla 2018, Eletropaulo 2025 | |
| Reapresentada | Coelce 2016 e 2017, Ampla 2017, Eletropaulo 2025 | Coelce 2015, Ampla 2015 |

São 7 células, em 6 exercícios. Nas 7 a D&A implícita é igual à de uma das fontes, sem diferença: a DVA na Coelce e na Ampla, a DFC na Eletropaulo. O juiz escolhe essa fonte, e a D&A também deixa de ficar vazia.

- **Coelce 2015 a 2017 e Ampla 2015 e 2017 não entram na visão da época.** O relatório foi entregue depois da DFP, e quem lesse a DFP no dia não o conhecia.
- **Coelce 2015 e Ampla 2015 não entram na reapresentada.** O EBIT foi reapresentado depois, e a conta com o divulgado de 2016 deixou de fechar.
- **Coelce 2018** vem da coleta 6a.

## Limites

- A conta é feita com as células do painel, não com uma rodada. O painel não traz a data das linhas reapresentadas, e o descarte do divulgado mais velho que a reapresentação só se vê na rodada. Pela revisão independente, ele não deve tirar nenhuma: as DFP lidas estão na versão 1, e o descarte só olha versão posterior.
- Só foram medidas as células com o EBITDA vazio. Onde ele já existe, a chave não o muda, mas ainda pode preencher a coluna `ebitda_disclosed_ttm`.
- Os PDFs não estão na nuvem: o sha256 de cada um é conferido no preparo da rodada.

```
python versionado/audits/ebitda_rotulo_individual_20261228/medir.py --epoca <painel_fundamentos.parquet> --reapresentado <painel_reapresentado.parquet> --saida <celulas.csv>
```
