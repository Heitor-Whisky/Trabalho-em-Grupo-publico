# E17b — Verificação adversarial independente

Revisão v11.1, 04/10/2026. Verificador independente do coletor. Nesta pasta só foram gravados `verificacao.json` e este arquivo. Não há `correcoes_verificadas.csv`, porque nenhum valor nem decisão mudou.

## Parecer

As 30 decisões foram confirmadas e nenhuma foi refutada.

| Decisão final | Rótulo | Janelas | Veredito |
|---|---|---:|---|
| manter | `concordante` | 29 | confirmado |
| documental | `corrigido_documental` | 1 (BLAU3 31/12/2025) | confirmado, −3,4041% |

As 30 janelas foram recalculadas, não só amostradas: as 7 que não são da Fras-le, as 22 da Fras-le e a BLAU3. Nenhuma das 29 mantidas passa de 1 pp. A maior diferença é a da CSMG3 (−0,79 pp), e ela é só de convenção: na variante reinvestida fica em 0,000 pp.

## O que foi conferido e como

### Independência

- **Documentos.** O sha256 dos 80 arquivos de `fontes/` confere com `fontes.json`, sem arquivo faltando.
  - O texto foi extraído de novo dos PDFs com `pdftotext`. Os textos de `textos/` do coletor não foram usados.
  - As quatro atas e avisos da KLBN4 de 2014 são Word 97 (`.doc`) e foram lidos direto do binário (cp1252).
  - Os 6 documentos da BLAU3 foram baixados de novo do RAD/CVM e têm sha256 igual: 1457531, 1462036, 1462052, 1462056, 1491658 e 1491661.
- **Eventos.** Montei a tabela abaixo lendo os documentos. Os scripts e as colunas numéricas do coletor não foram usados.
- **Preços.** As fontes são a COTAHIST à vista v11 (`anos/*.parquet`, BDI 02, mercado 010), o Yahoo v11 (`precos.parquet`) e `formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet`.

### Fórmulas

- **Convenção documental (E03b/E16):** retorno = (F_saída × A + Σ D_i × A_i) / F_entrada − 1.
  - F é o fechamento bruto da COTAHIST, com quantidade positiva nas duas pontas.
  - A é o produto das razões dos eventos em ações com ex em (entrada, saída].
  - A_i é o número de ações detidas na data com do provento i.
- **Variante reinvestida no ex (diagnóstico):** o fator do Yahoo, F_saída × A × Π P_i / (P_i − D_i) / F_entrada − 1, com P_i igual ao fechamento bruto da data com.
- **Provento implícito do Yahoo:** D_Y = P_com × (1 − r_com / r_ex), com r = adjusted_close / close.
- **Pontas:** k = COTAHIST / Yahoo em todos os pregões da janela, normalizado pelos eventos em ações documentados.
- **Conferência de completude:** toda mudança do número de distribuição da COTAHIST em (entrada, saída] tem de ser um evento documentado, e todo evento documentado tem de ter a sua mudança.

### Eventos lidos nos documentos

Valor por ação na data com. A data com e a data ex conferem com a marca e com a mudança de distribuição da COTAHIST.

