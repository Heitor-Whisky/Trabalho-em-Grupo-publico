# Parte J: conferência do PR 21, "só com prova do lado que não mudou" (`claude/versao-vigente-20261209`, 1c605f8)

Conferência só de leitura, feita em 09/12/2026 na trilha da rodada4 (`C:/motor_execucoes/vivo_rodada4`), no clone do público
(`C:/motor_execucoes/conferencia_20261209`) em checkout destacado em 1c605f8. Ambiente igual ao da parte I2, um processo por vez. Scripts em
`../scripts/j*.py.txt`. A trava (`guard_j.json`, 11,8 MB) e o contrato com ela (16 MB) ficaram no PC, em
`C:/motor_execucoes/conferencia_20261209/saida/parte_j`; `j1_trava.py` os refaz.

**O que o PR faz.**
- **No preparo.** `superseded.proofs` grava em `reread_in_force.proofs`:
  - `lists`: uma lista por conta e janela, `[data de entrega, valor, canonical_id]`. "Mesma conta" é demonstração, escopo, seção do código e
    nome normalizado. Na mesma data vale o documento de maior versão, e um nome repetido com código ou valor diferente dá `[data, None, None]`;
  - `of`: canonical_id → índice da lista, para as linhas ÚLTIMO de documentos da companhia a menos de 366 dias de um documento da trava, nas
    contas que mudam na trava.
- **No motor.** `version_in_force._proof` age nos nós `DIFFERENCES` em que só um lado muda. A prova é a linha mais recente entregue depois da
  versão vigente do lado que mudou e até o corte. Sem ela, ou com valor diferente, o trimestre não é relido.

## Resumo

1. **O motor reproduz a medição H sem nenhuma divergência.**
   - **1.180 trimestres.**
     - 665 relidos: 302 que não são diferença, 223 em que nada muda, 136 em que os dois lados mudam e 4 H-igual.
     - 107 barrados por `unchanged_side_of_difference_differs_in_later_document`: são os H-difere.
     - 406 barrados por `unchanged_side_of_difference_without_later_row_at_cutoff`: são os H-sem-prova.
     - 2 da 017450 (`calculation_node_unknown`), como na F2.
     - Valores relidos iguais aos da F2.3 nos 665.
   - **742 células.** 235 liberadas, das quais 164 na base, e 507 barradas, célula a célula igual à H. As somas liberadas são iguais às da H.
     - **Como comparei.** Recompus as células a partir do `reread` por trimestre, pelo mesmo método da H.
     - **De ponta a ponta.** Rodei `apply_contract` nas 4 companhias dos casos-âncora, com 63 das 742 células. Em todas o resultado bate:
       - as 52 barradas ficam sem valor;
       - 7 liberadas recebem a soma relida;
       - 4 liberadas já tinham, no contrato da rodada4, o mesmo valor da releitura (a soma relida é igual à barrada), então nada muda.
       - Arquivo: `j4_celulas_4_companhias_ponta_a_ponta.csv`.
   - **Nenhuma célula liberada usa um trimestre que a regra H barra.**
2. **Nó a nó (521 nós de um lado só).** Todas as linhas do lado que não mudou estão em `of`. Os estados são os mesmos da H: 4 igual, 108 difere e
   409 sem prova. As 112 provas também são as mesmas da H em data, valor e documento.
   - Sem prova: em 389 nós a linha posterior foi entregue depois do corte; em 20 ela só existe no dia da versão nova. Há 37 nós sem prova com
     uma linha no mesmo dia, e o "depois" estrito do motor é o mesmo da H.
   - Nenhuma entrada ambígua (`None`) nas 28.607 listas.
3. **Casos-âncora: os quatro como esperado.**
   - **015539, capex de intangível do 4T18.** Barrado. As células 2019-03 e 2019-06 ficam sem prova. A 2019-09 difere: a prova é o ITR 3T19 v2
     (88731), entregue em 21/10/2019, com −874 mil contra −2.150.029 mil.
   - **024392, `dda_dva` do 4T23.** Barrado. As células 2024-03 e 2024-06 ficam sem prova. A 2024-09 difere: ITR 3T24 (142969), de 12/11/2024,
     com −358.526 contra −1.576.238.
   - **014346, `ebit` 2024-09.** Barrado, difere: ITR 3T24 (143159), de 13/11/2024, com 585.473 contra 742.276.
   - **022187 2020-09, `income_tax_ttm`.** Liberado, com os dois lados mudados: o 4T19 relido dá 164.664 mil e a célula dá 142.285 mil (barrada:
     −36.647). Pela `apply_contract` de ponta a ponta, com o contrato da rodada4 mais a trava, as células da 015539, da 024392 e da 014346 ficam
     vazias e a da 022187 recebe 142.285.000.
