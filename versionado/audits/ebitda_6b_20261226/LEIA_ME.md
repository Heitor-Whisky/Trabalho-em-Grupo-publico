# Coleta 6b do EBITDA divulgado (25 a 28/12/2026)

Quando a D&A da DVA e a da DFC discordam, o motor deixa o EBITDA vazio. O último recurso é o EBITDA que a própria companhia divulgou, sem ajuste. Aqui estão 614 exercícios de dezembro, 441 da amostra principal e 173 de fora, lidos no contrato da 6a. **Nada disto está na Base 4.0**: entra na próxima rodada, pelo catálogo.

## Resultado

| | Exercícios |
|---|---|
| Lidos | 357 |
| com valor sem ajuste | 238 |
| só com valor ajustado, que não entra na base | 119 |
| Em falta | 257 |

Ganho no painel da Base 4.0 (`ganho_base40.csv`, feito por `medir_ganho.py`), em células de EBITDA de 12 meses hoje vazias:

| Visão | Ganha | Fora da faixa do motor | Já tinha EBITDA | Escopo diferente do da base |
|---|---|---|---|---|
| Da época | **180** (mais 32 só com documento entregue depois da DFP, que a época não vê) | 12 | 7 | 7 |
| Reapresentada | **até 182** | 14 | 35 | 7 |

- **Conferência independente.** Os leitores não viram valor calculado. Dos 212 valores que cabem na visão da época, 170 batem a 1% com EBIT mais a D&A da DVA ou da DFC; os outros 42 ficam entre metade da menor e o dobro da maior.
- **Companhia sem controladas.** Quem não tem controladas só publica o balanço individual, e ali a base já lê o individual. O motor aceita então o EBITDA divulgado individual, e só ali: a companhia com consolidado continua a exigir o consolidado. O pesquisador confirmou essa regra em 28/12/2026. São 13 valores (Casan, Comgás, Eletropaulo e outras), todos dentro da faixa; na reapresentada, 2 das 13 células já tinham EBITDA.
- **Coelce 2015 a 2017, Ampla 2015, 2017 e 2018 e Eletropaulo 2025** são o caso inverso: o relatório chama os números de consolidados, mas a base só tem o balanço individual. O motor não mistura os dois, e os 7 valores ficam de fora. Nos 7, porém, o divulgado menos o EBIT da visão da época dá a D&A da DVA ou da DFC do individual, com até R$ 1 mil de diferença. O pesquisador decidiu em 28/12/2026 aceitar com essa prova. Pela data de entrega e pela reapresentação, nem todos os 7 entram: ver a [medição da regra](../ebitda_rotulo_individual_20261228/LEIA_ME.md).
- **"Até" na reapresentada.** O motor descarta o divulgado mais velho que a reapresentação que a célula lê, e o painel não diz isso.
- **A conta aproxima a regra do motor.** O número certo sai da rodada.
- **Por que tanta falta.** Em geral o documento não prova que o EBITDA é o consolidado. A Triunfo, por exemplo, só divulga em base proporcional.

## Como foi feito

1. **Primeira passagem:** 389 exercícios em 39 lotes, com duas leituras independentes e um comparador. São os da lista de 24/12 que nem a rodada5 nem o ensaio da 4.0 preenchiam e cujo documento fala em EBITDA, sem os de exercício não civil.
2. **Segunda passagem:** 84 exercícios relidos do zero em 8 lotes, 77 da primeira (faltava prova de escopo ou unidade no release; o contrato manda olhar também as demonstrações) e 7 cujo PDF passava de 10 MB. Deu 14 valores a mais. Vale a segunda leitura.
3. **Terceira passagem:** 172 exercícios que a Base 4.0 deixou vazios, em 18 lotes: 45 da amostra (lotes 51 a 55 em `decisoes.csv`) e 127 de fora (56 a 68). Deu 61 valores sem ajuste, 23 na amostra e 38 fora, e 48 células a mais na visão da época (17 e 31). Na reapresentada, 26 dos 61 exercícios já tinham EBITDA, por isso ela ganha menos.
4. **Quarta passagem:** os 75 documentos que faltavam foram baixados em 28/12/2026. Foram lidos os 46 exercícios de fora que esperavam por elas (18 valores sem ajuste) e relidos do zero os 28 em falta (3 valores), em 8 lotes (69 a 76). Vale a releitura. A JSL 2020 teve mais duas leituras (lote 77), porque o comparador achou o mesmo erro nas duas primeiras. São 8 células a mais na visão da época. Dois releases da Neoenergia são arquivos do Word: foram lidos em PDF convertido, o sha256 da lista é o do original, e nenhum valor saiu deles.
5. **Montagem:** `ebitda_coleta montar`, em cada passagem. As leituras originais estão em `leituras.zip`, sem mudança; os acertos só de forma, um a um, em `acertos_de_forma.csv`.

## Limites

- **Trisul 2018** perdeu o valor ajustado sem as duas leituras novas que a regra J16e pede. É o resultado mais severo que elas dariam, e o ajustado não entra na base.
- **Bombril 2023 e TPI 2024:** demonstrações com páginas só em imagem, parte vista em miniatura. Uma menção a EBITDA pode ter escapado.
- **Lote 11:** a primeira comparação saiu incompleta e foi descartada; vale a segunda.
- Em `documentos_candidatos.csv`, o documento antigo sem protocolo no índice leva o `numProtocolo` do link.

## Falta ler

- **246 exercícios** que não estavam na lista de 24/12 (176 vazios só na visão reapresentada) e ainda não têm documento escolhido.

## Gerar o catálogo (no PC, com os PDFs)

```
python versionado/audits/ebitda_6b_20261226/juntar_coletas.py <pasta nova>
python -m marketdata atualizar ebitda-divulgado <rotulo> --coleta <pasta nova>/coleta.csv --documentos <pasta nova>/documentos_candidatos.csv \
    --pdfs <pasta com os PDFs da 6a e da 6b> --revisado-em <data> --saida <outra pasta nova>
```

São 300 registros: 62 da 6a e 238 da 6b. Se vier menos, `linhas_fora.csv` diz que PDF faltou.