| E17b | Eventos (ex) | Protocolos |
|---|---|---|
| 01 KLBN4 | dividendo R$ 98,33 por mil ações (R$ 0,09833) em 21/03/2014; desdobramento 1→5 em 25/03/2014 | 410403, 414927, 414929 |
| 02 FRAS3 | dividendo R$ 0,05071921 em 05/05/2017; JCP R$ 0,12330 em 23/06/2017 | 559063, 565753, 572513 |
| 03 FRAS3 | JCP R$ 0,12230 em 20/12/2017 | 590456 |
| 04 FRAS3 | JCP R$ 0,11475 em 28/06/2018 | 633718 |
| 05 FRAS3 | JCP R$ 0,11651 em 17/12/2018 | 656388 |
| 06 FRAS3 | dividendo R$ 0,188598680 em 06/05/2019 | 679363, 700412 |
| 07 FRAS3 | JCP R$ 0,03777 em 29/07/2019 | 701382 |
| 08 FRAS3 | JCP R$ 0,07227 em 17/12/2019 | 725924 |
| 09 TOTS3 | dividendo R$ 0,13 em 28/04/2020; desdobramento 1→3 em 04/05/2020 | 756747, 756672 |
| 10 CSMG3 | dividendo extraordinário R$ 6,4876594827 em 20/11/2020; desdobramento 1→3 em 26/11/2020 | 809993, 810072, 810079 |
| 11 FRAS3 | JCP R$ 0,17477 em 21/12/2020 | 816982 |
| 12 FRAS3 | dividendo R$ 0,099688300 em 19/04/2021 | 860309 |
| 13 FRAS3 | JCP R$ 0,0932 em 23/07/2021 | 884795 |
| 14 FRAS3 | JCP R$ 0,107239 em 22/12/2021 | 926606, 926633 |
| 15 FRAS3 | dividendo R$ 0,08720190 em 19/04/2022 (já ajustado às ações da oferta) | 966790, 962674 |
| 16 FRAS3 | JCP R$ 0,089195 em 20/07/2022 | 997865, 997871 |
| 17 FRAS3 | JCP R$ 0,175034 em 22/12/2022 | 1041440, 1041449 |
| 18 FRAS3 | JCP R$ 0,241669 em 21/07/2023 | 1123068, 1123071 |
| 19 FRAS3 | JCP R$ 0,231861 em 21/12/2023 | 1173085, 1173088 |
| 20 FRAS3 | dividendo R$ 0,13207637 em 23/04/2024 | 1208228, 1222895 |
| 21 ROMI3 | bonificação 1 para 20 em 02/04/2024; JCP R$ 0,23 (sobre as ações bonificadas) em 18/06/2024 | 1212656, 1249060, 1249066 |
| 22 FRAS3 | JCP R$ 0,245881 em 23/07/2024 | 1260536, 1260551 |
| 23 FRAS3 | JCP R$ 0,272669 em 20/12/2024 | 1314507, 1314821 |
| 24 TASA3 | dividendo R$ 0,20268361310 em 30/04/2025 (pago em três parcelas, aviso 1373517); bonificação 1 para 10 em 08/05/2025 | 1367277, 1367305, 1367306 |
| 25 FRAS3 | JCP R$ 0,340245 em 07/07/2025 | 1396602, 1396603 |
| 26 ENGI3 | dividendo R$ 0,14023106424 em 27/11/2025; bonificação de 10% em 28/11/2025 | 1448800, 1447537, 1447539 |
| 27 FRAS3 | JCP R$ 0,369259 em 17/12/2025 | 1455479, 1455581 |
| 28 KLBN3 | dividendo R$ 0,05215774063 em 10/11/2025; intercalares R$ 0,18238868899 em 16/12/2025; bonificação 1 para 100 em 18/12/2025 (sem direito aos intercalares) | 1439086, 1439087, 1454093, 1454103, 1454107 |
| 29 BLAU3 | bonificação 3 para 10 em 06/01/2026; JCP R$ 0,07576250819 (por ação bonificada) em 24/03/2026 | 1462052, 1462036, 1462056, 1491658, 1491661 |
| 30 FRAS3 | JCP R$ 0,251577 em 17/07/2026 (o FR 1545311 retifica só o IR) | 1544412, 1544413, 1545311 |

### Recálculo das 30 janelas

