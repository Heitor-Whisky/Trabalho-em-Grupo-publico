# Formação v13 (19/10/2026)

A formação v13 é a [formação v12.4](../formacao_v12_4_20261018/LEIA_ME.md) com duas mudanças:
- o painel contábil v13 ([LEIA_ME](../v13_20261018/LEIA_ME.md));
- a chave `market_signals.signal_b3_trades`.

A configuração é [formacao_v13.json](formacao_v13.json), gerada por [preparar_formacao_v13.py](preparar_formacao_v13.py). As variantes de limiar de 3 pp e 10 pp ficam em `variantes/`. A v12.4 fica preservada.

## Mudanças

- **Painel contábil v13 (correção necessária):** os fundamentos das companhias com mudança documentada no painel.
- **Barras mensais comprovadas pela B3 (escolha metodológica, mesma regra das pontas da v12.4):** no momento e nos betas, a barra do mês conta como negociada também com negócio da B3 no pregão. O preço continua o ajustado do Yahoo.
  - O volume do Yahoo, ajustado por grupamentos posteriores, arredonda a zero em anos inteiros. Na PDG, isso deixava a série mensal vazia.
  - Efeito: 52 momentos e 56 betas deixam de ser nulos, 47 dos momentos na PDG. 3 momentos da Lupatech (12/2014 a 06/2015) passam a nulos, porque a janela passa a cobrir um evento corrigido com k desconhecido (regra vigente). Nenhum beta passa a nulo.

## Trava contra a v12.4 ([comparar_formacao_v13.py](comparar_formacao_v13.py), [trava_formacao_v13.json](trava_formacao_v13.json))

- **Retornos:** idênticos.
- **Painel:**
  - mesmas linhas e colunas;
  - as colunas contábeis mudam só nas companhias documentadas;
  - os sinais mudam só nos papéis com barra comprovada só pela B3 ou nessas companhias ([sinais_alterados_v13.csv](sinais_alterados_v13.csv));
  - a identificação da política de comparabilidade muda em todas as linhas.

## Como rodar (da raiz)

```
python data/audits/formacao_v13_20261018/preparar_formacao_v13.py
cd data/audits/formacao_v13_20261018 && python -m marketdata formation formacao_v13.json && cd -
python data/audits/formacao_v13_20261018/comparar_formacao_v13.py
```

Para as variantes, rode `preparar_formacao_v13.py 3` e `preparar_formacao_v13.py 10`, depois a formação em `variantes/limiar_<n>pp`.
