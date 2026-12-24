# A linha que o documento prova zero no acumulado (24/12/2026)

Correção de cinco células do capex ampliado da Irani (002429). O defeito está na v17, que não muda; a correção entra na rodada nova, na mesma chave da [linha que só existe em outro acumulado](../linha_so_no_acumulado_20261224/LEIA_ME.md).

## O que aconteceu

Os 12 meses que terminam em março de 2016 são o ano de 2015, mais janeiro a março de 2016, menos janeiro a março de 2015. O motor faz a conta código a código e só lê os códigos que existem em março de 2016.

A companhia aplicou R$ 10,404 milhões em propriedade para investimento em 2015. A linha (6.02.11) aparece na DFP e não aparece nos ITRs de 2015 e de 2016, porque ali não houve gasto. O motor não a leu, e os 12 meses de março, junho e setembro de 2016 saíram sem os R$ 10,404 milhões.

## A prova

Em cada ITR de 2015 e de 2016, o total das atividades de investimento (6.02) é exatamente a soma das linhas mostradas, sem a 6.02.11. Logo ela é zero nesses acumulados. A DFP de 2016 repete os R$ 10,404 milhões em 2015 e mostra zero em 2016. O ITR de 03/2017 mostra zero em 03/2016. O gasto foi, então, no quarto trimestre de 2015, e entra inteiro nos 12 meses das três datas. Documento a documento em [fechamento.csv](fechamento.csv).

| Documento | Número no RAD | Entrega | sha256 do arquivo da companhia |
| --- | --- | --- | --- |
| DFP 12/2015 | 53705 | 29/02/2016 | 0b936a54847184a4359f06218a50003b3a7d42680e84442e9eec53aaee52b894 |
| ITR 03/2016 | 55370 | 29/04/2016 | 8aa35057179367ab2d81da2f20c67718425ce75bd11c08b64b22c59984203f7b |
| ITR 06/2016 | 58336 | 29/07/2016 | a9764a157e99142e0233cb143082eae3d42c4fad79e518220fbf8d741ff75ca1 |
| ITR 09/2016 | 60068 | 17/10/2016 | ff9a8d87f333e09743875546fbb12f7a132d79df607307589c91dd3f03b3d858 |

Na visão da época, a prova já existia em cada data: a DFP de 2015, o ITR da própria data e o do ano anterior bastam.

## A correção

Em `latest_document_lines.lines_only_before` do dicionário, `capex_extended_items` recebe os documentos lidos: companhia, janela (só os 12 meses) e datas (03 a 09/2016). Ali vale a diferença dos acumulados inteiros. O valor continua vindo dos documentos; nada é digitado. A célula leva a versão `linha_provada_no_documento_20261224`, os documentos e as duas leituras em `calculation_json`.

Não é regra geral, de propósito. Nenhuma outra demonstração prova o capex ampliado, como a DVA prova a D&A, e a diferença dos acumulados inteiros erra quando a linha mudou de código e de valor (018708, terceiro trimestre de 2025). Fora da companhia, da janela e das datas lidas, o motor segue o caminho de antes.

## O que muda

`conferir.py` roda o motor com e sem a chave nas demonstrações da companhia de 2013 a 2019, tiradas dos dados abertos da CVM, nas duas visões. De 2.940 variáveis entre 03/2014 e 12/2018, mudam cinco ([celulas.csv](celulas.csv)), todas `capex_extended_ttm`, em R$ mil:

| Data | Visão da época | Visão reapresentada |
| --- | --- | --- |
| 03/2016 | 52.376 para 62.780 | vazia, por outra causa |
| 06/2016 | 55.639 para 66.043 | 55.639 para 66.043 |
| 09/2016 | 67.067 para 77.471 | 67.067 para 77.471 |

Os valores de antes são os do motor sem esta chave. A v17 faz a mesma conta, mas o painel dela só existe no PC e a comparação célula a célula não foi feita. Os dados abertos trazem só a última versão de cada documento, e o EBITDA divulgado ficou desligado, porque o catálogo só existe no PC; nenhum dos dois toca estas células.

```
python versionado/audits/linha_provada_no_documento_20261224/conferir.py <pasta com os zips da CVM>
```