| E17b | Janela | Pontas COTAHIST (entrada → saída) | Ações | Proventos em caixa (R$) | Documental % | Yahoo % | Dif. pp | Reinvestido pp | Fatores Yahoo / proventos | Veredito |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|
| 01 | KLBN4 31/12/2013 | 11,99 → 2,33 | 5,00 | 0,098330 | −2,02 | −1,98 | −0,03 | −0,008 | 1 / 1 | confirmado (manter) |
| 02 | FRAS3 31/03/2017 | 4,41 → 4,42 | 1,00 | 0,174019 | 4,17 | 4,18 | −0,00 | 0,015 | 2 / 2 | confirmado (manter) |
| 03 | FRAS3 30/09/2017 | 5,90 → 5,63 | 1,00 | 0,122300 | −2,50 | −2,39 | −0,11 | 0,008 | 1 / 1 | confirmado (manter) |
| 04 | FRAS3 31/03/2018 | 5,62 → 4,60 | 1,00 | 0,114750 | −16,11 | −16,15 | 0,04 | 0,008 | 1 / 1 | confirmado (manter) |
| 05 | FRAS3 30/09/2018 | 3,95 → 4,82 | 1,00 | 0,116510 | 24,97 | 25,14 | −0,17 | 0,012 | 1 / 1 | confirmado (manter) |
| 06 | FRAS3 31/03/2019 | 5,03 → 4,74 | 1,00 | 0,188599 | −2,02 | −2,18 | 0,17 | 0,014 | 1 / 1 | confirmado (manter) |
| 07 | FRAS3 30/06/2019 | 4,74 → 4,58 | 1,00 | 0,037770 | −2,58 | −2,61 | 0,03 | 0,003 | 1 / 1 | confirmado (manter) |
| 08 | FRAS3 30/09/2019 | 4,59 → 6,20 | 1,00 | 0,072270 | 36,65 | 37,05 | −0,40 | 0,008 | 1 / 1 | confirmado (manter) |
| 09 | TOTS3 31/03/2020 | 44,77 → 23,15 | 3,00 | 0,130000 | 55,42 | 55,47 | −0,06 | −0,000 | 1 / 1 | confirmado (manter) |
| 10 | CSMG3 30/09/2020 | 47,67 → 16,33 | 3,00 | 6,487659 | 16,38 | 17,17 | −0,79 | 0,000 | 1 / 1 | confirmado (manter) |
| 11 | FRAS3 30/09/2020 | 5,80 → 10,52 | 1,00 | 0,174770 | 84,39 | 84,70 | −0,31 | 0,013 | 1 / 1 | confirmado (manter) |
| 12 | FRAS3 31/03/2021 | 12,73 → 12,70 | 1,00 | 0,099688 | 0,55 | 0,59 | −0,04 | 0,003 | 1 / 1 | confirmado (manter) |
| 13 | FRAS3 30/06/2021 | 12,85 → 14,09 | 1,00 | 0,093200 | 10,38 | 10,29 | 0,09 | 0,002 | 1 / 1 | confirmado (manter) |
| 14 | FRAS3 30/09/2021 | 14,34 → 13,60 | 1,00 | 0,107239 | −4,41 | −4,39 | −0,02 | 0,003 | 1 / 1 | confirmado (manter) |
| 15 | FRAS3 31/03/2022 | 14,54 → 9,80 | 1,00 | 0,087202 | −32,00 | −32,06 | 0,06 | 0,002 | 1 / 1 | confirmado (manter) |
| 16 | FRAS3 30/06/2022 | 9,80 → 12,53 | 1,00 | 0,089195 | 28,77 | 29,00 | −0,23 | 0,004 | 1 / 1 | confirmado (manter) |
| 17 | FRAS3 30/09/2022 | 12,81 → 9,25 | 1,00 | 0,175034 | −26,42 | −26,53 | 0,11 | 0,005 | 1 / 1 | confirmado (manter) |
| 18 | FRAS3 30/06/2023 | 13,05 → 16,09 | 1,00 | 0,241669 | 25,15 | 25,59 | −0,44 | 0,009 | 1 / 1 | confirmado (manter) |
| 19 | FRAS3 30/09/2023 | 16,09 → 16,43 | 1,00 | 0,231861 | 3,55 | 3,51 | 0,05 | 0,005 | 1 / 1 | confirmado (manter) |
| 20 | FRAS3 31/03/2024 | 17,75 → 19,43 | 1,00 | 0,132076 | 10,21 | 10,27 | −0,06 | 0,003 | 1 / 1 | confirmado (manter) |
| 21 | ROMI3 31/03/2024 | 13,13 → 10,47 | 1,05 | 0,241500 | −14,43 | −14,41 | −0,02 | −0,000 | 1 / 1 | confirmado (manter) |
| 22 | FRAS3 30/06/2024 | 19,43 → 20,28 | 1,00 | 0,245881 | 5,64 | 5,64 | 0,00 | 0,005 | 1 / 1 | confirmado (manter) |
| 23 | FRAS3 30/09/2024 | 20,81 → 20,48 | 1,00 | 0,272669 | −0,28 | −0,28 | 0,00 | 0,005 | 1 / 1 | confirmado (manter) |
| 24 | TASA3 31/03/2025 | 8,38 → 7,40 | 1,10 | 0,202684 | −0,45 | −0,52 | 0,07 | −0,000 | 1 / 1 | confirmado (manter) |
| 25 | FRAS3 30/06/2025 | 26,70 → 22,56 | 1,00 | 0,340245 | −14,23 | −14,46 | 0,23 | −0,000 | 1 / 1 | confirmado (manter) |
| 26 | ENGI3 30/09/2025 | 13,15 → 12,25 | 1,10 | 0,140231 | 3,54 | 3,47 | 0,07 | −0,000 | 1 / 1 | confirmado (manter) |
| 27 | FRAS3 30/09/2025 | 22,49 → 24,11 | 1,00 | 0,369259 | 8,85 | 8,92 | −0,08 | 0,000 | 1 / 1 | confirmado (manter) |
| 28 | KLBN3 30/09/2025 | 3,69 → 3,82 | 1,01 | 0,234546 | 10,91 | 11,32 | −0,41 | 0,000 | 2 / 2 | confirmado (manter) |
| 29 | BLAU3 31/12/2025 | 13,91 → 10,26 | 1,30 | 0,098491 | −3,40 | −25,68 | 22,28 | 22,296 | 1 / 1 | **confirmado (documental)** |
| 30 | FRAS3 30/06/2026 | 20,45 → 22,60 | 1,00 | 0,251577 | 11,74 | 11,87 | −0,13 | 0,000 | 1 / 1 | confirmado (manter) |

