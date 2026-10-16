# E17a — Verificação adversarial independente

Revisão v11.1, 04/10/2026. Fiz só leitura nesta pasta e fora dela. Gravei apenas `verificacao.json` e este arquivo. Não há `correcoes_verificadas.csv`, porque nenhum valor nem decisão de correção mudou.

## Veredito

| Decisão do coletor | Janelas | Veredito | Decisão final |
|---|---:|---|---|
| documental | 4 | confirmado | documental (valor de `correcoes.csv`) |
| concordante | 69 | confirmado | manter, rótulo `concordante` |
| remetida_E17c | 1 | confirmado (só a remessa) | remetida_E17c |

Nenhum item ficou refutado ou insuficiente. A leitura de `verificacao.json` pelo `theme_rows` de `montar_correcoes_v11_1.py` (só leitura) dá 4 correções aceitas, com valores idênticos aos do CSV, 69 mantidas registradas e 0 não aplicadas.

## Método (independente dos scripts do coletor)

- **Pontas.** Fechamento bruto (`close_per_unit`), quantidade e volume da COTAHIST à vista v11 nas datas de entrada e saída da formação v11 sem correções.
  - O papel foi localizado pelo ISIN do Yahoo. Quando o código e o ISIN mudaram (FJTA4, GPCP3, KROT3, TRPL4, IDNT3, DTEX3, BBRK3, LLIS3, HRTP3, GUAR3, ODPV3, TRAD3), usei o antecessor da triagem.
  - O ISIN é o mesmo nas duas pontas em todas as janelas.
- **Eventos e proventos.** Não usei a série B3 do coletor.
  - Os eventos vêm das coletas brutas da B3 (`eventos_acoes` e `eventos_dinheiro` das quatro coletas).
  - Os proventos entram pela data com em [entrada, saída), por ação possuída na data com. Um provento no mesmo ex de um evento conta por ação antiga.
  - Os eventos registrados entram pelo `factor` da B3: bonificação e desdobramento como 1 + f/100, grupamento como f.
  - Os eventos sem registro entram pela proporção do coletor.
  - Linhas iguais vindas de códigos diferentes do mesmo emissor (GUAR/RIAA, GPCP/DEXP, KROT/COGN, ODPV/SAUD) contam uma vez. Linhas repetidas dentro do mesmo código foram calculadas nas duas leituras, como parcelas e como duplicata.
- **Documentos.** Os 208 arquivos de `fontes/` conferem com o sha256 de `fontes.json`. Extraí o texto de novo com PyMuPDF, um extrator diferente do pdftotext do coletor.
- **Yahoo.**
  - k = COTAHIST / fechamento do Yahoo dá o fator de ações aplicado e os desvios de barra.
  - G = ajustado / fechamento dá o provento implícito: D = C(véspera) × (1 − G(véspera) / G(dia)), convertido por k.

## As 4 correções (todas confirmadas)

O recálculo reproduz exatamente `entry_adjusted`, `exit_adjusted`, `entry_volume`, `exit_volume` e `return` das 4 linhas de `correcoes.csv`. Nenhuma das 4 janelas, nem qualquer outra das 74, tem correção em `correcoes_v11.parquet`. As da CPFE3 na v11 são 2024-03 e 2025-03; as da CMIG3, 2012-09, 2013-03, 2013-09, 2014-03 e 2017-09; a da EGIE3, 2012-03.

| Janela | Documento | Yahoo implícito | Valor |
|---|---|---|---:|
| CMIG3 2022-03-31 | 973994: bonificação de 29,999999976%, ex 02/05/2022, bonificadas sem direito; dividendo de R$ 0,59741792736 por ação antiga em duas parcelas. 991033: 1ª parcela de R$ 0,29870896368. 991062: JCP de R$ 0,160416299, ex 27/06. | R$ 1,5533 por ação antiga em 02/05 (≈ 2 × 0,5974 × 1,3) | (15,16 × 1,3 + 0,5974 + 0,1604 × 1,3) / 20,71 − 1 = **−0,9466%** (Yahoo +4,64%) |
| RIAA3 2019-03-31 | GUAR3 685074: desdobramento 1:8, ex 02/05/2019. Ata 685017: R$ 0,3312 por ação na Data-Base de 30/04 (R$ 20.663.760; 499,2 mi / 8 = 62,4 mi ações). | R$ 2,6496 = 8 × 0,3312 | (15,90 × 8 + 0,3312 + 0,0326 × 8) / 146,20 − 1 = **−12,5910%** (Yahoo −11,19%) |
| EGIE3 2018-09-30 | 648580: dividendo intermediário de R$ 1,0000000000, ex 13/11/2018. 655049: bonificação de 1 para 4 (163.185.548 / 652.742.192 = 0,25), ex 12/12; JCP de R$ 0,4865626949. 657441: ex do JCP em 27/12. | R$ 1,9845 em 13/11 | (34,14 × 1,25 + 1,00 + 0,4866 × 1,25) / 35,32 − 1 = **+25,3771%** (Yahoo +28,79%) |
| CPFE3 2015-03-31 | 467227 e ata 467041: bonificação de 3,194510783% (30.739.955 ações), ex 30/04/2015. A AGO não declara dividendo novo. | sem fator de ações líquido (k da abertura em 1,02508 antes e depois do ex) | 19,25 × 1,03194510783 / 20,76 − 1 = **−4,3114%** (Yahoo −8,11%) |

