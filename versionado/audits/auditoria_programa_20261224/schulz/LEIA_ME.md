# Schulz (014664): a classe quase sem negócio com a outra classe somada pela estrutura

Achado D2 da [auditoria do programa](../LEIA_ME.md). Decisão do pesquisador em cartão, 24/12/2026: "Aplicar, pelo preço da líquida".

## O mecanismo

O valor de mercado é a soma, classe por classe, de quantidade de ações vezes preço. A PN da Schulz é a "Preferencial Classe U", que a FF3 deixa fora do conjunto, e a regra de estrutura `classe_a_somar` a soma à linha. Para a regra da liquidez a linha tinha uma classe só, a ON, e não era medida. A ON negociou em 10 pregões desde 2015, sempre muito acima da PN (12,00 contra 4,14 em 11/2015; 112,01 contra 10,18 em 06/2021; 27,94 contra 4,59 em 09/2022; 30,00 contra 4,11 em 10/2026), e a linha valia por esse negócio isolado até o preço caducar.

Com a decisão, a liquidez mede a linha com as duas classes, e a ON, com negócio em menos de 9 dos 11 meses anteriores, vale pelo preço da PN.

## O que muda no ensaio (FF3 2.25 definitiva, rodada e8307ebf)

A tabela tem as mesmas 64.715 linhas e só 12 linhas mensais mudam, todas da Schulz. Nenhuma outra coluna muda, e nenhuma outra companhia.

| Meses | Antes | Depois | Como |
|---|---|---|---|
| 2015-11, 2015-12, 2016-04 | R$ 468 a 478 mi | R$ 247 a 263 mi | direto (queda de 45% a 47%, abaixo da trava de 50%) |
| 2016-01 a 2016-03 | R$ 431 a 456 mi | R$ 181 a 226 mi | liberada da trava |
| 2021-06 a 2021-08 | R$ 9,5 a 9,6 bi | R$ 1,7 a 1,8 bi | liberada da trava |
| 2022-09 a 2022-11 | R$ 5,2 a 5,3 bi | R$ 1,6 a 1,7 bi | liberada da trava |
| 2026-10 | R$ 5,4 bi | igual | fica na trava: falta o FRE |
| 2026-11 | R$ 5,4 bi | igual | o ensaio tem cotações só até 25/11; com o mês inteiro, deve ir à trava como 2026-10 |

2026-10 e 2026-11 são posteriores ao mês de cobertura (2026-09). Os 9 meses liberados aparecem na lista de casos como `serie_diverge`, porque a série de referência da FF3 ainda traz o valor antigo.

## A prova das linhas da trava

`conferir_trava.py` aplica os critérios a a h da conferência N (`versionado/audits/conferencia_20261209/pc/parte_n/LEIA_ME.md`), iguais para todas as companhias, às 10 linhas que a trava segura. O resultado está em `classificacao_trava.csv` e a proposta em `proposta_liquidez_conferida_schulz.json` (as 9 linhas que entraram em `versionado/live/capitalizacao/liquidez_conferida.json`, chave `acrescimo_20261224`).

| | Critério | Passa |
|---|---|---|
| a | Fator de cotação 1 nas duas séries, em toda a janela de 12 meses | 10 de 10 |
| b1, b2 | A referência é a PN, a mais líquida, negociada no mês | 10 |
| c | ISIN `OR` para a ON e `PR` para a PN | 10 |
| d | Nenhuma unit nem outro papel do emissor na janela | 10 |
| e | As quantidades das duas classes vêm do mesmo documento e data, inteiras, com a marca de comprovadas | 10 |
| f | Nenhum marcador EG, EB, EX ou EC depois do documento da quantidade (os da Schulz são de 12/2018, 04/2021 e 04/2022, sempre antes) | 10 |
| h | O FRE traz o direito das duas classes, sem múltiplo: a PN recebe dividendo 10% maior que o da ON | 9 |

- **2021-06 a 08 e 2022-09 a 11:** o FRE citado foi entregue antes do mês (FRE 102937, de 19/04/2021, e FRE 113893, de 22/04/2022).
- **2016-01 a 03:** os dados abertos só trazem a última versão de cada ano, e as de 2015 e 2016 foram entregues depois do mês. Vale o cartão "FRE de qualquer data" (09/12/2026). O FRE 46119, de 24/04/2015, já trazia o mesmo texto, e está citado no motivo.
- **2026-10:** a CVM não publica a tabela `direito_acao` depois de 2023. Sem documento, a linha fica na trava.

A classificação "sem múltiplo" foi feita por leitura do texto do FRE (`fre_lidos.json` guarda as linhas lidas); o script só confere que ele não traz "vezes", "razão", "proporção", "múltiplo" nem "unit".

## Fontes

- FRE dos dados abertos da CVM (`dados.cvm.gov.br`, `fre_cia_aberta_AAAA.zip` de 2014, 2015, 2016, 2020, 2021, 2022 e 2023), baixados em 24/12/2026; os sha256 estão em `fre_lidos.json`. Os de 2015 e 2016 têm o mesmo sha256 dos já citados em `liquidez_conferida.json`.
- Cotações da B3 da fase F (`cotacoes_2010_2026.parquet`, com o arquivo e o sha256 de cada COTAHIST de origem).
- Tabela, classes e casos: saída de `atualizar capitalizacao ensaio --base-inteira` sobre a capitalização da rodada e8307ebf, sem a parte C.

## Como refazer

```
python -I conferir_trava.py --tabela <saida>/capitalizacao_documental_contemporanea.parquet --classes <saida>/liquidez_classe.csv
    --casos <saida>/casos_para_curadoria.csv --cotacoes <cotacoes_2010_2026.parquet> --fre <pasta dos zips do FRE> --saida <pasta>
```

A tabela tem de ser a do ensaio sem as 9 linhas liberadas (com elas, só 2026-10 aparece).
