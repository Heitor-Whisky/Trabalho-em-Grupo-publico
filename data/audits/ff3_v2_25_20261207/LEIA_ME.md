# FF3 2.25: código das decisões de 07/12/2026 e testes leves

A pasta da versão é `Trabalho Fama 3 Fatores/ff3_v2_25`. Ela é uma cópia da 2.24 com as decisões a–d codificadas. **A 2.25 ainda não rodou inteira.** A rodada completa espera o fim da coleta do RAD (`C:/motor_execucoes/fre_versoes_rad_20261207`), porque o mecanismo A exige um trecho conferido para cada um dos 25.013 documentos da lista. Se faltar algum, a rodada para. A 2.24, a 2.23 e as versões anteriores não foram tocadas.

## Arquivos desta pasta

| arquivo | conteúdo |
|---|---|
| `diff_scripts_v2_24_v2_25.txt` | diff de `scripts/`: comum.py, e02_documentos_acoes.py, dicionario_extra.py, versao.py |
| `diff_camada_v2_24_v2_25.txt` | diff de `camada_dados/scripts/v2_06_acoes.py` |
| `arvore_py_sha256_v2_25.csv` | os 259 `.py` da 2.25 com sha256 |
| `testes_camada/` | v2_06 da 2.24 contra a da 2.25, com os mesmos insumos |
| `testes_e02/` | cadeia do e02 da 2.24 contra a da 2.25, com os mesmos insumos |
| `scripts/*.py.txt` | scripts dos testes, em .txt para não entrarem no lint |

## Regras como ficaram no código

Cada regra vale igual para todas as companhias.

**(a) Quantidade impossível contra o FRE (e02, antes da triagem)**

Um ITR/DFP é descartado com a evidência `interna_quantidade_impossivel_contra_fre` quando a sua quantidade é impossível diante do FRE de comparação. O FRE de comparação é o último entregue até a entrega do ITR, dentro de uma janela de 400 dias entre as referências e sem conversão de espécie entre elas. A quantidade é impossível em três casos:

1. ela difere do FRE por um fator 10^k, com tolerância de 2%;
2. é a quantidade da outra espécie copiada, com tolerância de 2%;
3. é o capital em reais (ou em milhares de reais), com tolerância de 0,5% e |ln| ≥ ln 2.

Refinamento em relação ao cartão: o FRE de comparação não pode ter sido descartado por uma primeira passada da triagem. Por isso a regra roda em duas passadas. Na primeira versão a comparação usava qualquer FRE e gerou 72 descartes a mais, alguns errados (por exemplo, 011258 contra um FRE desatualizado).

**(b) B2 (triagem do e02)**

O vizinho seguinte de um FRE não conta quando a referência desse vizinho é anterior à data de aprovação do capital que o FRE informa.

Na camada (v2_06), o filtro que tirava os FRE foi retirado. No lugar entrou uma confirmação: depois do primeiro ITR da série, um FRE que muda a quantidade só vale se a âncora seguinte ficar mais perto dele do que da quantidade anterior. Se não ficar, o FRE recebe `fre_nao_confirmado_ignorado`.

Esse portão não estava no cartão. Sem ele, 100 âncoras em 67 companhias faziam a série ir e voltar. **Peço confirmação do portão.**

**(c) Âncora levada à data ex (camada)**

Considere um ITR cujo resíduo passa da tolerância, que não é caso de escala ×1000 e que nenhum evento explica. Se um evento entre a data de referência e a entrega explica esse resíduo, a âncora vai para a data ex do evento. O tratamento registrado é `ancora_movida_para_data_ex`, com a coluna `data_movida`.

**(d) Capital em reais (camada) e mecanismo A (e02)**

- Camada: um ITR com |ln| ≥ ln 2 cujo valor bate com o capital em R$ do FRE recebe `capital_em_reais_ignorado`.
- Mecanismo A: as versões do RAD entram pelos trechos conferidos. O sha256 de cada trecho é conferido antes da leitura. Se faltar algum documento da lista, a rodada para e grava `logs/rad_versoes_faltantes.csv`.

**Zeros (camada, parte da decisão a)**

- Um zero documentado zera a série (`zero_documentado`).
- Um zero isolado entre valores positivos é ignorado (`zero_isolado_ignorado`).
- Um valor positivo depois de um zero reinicia a série (`reinicio_apos_zero`), salvo quando a próxima âncora bruta também é zero. Nesse caso o positivo é tratado como `ancora_isolada_ignorada`.
- A camada passou a guardar as quantidades zero que antes eram filtradas.

## Testes

Todos os testes rodaram fora da versão, com os insumos gravados pela 2.24.

### Camada (`testes_camada/`)

A rodada isolada da 2.24 reproduz a camada oficial da 2.24 em `acoes_diarias` e em `conferencia_ancoras`. A diferença medida vem só do código.

- **Séries alteradas:** 146 de 642 séries mudam, em 139 mil de 2,69 milhões de dias.
- **Concordância com a B3 atual:** as séries (companhia × espécie) com a âncora `B3_atual` a até 1% da série projetada sobem de 326 para 343, de 351. As companhias com todas as séries dentro de 1% sobem de 249 para 264, de 272. Os números estão no fim de `resumo.txt`.
- **Casos medidos** (detalhe em `casos_medidos.txt`):
  - A PN de Contax, Manguinhos e Azul vai a zero.
  - AZTE (027626): o ITR de 30/06/2026 vai para a data ex de 09/07/2026, e a B3 passa a confirmar.
  - Revee: o ITR com o capital em reais é ignorado, e a B3 confirma.
  - PDG e Gafisa: os aumentos do FRE entram na data de entrega do FRE.