As pontas têm volume positivo nas 4 janelas: CMIG3 422.700 / 1.105.300; GUAR3 32.300 / 763.800; EGIE3 358.200 / 1.297.200; CPFE3 1.464.400 / 1.457.700 ações. A B3 bruta registra os proventos da CMIG3 em duas linhas de metade, como as parcelas.

**CPFE3: os cerca de 0,9 pp.** A diferença de 3,80 pp decompõe-se, em log, em 3,15% da bonificação omitida, ln(1,031945), e 0,91% das pontas, ln(1,030429/1,021141).
- Nas pontas, o fechamento do Yahoo convertido é 20,84 contra 20,76 oficial (01/04) e 19,15 contra 19,25 (30/06).
- Em 2015, o fechamento do Yahoo coincide com o oficial em 115 pregões, e em 101 deles o volume também coincide. Nos 131 pregões com fechamento diferente, o volume do Yahoo é maior em 130 e menor em 1; em 20 dias distintos, a máxima ou a mínima saem da faixa da B3.
- Isso é compatível com barras que incluem negócios fora do pregão regular (after-market), mas não está provado.
- A barra de 30/04 do Yahoo vem escalada pela bonificação e é revertida em 04/05; isso não afeta a janela.

Restaurar só a bonificação no Yahoo daria cerca de −5,17%. A decisão documental fica com −4,31%: aberta a via documental por evento documentado, as pontas são os fechamentos oficiais da COTAHIST por definição da convenção.

**Ressalva da RIAA3.** O JCP de R$ 0,0326 (ex 28/06/2019, por ação pós-desdobramento) não está nos documentos abertos. A B3 e o Yahoo concordam no valor, e ele pesa até 0,18 pp.

## As 69 concordantes (todas confirmadas)

**Recálculo em bloco.** Reproduz a diferença do coletor nas 73 janelas, com erro abaixo de 1e−8 pp, quando se lêem as linhas repetidas da B3 como ele leu.
- Em 70 janelas, a leitura é de linha única.
- Em CMIG3 2021, CMIG3 2022 e TRIS3, as parcelas são somadas, que é o valor do documento. Na CMIG3 2022, corrigida, a diferença é de −7,533 pp pela linha única e de −5,587 pp com os avisos 973994 e 991033.

Em 4 concordantes, a leitura muda o número:
- **CMIG3 2021-03-31:** −1,960 pp pela linha única e +0,005 pp com o documento. O aviso 861099 dá R$ 0,61169613494 por ação, ex 03/05/2021, em duas parcelas, valor que o Yahoo também aplica.
- **TRIS3 2025-09-30:** −2,924 pp pela linha única e −0,406 pp com o documento. O aviso 1459723 dá R$ 0,4282343726 por ação já bonificada, ex 29/12/2025, em 3 parcelas, e a B3 traz 3 linhas.
- **CMIG3 2020-06-30:** −0,283 pp pelo coletor e +0,064 pp com o documento. O aviso 861099 dá o JCP de 22/09/2020 como R$ 0,07904259285 por ação; a série do coletor contou só uma das duas linhas de R$ 0,0395213, e o Yahoo aplica 0,079042.
- **COGN3 2014-06-30:** −0,651 pp com uma parcela única de R$ 0,3407 e −0,097 pp com a repetida. É concordante nas duas leituras.

Com os valores dos documentos, todas as 69 ficam em |dif| ≤ 1 pp: 52 até 0,1 pp, 12 entre 0,1 e 0,5 pp e 5 entre 0,5 e 1 pp. A maior é ROMI3 2020, com −0,946 pp. Todas têm volume positivo nas duas pontas.

