# Parte P4: as linhas da trava em que a classe mais líquida não negociou no mês (caso b2)

Data: 10/12/2026. Só medição. Nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público. Nenhum arquivo foi baixado: os documentos são os FRE dos dados abertos da CVM e os eventos da B3 que já estavam na máquina. Autorização do pesquisador: "pode" (chat do projeto, 10/12/2026 20:23 UTC), para a frente "criar uma regra para as linhas da trava em que a classe mais líquida não negociou no mês".

## O mecanismo, em palavras simples

Quando uma classe quase não negocia, o motor dá a ela o preço da classe mais líquida da companhia. Se a linha sobe mais de 20% ou cai mais de 50% por causa dessa troca, ela fica parada na **trava** até alguém conferir com documento.

Na conferência O, as linhas b2 ficaram fora de qualquer liberação. Nelas, a própria classe mais líquida não negociou no mês. O preço de referência é então o último negócio dela, que pode ser de um ou mais meses antes.

A pergunta desta parte é que regra, igual para todas as companhias, decide essas linhas.

## O que foi feito

1. **Medição** (`p4_1_medir.py.txt`). Usei o código do master público b0479c48, depois do PR 39, exportado em `motor_p4/`.
   - As cotações são as de 2009 a 2026 com o ESPECI, o mesmo parquet da P1.
   - Mediram-se as duas tabelas, v15.3 e FF3 2.24 bruta, e rodou-se `decisoes` com as 150 linhas conferidas do master.
   - As classes medidas saíram idênticas às da P1: o `medir` não mudou desde lá.
   - Rodou por `python -m marketdata conferir --esperar --teto 4`, com pico de 1,33 GB.
   - Trava: 71 linhas na v15.3 e 73 na FF3 2.24 bruta, os mesmos números da P1.
   - Linhas b2 (a classe que a regra mede como mais líquida tem zero dias com negócio no mês): **21 nas duas tabelas**, com os mesmos números nas duas.
2. **Documentos** (`p4_2_documentos.py.txt` e `p4_3_ver_fre.py.txt`).
   - FRE dos dados abertos, de 2010 a 2026, lidos de `C:/motor_execucoes/ff3_v2_24_insumos_20261207/fre`. O sha256 de cada zip está em `documentos_b2.json`. Usei:
     - 18.1, os direitos de cada classe;
     - 17.1, o capital integralizado por espécie e por classe;
     - 17.3, grupamento, desdobramento e bonificação, com a data de aprovação.
   - Eventos da B3, de `eventos_b3_20261207_cortado`.
   - Os dados abertos só trazem o detalhe da última versão de cada FRE, e de 2024 em diante não trazem as tabelas de direitos nem as de eventos.
3. **Quadro** (`p4_4_quadro.py.txt`). A leitura de cada documento está escrita no script, linha por linha, com o FRE, a versão e o trecho. O script confere que cada FRE citado é da companhia.

## As 21 linhas

- **4 já estão no erro provado do master:** 000094 em 2016-12 e 014451 em 2015-12, 2016-01 e 2016-04. O motor não aplica a liquidez a uma linha já decidida, então nenhuma regra desta parte as alcança.
- **Sobram 17 linhas:** as 16 que a O3 e a O4 deixaram no subgrupo b2, mais **012262 em 2010-11**, que é uma das 6 linhas novas de 2010 da P1. As outras 5 linhas novas de 2010 não são b2.

| linha | troca | refer. (último negócio) | meses | evento | quantidade × documento | regra (b) |
|---|---:|---|---:|---|---|---|
| 000094 2017-05 | +21,1% | PN 15,90 (20/04) | 1 | não | confere (FRE 64708 v5) | sai |
| 003182 2014-02 | −53,2% | PN 5,01 (03/01) | 1 | não | confere (FRE 26875 v3) | sai |
| 003182 2014-04 | −53,3% | PN 5,00 (31/03) | 1 | não | confere (FRE 38289 v3) | sai |
| 007544 2026-07 | −60,4% | PN 1,65 (02/06) | 1 | não | confere (FRE 116205 v1) | sai |
| 007544 2026-08 | −60,4% | PN 1,65 (02/06) | 2 | não | ITR em milhares (efeito < 0,01%) | fica |
| 008605 2016-05 | −59,0% | PN 0,98 (27/04) | 1 | **sim, no FRE** | base anterior ao grupamento | sai |
| 008605 2016-06 | −59,0% | PN 0,98 (27/04) | 2 | **sim, no FRE** | base anterior ao grupamento | fica |
| 012262 2010-11 | +24,6% | PN 1,85 (06/10) | 1 | não | confere (FRE 2803 v1) | sai |
| 013854 2022-11 | −56,9% | PNA 10,21 (10/10) | 1 | não | confere (FRE 115505 v1) | sai |
| 013854 2023-04 | −62,8% | PNA 6,82 (31/03) | 1 | não | confere | sai |
| 013854 2023-05 | −62,8% | PNA 6,82 (31/03) | 2 | não | confere | fica |
| 013854 2023-08 | +47,1% | ON 30,05 (19/06) | 2 | não | confere | fica |
| 014362 2012-11 | +20,1% | PNA 30,21 (19/10) | 1 | não | confere (FRE 16399 v10) | sai |
| 014451 2016-05 | +35,1% | PNA 28,12 (22/03) | 2 | não | discordante, 9 ações (O4) | fica |
| 014605 2017-06 | +43,4% | ON 15,80 (23/05) | 1 | não | **desmentida (FRE 74949 v13)** | sai |
| 014605 2017-07 | +43,4% | ON 15,80 (23/05) | 2 | não | **desmentida (FRE 74949 v13)** | fica |
| 020648 2012-08 | +54,5% | PN 3,29 (08/06) | 2 | não | confere (FRE 16698 v5) | fica |

