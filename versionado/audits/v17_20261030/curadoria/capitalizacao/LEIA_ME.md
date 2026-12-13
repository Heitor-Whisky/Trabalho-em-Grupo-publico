# Curadoria do valor de mercado (Fase 2 da v17, 30/10/2026)

Lista de correções para a Fase 4. Nenhum dado foi alterado. Base conferida: `mestrado_didatico_v16_2_20261030`. Insumo: `ff3_capitalizacao_v15_3_20261027`.

## Resultado

Mudam **77 linhas da base, 69 em `complete_mercado`**, todas com documento entregue até a data de formação (`sha256` e `disponibilidade` apontam para ele). Das 77, 11 são TCNO com efeito de só 3% a 4%: a divergência de 15 vezes é da série. POSI3 não estava na lista pedida e veio do sinal de excursão. `decisoes.csv` tem uma linha por formação corrigida e uma por caso mantido.

| Ticker | Linhas (mercado) | ME novo / atual | Causa | Regra em `decisoes.csv` |
|---|---|---|---|---|
| SHUL4 | 48 (47) | 2,33 a 2,34 | Classe PN fora da soma | `classe_pn_fora_da_soma` |
| TCNO3 e TCNO4 | 11 (7) | 1,03 a 1,04 | FRE de 2011 dividido por 15 | `quantidade_reconstruida_errada` |
| EALT4 | 6 (5) | 1/11 | Reconstrução do FF3 ×110 sobre o FRE | `quantidade_reconstruida_errada` |
| POSI3 | 6 (6) | 1,62 a 1,63 | FRE repete 87,8 milhões | `fre_defasado` |
| GMAT3 | 1 (1) | 4,76 | Campo do formulário traz a oferta de 2020 | `campo_do_formulario_errado` |
| PRIO3 | 1 (1) | 1,65 | Tesouraria 10 vezes maior no formulário | `campo_do_formulario_errado` |
| RDNI3 | 1 (1) | 0,085 | Capital em R$ mil no campo de ações | `campo_do_formulario_errado` |
| DOTZ3 | 1 (0) | 0,33 | Campo do formulário sem respaldo na nota | `campo_do_formulario_errado` |
| JFEN3 | 1 (1) | 3,34 | Nota 28 do DFP 2017 não usada | `quantidade_reconstruida_errada` |
| NEXP3 | 1 (0) | 0,59 | ITR mais novo que o FRE não usado | `documento_mais_novo_ignorado` |

Confiança alta em tudo, menos NEXP3, que fica em média: a diferença do FRE não tem explicação nos documentos.

## `classe_pn_fora_do_conjunto`

Definição provada: `q_PN_total − (q_PN + q_PNA + q_PNB + q_PNC + q_PND)`. Vale nas 457 linhas com a coluna e dá zero nas demais. Em todas as 457, `me_documental` é a soma dos `me_` das classes, então **a quantidade da coluna fica fora do valor de mercado**. A coluna guarda a quantidade de PN cujo código de classe no FRE não tem coluna no FF3.

| Companhia | Linhas na base | O que há na coluna | Decisão |
|---|---|---|---|
| Schulz (014664) | 52 | PN inteira, código 21, "Preferencial Classe U" | 48 corrigir, 4 `na` |
| Corrêa Ribeiro (004863) | 0 | PN inteira, código 5, "Preferencial Classe E" | manter; regra da Schulz se a Fase 4 corrigir o insumo |
| Embpar (015458) | 0 | 36.457 PN, 0,6% do ME | manter |
| Vale (004170) | 38 | 12 ações especiais | manter; efeito de 2,9e-9 |
| Eletrobras (002437) | 1 | Resíduo abaixo de 1 ação | manter; efeito de 3,4e-10 |

Na Schulz, cada formação tem um documento entregue até a data com a quantidade da linha: FRE, ITR, DFP, CSV aberto ou, em 2018-12, a ata da AGE de 04/12/2018 (ex em 05/12). Em 2021-12, 76.331.262 ON + 102.179.186 PN a 8,41 dão 1,50e9. As 4 linhas `na` (2015-12, 2016-03, 2021-06, 2022-09) já são NA desde a v12.3 pelo preço isolado de SHUL3, questão de método (D15). A base tem 52 linhas de SHUL4, não 48: as 48 são as que têm ME.

## GMAT3 e PRIO3: a hipótese não se sustenta

- **GMAT3:** o FF3 leu certo o campo. É o emissor que escreveu 463.952.163, o total da oferta de 2020 (21,00% do capital, a fatia dos minoritários). A nota 20a do mesmo ITR dá 2.209.346.079.
- **PRIO3:** não há ações em circulação no campo. A tesouraria é que está errada: 391.523.650 no formulário contra 39.152.365 na nota. O ME novo usa 843.494.020 ações, só com o que era público em 31/03/2023. O valor de 847 milhões da série vem de documento posterior.

**Leitor do documento.** Nos quatro casos de campo errado (GMAT3, PRIO3, DOTZ3, RDNI3) o FF3 leu o que o documento diz, e o erro é do emissor. Há, porém, três defeitos de lógica do FF3:

