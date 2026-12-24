# Coleta 6b do EBITDA divulgado: tamanho e ganho, medidos antes de ler (24/12/2026)

A 6a leu 133 exercícios. A regra do juiz e a do último recurso já estão no motor, mas só agem onde há divulgado coletado. Esta pasta mede o que falta coletar. Nenhum valor foi lido e nada aqui entra na Base 4.0.

A contagem usa o painel publicado da rodada5 (`painel_fundamentos.parquet`, sha256 `b3a6d1c5…`, 12.085 EBITDAs de 12 meses) e a linhagem dele (`linhagem_pit.parquet`, `b1aaa0e7…`), que traz a causa gravada em cada célula.

## Resultado

Células de EBITDA de 12 meses vazias, na visão da época:

| Grupo | Células | Companhias | Na amostra principal | Companhias na amostra |
|---|---|---|---|---|
| Todas as vazias | 7.452 | 385 | 4.357 | 280 |
| **DVA e DFC divergem, provado** | **3.282** | **295** | **1.949** | **212** |
| – divergência é a causa gravada na célula | 1.843 | 219 | 1.085 | 153 |
| – as duas fontes diferem em mais de 1%, mas o motor parou antes em outra causa | 1.439 | 205 | 864 | 132 |
| Há DVA, e nem a estimativa saiu, por outra causa | 1.336 | 216 | 862 | 147 |

As outras vazias têm só estimativa (2.433), não têm DVA (158) ou não têm EBIT (252). A soma dos grupos passa do total em 9 células, que têm a causa gravada e também cabem em uma dessas três.

"Na amostra principal" conta as linhas do painel que a base da rodada5 usa (11.599).

**O alcance da coleta é maior que a divergência.** O juiz só decide quando a DVA e a DFC divergem, mas o último recurso preenche a célula vazia por qualquer causa. Por isso a lista de documentos cobre as 4.609 células com DVA e sem estimativa ou com as fontes em desacordo (316 companhias; 2.810 na amostra, em 233 companhias): 900 em dezembro e 3.709 em março, junho e setembro. É o grupo `divergencia` do `resumo.json`.

**Correção de uma contagem anterior.** A primeira versão, sem a linhagem, dava 4.683 células "por divergência". A linhagem mostra que cerca de 1.300 dessas estão vazias por outra causa.

### Dezembro (primeira fase)

O contrato da 6a já cobre o exercício inteiro, então esta fase não pede regra nova.

| | Todas | Na amostra principal |
|---|---|---|
| Células ao alcance da coleta | 900 | 590 |
| Dessas, com divergência provada | 759 | 489 |
| Com release do exercício | 553 | 477 |
| Só com a demonstração anual completa | 309 | 109 |
| Sem nenhum dos dois | 38 | 4 |
| **Ganho esperado** | **cerca de 262** | **cerca de 192** |
| Ganho esperado na visão da época | cerca de 216 | cerca de 166 |

- **De onde vem o ganho esperado.** Na 6a, 62 exercícios eram deste grupo. Dos 48 com release, 20 deram EBITDA sem ajuste e 17 desses passam pela regra: batem com a DVA ou com a DFC a 1%, ou ficam na faixa de metade da menor a dobro da maior D&A. Dos 14 sem release, 3 deram valor e os 3 passam. São poucos casos, e a 6a sorteou por estrato, não por este grupo: leia como ordem de grandeza.
- **As 20 da 6a estão dentro.** A rodada6 já as recebe. O ganho novo da 6b é o esperado menos 20.
- **Por que a visão da época ganha menos.** O release só conta se foi entregue até a entrega da DFP.

### Dezembro que hoje só tem estimativa (extensão possível)

O divulgado vem antes da estimativa na ordem decidida em 08/12/2026, então também preenche a célula que hoje só tem estimativa. São mais 414 exercícios (262 na amostra), 237 deles com release, e 399 PDFs além da lista. Na 6a, 18 exercícios com release eram deste grupo e 7 entraram; na mesma taxa, seriam cerca de 90 células. Esses PDFs não foram pedidos: decidir depois da rodada6, com a lista refeita.

### Março, junho e setembro (segunda fase)

O release anual não preenche esses 12 meses. Eles só fecham pela soma de quatro trimestres, cada um calculado ou divulgado. Em 2.044 das 3.709 células (1.731 na amostra) cada trimestre já tem EBITDA ou tem release do período. É o teto, não o ganho esperado: a taxa da 6a é do ano, e aqui os quatro trimestres têm de dar certo. Falta decidir a regra de leitura do trimestre, porque o contrato da 6a e o `atualizar ebitda-divulgado` só aceitam o exercício.

## Documentos

| Lista | PDFs | Na amostra | Tamanho estimado | Origem |
|---|---|---|---|---|
| `documentos_dezembro.csv` | 887 (562 releases, 325 demonstrações) | 578 | 2,6 GB | RAD da CVM |
| `documentos_trimestres.csv` | 1.759 releases | 1.351 | 4,3 GB | RAD da CVM |

- **O que ficou de fora.** A primeira lista já não tem os 133 exercícios da 6a. O release em inglês só entra quando não há em português, e a demonstração anual, só quando não há release. A amostra principal vem primeiro.
- **O que já foi baixado.** O PC baixou em 24/12/2026 a lista anterior, de 921 PDFs, feita antes do painel publicado; ela contém todos os 887 desta. Vieram 912. Oito links não devolveram PDF e um veio cortado; esses nove estão na lista nova.
- **O tamanho** usa a média dos arquivos da 6a: 2,44 MB por release e 3,83 MB por demonstração.
- **O download é pelo PC.** Em 24/12/2026 o RAD entregou quatro PDFs à nuvem e recusou o quinto pedido com HTTP 403. O programa parou ali, sem nova tentativa.
- **`baixar.py`** baixa um por vez, com pausa, guarda o sha256, retoma de onde parou e para na primeira recusa.

## Tamanho da leitura

Contado no texto dos PDFs (`contar_mencoes.py`, que procura EBITDA ou LAJIDA e não lê valor):

| | PDFs | Falam em EBITDA | Páginas com a sigla |
|---|---|---|---|
| Releases | 562 | 524 | 6.017 |
| Demonstrações anuais | 325 | 180 | 599 |

Dos 800 exercícios da lista, **645 têm EBITDA em algum documento (470 na amostra principal)**, 143 não têm e não precisam de leitura, e em 12 não dá para saber, porque o PDF não veio ou não tem texto. A sigla pode vir só como imagem, então os 143 são "sem menção no texto", não prova de que a companhia não divulgou.

## Quando ler

Depois da rodada6. Ela corrige a linha que mudava de código e era somada duas vezes, uma causa de divergência falsa, e já usa as leituras da 6a. Parte destas células se preenche sozinha. Refaça a lista com o painel dela e leia só o que sobrar.

A leitura segue a 6a: duas leituras independentes por exercício, um comparador e a montagem, que agora está no pacote ([ATUALIZACAO.md](../../../docs/operacao/ATUALIZACAO.md)).

## Refazer

```
python medir_vazias.py --painel <painel> --base <base_principal> --documentos <documentos.parquet> --ipe <pasta dos ipe_cia_aberta_AAAA.zip> --saida <pasta> [--linhagem <linhagem_pit>]
```

`contar_mencoes.py` traz o próprio uso no cabeçalho. `documentos.parquet` é a saída de `extrair_cvm.py` da auditoria da Base 4.0. Os números estão em `resumo.json`.
