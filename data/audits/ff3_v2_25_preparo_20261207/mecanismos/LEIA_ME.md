# Mecanismos de leitura A e B na contemporânea da FF3 2.24 (preparo da 2.25, 07/12/2026)

Este trabalho é só de leitura. Não mudei nada no motor, na 2.24, no registro (`erro_provado.csv`) nem em `data/live`, e não criei a pasta da 2.25.

**Bases usadas:**
- `ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet`, sha256 `b838dab8…`, com 59.971 linhas mensais.
- Os documentos e estados da mesma pasta:
  - `acoes_docs_emitidas_temporal`;
  - `acoes_docs_emitidas`;
  - `fre_indice_versoes`, com 44.988 versões de FRE;
  - `cadeia_entradas_itr`;
  - `eventos_composicao`.
- O quadro 17.1 da camada, `camada_dados/dados/fre_capital.parquet`.
- O registro `erro_provado.csv` de master (`eb0f764c`), com 361 linhas e sha256 `c30747d2…`.

**Scripts** (em `scripts/`, gravados como `.py.txt`):
- `medir_mecanismos.py`: a medida;
- `analise_b.py`: o critério que separa os casos do mecanismo B;
- `amostra_rad.py`: o sorteio da amostra;
- `baixar_rad.py`;
- `ler_amostra_rad.py`: lê o capital das versões baixadas.

Todos rodam com `python -I` e as variáveis do projeto.

**Convenção:** "material" quer dizer uma diferença maior que 2% na quantidade levada à mesma base de eventos.

## Antes de medir: a reprodução confere com o motor

- **Triagem do e02.** Reproduzi a triagem de coerência do e02 (`scripts/e02_documentos_acoes.py`, linhas 397–427) com os estados gravados em cada data `a`: são 2.280.819 pares (documento, data). O descarte reproduzido é igual ao gravado em todos eles: 6.699 descartes iguais e 0 diferenças.
- **Escolha da âncora do e04.** Reproduzi a escolha da âncora do e04 (`escolher`, linhas 55–81). Ela casa com `doc_ON`/`doc_PN` da tabela em 107.682 de 107.729 âncoras. As 47 que diferem são de sucessão, âncora sintética ou preferência pelo mesmo documento, e ficam fora das medidas.

Com isso, cada contagem abaixo vem de uma regra rodada sobre o mesmo estado que o motor via em cada mês, e não de uma aproximação.

## A. A versão vigente na data não está nos dados abertos

### Mecanismo

A CVM guarda nos dados abertos só a última versão de cada FRE (uma por ano do formulário) e de cada ITR/DFP (uma por data de referência). Quando a companhia reapresenta o formulário, a versão anterior some do arquivo aberto e fica só no RAD (o sistema de documentos da CVM).

O motor lê o FRE assim:
- o quadro 17.1 da última versão, em `e02_documentos_acoes.py` `fre_emitidas`, linhas 43–58;
- a versão 1 e as versões intermediárias baixadas do ENET, só nos casos já curados (D39/D48), nas linhas 59–80.

Na contemporânea, cada documento vale a partir da própria entrega:
- e02 linha 1200: `utilizavel_desde = data_pub`;
- e04 `escolher` linha 66: `if x["pub"] > a: continue`.

Por isso, entre a entrega da versão que valia na data e a entrega da versão que ficou guardada, o motor usa a âncora anterior, sem marca. Assim aconteceu com a OceanPact em 2026-10: a versão v6 do FRE 2026 (161481, de 28/09) só existe no RAD.

A **versão vigente** em `a` foi definida como a última versão (por data de entrega) do ano de FRE mais recente entregue até `a`. Um FRE de ano antigo reapresentado depois não conta como vigente; ver o item C.

### Tamanho

| Medida | Linhas | Empresas |
|---|---|---|
| Versão vigente do FRE fora dos documentos do motor | 51.235 | 447 |
| … e entregue depois da referência da âncora da linha | 45.764 (76% das mensais) | 447 |
| … e a versão guardada depois difere da quantidade da linha em mais de 2% | 6.592 | 316 |
| ITR/DFP: versão 1 entregue até `a`, mais nova que a âncora, e o motor só tem a versão posterior | 161 | 66 |
| … com diferença material | 45 | 21 |

