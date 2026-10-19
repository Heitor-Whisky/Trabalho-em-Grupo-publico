# Formação v14.1 (19/10/2026)

A formação v14.1 é a [formação v14](../formacao_v14_20261019/LEIA_ME.md) sobre o painel contábil v14.1 ([LEIA_ME](../v14_1_20261019/LEIA_ME.md)). Nenhuma outra regra muda. A configuração é [formacao_v14_1.json](formacao_v14_1.json), gerada por [preparar_formacao_v14_1.py](preparar_formacao_v14_1.py), que troca só o painel. Os insumos derivados da v14 (candidatos, série B3 da JSL, volumes) são lidos da pasta da v14. As variantes de limiar de 3 pp e 10 pp ficam em `variantes/`.

## Redação da liquidez (correção da documentação da v14)

Os textos da v14 diziam "presença de 0,90 **ou** 6 meses". A regra no código e nas linhas selecionadas exige as duas condições:
- o nível principal é presença de pelo menos 95% e um ano de listagem;
- só quando nenhum papel da companhia passa nele vale o nível flexível: presença de pelo menos **90% e** pelo menos **182 dias** de listagem, com a presença medida na janela que o papel tem (`fallback_minimum_presence` e `fallback_minimum_history_days`);
- `selection_tier` diz qual nível escolheu o papel.

`full_history` verdadeiro quer dizer histórico suficiente **para o nível que escolheu o papel**. No nível principal, o papel está listado desde o início da janela de um ano. No nível flexível, basta ter ao menos 182 dias: não significa 12 meses completos.

## Trava contra a v14 ([comparar_formacao_v14_1.py](comparar_formacao_v14_1.py), [trava_formacao_v14_1.json](trava_formacao_v14_1.json))

- **Linhas e colunas:** as mesmas 18.299 linhas e as mesmas colunas.
- **Mercado:** papéis, seleção e retornos idênticos (12.336 selecionadas, 11.950 retornos observados).
- **Contábil:** só colunas contábeis mudam, e só nas 2 companhias documentadas no painel v14.1 (Sinqia e Estrela), em 46 colunas ([mudancas_formacao_v14_1.csv](mudancas_formacao_v14_1.csv)).

## Como rodar (da raiz)

```
python data/audits/formacao_v14_1_20261019/preparar_formacao_v14_1.py
cd data/audits/formacao_v14_1_20261019 && python -m marketdata formation formacao_v14_1.json && cd -
python data/audits/formacao_v14_1_20261019/comparar_formacao_v14_1.py
```

Para as variantes, rode `preparar_formacao_v14_1.py 3` e `preparar_formacao_v14_1.py 10`, depois a formação em `variantes/limiar_<n>pp`.