O detalhe por classe está em `linhas_b2_detalhe.csv`:

- o preço próprio e a data do último negócio;
- quantos meses a classe negociou;
- o preço e a data da referência;
- os pregões com marcador de evento;
- o valor com a troca.

O quadro com os documentos está em `quadro_b2.csv`.

**Direitos.** Em nenhuma das 10 companhias o FRE dá a uma classe um múltiplo do dividendo da outra.

- Há prioridades e dividendos 10% maiores.
- Na 013854, o FRE só diz "Sim", e a prova vem do estatuto lido na O4.

## As três regras

| | (a) como hoje | (b) referência do mês anterior, sem evento | (c) sem troca, preço próprio |
|---|---:|---:|---:|
| linhas que saem da trava | 0 | **10** | 17 |
| linhas cujo valor muda | 0 | 10 (de −60% a +43%) | 0 |
| linhas que ficam na trava | 17 | 7 (referência de 2 meses) | 0 |
| desmentidas pelo documento | 2 | **2** | 2 |

- **(a)** As 17 seguem paradas com o valor de hoje. O documento desmente as duas da 014605, pela quantidade, e isso valeria para qualquer regra.
- **(b)** Liberaria 10 linhas, com a troca. Duas delas o documento desmente:
  - **008605 em 2016-05.** O FRE 62235 v4 (17.3) mostra um grupamento de 30 para 1 aprovado em 27/04/2016, no mesmo dia do último negócio da PN.
    - A B3 ficou sem negócio de 28/04 a 05/07/2016 e voltou a R$ 21 (0,70 × 30). Como não houve pregão, o ESPECI não traz o marcador EG.
    - Pela própria condição da regra (b), sem evento entre as datas, a linha deveria ficar. Medida só pela B3, ela sai.
    - O valor da troca fica coerente, porque preço e quantidade da linha estão os dois na base de antes. Mesmo assim, a regra liberaria a linha sem cumprir a condição dela.
  - **014605 em 2017-06.** O preço não é o problema: a quantidade está errada.
    - O FRE 74949 v13 dá 73.478.111 ON e 139.432.535 PN desde o aumento homologado em 24/11/2016.
    - A linha segue com 58.782.489 e 111.546.028. É o mesmo documento do erro provado de 2016-11 a 2017-02.
- **(c)** Liberaria as 17 com o valor de hoje. O documento não desmente nenhum preço, mas desmente as mesmas duas quantidades da 014605.
  - Em 12 das 17 linhas, o documento prova a mesma base por ação: direito sem múltiplo, quantidade conferida e nenhum evento.
  - Nessas 12, a regra aprovada em 08/12 manda a classe com menos de 9 meses de negócio ao preço da mais líquida. A regra (c) faria o contrário.
  - Exemplos: na 003182, a ON fica a 11,00 contra a PN a 5,01, com a PN tendo dividendo 10% maior; na 013854, a ON fica a 37,50 contra a PNA a 10,21, com participação igual.

**Para o pesquisador decidir.** Com o documento, a regra (b) erra 1 das 10 linhas que libera (008605 2016-05), além da quantidade da 014605, que é outro defeito. A forma de evitar esse erro, igual para todas, é exigir que a condição "sem evento" seja conferida também no 17.3 do FRE e nos eventos da B3, não só no ESPECI. Com isso, a (b) liberaria 9 linhas, e a 008605 em 2016-05 ficaria com as outras 7.

## Achado fora da pergunta: 014605 de 2017-03 a 2018-02

O FRE 74949 v13 desmente a quantidade da 014605 em 2017-06 e 2017-07, e também nos outros meses até 2018-02.

- Na FF3 2.24 bruta, de 2017-03 a 2018-02 a linha mantém 58.782.489 ON e 111.546.028 PN.
- A quantidade nova só aparece em 2018-03.
- O erro provado do master cobre só de 2016-11 a 2017-02.

São 12 meses a mais, com o mesmo documento, todos com correção de cerca de +25%. Não propus as linhas aqui: isso pede a mesma leitura da conferência O.

## Arquivos

- `quadro_b2.csv`: as 21 linhas, com o documento, o FRE (id, versão, entrega e link) e o veredito de cada regra.
- `linhas_b2_detalhe.csv`: uma linha por classe que troca. É o detalhe da FF3 2.24 bruta, igual ao da v15.3.
- `p4_1_resultado.json`: a trava e as linhas b2 das duas tabelas.
- `p4_resumo.json`: as contagens das três regras.
- `documentos_b2.json`: as versões do FRE, os direitos, o capital e os eventos das 10 companhias, com o sha256 dos zips.
- `fre_por_linha_b2.json`: o FRE com detalhe mais próximo de cada linha.
- Os scripts estão em `../scripts/p4_*.py.txt`.
