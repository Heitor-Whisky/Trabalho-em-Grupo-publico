# Parte P7: 008605 (Metalgráfica Iguaçu) e o grupamento de 27/04/2016

Data: 10/12/2026 (noite, BRT). Pedido: `pc/pedidos_008605/PEDIDO_P7.md` (tópico "Destravar a 008605 presa pelo grupamento").
Só leitura, proposta e validação. Nada foi gravado em `data/live`, em `vivo_rodada4` nem no repositório público, e nenhum arquivo foi baixado.
Nada pediu ao RAD: as versões 1 a 3 do FRE ref 2016 vêm dos trechos que a coleta já tinha gravado em `C:/motor_execucoes/fre_versoes_rad_20261207/trechos`.
O sha256 de cada trecho foi conferido contra `trechos.csv`. Código: master público c6e9c0c1 (`motor_p6m`), só leitura.
Tudo rodou por `python -m marketdata conferir --esperar --teto 4`, com pico de 0,48 GB.

## Resumo

1. **A quantidade nova estava em documento entregue antes de cada linha.**
   - FRE ref 2016 v1 (RAD 56855, entregue em 25/05/2016):
     - o 17.3 traz o grupamento de 27/04/2016, de 2.083.440 ON e 4.166.880 PN para 69.448 e 138.896, com o fator 30 nas duas classes;
     - o quadro do capital traz 69.448/138.896 em 27/04/2016, mas com o código de tipo 4;
     - o integralizado (tipo 3) dessa versão ainda mostra 2.083.440/4.166.880, de 29/04/2015.
   - FRE v2 (60109, 20/10/2016) é a primeira versão com o integralizado novo: 69.448/138.896 em 27/04 e 80.448/160.896 em 14/10/2016. A v3 (61611, 26/12/2016) e a v4 (62235, 01/02/2017, nos dados abertos) dizem o mesmo.
2. **Proposta de 7 linhas no erro provado**, de 2016-07 a 2017-01, em `erro_provado_proposto_p7.csv`, camada `conferencia_p7_20261211`.
   - O leitor aceita a proposta sozinha (7) e somada ao registro do master (412 + 7 = 419).
   - `erro_provado_base_inteira` aplica as 7 nas duas tabelas, sem divergência nova. As 3 da v15.3 e as 4 da 2.24 já existiam no master.
   - O valor aplicado confere com o depois.
   - Efeito na trava: nenhum. Nenhuma das 7 linhas estava na trava, nenhuma sai e nenhuma entra. A trava do master fica em 43 linhas (v15.3) e 45 (2.24 bruta), com o registro do master como decidido. Sem registro são 63 e 65, as da P4c.
3. **A premissa do item 3 não vale no mercado fracionário.**
   - O lote padrão (mercado 010) não negociou de 28/04 a 05/07/2016.
   - O fracionário (020) negociou a MTIG4F desde 28/04, com ESPECI `PN  EG` e preços de 17 a 25, e a MTIG3F a 144 em 17/05 e a 135 em 09/06. São preços de depois do grupamento.
   - Com isso, a variante do b2 não tira a 2016-05 da trava em nenhuma leitura estrita: o critério e (quantidade conferida com o documento) também falha.
4. **Os 91.418.464 ON da 2022-12 `dezembro_formacao` estão no documento.**
   - Estão na composição do capital do DFP 2022 v2 (126106). Não é erro de leitura.
   - O FRE 2022 v11 diz outra coisa: 122.190.540 ON integralizadas.
   - O que infla a linha é o preço. A ON não negociou e a linha usa o preço da PN (23,00) para os 91 mi de ON, quando a emissão de 06/09/2022 foi a R$ 1,09 por ação.
   - O registro do erro provado não alcança linhas `dezembro_formacao`.

## Item 1: qual documento trazia a quantidade nova em cada mês

