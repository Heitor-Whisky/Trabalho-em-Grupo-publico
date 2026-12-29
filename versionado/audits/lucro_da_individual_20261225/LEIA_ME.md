# Lucro da demonstração individual que o próprio documento desmente

Toda companhia aberta publica a demonstração individual, só da companhia-mãe, e muitas publicam também a consolidada, do grupo. O lucro da individual é, por definição, a parte dos controladores no lucro do grupo. O projeto o usa como prova da divisão do lucro entre os sócios.

A [regra dos erros de conta](../erros_de_conta_20261224/LEIA_ME.md) deixou de lado 96 janelas de companhias que publicam as duas, em que o valor adicionado e a mutação do patrimônio da individual trazem o mesmo lucro, e a demonstração do resultado, outro. Elas não alimentam a base, que lê o consolidado, mas o lucro errado ficava no painel e tirava o documento das provas.

## A regra

É aplicação da decisão "Corrigir lucro, receita e caixa" (pesquisador, 24/12/2026), igual para todas as companhias:

1. **O valor certo** é o que o valor adicionado e a mutação da individual repetem.
2. **Precisa de mais uma prova:** a parte dos controladores no consolidado, já com as correções do catálogo, ou o fluxo de caixa da individual.
3. **Se o consolidado repete o lucro publicado, fica o publicado.** São duas demonstrações do resultado iguais, e a causa provável é a reapresentação em que só elas foram atualizadas.
4. **As contas acima do lucro** seguem a forma `conta_sem_prova`: ficam vazias, menos o resultado antes dos impostos que o fluxo de caixa confirma. Se as operações continuadas já trazem o lucro certo, só a descontinuada fica vazia.
5. **A divisão do consolidado.** Se as partes publicadas não somam o total já corrigido, e a mutação soma e bate com a individual provada, vale a mutação (decisão "Usar a mutação do patrimônio", 25/12/2026).

## O que entra

São 360 regras, em 68 documentos: 358 `INDIVIDUAL_PROFIT_CONTRADICTED_`, em 77 janelas, e duas `SPLIT_AFTER_INDIVIDUAL_PROVEN_`. Alguns casos (R$ mil):

| Companhia | Janela | Publicado | Certo |
| --- | --- | ---: | ---: |
| CPFL Energia (018660) | nove meses de 2020 | 1.969.385 | 2.678.569 |
| JHSF (020605) | nove meses de 2021 | −222.868 | 736.552 |
| PetroReconcavo (025780) | 1º trimestre de 2022 | 812.797 | 401.838 |
| Braskem (004820) | 2023 | −4.759.000 | −4.579.000 |
| Nutriplant (021334) | nove meses de 2024 | 13.251.668 | 5.645 |

Só a Metal Leve (008575), nos nove meses de 2018 (documento 89630), muda o consolidado: os controladores passam de 230.225 para 223.811, e os minoritários, de 5.157 para 1.373, que somam o total de 225.184 já corrigido.

## O que fica como publicado

| Motivo | Janelas |
| --- | --- |
| O consolidado repete o lucro publicado | Lix 13030, JHSF 137375, Triunfo 137568, Moura Dubeux 19550, CCX 22236, IGB 30129, Telemar 37665, PDG 6307 e Bombril 65799 |
| Nenhum outro quadro confirma | IGB 59830 e 9734, Recrusul 8146 e Docas de Imbituba 8744 |
| O catálogo já corrige | Cobrasma 59161 |
| Documento que ainda não entrou numa rodada | 162298, 162308, 162477, 162632 e 162730: tratar na próxima atualização |

O trimestre isolado desses documentos não foi lido: ele não traz os outros quadros, e a individual não alimenta a base.

## Como refazer

```
python versionado/audits/lucro_da_individual_20261225/gerar_regras.py
```

Sem argumento, confere. Com `--gravar`, escreve, por último entre as [quatro leituras](../minoritarios_no_operacional_20261225/LEIA_ME.md): ela usa o consolidado já corrigido. Com `--situacao`, diz o que aconteceu com cada janela. `buscar.py` tira `linhas.csv` dos dados abertos.