- **Versões fora do motor:** são 24.908 versões distintas. Nas 6.592 linhas materiais, são 4.374 versões (a soma das classes abaixo).
- **A maior parte não muda nada.** Na maioria das 45.764 linhas, a versão guardada traz a mesma quantidade, porque a reapresentação do FRE mexeu em outras seções.
- **Diferenças materiais.** Elas vêm de dois motivos opostos:
  - o capital mudou antes da data e o motor ficou defasado;
  - o capital mudou depois da data e a versão posterior anteciparia o futuro.

Para separar os dois motivos, usei a data de aprovação do capital que a versão guardada informa (quadro 17.1, na mesma linha que o e02 usa para a quantidade: prioridade integralizado, emitido, subscrito e, dentro do tipo, a autorização mais recente). A primeira versão deste LEIA_ME (commit `876e8f35`) pegava uma data arbitrária dentro do tipo; os números abaixo são os corrigidos:

| Classe nas 6.592 linhas materiais | Linhas | Versões a baixar | Empresas |
|---|---|---|---|
| Capital aprovado até a entrega da versão vigente (o motor ficou defasado) | 2.450 | 1.495 | 279 |
| Aprovado entre a versão vigente e `a` | 172 | 153 | 114 |
| Aprovado depois de `a` (a versão posterior anteciparia) | 3.489 | 2.371 | 253 |
| Sem data de aprovação | 481 | 355 | 74 |

Conferi cada caso pelo documento seguinte, isto é, o primeiro documento entregue depois de `a` que não seja a própria versão guardada. A tabela mostra só a ON; as linhas em que a diferença está só na PN ficam fora dela.

| Classe | Seguinte confirma a versão posterior | Seguinte confirma o motor | Diverge de ambos | Não distingue / sem seguinte |
|---|---|---|---|---|
| Aprovado até a versão vigente | 1.523 | 489 | 241 | 24 |
| Aprovado entre a vigente e `a` | 102 | 35 | 16 | 8 |
| Aprovado depois de `a` | 1.077 | 1.704 | 464 | 56 |
| Sem data | 169 | 241 | 43 | 0 |

### Amostra do RAD

**Como a amostra foi tirada:**
- Sorteei, com semente fixa (20261207), versões vigentes distintas dentro de cada classe: 10, 6, 4 e 4.
- O sorteio foi feito com as classes da primeira versão. A correção da data de aprovação não mudou a classe de nenhum ponto sorteado.
- Juntei as versões vigentes dos 10 maiores casos da classe A2', já com as classes corrigidas.
- Baixei os pacotes do RAD:
  - 32 em `C:/motor_execucoes/mecanismos_rad_20261207`;
  - 3 do novo top 10 em `C:/motor_execucoes/mecanismos_rad_top10_20261207`.
  - Todos têm zip íntegro, com sha256 em `registro_download_rad*.json` e em `amostra_rad_resultado.csv`.
- Li o quadro 17.1 só por expressão regular sobre os bytes, sem executar nada. Os pacotes até cerca de 2021 têm formato antigo: um `.fre` que é outro zip com `CapitalSocial.xml`. Neles, os códigos de capital 1 a 3 são emitido, subscrito e integralizado, que trazem quantidades iguais, e o código 4 é o autorizado.
- Todos os 34 casos foram lidos.
- A comparação é na ON:
  - a versão vigente contra a versão posterior guardada;
  - a versão vigente contra as ações emitidas da linha do motor (circulantes mais tesouraria).
- Tolerância de 2%.

| Classe | A vigente traz o valor da versão posterior | Traz o valor do motor | Igual a ambos | Diferente de ambos |
|---|---|---|---|---|
| Aprovado até a vigente (sorteio, 10) | **8** | 1 | 1 | 0 |
| Aprovado entre a vigente e `a` (sorteio, 4) | 1 | 3 | 0 | 0 |
| Aprovado depois de `a` (sorteio, 6) | 1 | 3 | 0 | 2 |
| Sem data de aprovação (sorteio, 4) | 1 | 3 | 0 | 0 |
| 10 maiores casos de A2' (classes corrigidas) | **10** | 0 | 0 | 0 |

Há também dois pontos já conhecidos da curadoria do mês novo, que trazem o valor da versão posterior:
- a OceanPact v6 (161481), da classe "aprovado até a vigente";
- a Gafisa v9 (161294), da classe "entre a vigente e `a`".