| mês da linha | FRE ref 2016 mais recente entregue até o fim do mês | quantidade que ele dá | quantidade da linha |
|---|---|---|---|
| 2016-05, 2016-06 | v1 (56855, 25/05/2016) | 69.448 / 138.896 (17.3; capital com código 4) | 2.083.440 / 4.166.880 |
| 2016-07 a 2016-09 | v1 | 69.448 / 138.896 | 2.083.440 / 4.166.880 |
| 2016-10, 2016-11 | v2 (60109, 20/10/2016) | 80.448 / 160.896 (integralizado em 14/10/2016) | 2.083.440 / 4.166.880 |
| 2016-12, 2017-01 | v3 (61611, 26/12/2016) | 80.448 / 160.896 | 2.083.440 / 4.166.880 |
| 2017-02 em diante | v4 (62235, 01/02/2017) | 80.448 / 160.896 | 80.448 / 160.896 (certo) |

**O que não está nos dados abertos**
- Os zips ITR 2016 e DFP 2016 não têm o arquivo `composicao_capital`; ele só aparece a partir de anos posteriores.
- O capital social realizado (BPP, conta 2.03.01) corrobora as datas:
  - 48.319.313 no 1T16, no 2T16 e no 3T16 (30/09, antes do aumento);
  - 32.702.582 no DFP 2016, que é 48.319.313 + 25.032.810 do aumento − 40.649.541 da redução por absorção de prejuízos de 21/12/2016.
- O IPE 2016 (`docs_ipe_2016.csv`) só dá o índice; as atas estão no RAD e não foram lidas. O índice mostra:
  - fato relevante do grupamento em 15/03/2016;
  - AGO/E de 27/04/2016 com "Grupamento de Ações" (ata entregue em 29/04);
  - aviso de 16/04/2016;
  - RCA de 14/10/2016, "Aumento do capital social por subscrição privada, no limite do capital autorizado";
  - avisos de subscrição/prioridade e de sobras de 21/11 e 30/11/2016.
- O prazo de ajuste do grupamento e a ata de homologação do aumento ficam sem leitura.
- Para 2016-10 sigo o pedido e o FRE v2, que dá o integralizado em 14/10/2016. Os avisos de novembro não mudam o total emitido, porque a controladora integralizou com crédito; a homologação não está provada nos dados abertos.

## Item 2: antes e depois (`quadro_p7.csv`)

O depois troca a quantidade das duas classes e mantém o preço de cada classe na linha. A linha não tem p_ON, então a ON usa me_ON/q_ON, que é o preço da PN.

| mês | FRE do mês | antes (v15.3 = 2.24) | depois | variação |
|---|---|---|---|---|
| 2016-07 | v1 | 178.134.120 | 5.937.804 | −96,7% |
| 2016-08 | v1 | 181.259.280 | 6.041.976 | −96,7% |
| 2016-09 | v1 | 181.259.280 | 6.041.976 | −96,7% |
| 2016-10 | v2 | 205.385.515,20 | 7.930.563,84 | −96,1% |
| 2016-11 | v2 | 251.887.896 | 9.726.163,20 | −96,1% |
| 2016-12 | v3 | 218.823.703,20 | 8.449.453,44 | −96,1% |
| 2017-01 | v3 | 212.510.880 | 8.205.696 | −96,1% |

**Conferências cruzadas (asserts no script)**
- 2016-07 = 208.344 × 28,50 = 5.937.804.
- A 2016-12 mensal corrigida (8.449.453,44) é igual à linha `dezembro_formacao` 2016-12 que já existe nas duas tabelas, que já usava o FRE 62235.
- Nenhuma linha da 008605 está no registro do master.

**Campos `documento` e `sha256` de cada linha**
- Citam o zip do RAD da versão do mês (o `zip_sha256` da coleta), os trechos do capital e do 17.3, e `fre_cia_aberta_2016.zip`.
- O `sha256` traz só os hashes, na ordem que o `documento` diz, porque o leitor exige 64 hexadecimais separados por `|`.

## Item 3: 2016-05 e 2016-06, e a variante do b2 (`variante_b2_p7.csv`, `cotahist_2016_mtig.csv`)