Conferências comuns às 30 janelas:

- **Retorno do Yahoo.** O retorno da formação é igual ao recalculado a partir de `precos.parquet`.
- **Formação.** `provider_symbol`, entrada e saída coincidem com `decisoes.csv`; `return_status = observed`, com negócio nas duas pontas.
- **Valores documentados.** Meu valor documental é igual ao `retorno_b3_ligado` do coletor em todas as janelas.
- **Proventos do Yahoo.** Há um fator por provento documentado, no ex. O D implícito confere até 1e−4 do pré-ex, com duas exceções no limite já registradas pelo coletor: FRAS3 em 23/06/2017 (−1,0e−4) e em 06/05/2019 (−1,4e−4).
- **CSMG3.** O Yahoo não tem a barra de 20/11/2020 e põe o fator em 19/11, com o P de 19/11. As duas datas estão dentro da janela, que não muda.
- **Pontas.** O k das pontas é compatível com os eventos em ações (k_entrada / k_saída = A) em todas as janelas, menos na BLAU3.

## BLAU3 31/12/2025 (E17b-29): documental confirmado

- **Bonificação.** A proporção é de 3 novas ações ON para cada 10, ou 30%. Conferi:
  - no aviso 1462052, que dá base acionária em 05/01/2026, ex em 06/01/2026 e crédito em 08/01/2026;
  - na ata do CA 1462036 e no FR 1462056, que dão a mesma proporção, 53.818.182 ações novas e 233.212.121 depois;
  - na COTAHIST, que tem marca EDB e distribuição 119→120 em 06/01/2026.

  As novas ações têm direito aos proventos declarados depois de 05/01/2026.
- **JCP.** O valor é de R$ 0,07576250819 por ação (R$ 17,5 milhões no total), com posição em 23/03/2026 e ex em 24/03/2026.
  - Está na ata 1491658 e no aviso 1491661, de 18/03/2026. É declarado depois da bonificação, então entra por 1,3 ação.
  - Na COTAHIST, a marca é EJ, com distribuição 120→121. O D implícito do Yahoo confere (+2,7e−9).
- **Fora da janela.** Os dividendos de R$ 0,56280720444 (aviso 1457531) têm ex em 19/12/2025, antes da entrada. Na janela, a COTAHIST só muda a distribuição em 06/01 e em 24/03.
- **Barra do Yahoo.** Em 02/01/2026 o Yahoo traz close R$ 13,91 e volume 300.000, iguais ao fechamento e à quantidade brutos da COTAHIST (linha 72 de COTAHIST_A2026.ZIP). Com o ajuste esperado seriam R$ 10,70 e 390.000.
  - Os pregões vizinhos estão ajustados: em 30/12/2025, R$ 10,8077 com k 1,3, e em 05/01/2026, R$ 11,2231 com k 1,3.
  - Na série inteira do BLAU3.SA, de 1.363 pregões entre 2021 e 2026, é a única barra fora do k esperado (desvio de 26,2% em log). Os outros dois desvios são de 2021-10-20 (1,0%) e 2022-09-12 (0,75%) e estão longe de qualquer janela do tema.
  - O fator de provento do Yahoo não está errado: o ajuste é de 0,977938 na entrada, como nos vizinhos.
