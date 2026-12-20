# Parte E5q: DFP de 31/12 sem a quantidade de ações, 2010 a 2019

Levantamento só por consulta, em 20/12/2026, sobre o pacote da E5p (`ff3_pacote_v2_25_e5p`) e as 452 companhias do universo. Nada foi baixado nem apagado, e nada entrou na base.

## Resultado

1. **Faltam 2.010 pares de companhia e ano** (376 companhias) que têm DFP na CVM e linha na capitalização, mas não têm a quantidade de ações na entrada do e02. Outros 194 faltam e não têm linha que os use.
2. **A causa é uma só.** Os arquivos de dados abertos da CVM de 2010 a 2019 não têm a tabela de composição do capital; ela começa em 2020. As 878 DFP que a base já tem vieram de coletas do documento completo (ENET), feitas antes e só para parte das companhias.
3. **99 dos 2.010 já estão no PC**, em pacotes baixados para outras conferências, e trazem a composição. Nenhum é das linhas NA.
4. **Para as linhas NA bastam 10 documentos**, cerca de 60 MB. Eles cobrem 22 das 30 linhas da E5p e 126 dos 142 meses da E5o, mais os 11 dezembros.
5. **Para tudo**, são 1.917 documentos e 15 GB (só a primeira versão de cada DFP) ou 2.715 e 20 GB (todas as versões).

**Correção da E5p:** lá escrevi que faltava a DFP de 25 a 38 companhias por ano. Esse número só conta quem tem tesouraria no ITR de setembro. O total é de 162 a 308 por ano.

## Por ano

Pares de companhia e ano com linha na capitalização que pode usar a posição (de dezembro do ano a dezembro do seguinte).

| ano | já tem | (b) falta a quantidade | (a) sem DFP nos dados abertos | versões em (b) |
|---|---|---|---|---|
| 2010 | 2 | 308 | 5 | 580 |
| 2011 | 86 | 219 | 7 | 330 |
| 2012 | 95 | 205 | 5 | 293 |
| 2013 | 106 | 187 | 3 | 254 |
| 2014 | 90 | 196 | 9 | 255 |
| 2015 | 93 | 185 | 8 | 227 |
| 2016 | 97 | 184 | 2 | 235 |
| 2017 | 98 | 177 | 2 | 233 |
| 2018 | 107 | 162 | 7 | 202 |
| 2019 | 104 | 187 | 2 | 230 |
| **total** | **878** | **2.010** | **50** | **2.839** |

Há ainda um par incompleto: 022055 em 2018, com as emitidas e sem a tesouraria da ON.

## (a) Documento ausente dos dados abertos: 50

São 46 companhias e 207 linhas mensais. Em 36 casos há ITR no ano e falta a DFP; nos outros 14, não. Em 2010 isso não diz nada, porque o índice de ITR começa em 2011. Em vários a companhia tem poucas linhas depois de dezembro, o que sugere que saiu da bolsa antes da entrega; não conferi caso a caso. Se o documento existe no RAD, só uma busca por companhia mostra. Lista em `saidas/a_ausentes.csv`.

À parte, 57 pares de 10 companhias têm o exercício terminado em outra data (a Cosan, 019836, e a São Martinho, 020516, por exemplo, em 31/03). Não são faltas de 31/12.

## (b) Documento presente sem a composição: 2.010

O índice dos dados abertos traz o número, a versão e a data de entrega de cada um. Lista por documento, com o tamanho estimado, em `saidas/documentos_a_buscar.csv`.

## (c) O que o RAD já baixado traz

Das DFP do grupo b, 134 documentos têm cópia no PC. Abri os que estão no disco com o mesmo leitor do e02:

| conteúdo | documentos |
|---|---|
| com a composição completa (emitidas e tesouraria, ON e PN) | 126 |
| só as demonstrações, sem o quadro de capital | 3 |
| só na nuvem, não abertos | 5 |

Dos 126, 49 são da coleta de primeiras versões do RAD e 77 de outras pastas. Somam 101 pares de companhia e ano, 99 com linha na capitalização; em 57 dos 101 estão todas as versões. Os trechos do RAD que a cadeia já lê (50 DFP) não cobrem nenhum par do grupo b. Lista em `saidas/c_ja_no_pc.csv`.

Procurei por nome de arquivo e de pasta no projeto e em `C:/motor_execucoes`. Um documento guardado com outro nome não aparece, e 231 pastas de testes negaram o acesso.

## Linhas NA

