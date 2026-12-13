# Dicionário de 29/11/2026: a DFC só bloqueia quando nenhuma leitura bate com a DVA

`current_dictionary_20261129.json` é o de 28/11 (`../ebitda_dfc_20261128`) com uma segunda leitura da DFC. O teste `tests/test_live_ingest.py` confere que é só isso.

## Por quê

A rodada `ebitda_dfc` de 29/11/2026 leu a DFC inteira pela definição de D&A. Comparada com a rodada do Bloco 7, que usou a mesma safra e o dicionário v10d, ela deu este resultado no PIT:

- **EBITDA validado:** 1.229 células ganharam valor e 1.072 perderam.
- **EBITDA estimado:** 607 células ganharam valor e 2.142 perderam.

Quase todas as perdas vêm de divergência entre DVA e DFC. São trimestres em que a linha única da v17 batia com a DVA e a soma das folhas deixou de bater. O EBITDA divulgado, que seria o juiz, ainda não foi coletado.

## A regra

A DVA continua sendo a fonte. A DFC confirma ou bloqueia, e há três leituras dela:

1. a soma das folhas pela definição de D&A (`dda_dfc_candidate`);
2. a linha única da v17 (`dda_dfc_single_line`, igual ao `dda_dfc_candidate` do v10d);
3. a linha única mais o direito de uso separado (`dda_rou_single_line`, igual ao `dda_rou_candidate` do v10d).

A célula só fica vazia por divergência quando nenhuma das três bate com a DVA. A regra vale nas quatro comparações: a rota por janela da fonte, a D&A trimestral e a de 12 meses, a série YTD e o EBITDA estimado. Vale também para as confirmações de construção própria e de outras retenções. A leitura que bateu fica na linhagem, em `dfc_alternative_reading` ou em `secondary_source_checks`.

O estimado continua escolhendo a fonte na ordem DVA e depois DFC (soma das folhas). A segunda leitura só decide se há divergência; ela nunca vira o valor.

## Como usar

```bash
python -m marketdata atualizar preparar <rotulo> --dicionario data/audits/ebitda_dfc_20261129/current_dictionary_20261129.json
```

## A revisar antes de publicar

No estimado, 39 células do PIT (29 companhias) mudaram de valor na rodada de 28/11. Na maior mudança, a 019569 em 30/06/2013, o valor foi de 254,7 milhões para 3,6 milhões. A causa é que a D&A da DFC passou a ser a soma das folhas.