1. Classes sem coluna: códigos 21 e 5 (Schulz, Corrêa Ribeiro) e 28 (Embpar).
2. Reconstrução por eventos: Altona ×110, TCNO ÷15, JFEN3 com fluxo.
3. Precedência do documento: FRE velho sobre ITR ou DFP mais novo (POSI3, NEXP3), e o FF3 manteve quantidade antiga em vez da nota de evento subsequente (JFEN3).

O gerador do FF3 não está neste repositório: é insumo congelado. Aqui nenhum código de leitor muda, e a correção é por entradas no `corrigir.py` da Fase 4. Se o gerador for tocado um dia, são esses os três pontos.

**Mesmo sinal em outras linhas** (`sinal_excursao_documento.csv`: quantidade sai mais de 1,25 vez do nível e volta a ±5% em até 12 meses): 30 excursões com linha na base, 49 linhas, 36 no mercado. Sem os quatro casos acima (4 linhas) sobram 45. Os 11 de POSI3 são o espelho das 6 linhas corrigidas. **Restam 34 linhas, 23 no mercado, não examinadas:** AMAR3, AMER3, AURE3, BISA3, BRPR3, CGRA4, ENGI3, GFSA3, LEVE3, MEAL3, NATU3, NGRD3, RLOG3, SOMA3, SUZB3 e TPIS3. Parte tem evento real.

## Correções ao que a revisão dizia

- **Altona:** o FRE de 2018 não traz 1,0725e8. Traz 975.000 ON e 1.275.000 PN, e os 107.250.000 são reconstrução do FF3.
- **JFEN3:** deixa de ser caso fraco, e a série não é gabarito. A nota 28 do DFP 2017, entregue em 28/03/2018, dá 1.052.038.158 ações homologadas nesse dia. O ME documental é 6,83e8, acima do atual (2,04e8) e da série (1,57e8). Depois da correção a linha fica 4,4× acima da série.
- **TCNO:** quase toda a divergência é da série. O ME só muda 3% a 4%.
- **Triagem:** deu 417 linhas (196 no mercado, 66 companhias), não 415.

## Triagem e `excursao_quantidade`

- **`triagem_linhas.csv` e `triagem_por_companhia.csv`:** das 417 linhas, 69 são corrigidas: SHUL4 48, TCNO 11, EALT4 6, e GMAT3, RDNI3, DOTZ3 e NEXP3 com 1 cada. Outras 21 ficam como estão após conferência: SGPS3 (15), com ME certo, e PDGR3 (6), em que 2021-06 e 2024-09 têm aumento só em ITR posterior à data. Outras 133 são decisões anteriores: MEAL3, GOLL54, AZUL3 e TFCO4. As 8 demais linhas corrigidas (POSI3 6, JFEN3 e PRIO3 2023) estão abaixo de 2×.
- **Sem conferência documental:** 194 linhas, marcadas `nao_examinado`, de 54 companhias, 8 delas de NEXP3. A coluna de salto da triagem é só indício.
- **`excursoes.csv` (a função do portão sobre a base):** 21 excursões, 43 linhas, 1 com evento. Documento provado: DOTZ3, GMAT3, NEXP3, PRIO3 (4 linhas). Espelho do FRE: POSI3 (5). Preço de classe fina, D15: DOHL4, EMAE4, ESTR4, HETA4 (6). Não examinadas: AZEV3, CLSC4, ENEV3, ENGI11, EUCA4, MEAL3, PTNT4, RCSL4 (28).
- **O portão não acha tudo.** Não vê SHUL4 (erro constante), EALT4 (erro já no início da amostra da base), RDNI3 (2017 fora da base), TCNO nem JFEN3.

## Sem prova ou pendente

- **POSI3 2020-03:** mantida; não há composição aberta anterior à data.
- **TPIS3 2024-03 e 2025-03:** seguem NA. As DFP trazem 176.000 mil contra 44.000 mil nos ITR vizinhos, e essas linhas podem voltar se a Fase 4 quiser.
- **Vale:** "ações especiais" vem da contagem de 12, sem documento aberto aqui.
- **MEAL3, GOLL54, AZUL3 e TFCO4:** decisões anteriores, não reconferidas.
- **Meses fora da formação:** `decisoes.csv` cobre os meses de formação da base. Se a Fase 4 corrigir o insumo inteiro, as mesmas regras alcançam os outros meses (Altona 2018-05 a 2020-05).

## Reproduzir

Da raiz, com o Python do P314:

```
python scripts/s04_composicao.py <rascunho>/composicao.parquet
python scripts/s08_triagem.py
python scripts/s09_sinal_e_triagem.py
python scripts/s11_decisoes.py <rascunho>
```

`s11_decisoes.py` falha se a disponibilidade for posterior à data, se uma quantidade da Schulz não tiver documento até a data ou se a Altona não der ME/11. Nenhuma quantidade vem de `mktcap_serie_v2`. Os demais scripts são consultas pontuais.

`fontes/fontes.json` registra 49 documentos do RAD e do IPE (464 MiB) com url, sha256, tipo e data. A pasta é grande para versionar: o precedente (`eventos_documentados_v15`) é manter só os hashes, então convém ignorá-la ou movê-la antes de qualquer commit. As linhas com CSV aberto trazem o sha256 do zip da CVM em `data/research/round3/raw` ou `data/raw/cvm`. Pacotes com PDF cortado em 8 ou 32 MiB foram lidos pelo XML. A nota da PRIO veio do PDF embutido no XML, em imagem, e foi lida na página renderizada.
