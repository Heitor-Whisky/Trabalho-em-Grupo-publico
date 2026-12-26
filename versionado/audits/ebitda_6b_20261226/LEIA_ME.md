# Coleta 6b do EBITDA divulgado: leitura da amostra principal (25 e 26/12/2026)

Quando a D&A da DVA e a da DFC discordam, o motor deixa o EBITDA vazio. O último recurso é o EBITDA que a própria companhia divulgou, sem ajuste. Aqui estão 396 exercícios de dezembro da amostra principal, lidos no contrato da 6a. **Nada disto está na Base 4.0**: entra na próxima rodada, pelo catálogo.

## Resultado

| | Exercícios |
|---|---|
| Lidos | 246 |
| com valor sem ajuste | 156 |
| só com valor ajustado, que não entra na base | 90 |
| Em falta | 150 |

Ganho no painel da Base 4.0 (`ganho_base40.csv`, feito por `medir_ganho.py`), em células de EBITDA de 12 meses hoje vazias:

| Visão | Ganha | Fora da faixa do motor | Já tinha EBITDA | Só individual |
|---|---|---|---|---|
| Da época | **124** (mais 17 só com documento entregue depois da DFP, que a época não vê) | 6 | 7 | 2 |
| Reapresentada | **até 138** | 9 | 7 | 2 |

- **Conferência independente.** Os leitores não viram valor calculado. Dos 141 valores que cabem na visão da época, 114 batem a 1% com EBIT mais a D&A da DVA ou da DFC; os outros 27 ficam entre metade da menor e o dobro da maior.
- **"Até" na reapresentada.** O motor descarta o divulgado mais velho que a reapresentação que a célula lê, e o painel não diz isso.
- **A conta aproxima a regra do motor.** O número certo sai da rodada.
- **Por que tanta falta.** Em geral o documento não prova que o EBITDA é o consolidado. A Triunfo, por exemplo, só divulga em base proporcional.

## Como foi feito

1. **Primeira passagem:** 389 exercícios em 39 lotes, com duas leituras independentes e um comparador. São os da lista de 24/12 que nem a rodada5 nem o ensaio da 4.0 preenchiam e cujo documento fala em EBITDA, sem os de exercício não civil.
2. **Segunda passagem:** 84 exercícios relidos do zero em 8 lotes, 77 da primeira (faltava prova de escopo ou unidade no release; o contrato manda olhar também as demonstrações) e 7 cujo PDF passava de 10 MB. Deu 14 valores a mais. Vale a segunda leitura.
3. **Montagem:** `ebitda_coleta montar`, em cada passagem. As leituras originais estão em `leituras.zip`, sem mudança; os acertos só de forma, um a um, em `acertos_de_forma.csv`.

## Limites

- **Trisul 2018** perdeu o valor ajustado sem as duas leituras novas que a regra J16e pede. É o resultado mais severo que elas dariam, e o ajustado não entra na base.
- **Bombril 2023 e TPI 2024:** demonstrações com páginas só em imagem, parte vista em miniatura. Uma menção a EBITDA pode ter escapado.
- **Lote 11:** a primeira comparação saiu incompleta e foi descartada; vale a segunda.
- Em `documentos_candidatos.csv`, o documento antigo sem protocolo no índice leva o `numProtocolo` do link.

## Falta ler

No painel da Base 4.0, 218 exercícios de dezembro continuam vazios e têm documento que fala em EBITDA: 45 da amostra principal e 173 de fora. Os PDFs de demonstração que faltam para eles estão pedidos. Fora disso, há 246 exercícios que não estavam na lista de 24/12 (176 vazios só na visão reapresentada) e ainda não têm documento escolhido.

## Gerar o catálogo (no PC, com os PDFs)

```
python versionado/audits/ebitda_6b_20261226/juntar_coletas.py <pasta nova>
python -m marketdata atualizar ebitda-divulgado <rotulo> --coleta <pasta nova>/coleta.csv --documentos <pasta nova>/documentos_candidatos.csv \
    --pdfs <pasta com os PDFs da 6a e da 6b> --revisado-em <data> --saida <outra pasta nova>
```

São 218 registros: 62 da 6a e 156 da 6b. Se vier menos, `linhas_fora.csv` diz que PDF faltou.