**O que a COTAHIST 2016 mostra (FATCOT 1 em todo o ano)**
- 27/04/2016: a PN negociou no lote padrão (MTIG4, 41 negócios, último 0,98) e no fracionário (1,01), sem marcador. Esse negócio é de antes do grupamento, e 0,98 é a referência da trava, que lê o lote padrão.
- De 28/04 a 05/07/2016 não houve negócio no lote padrão.
- No fracionário houve 16 pregões até 30/06:
  - MTIG4F em 28/04, 29/04, 03/05 e 06/05, com ESPECI `PN  EG`, de 21,00 a 24,98;
  - depois, MTIG4F sem marcador, de 15,21 a 20,60;
  - MTIG3F a 144,00 em 17/05 e a 135,00 em 09/06.
- O lote padrão volta em 06/07/2016 a 21,00.
- Erratum da P4: o texto "sem marcador EG no ESPECI" (`quadro_b2.csv`, `evento_no_documento`) olhou só o lote padrão. Os quatro EG que a P4c contou são esses do fracionário.

**A variante, medida nas linhas b2 da trava de hoje (master c6e9c0c1, 158 conferidas, registro do master como decidido)**
- A única candidata é a 008605 2016-05, nas duas tabelas. É a única linha b2 de um mês cujo motivo era um evento no FRE. As conferidas só tiram linhas da trava, então as b2 de hoje estão dentro das 21 da P4.
- Condições:
  - (i) o mesmo fator nas classes: sim, 30 nas duas;
  - (ii) nenhum negócio depois do evento até o fim do mês: sim lendo só o lote padrão, não lendo todos os mercados;
  - (iii) a quantidade da linha é a de antes: sim.
- Outro critério que falha: e, porque a quantidade é desmentida pelo FRE v1, entregue em 25/05, dentro do mês.
- Resultado:
  - na leitura estrita, a variante não tira nenhuma linha em nenhuma das duas leituras da COTAHIST;
  - se a condição (iii) dispensar o critério e, a 2016-05 sai lendo só o lote padrão e fica lendo todos os mercados;
  - nenhuma linha entra.
- A 2016-06 continua presa pela referência de dois meses, que é a regra decidida.

**Ponto para o pesquisador (não decidido aqui)**
- No fim de maio já havia documento com a quantidade nova (FRE v1) e preços de depois do grupamento no fracionário.
- Há duas linhas coerentes para 2016-05 e 2016-06:
  - antes e antes: 2.083.440 ON e 4.166.880 PN a 0,98 (a troca da liquidez), 6,13 mi;
  - depois e depois: 69.448 ON e 138.896 PN com o preço do fracionário. Por exemplo, em 2016-05: ON 144,00 e PN 17,01, 12,36 mi; ou a PN nas duas classes, 3,54 mi.
- A tabela hoje mistura antes e antes com a ON de 01/04 (14,94 mi).
- Escolher a regra (usar ou não o fracionário quando o lote padrão para) é decisão do pesquisador, igual para todas as companhias.

## Item 4: 2022-12 `dezembro_formacao` (`cotahist_dfp2022_p7.json`)

- **DFP 2022**:
  - v1 (125424, 25/04/2023);
  - v2 (126106, 10/05/2023): composição do capital com 91.418.464 ON, 160.896 PN e tesouraria 0. Está no documento.
- **FRE ref 2022 v11** (126159, 10/05/2023, dados abertos):
  - aumento deliberado pelo conselho em 06/09/2022: 122.110.092 ON a R$ 1,09, total de 133,1 mi;
  - integralizado em 06/09/2022: 122.190.540 ON e 160.896 PN;
  - subscrito: 122.110.092 ON.
- **Trechos da coleta**: a v1 (115030) e a v4 (120698) mostram o integralizado em 80.448/160.896. A v6 (122271, 21/11/2022) mostra o subscrito de 122.110.092 ON e o integralizado ainda em 80.448.
- O DFP (91,4 mi de ON integralizadas em 31/12) e o FRE v11 (122,2 mi) não batem.
- A linha mensal de 2022-10 a 2022-12 (80.448 ON) é coerente com o FRE entregue até então (integralizado).
- **O que pesa é o preço**:
  - a ON não negociou e a linha usa 23,00 (PN) para 91.418.464 ON, o que dá me_ON de 2,10 bi;
  - a emissão saiu a 1,09 por ação, o que daria cerca de 99,6 mi nessas ações.
