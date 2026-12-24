# Coleta 6b do EBITDA divulgado: tamanho e ganho, medidos antes de ler (24/12/2026)

A 6a leu 133 exercícios. A regra do juiz e a do último recurso já estão no motor, mas só agem onde há divulgado coletado. Esta pasta mede o que falta coletar. Nenhum valor foi lido e nada aqui entra na Base 4.0.

**Contagem provisória.** Ela usa o painel da rodada5 antes da reintegração (`vivo_rodada5/pit/regeneracao/analytical_wide.parquet`, sha256 `84efb80f…`), que tem 11.697 EBITDAs de 12 meses. O painel publicado tem 12.085. Falta repetir com ele e com a linhagem, que traz a causa gravada em cada célula.

## Resultado

Células de EBITDA de 12 meses vazias, na visão da época:

| Grupo | Células | Companhias | Na amostra principal | Companhias na amostra |
|---|---|---|---|---|
| Todas as vazias | 7.840 | 395 | 4.592 | 294 |
| **DVA e DFC divergem** | **4.683** | **325** | **2.862** | **244** |
| – em dezembro | 935 | 250 | 613 | 193 |
| – em março, junho e setembro | 3.748 | 313 | 2.249 | 231 |
| Só estimado (outra causa, sem divergência) | 2.558 | 280 | 1.503 | 196 |
| Sem DVA nos 12 meses | 152 | 62 | 94 | 36 |
| Sem EBIT de 12 meses | 447 | 175 | 133 | 80 |

"Na amostra principal" conta as linhas do painel que a base da rodada5 usa (11.599).

**Como a divergência foi reconhecida.** Sem a linhagem, a célula entra no grupo quando há DVA e uma de duas coisas: a DVA e a DFC diferem em mais de 1% nos 12 meses, ou a estimativa também parou. Com DVA lida, a estimativa quase só para em conflito conhecido entre as fontes. Muitas dessas células têm outra causa gravada antes, como construção própria, porque o motor para na primeira. Para o divulgado isso não muda nada: o juiz decide a divergência, e o último recurso preenche a célula vazia por qualquer causa.

### Dezembro (primeira fase)

O contrato da 6a já cobre o exercício inteiro, então esta fase não pede regra nova.

| | Todas | Na amostra principal |
|---|---|---|
| Células | 935 | 613 |
| Com release do exercício | 583 | 498 |
| Só com a demonstração anual completa | 313 | 110 |
| Sem nenhum dos dois | 39 | 5 |
| **Ganho esperado** | **cerca de 265** | **cerca de 193** |
| Ganho esperado na visão da época | cerca de 219 | cerca de 167 |

- **De onde vem o ganho esperado.** Na 6a, 64 exercícios eram deste grupo. Dos 50 com release, 20 deram EBITDA sem ajuste e 17 desses passam pela regra: batem com a DVA ou com a DFC a 1%, ou ficam na faixa de metade da menor a dobro da maior D&A. Dos 14 sem release, 3 deram valor e os 3 passam. São poucos casos, e a 6a sorteou por estrato, não por este grupo: leia como ordem de grandeza.
- **As 20 da 6a estão dentro.** A rodada6 já as recebe. O ganho novo da 6b é o esperado menos 20.
- **Por que a visão da época ganha menos.** O release só conta se foi entregue até a entrega da DFP.

### Março, junho e setembro (segunda fase)

O release anual não preenche esses 12 meses. Eles só fecham pela soma de quatro trimestres, cada um calculado ou divulgado. Em 2.087 das 3.748 células (1.766 na amostra) cada trimestre já tem EBITDA ou tem release do período. É o teto, não o ganho esperado: a taxa da 6a é do ano, e aqui os quatro trimestres têm de dar certo. Falta decidir a regra de leitura do trimestre, porque o contrato da 6a e o `atualizar ebitda-divulgado` só aceitam o exercício.

## Documentos

| Lista | PDFs | Na amostra | Tamanho estimado | Origem |
|---|---|---|---|---|
| `documentos_dezembro.csv` | 921 (592 releases, 329 demonstrações) | 600 | 2,7 GB | RAD da CVM |
| `documentos_trimestres.csv` | 1.759 releases | 1.351 | 4,3 GB | RAD da CVM |

- **O que ficou de fora.** A primeira lista já não tem os 133 exercícios da 6a. O release em inglês só entra quando não há em português, e a demonstração anual, só quando não há release. A amostra principal vem primeiro.
- **O tamanho** usa a média dos arquivos da 6a: 2,44 MB por release e 3,83 MB por demonstração.
- **O download é pelo PC.** Em 24/12/2026 o RAD entregou quatro PDFs à nuvem e recusou o quinto pedido com HTTP 403. O programa parou ali, sem nova tentativa.
- **`baixar.py`** baixa um por vez, com pausa, guarda o sha256, retoma de onde parou e para na primeira recusa.

## Quando ler

Depois da rodada6. Ela corrige a linha que mudava de código e era somada duas vezes, uma causa de divergência falsa, e já usa as leituras da 6a. Parte destas células se preenche sozinha. Refaça a lista com o painel dela e leia só o que sobrar.

A leitura segue a 6a: duas leituras independentes por exercício, um comparador e a montagem, que agora está no pacote ([ATUALIZACAO.md](../../../docs/operacao/ATUALIZACAO.md)).

## Refazer

```
python medir_vazias.py --painel <painel> --base <base_principal> --documentos <documentos.parquet> --ipe <pasta dos ipe_cia_aberta_AAAA.zip> --saida <pasta> [--linhagem <linhagem_pit>]
```

`documentos.parquet` é a saída de `extrair_cvm.py` da auditoria da Base 4.0. Os números estão em `resumo.json`.