4. **Tamanho e custo.**
   - **O preparo** (flow_rows + superseded + in_force + proofs + guard) leva 4,2 s. Só o `proofs` leva 2,9 s. O pico é de 2,1 GB.
   - **`of`** tem 37.850 linhas. Há 28.607 listas, com 71.834 entradas: 15.536 listas têm 2 entradas e a maior tem 6.
   - **A trava** passa de 2,0 MB (F2.1) para 11,8 MB em JSON compacto e 14,8 MB com `indent=1`. Só `proofs` ocupa 9,8 MB. O contrato de
     reintegração gravado com `indent=1` vai de 2,96 MB (com a trava da F2.1) para 16,25 MB.
     - É mais que o "intermediário" estimado na H6 (18.496 linhas, 4,5 MB). Medi a parte da janela (`resumo_j5_janela.json`):
       - das 37.850 linhas de `of`, 12.329 (de 724 documentos) estão fora do exercício de um documento da trava e entram só pela janela de 366
         dias;
       - as outras 25.521 (de 1.420 documentos) são do mesmo exercício. Isso ainda é mais que as 18.496 da H6, e essa diferença de definição
         eu não decompus;
       - além disso, as listas guardam entradas de todos os documentos da companhia, inclusive colunas PENÚLTIMO.
   - **Validação:** 16 ms na primeira vez e 0,2 ms nas seguintes (cache por lista). Com uma cópia nova do contrato (`json.loads`), 97 ms.
   - **Releitura:** 0,05 ms por trimestre.
   - **`apply_contract` por linha da trilha** (4 companhias, melhor de 2): de 382 para 378 µs na 015539, de 152 para 163 na 024392, de 161 para
     173 na 014346 e de 173 para 174 na 022187. É no máximo 7% a mais, dentro do ruído.
   - **Ler o contrato de 16 MB** leva 57 ms.
5. **Controle.** A trava nova tem `superseded`, `versions`, `rows` e `undated` idênticos aos da F2.1. A única chave nova é `proofs`.

## Divergências e riscos

Não há divergência na amostra. Os pontos em que o PR pode se afastar da regra H, nenhum deles exercido aqui:
- **Linha fora de `of`.** O `of` só tem linhas ÚLTIMO de documentos a menos de 366 dias de um documento da trava. Se o lado que não mudou for uma
  coluna PENÚLTIMO, ou um documento mais distante, o trimestre fica sem prova (`without_later_row`) mesmo havendo prova. Nos 521 nós isso não
  acontece.
- **`DIFFERENCES` tem dois métodos a mais que a H** (`fiscal_ytd_difference_noncalendar` e `fiscal_annual_minus_nine_months_noncalendar`).
  Nenhum dos dois aparece nos 769 trimestres da trilha das 742 células.
- **Empate de data.** Na mesma data vale o documento de maior versão. Nas 112 provas a linha escolhida é a mesma que a H escolheu. Não medi
  quantas datas têm mais de um documento.
- **Nome repetido.** Nenhuma entrada `[data, None, None]` na trava inteira.

## Arquivos

- `resumo_j1.json`: tempo, memória e bytes da trava e do contrato, contagens de `proofs`, validação e controle contra a F2.1.
- `j2_trimestres.csv` e `j2_celulas.csv`: resultado do motor por trimestre (com a causa e as provas usadas) e por célula, ao lado da classe e da
  liberação da H; resumo em `resumo_j2.json`.
- `j3_nos.csv`: os 521 nós, com a lista de `of`, a prova que a trava dá e a prova da H; resumo em `resumo_j3.json`.
- `j4_mudancas_A_para_J_4_companhias.csv` e `resumo_j4.json`: `apply_contract` com e sem a trava nas 4 companhias dos casos-âncora.