- **O registro do erro provado não alcança a linha**:
  - `erro_provado.csv` não tem a coluna `finalidade`;
  - `erro_provado_base_inteira` filtra `finalidade == "mensal"` e grava a correção com `finalidade` fixa em "mensal".
  - Corrigir a `dezembro_formacao` exige outra via ou uma mudança no código, a decidir.

## sha256 dos arquivos lidos

| arquivo | sha256 |
|---|---|
| `C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_2016.zip` | bfd0513d903cb3e5a43360dcb1673b3c9ac1f23396974726cca764df64d481cc |
| `C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_2017.zip` | cb90963d1e7d6b2416265eb7aa0a463b98d067ade096f47b724467184273b0ab |
| `baixados/itr/itr_cia_aberta_2016.zip` | 3c2954a0d7e2c4c1c6dec157134e959fd0dea0ba53001d4bab01d04727d67c21 |
| `baixados/dfp/dfp_cia_aberta_2016.zip` | 772f06a73c5fe80534b61365ea5d03f9d8fcce21b87823bd5c9d48699bcf71d5 |
| `baixados/ipe/ipe_cia_aberta_2016.zip` | b216fc82aa83206d8c7ded8f7841f1ca70572f0d2b10f0655971854ceab179d7 |
| `C:/motor_execucoes/cotahist_20261208/COTAHIST_A2016.ZIP` | ffc82a9b973cb5901e68dc11bea1bbc9bf0a2c46749e0efe5a7a89229bc0d81f |
| `ff3_v2_24_insumos_20261207/cvm/dfp/dfp_cia_aberta_2021.zip` | d8038ca5fb697c8427b55cd263f0b1cd91473d00ce7deb7e9d6024e13a138c0b |
| `ff3_v2_24_insumos_20261207/cvm/dfp/dfp_cia_aberta_2022.zip` | 6c5ffb6a07089a9bef1d90720b080d94ba30d4435bfb4384f325e5b477856dc7 |
| `ff3_v2_24_insumos_20261207/cvm/dfp/dfp_cia_aberta_2023.zip` | cb7671ef36ea9257fa6fe84fb30b6b2692e15a672171d116c971bd2f8cd02200 |
| `ff3_v2_24_insumos_20261207/fre/fre_cia_aberta_2022.zip` | ceb96d5b251dc952f0ed0fa59b7b45f5dd6a9678b1642a47fdac793b3ede02bb |
| `ff3_v2_24_insumos_20261207/fre/fre_cia_aberta_2023.zip` | 183874b2a2b405149f588b70ba16efb4c5744b403cf7c6d1233a04e4290da0b2 |

Os trechos e zips do RAD das versões 1 a 3 do FRE ref 2016 estão em `validacao_p7.json` (`fre_versoes`); os trechos de 2022, em `trechos.csv` da coleta.

## Arquivos

- `erro_provado_proposto_p7.csv`: a proposta (7 linhas), no formato de `erro_provado.csv`.
- `quadro_p7.csv`: o antes e o depois, com as classes corrigidas.
- `validacao_p7.json`: o leitor, a base inteira, a trava (sem registro, com o master e com o master mais a P7), a variante e os documentos.
- `variante_b2_p7.csv`: a variante do b2, linha a linha.
- `cotahist_2016_mtig.csv`: todos os negócios MTIG de 2016, nos dois mercados.
- `linhas_008605_*.csv`: as linhas das duas tabelas de 2016-03 a 2017-03 e de 2022-10 a 2023.
- `docs_*.csv`, `documentos_p7.json`, `fre_versoes_008605.json` e `cotahist_dfp2022_p7.json`: as leituras dos documentos.
- `scripts/`:
  - `p7_1_documentos.py`: dados abertos;
  - `p7_2_linhas.py`: linhas e trechos das versões;
  - `p7_3_cotahist_dfp2022.py`;
  - `p7_4_proposta.py`: proposta, validação, trava e variante.