**Decomposição em bloco.** Separa ações/barra de proventos e não acha erro grande compensado dentro de 1 pp:
- EZTC3 2016: −0,31 / +0,39 no mesmo ex, a mesma correção total dividida de outra forma;
- OIBR3 2014: −0,77% em log de barras;
- RENT3 2013: +0,63% de barras.

**Amostra documental de 18 concordantes** (texto próprio):
- As 5 entre 0,5 e 1 pp:
  - ROMI3 2020: 1 para 6, ex 29/10. O JCP de R$ 1,00 tem data com depois do ex e é igual no Yahoo; a diferença vem só da convenção de caixa.
  - ALUP3 2023: 4%, ex 18/04. Pelo fato relevante 1086802, as novas "não farão jus aos dividendos declarados na AGOE", e o Yahoo aplica 0,48 × 1,04.
  - DEXP3/GPCP3 2020: 1:5, ex 11/09. O dividendo de 0,30672 é igual no Yahoo.
  - COGN3/KROT3 2014: 1:4, ex 12/09.
  - RENT3 2013: 1 para 20, ex 02/05. A diferença vem das barras.
- CMIG3 2020 e 2021 e TRIS3 2025.
- Deliberação diferente da proposta:
  - VSTE3/LLIS3 2017: 7:1, contra 8:1 proposto;
  - PRIO3/HRTP3 2014: 10:1, contra 30:1;
  - OIBR3 2023: 10:1, ex 09/01;
  - RCSL4 2017: 2,5:1;
  - PDGR3 2025: 125:1, ex 28/02;
  - RADL3 2023: 1 para 25, ex 22/05.
- SHUL4 2021: 100%, ex 16/04; dividendo complementar de R$ 0,038403561 por PN já bonificada.
- MGLU3 2017: 1:8.
- LUPA3 2015: 500:1.
- EZTC3 2016: 5,0575541722 por 100.

Em todas, a proporção e a data ex do documento conferem com as do coletor.

## Formação

`apply_return_corrections(retornos, correcoes, strict=True)` roda sobre `formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet` (sha256 inalterado), carregando por `load_return_corrections` o CSV e o parquet.
- As 4 linhas são aplicadas com o retorno proposto, `return_status = observed` e negócio nas duas pontas.
- As outras 17.685 linhas ficam idênticas.
- Junto com as 307 de `correcoes_v11.parquet`, não há chave repetida, e 311 linhas são aplicadas.

## Achados (não bloqueiam)

1. **Parcelas repetidas nas coletas brutas da B3.** Dentro do mesmo código, a B3 repete linhas de parcelas (CMIG3 2020 a 2022, TRIS3 2025, KROT3 2014), e a série B3 do coletor conta só uma.
   - Nas janelas desta verificação, o efeito foi tratado pelo documento: CMIG3 2021 e 2022, TRIS3, CMIG3 2020.
   - Janelas de outros temas que usem a série B3 nesses pregões herdam o erro, o mesmo padrão do E03b e do E16.
2. **CMIG3 2020-06-30.** A diferença registrada pelo coletor (−0,283 pp) usa metade do JCP de 22/09/2020; com o documento ela é +0,064 pp. A decisão não muda.
   - O valor de R$ 0,07904259285 por ação vem do aviso de 2021 (protocolo 861099, ratificação na AGOE de 30/04/2021), não de um documento de 2020.
   - O Yahoo aplica R$ 0,079042.
3. **Formação v11.1 ainda inexistente.** `formacao_v11_1_20261004/resultado_sem_correcoes` não existe ainda. O montador confere o `provider_symbol` nela, e o teste estrito aqui foi feito na formação v11, como pedido.
4. **BDI das pontas.** Algumas concordantes têm pontas em BDI 08 (INEP4, JFEN3, OIBR3 2023 e 2024, GPCP3, VIVR3 2019) ou 58 (entrada da LUPA3 2015). Isso não afeta a decisão, porque o Yahoo é mantido.

## Reprodução

Os scripts de verificação ficaram no rascunho da sessão, não nesta pasta, que só recebe os arquivos pedidos. Para refazer, siga o método acima:
1. Pontas pela COTAHIST por ISIN ou antecessor.
2. Eventos e proventos pelas coletas brutas `data/research/eventos_b3_*`.
3. Retorno = (P_saída × ações acumuladas + Σ D × ações na data com) / P_entrada − 1.
4. Comparação com `return_yahoo_adj`.
5. Documentos lidos em `fontes/`.