| | linhas | DFP já entregue na data e faltando | DFP só entregue depois | sem DFP nessa data no índice | DFP já na base |
|---|---|---|---|---|---|
| E5p, 25 meses | 25 | 17 | 1 | 7 | 0 |
| E5p, 5 dezembros | 5 | 5 | 0 | 0 | 0 |
| E5o, 142 meses | 142 | 126 | 0 | 11 | 5 |
| E5o, 11 dezembros | 11 | 11 | 0 | 0 | 0 |

Os 10 documentos, com a versão vigente na data de cada linha:

| companhia | posição | documento (versão, entrega) | linhas da E5p | linhas da E5o |
|---|---|---|---|---|
| 006173 Taurus | 31/12/2013 | 35957 (v3, 31/03/2014) | 2 meses, 1 dezembro | 9 meses |
| 011312 Oi | 31/12/2013 | 34636 (v1, 19/02/2014) | 3 meses, 1 dezembro | |
| 014460 Cyrela | 31/12/2012 | 25161 (v1, 21/03/2013) | 3 meses, 1 dezembro | |
| 020265 Brookfield | 31/12/2010 | 5891 (v1, 29/03/2011) | 5 meses, 1 dezembro | 9 meses, 1 dezembro |
| 020842 Magnesita | 31/12/2015 | 53954 (v1, 09/03/2016) | 2 meses, 1 dezembro | |
| 020931 Minerva | 31/12/2010 | 5365 (v3), 6769 (v4) e 8800 (v8), de 21/03 a 30/05/2011 | 2 meses | 1 dezembro |
| 021393 Celgpar | 31/12/2010 | 8617 (v2) e 9688 (v3), de 27/05 e 13/06/2011 | | 108 meses, 9 dezembros |

- **Quase tudo é Celgpar:** 108 dos 126 meses e 9 dos 11 dezembros da E5o. Sem ela, os documentos alcançam 18 meses e 2 dezembros, além das 22 linhas da E5p.
- **Efeito não medido:** com a DFP na entrada, a posição dela passa a valer também para outras linhas das mesmas companhias, não só para as que hoje são NA.
- **Não há garantia de valor.** A DFP só resolve a linha se trouxer uma quantidade possível. Na Celgpar, que responde por 108 dos 126 meses, o FRE põe em tesouraria todas as ações emitidas; não sei o que a DFP diz.
- **Sem solução por aqui:** 020974 (3 meses, posição de 31/12/2008), 021180 (10 meses, 31/12/2009) e 020141 (5 meses, 31/12/2009). O índice dos dados abertos começa em 2010. O 020931 de 02/2011 também fica NA, porque a DFP só foi entregue em 04/03/2011.
- **DFP já na base (5 meses):** 012653 e 024112. São os do mesmo saldo na outra espécie, e a causa não é falta de DFP.

## Fonte e tamanho do que falta

Fonte: RAD/ENET da CVM, um pacote por número de documento. O número é o mesmo do índice dos dados abertos (confere nos 126 já abertos). O tamanho é estimado pela média dos 1.033 pacotes de DFP de 2011 a 2019 já baixados do ENET e do RAD, por ano (de 6,9 a 10,3 MB). Para 2010 a amostra é de só 4 pacotes, com 5,0 MB de média.

| opção | documentos | pares | tamanho |
|---|---|---|---|
| só as linhas NA | 10 | 7 | 0,06 GB |
| primeira versão de cada DFP | 1.917 | 1.917 | 14,8 GB |
| primeira e última | 2.523 | 1.952 | 19,2 GB |
| todas as versões | 2.715 | 1.953 | 20,4 GB |

Já descontei os 126 que estão no PC. Só a primeira versão não basta para as linhas NA: em 006173, 020931 e 021393 a versão vigente é outra.

- **Tempo:** nas coletas anteriores do RAD a mediana foi de 6 e de 26 segundos por documento. Para todas as versões, isso dá de 5 a 20 horas, sem contar falhas.
- **Disco:** há 27 GB livres. O que a cadeia lê é só o trecho, com cerca de 0,1 MB por documento, mas guardar os pacotes inteiros deixaria o disco quase cheio. Apagar cada pacote depois de extrair e conferir o trecho, como na coleta do FRE, precisa de autorização.

## Arquivos

`scripts/`: `e5q_faltantes.py` (a grade e as linhas NA), `e5q_conteudo.py` (o que já está no PC) e `e5q_volume.py` (o volume). `e5q_nomes_no_disco.py` lista os nomes de arquivo que os outros usam. Todos rodaram direto, com `python -I`, fora do `conferir`. `saidas/`: `grade_companhia_ano.csv.gz` tem os 4.520 pares com a situação de cada um; `linhas_na.csv`, uma linha por espécie.
