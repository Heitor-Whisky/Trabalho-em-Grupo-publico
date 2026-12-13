# Parte P11, parte A: 008605 (Metalgráfica Iguaçu), 2022-12, linha `dezembro_formacao`

Data: 11/12/2026.

**Código:** o PR 50 em 004e7f6, exportado com `git archive` em `motor_p11`. Lá estão `ler_erro_provado_dezembro` e `erro_provado_base_inteira(..., "dezembro_formacao")`.

**Fontes:** dados abertos e arquivos que já estavam no PC; nenhum pedido ao RAD e nada baixado.

**Como rodou:** pelo `conferir --teto 4`, com pico de 0,5 GB. Nada foi gravado em `data/live`.

## A linha hoje

**A mesma na v15.3 e na 2.24 bruta:**
- 91.418.464 ON e 160.896 PN, as duas classes a 23,00;
- `me_documental` de 2.106.325.280;
- `d` em 29/12/2022, `a` em 30/06/2023.

**A mensal do mesmo mês** tem 80.448 ON e 160.896 PN, também a 23,00, e dá 5.550.912.

## 1. Quantidade: a da linha está certa

Os três documentos não se contradizem; são uma sequência no tempo:

| documento | entrega | ON integralizadas | PN |
|---|---|---:|---:|
| FRE ref 2022 v6 (RAD 122271, trecho do capital) | 21/11/2022 | 80.448 (desde 24/05/2022) | 160.896 |
| DFP 2022 v2 (ID 126106, composição do capital, posição 31/12/2022) | 10/05/2023 | **91.418.464** | 160.896 |
| FRE ref 2022 v11 (ID 126159, dados abertos) | 10/05/2023 | 122.190.540 = 80.448 + 122.110.092 | 160.896 |

**O evento.** O FRE v6 traz o aumento aprovado em 06/09/2022 pelo Conselho: subscrição particular de 122.110.092 ON a R$ 1,09, ou R$ 133,1 mi, com prazo de integralização de 24 meses.
- Em 21/11/2022, o capital integralizado ainda é o antigo.
- Em 31/12/2022, o DFP dá 91,4 mi de ON integralizadas.
- O FRE v11, entregue no mesmo dia do DFP, dá o total depois de 31/12.

**Qual documento vale.** Para a posição de 31/12, que a linha `dezembro_formacao` usa, o documento é o DFP, e ele foi entregue antes da formação de 30/06/2023. Trocar pela quantidade do v11 faria a linha subir para cerca de 2,81 bi.

**A mensal 2022-12** fica com o FRE v6, o documento vigente no fim do mês. As duas linhas estão certas na quantidade, cada uma pelo seu critério.

**Arquivos (sha256):**
- DFP: `dfp_cia_aberta_2022.zip` da safra 20261124, 9eb49d92…, atestado no `manifest.json` da safra. As cópias de outras safras têm outro sha256.
- FRE v6: zip do RAD, bcae96e2…, com o trecho conferido.
- Dados abertos do FRE 2022: 457964d7….

## 2. Preço

**Na B3:**
- A MTIG4 (PN) teve o último negócio de 2022 em 20/10/2022: 1 negócio a 23,00, R$ 2.300. Não houve negócio em novembro e dezembro.
- A MTIG3 (ON) não negocia desde 01/04/2016.
- Nenhuma série da companhia negocia de 21/10/2022 em diante, nem até a formação de 30/06/2023, na COTAHIST que está no PC.

**A linha mensal de 2022-12**, depois da liquidez da classe: a PN é a mais líquida, a 23,00 de 20/10, e a ON fica "igual" (estimada), a 23,00.

**O que a regra vigente dá** (liquidez de 9/11, `liquidez_classe.medir`):
- A PN é a mais líquida. Sem negócio no mês, o último preço dela é aceito como referência, porque a quantidade da própria PN não mudou desde o negócio.
- A ON fica abaixo do limite e recebe o preço da PN.
- Logo, a regra dá 23,00 às duas classes, o mesmo que a linha já tem.

**Onde a regra falha.** Ela só confere se a quantidade da classe de referência mudou, não a da classe que recebe o preço.
- Aqui, a ON foi multiplicada por 1.136 por uma emissão a R$ 1,09, integralizada depois do único negócio de referência.
- Dar 23,00 a essas ações é usar um preço de antes do evento numa quantidade de depois. É o mesmo formato da 008192 em 2015-04 (parte P10).

## 3. Proposta: NA com causa (`erro_provado_dezembro_proposto_p11.csv`)

Uma linha na camada `conferencia_p11_20261211`:
- `antes` = 2.106.325.280;
- `depois` vazio;
- `sha256` com os três documentos.

**Por que NA.** O registro aceita `depois` vazio com documento: há duas linhas assim, da 021636 em 2012-12 e 2013-03, "sem preço, o valor continua vazio".

**Validação:** `ler_erro_provado_dezembro` lê 1 linha.

**Opções para o pesquisador, como regras iguais para todas as companhias:**
- **a) NA com causa, a proposta.** Quando a classe que recebe o preço da mais líquida mudou de quantidade além da tolerância depois do negócio de referência, e nenhuma classe negocia depois do evento até a data da formação, a linha fica NA.
- **b) Deixar como está.** A regra vigente dá 23,00.
- **c) Preço de emissão.** Usar o preço da emissão do FRE (1,09) para a classe emitida. É uma regra nova de preço, não erro provado, e não entrou no arquivo.