- **Efeito fora dos casos medidos:**
  - A maior parte das 146 séries é PN de companhias que só têm ON. Na 2.24, uma quantidade PN de um único documento era levada para trás por toda a história (por exemplo 025119, um ITR com PN de 5,78 milhões). Na 2.25 essas séries ficam em zero, pela mesma regra dos zeros.
  - As âncoras FRE `confere` sobem 3.110 porque os FRE deixaram de ser filtrados. Pelo mesmo motivo sobem `ancora_isolada_ignorada` (+43) e `mudanca_de_capital_nao_datada` (+97) no FRE.
  - As âncoras ITR/DFP `confere` sobem 947. São todas PN de quantidade zero, em 48 séries, que agora ficam na camada e confirmam a série zerada.
  - Há 28 âncoras ITR que passam a `ancora_isolada_ignorada`, em 20 séries. Há duas causas:
    - um FRE agora visível as contradiz, por exemplo TecBlu 011215 PN com ITR de 1.025.897 contra 102.590 do FRE (10 vezes);
    - são valores positivos entre zeros, por exemplo 016101 PN com 33 ações.
  - **Regra (c) fora da medição:** além da AZTE, duas âncoras foram levadas à data ex. Nas duas, o evento da B3 explica **só parte** da diferença, e o resíduo entra como `mudanca_de_capital_nao_datada` na data ex (frase corrigida na revisão de 07/12, ver `revisao/LEIA_ME.md`):
    - 004081 PN, ITR de 30/06/2020 levado a 02/07/2020 (bonificação, razão 2,83). Sobra ln 3,02 (×20,6). O FRE de 06/07/2020 confere;
    - 021180 ON, ITR de 31/12/2022 levado a 27/01/2023 (grupamento 50:1). Sobra ln 0,525 (×1,69). O ITR de 31/03/2023 passa de `defasagem_de_base_ignorada` a `confere`.
  - 31 linhas ainda vão e voltam abaixo de 1% (`fre_vaivem.csv`): são mudanças pequenas.

### e02 (`testes_e02/`)

Esta cadeia usa os 359 documentos do RAD já extraídos, numa cópia congelada.

**Regra (a)**

Há 41 descartes (`quantidade_impossivel.csv`). Eles atingem 22 dos 25 pares (documento, espécie) medidos. Os 3 que faltam:

- 025526 135364 e 007510 109229 já saem por reapresentação na cadeia final. Nos estados por corte devem ser atingidos.
- 014311 154946: a regra compara com o FRE entregue até a entrega do ITR, e não até a data usada na medição.

Fora da medição há 21 descartes em 8 companhias (`impossiveis_fora_dos_medidos.csv`): TecBlu 011215 (12), FICA, IMC (2), Lavvi, Jalles, Kora, Revee (2) e Automob. Em todos, o valor do FRE de comparação é igual à quantidade atual da B3.

A 2.25 também libera 7 documentos que a 2.24 descartava: passam de posterior a usado.

**B2**

- Os dois casos medidos passam de posterior a usado: PDG FRE 161835 e 025275 FRE 135498.
- Efeito colateral: 017493 FRE 144580 passa de usado a contemporâneo, porque o vizinho anterior tem a escala errada. Deve ter efeito pequeno nos estados mensais.

**Mecanismo A**

- Entram 714 linhas novas, das quais 710 são usadas.
- OceanPact 161481 v6 e Gafisa 161294 v9 são usados, como medido.
- A parada por falta de trecho foi conferida: com a lista completa, a cadeia informa "24654 de 25013" e para.

**Efeito colateral a decidir: JBS (020575), 2011**

As versões v3–v5 do FRE no RAD trazem 4,94e8, um valor errado, e na triagem elas superam os ITRs. Os ITRs 11164 e 12967 passam a posterior e o FRE 10174 é usado. É a fraqueza conhecida da triagem com sequências alternadas: três documentos errados em seguida formam maioria.

## Decisões em aberto para o pesquisador

1. As versões do RAD entram na principal (retrospectiva) ou só na contemporânea? A JBS 2011 mostra o risco na principal.
2. Proposta: medir a alternância de valores no conjunto completo do RAD quando a coleta terminar, antes da rodada completa.
3. Confirmar o portão de confirmação do FRE na camada, descrito em (b).
4. Confirmar a regra (a) em duas passadas, com o FRE de comparação não descartado e entregue até a entrega do ITR.

## Conferências deste pacote

- O sha256 dos cinco arquivos alterados na pasta da versão é igual ao de `arvore_py_sha256_v2_25.csv`.
- A cadeia do e02 rodou de novo com o código atual e os mesmos insumos. Saíram iguais `emit`, `impossiveis`, `versoes_rad` e o conteúdo de `pre` (só a ordem das linhas difere). Os resultados de `testes_e02/` são do código do diff.
- Na primeira versão deste pacote (358eeb8d), a coluna `dif` de `tratamentos_v2_24_v2_25.csv` vinha com 4294967295 no lugar dos negativos, um estouro de inteiro sem sinal. Ela foi corrigida.

## Vestígios dos testes deixados na pasta da versão

- `ff3_v2_25/variantes/contemporanea/logs/rad_versoes_faltantes.csv`, do teste de parada.
- `ff3_v2_25/scripts/__pycache__`.

Não apaguei nenhum dos dois. A rodada completa sobrescreve o log.