**Leitura dos números:**
- Na classe "aprovado até a vigente", a data de aprovação acerta 8 de 10 no sorteio. A exceção é a BR_CVM_014311 em 2025-06: a versão vigente ainda trazia o capital de 2023. Com o ponto da OceanPact, são 9 de 11.
- Nas outras classes, o motor está certo na maioria das vezes.
- Os 3 casos da BR_CVM_015369 de 2016-05 a 07 estavam no top 10 da primeira versão. Com a data corrigida, passaram para "aprovado depois de `a`", e o RAD confirma que ali a versão vigente traz o valor do motor (2,1×10¹⁴ ações, erro de escala na própria fonte). A correção da data acertou a classe deles.
- Nos 10 maiores casos com as classes corrigidas, a versão vigente traz o valor da versão posterior em todos os 10.
- A amostra é pequena. Ela dá a ordem de grandeza (cerca de 80% de acerto onde A2' se aplica), não uma taxa precisa.

### Opções de regra (iguais para todas as companhias)

**A1. Baixar do RAD a versão vigente e registrar o sha256.**
- É a única opção que dá o valor do documento que valia na data.
- Custo: 24.908 versões para cobrir tudo, ou 4.374 só onde a versão guardada difere da linha. Esse recorte exige olhar a versão posterior, mas só para decidir o que baixar.
- O valor usado continua sendo o do documento da data, então não há antecipação.
- A coleta segue o padrão já usado na D39/D48.

**A2. Usar a versão posterior guardada, com marca.**
- Muda 6.592 linhas.
- Em 3.489 delas o capital foi aprovado depois de `a`: a regra anteciparia um aumento que ainda não existia. O documento seguinte confirma o motor em 1.704 e a regra em 1.077.
- **Não serve como regra geral.**

**A2'. Usar a versão posterior, com marca, só quando a data de aprovação do capital que ela informa é anterior ou igual à entrega da versão vigente.**
- Muda 2.450 linhas de 279 empresas.
- Pelo documento seguinte, acerta 1.523 e erra 489.
- No RAD, a versão vigente traz o valor da versão posterior em 8 de 10 casos sorteados nessa classe e em 10 de 10 entre os maiores casos. Com a OceanPact, são 19 de 21.

**A3. NA com causa.**
- No sentido estrito (a versão vigente não está nos dados abertos), apagaria 45.764 linhas, 76% das mensais. Não é viável.
- Restrita às linhas em que a versão posterior difere, exigiria saber o futuro para escolher quais apagar.

**ITR/DFP (161 linhas).**
- A mesma regra A1 vale para as versões 1 dos ITR/DFP. A1 não pode ser medida sem a coleta; os 35 pontos baixados aqui são a única medida direta.
- Usar a versão posterior acerta 26 e erra 9 pelo documento seguinte, nas 45 linhas materiais.

### Os 10 maiores casos na classe em que A2' se aplica

Os 10 maiores estão em `A_fre_top10.csv`, ordenados pela diferença absoluta de valor de mercado.

Em todos eles, a versão vigente baixada do RAD traz o valor da versão posterior. Os casos são:
- BR_CVM_015369 em 2016-10: 2,1×10¹⁴ ações na linha e 3,7×10¹⁴ na versão vigente. Os dois lados estão fora de escala na própria fonte.
- Gol (019569) em 2025-06: a linha tem 2,9×10⁹ ações. A versão vigente (149498) já traz 8,2×10¹², a quantidade que o preparo anterior tratou como real.
- BR_CVM_025500 em 2021-02 a 04: a linha tem 1,8×10¹⁰ e a versão vigente 9,1×10⁷.
- BR_CVM_025585 (2026-03), BR_CVM_025186 (2022-08 a 10) e BR_CVM_022349 (2024-11): a linha é cerca de 10 vezes a versão vigente. É o padrão do ITR com quantidade multiplicada por 10, que a regra ITR×FRE do preparo anterior também trata.

A regra A2' herda o erro de escala da versão posterior quando ele existe. Ela não substitui o controle ITR×FRE.

## B. Um documento de referência antiga, entregue depois, derruba o documento mais novo

### Mecanismo

A triagem do e02 compara cada documento com os vizinhos na ordem `ORDEM_DOCS = (company_id, especie, data_pub, data_ref, …)` (linha 35), isto é, pela data de entrega.

Um FRE entregue em 23/10, com referência 23/10, fica entre dois ITR:
- o anterior, de referência 30/06;
- o seguinte, de referência 30/09, entregue em 13/11.

Se o FRE difere mais de 5 vezes dos dois e os dois concordam entre si, o FRE é descartado com evidência `posterior`. Foi o caso da PDG em 2026-11.

O `escolher` do e04 já prefere a referência mais recente (menor distância até `d`, e a referência anterior a `d` desempata). O problema não está na escolha: o documento mais novo já foi retirado antes dela, na triagem.

### Tamanho e efeito da regra "triagem ordenada pela referência"

- **Documentos.** Com a triagem ordenada por `data_ref_efetiva` (depois entrega), o estado de descarte muda em 1.380 pares (documento, data): 1.344 deixam de ser descartados e 36 passam a ser descartados. Estão em `B_descartes_que_mudam.csv`.
- **Âncoras.** Ela só muda em 30 linhas de 11 empresas, 31 pares (linha, espécie), 23 deles materiais. As contagens abaixo são em pares:
  - em 27, a regra passa a usar uma referência mais nova;
  - em 4, uma referência igual ou mais antiga. É o efeito colateral dos 36 novos descartes, por exemplo BR_CVM_080152 em 2024-09.
- **Documento seguinte:** confirma a regra em 7 linhas e o motor em 10; diverge de ambos em 6; não distingue em 7; há 1 sem seguinte (PDG 2026-11, último mês da base).

**A ordem por referência sozinha erra tanto quanto acerta.** As 10 linhas em que o documento seguinte confirma o motor são de 3 companhias: BR_CVM_012572, 018597 e 020648. Elas têm o mesmo formato da PDG: um FRE mais novo contra um ITR de referência anterior. A diferença é que ali o FRE estava errado.

### Critério que separa: a data de aprovação do capital no FRE

O critério está em `B_discriminador_aprovacao.csv`. A pergunta é se o capital que o FRE informa foi aprovado depois da referência do outro documento.

| Linhas materiais | Seguinte confirma a regra | Seguinte confirma o motor | Diverge / sem seguinte |
|---|---|---|---|
| Aprovação depois da referência do outro (capital novo) | 1 (BR_CVM_025275 2024-04) | 0 | 1 sem seguinte (PDG 2026-11) |
| Aprovação antes da referência do outro (mesmo capital, um dos dois com erro de unidade) | 3 | 10 | 3 |
| Os dois documentos são ITR/DFP (sem FRE) | 3 | 0 | 3 |

**B2.** Na triagem, que continua ordenada pela entrega, o vizinho **seguinte** de um FRE não conta quando a referência dele é anterior à data de aprovação do capital que o próprio FRE informa. Nesse caso o FRE é julgado só contra o vizinho anterior, pela regra de vizinho único (desvio maior que 50 vezes). O FRE traz um capital que não existia na referência daquele vizinho, então a divergência não é sinal de erro. Rodei B2 como terceira variante da triagem em toda a história:
- 33 pares (documento, data) deixam de ser descartados, e nenhum passa a ser descartado.
- A âncora muda em 5 linhas de 2 empresas, e só 2 com diferença material: a PDG em 2026-11 e a BR_CVM_025275 em 2024-04. Nas outras 3 (BR_CVM_025275 de 2024-05 a 07), a quantidade é igual.
- Documento seguinte: confirma em 1 linha (BR_CVM_025275 2024-04), não distingue em 3 e falta em 1 (PDG, último mês). Nenhum o contradiz.
- Os casos estão em `B2_casos.csv` e `B2_top10.csv`.

Quando a aprovação é anterior, a divergência entre FRE e ITR é de unidade, e esse caso pertence à regra ITR×FRE do preparo anterior, não a esta.

### Os 10 maiores casos

Estão em `B_top10.csv`. Os três primeiros são da BR_CVM_027057 em 2024-08 a 10: a triagem por referência troca o ITR 1T24 v2 (1,96×10⁹ ações) pelo ITR 2T24 (1,34×10⁸), e o ITR 3T24 confirma o segundo. É um caso entre dois ITR, que o critério B2 não cobre.

## C. Achado lateral: FRE de ano antigo reapresentado depois de um FRE de ano mais novo

Na Gafisa, depois do FRE 2026 v1 (29/05/2026) foram entregues:
- o FRE **2022** v14 (159078, em 12/06/2026, com 60,4 milhões de ON);
- o FRE **2023** v28 (160991, em 19/08, com 89,4 milhões);
- o FRE **2025** v25 (161015, em 21/08, com 24,5 milhões).

O motor data o FRE pela entrega, então cada reapresentação vira "o documento mais recente".

- No índice de versões, 137 das 44.988 versões são desse tipo.
- 424 linhas de 63 empresas usam uma delas como âncora.
- Só 33 linhas diferem materialmente da alternativa.

A regra "FRE de ano antigo não conta" erra mais do que acerta:
- o documento seguinte confirma a regra em 12 casos (espécie × mês) e o motor em 27;
- em 136 não há alternativa.

O motivo é que, sem esse FRE, a escolha recua para documentos mais velhos. Na Gol em 2018, por exemplo, recua para o FRE de 2016.

Não proponho regra para C. O caso da Gafisa 2026-10 se resolve pela versão vigente do FRE 2026 (161294, item A).

## Cruzamento com as 361 linhas do `erro_provado.csv`

Uma linha só conta como resolvida se cumprir duas condições:
- o `me_documental` da 2.24 casa com o `antes` do registro (2%);
- o valor com a regra casa com o `depois` (2%).

| Regra | Linhas do registro atingidas | `antes` casa com a 2.24 | Resolvidas sozinhas |
|---|---|---|---|
| A2 (versão posterior do FRE, geral) | 257 | 252 | 116 |
| … das quais na classe de A2' (aprovado até a vigente) | | | 83 |
| … aprovado entre a vigente e `a` | | | 5 |
| … aprovado depois de `a` (antecipação) | | | 20 |
| … sem data / sem versão posterior para a ON | | | 8 |
| A, ITR/DFP versão posterior | 6 | 6 | 3 |
| B (triagem por referência) | 1 | 1 | 1 (PDG 2026-11) |
| B2 (aprovação depois da referência do seguinte) | 1 | 1 | 1 (PDG 2026-11) |
| A3 estrita (NA onde a versão vigente não está nos dados abertos) | 257 apagadas | | 0 |
| A1 (coleta no RAD) | não medível sem a coleta | | |
| C (FRE de ano antigo não conta) | 4 | 4 | 0 |

- **Regras recomendadas:** A2' e B2 juntas resolvem 84 linhas distintas do registro.
- **Teto:** contando também A2 geral e a versão posterior do ITR, são 117. É um teto, porque inclui as 20 linhas de antecipação de A2 geral.
- **Casos conhecidos da curadoria do mês novo:**
  - a OceanPact 2026-10 se resolve em A2', com o capital aprovado em 16/09, antes da v6 de 28/09;
  - a Gafisa 2026-10 se resolve em A, na classe "aprovado entre a vigente e `a`";
  - a PDG 2026-11 se resolve em B2.
- **Sobreposição com a regra ITR×FRE do preparo anterior:**
  - das 9 linhas do registro que aquela regra resolve, 4 também se resolvem por A2': BR_CVM_027707 de 2025-11 a 2026-02;
  - a BR_CVM_020451 2016-12 se resolve por A2'; a regra ITR×FRE dispara nela, mas não chega ao `depois` com 1%.

## Arquivos

- `resumo.json`: todas as contagens.
- `A_fre_casos_materiais.csv` (6.592 linhas) e `A_fre_top10.csv`. A lista completa das 45.764 linhas não foi gravada; o script a refaz.
- `A_itr_casos.csv` e `A_itr_top10.csv`.
- `B_casos.csv`, `B_top10.csv`, `B2_casos.csv`, `B2_top10.csv`, `B_descartes_que_mudam.csv` e `B_discriminador_aprovacao.csv`.
- `C_casos.csv` e `C_top10.csv`.
- `erro_provado_x_mecanismos.csv`.
- `amostra_rad.csv` e `amostra_rad_resultado.csv`. As versões baixadas ficam em `C:/motor_execucoes/mecanismos_rad_20261207` e `C:/motor_execucoes/mecanismos_rad_top10_20261207`. Os registros de download estão copiados aqui como `registro_download_rad.json` e `registro_download_rad_top10.json`, com o sha256 de cada pacote. Os pacotes não estão no git.

## Decisões que ficam com o pesquisador

1. **Mecanismo A:**
   - coletar as versões vigentes no RAD (A1: 4.374 versões nas linhas materiais, ou 24.908 para cobrir tudo); ou
   - adotar A2' com marca, como provisório até a coleta; ou
   - as duas coisas.
2. **Mecanismo B:** adotar B2 (2 linhas). A ordem por referência, sozinha, não é recomendada.
3. **Mecanismo C:** nenhuma regra. Fica registrado como peculiaridade da CVM: um FRE de ano antigo pode ser reapresentado depois de um mais novo.