**Uma fragilidade no PR 50.** O validador aceita `depois` escrito como `""` (texto vazio entre aspas), mas `erro_provado_base_inteira` faz `cast(Float64)` estrito e para com erro. O arquivo proposto usa o campo vazio sem aspas, que é lido como nulo. Vale o leitor também tratar `""` como nulo.

## 4. Na base inteira, só essa linha muda

Rodei o passo 1 da base inteira (`erro_provado_base_inteira(tabela, registro, "dezembro_formacao")` e depois `aplicar_base_inteira`) nas duas tabelas, com o arquivo numa pasta de rascunho (`saida_p11/rascunho`). Não rodei o `executar_base_inteira` inteiro, que pede fontes de FRE, eventos e cotações.

| tabela | correções | divergências | linhas que mudam | linhas da tabela |
|---|---:|---:|---|---|
| v15.3 | 1 | 0 | só a 008605 2022-12 `dezembro_formacao` (2.106.325.280 → NA) | 64.391, iguais |
| 2.24 bruta | 1 | 0 | só a 008605 2022-12 `dezembro_formacao` (2.106.325.280 → NA) | 64.715, iguais |

A parte B, a triagem das 104 linhas, vem em commit à parte.

# Parte B: triagem das 104 linhas `dezembro_formacao` a mais de 2x da mensal

**Arquivo:** `triagem_dezembro_p11.csv`, uma linha por companhia e mês, com a classe e a causa. É só leitura e não propõe registro.

**De onde vêm os valores da lista:** os 104 valores de dezembro são os da v15.3, iguais aos da 2.24 bruta.
- 88 das mensais são as da v15.3;
- as outras 16 já estão corrigidas pelo `erro_provado.csv`.

**O que separa as duas linhas é a quantidade.** Nas 104, o preço por classe é o mesmo na linha de dezembro e na mensal, e a data do preço também.

## Como classifiquei

É uma triagem mecânica, por classe: ON e o total das PN.

**Primeiro, o registro.** Se a mensal do mesmo mês tem erro provado e a dezembro está no "antes" desse erro, a mesma prova vale para ela: `dezembro_errada`.

**Senão, comparo as quantidades com dois documentos:**
- **Posição de 31/12**, o documento da linha de dezembro:
  - composição do capital do DFP do ano (integralizado menos tesouraria), na última versão entregue até 30/06 do ano seguinte;
  - antes de 2020 os dados abertos não têm essa composição; uso o capital integralizado do FRE da coleta, entregue de janeiro a junho do ano seguinte, com aprovação até 31/12.
- **Documento da mensal:**
  - composição do ITR do 3º trimestre;
  - antes de 2020, o capital integralizado do FRE vigente em 31/12.

**Escala.** A igualdade vale em unidades ou em milhares, porque a composição vem nas duas escalas, e a causa diz quando foi em milhares.

**Destino:**
- dezembro = documento de 31/12 e mensal = documento da mensal, os dois diferentes: `ambas_certas` (a posição mudou entre os documentos);
- mensal = documento de 31/12 e dezembro não: `dezembro_errada`;
- dezembro = documento de 31/12 e a mensal não bate com nenhum: `mensal_errada`;
- nenhum documento, ou nada bate, ou as duas batem: `sem_prova`.

## Resultado

| classe | linhas | companhias |
|---|---:|---:|
| `ambas_certas` | 27 | |
| `dezembro_errada` | 21 | 10 |
| `mensal_errada` | 18 | |
| `sem_prova` | 38 | |

**`dezembro_errada` (21):**
- 16 vêm do registro: camadas `correcao_v17`, `correcao_v15_3` e `unica_A`;
- 5 vêm da mensal batendo com o FRE de 31/12;
- as 4 da 009083 têm razão de 0,001: a linha de dezembro em milhares.

**`sem_prova` (38):**
- 15: nenhuma das duas bate com o FRE;
- 12: sem documento;
- 7: as duas batem com o DFP, e a diferença não é de quantidade;
- 4: a mensal tem erro provado no registro, mas a dezembro não está no "antes".

**Razão potência de 10:** 006815 2021-12, 009083 2010–2013, 012262 2015-12, 020630 2025-12 e 022179 2023-12. A causa da linha diz isso.

## Cautela

É uma triagem, não uma prova, e cada linha pede leitura antes de qualquer registro.

**Exemplo, 008605 2022-12.** Aparece como `mensal_errada`, porque a composição do ITR do 3T22 dá 122.190.540 ON. Isso contradiz o FRE v6, entregue em 21/11/2022, que ainda dá 80.448 integralizadas (parte A). Entre os dois documentos há um conflito a resolver.

**Fontes (`triagem_fontes_p11.json`):** os DFP e ITR dos dados abertos com o sha256 de cada zip; para o FRE, o zip do RAD aparece em cada linha.

**Errata (P11c, 11/12/2026):** 008605 2022-12 é `ambas_certas`, não `mensal_errada`. A composição do capital do ITR 3T22 conta 122,19 mi de ações subscritas e não integralizadas; o BP e a DMPL do mesmo ITR dão o capital realizado de antes. Ver `../parte_p11c/LEIA_ME.md`.