- **Valor.**
  - Documental: (10,26 × 1,3 + 0,07576250819 × 1,3) / 13,91 − 1 = **−3,4041%**. A saída está na linha 109982, com 334.900 ações.
  - Variante reinvestida: −3,3860%.
  - Variante "Yahoo com a entrada corrigida": 10,109631 / (10,70 × 0,977938) − 1 = −3,386%.

  As três ficam longe dos −25,68% do Yahoo.
- **`correcoes.csv`.**
  - A linha tem `entry_adjusted` 13,91, `exit_adjusted` 13,436491260647, volumes 300.000 e 334.900, `return` −0,03404088708504671, `provider_symbol` BLAU3.SA e `correction_type` documental.
  - `apply_return_corrections(..., strict=True)` passa sobre a formação v11 sem correções. Isso vale tanto para o CSV e o parquet lidos por `load_return_corrections` quanto para a tabela junto com as 307 de `correcoes_v11.parquet`: 308 aplicadas, sem chave repetida.
  - Só a linha do BLAU3 muda, com `return_original` de −25,6815%.
  - Não há chave em comum com E17a, E17c ou E19. A correção da v11 para o BLAU3 é a de 30/09/2025, outra janela.
- **Simulação da montagem.** Rodei à parte só a lógica de `theme_rows` de `montar_correcoes_v11_1.py` sobre este `verificacao.json`. Resultado: 1 aceita, valor igual ao do CSV, 29 mantidas e nenhuma rejeitada.

## Lacunas e observações

- **Formação v11.1.** A formação v11.1 sem correções (`formacao_v11_1_20261004/resultado_sem_correcoes`) ainda não existe. O `montar_correcoes_v11_1.py` precisa dela e exige o mesmo `provider_symbol`, que na v11 é BLAU3.SA. Essa conferência fica para a montagem.
- **Convenções misturadas** (herdado do E03b e do E16). A documental não reinveste e o Yahoo reinveste no ex.
  - A CSMG3 (−0,79 pp) só fica abaixo de 1 pp porque o dividendo, de 12,3% do preço, não é maior. Na variante reinvestida a diferença é de 0,000 pp.
  - Na variante "1 + D/P" a CSMG3 daria −1,77 pp. A coluna `diferenca_reinvestido_pp` do coletor corresponde ao fator do Yahoo, P/(P − D), e eu a reproduzo, com máximo de 0,015 pp nas 29.
- **Barras internas do Yahoo** com k fora da mediana em menos de 1%: KLBN4 em 20/03/2014 (0,88%); FRAS3 em 29/05/2017 (0,44%), 20/10/2021 (0,56%) e 26/09/2022 (0,57%); ENGI3 em 13/11/2025 (0,76%). Não entram no retorno das janelas, que só usa as pontas e os fatores.
- **Datas de entrega da Fras-le.** As atas 572513 e 633718 foram entregues à CVM depois da saída das janelas de 31/03/2017 e 31/03/2018. Isso não importa para manter, mas elas não serviriam de evidência PIT para uma correção. Nesses dois JCPs são os únicos documentos baixados; a data ex está na marca EJ da COTAHIST.
- **FRAS3 31/03/2022.** A prioridade da oferta restrita é intransferível. O FR 962674 diz: "Não será admitida a negociação ou cessão, total ou parcial, do Direito de Prioridade". A primeira data de corte é 28/03/2022, antes da entrada. Não há marca S nem fator no Yahoo. O tratamento é coerente com o E16-13.
- **Pendências herdadas, não verificadas aqui:**
  - falso positivo da regra `marker_breaks` nas 8 marcas residuais;
  - coleta de proventos da FRAS na B3 parada em 2002;
  - meia contagem dos intercalares da KLBN3 de 16/12/2025 na série B3.

## Reprodutibilidade

Os scripts do verificador ficaram no scratchpad da sessão, porque a tarefa só autoriza gravar estes arquivos na pasta. Para refazer, use a fórmula e a tabela de eventos acima com os insumos citados:

- COTAHIST: `ticker`, BDI 02, mercado 010, `close_raw`, `quantity`, `dist_number`, `share_spec`;
- Yahoo: `close` e `adjusted_close` de `provider_symbol`;
- formação: `return_yahoo_adj` de `horizon_months = 3`.

O texto dos documentos se reproduz com `pdftotext -enc UTF-8` sobre `fontes/*.pdf`.
