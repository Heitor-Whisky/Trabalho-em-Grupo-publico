# E5al: leitura de 11 documentos do IPE (020362, 024848, Gafisa e Klabin)

## Download

- **Autorização:** Heitor, nesta thread, em 22/12/2026: a mensagem "Pode baixar os 11" (08:08:51 UTC) e o cartão "Baixar os 11 documentos" (08:11:21 UTC).
- **Pasta:** `C:/motor_execucoes/ipe_e5al_20261222`, só os 11 PDFs.
- **Manifesto:** `saidas/e5al_manifesto_download.csv`, com url, bytes, sha256, http e hora.
- **Como baixei:**
  - as URLs vieram dos índices do IPE que já estavam no disco (`scripts/busca_url.py`);
  - baixei com `scripts/baixar.py`: uma conexão, pausa de 2 s;
  - os 11 vieram como PDF, http 200.
- **Leitura:** extraí o texto com `pdftotext -enc UTF-8 -layout`, fora da pasta do download. Os PDFs não foram abertos de outro jeito nem executados.
- **Trechos:** `scripts/e5al_linhas.py` confere cada trecho citado aqui contra esse texto, com os espaços normalizados.
- **Valores do pacote:** vêm de `scripts/a_dados.py` sobre a `_e5ak`. A primeira leitura (0d0a3ffd) rodou direto, fora do `conferir`. A versão final roda por `scripts/rodar.sh`, que usa o `conferir` com `--esperar`; a saída está em `logs/log_a_dados_1.txt`.
- **Texto:** `scripts/extrair.sh` gera o texto lido. `scripts/e5al_linhas.py` só vale sobre essa saída.

## A) 020362 (Positivo) e 024848 (C&A): cancelamentos de 11/2026

As linhas prontas para `cancelamentos_curados_2_25.csv` estão em `saidas/e5al_cancelamentos_curados_linhas.csv`. O formato é o do arquivo, e `ref_tesouraria` é o ITR de 30/09/2026.

| | 020362 ON | 024848 ON |
|---|---|---|
| Ato | RCA de 11/11/2026 (1587840), entregue em 11/11/2026 | RCA de 04/11/2026 (1584151), entregue em 04/11/2026. Comunicado ao Mercado da mesma data (1584227) |
| Cancelado | 2.000.000 ON | 6.306.587 ON |
| Emitidas no pacote, 10 para 11/2026 | 141.800.000 para 139.800.000 (−2.000.000) | 308.245.068 para 301.938.481 (−6.306.587) |
| Batem com o ato? | Sim: "passa a ser dividido em 139.800.000" | Sim: "reduzida de 308.245.068 para 301.938.481" |
| Tesouraria do ITR de 30/09 (`tes_ON` de 11/2026 no pacote) | 3.329.000 | 12.181.945 |
| ITR de 30/09 menos o cancelado | 1.329.000 | 5.875.358 |
| Tesouraria escrita no documento | 1.329.258, posição do escriturador em 10/11/2026 | 5.875.358, "que permanecem em tesouraria" |

**Trechos:**
- 1587840: "o cancelamento de 2.000.000 (dois milhões) ações ordinárias, sem valor nominal, de emissão da Companhia e mantidas em sua tesouraria, sem redução do capital social".
- 1584151: "o cancelamento de 6.306.587 (seis milhões, trezentas e seis mil, quinhentas e oitenta e sete) ações ordinárias de emissão da Companhia, mantidas em tesouraria".

**Linhas e espécies que passam a ter prova:** 020362 ON e 024848 ON, mês 2026-11 (mensal). São as duas linhas da E5af (`parte_e5af/saidas/e5af_queda_sem_ato.csv`).
- Nesse mês o pacote já tem as emitidas depois do cancelamento, mas usa a tesouraria do ITR de 30/09, que ainda inclui as ações canceladas. Hoje, `circ_ON` sai baixa em 2.000.000 e em 6.306.587.
- Com a regra de tesouraria sem o cancelado, `tes_ON` passa a 1.329.000 e a 5.875.358, e `circ_ON` a 138.471.000 e a 296.063.123.
- Estes valores saem da regra aplicada à mão. Não rodei o motor com as linhas.
- O pacote não tem 2026-12. Antes de 11/2026 nada muda, porque os dois atos foram entregues em novembro.

## B) 016101 (Gafisa): aumentos entre 31/12/2024 e 31/03/2025

- **Houve um só aumento no período:** a conversão obrigatória das debêntures da 17ª emissão. Foi homologada na RCA de 24/03/2025 (1350804, entregue em 24/03/2025), com Aviso aos Acionistas no mesmo dia (1350801).
  - Ações novas: 18.639.332 ON.
  - O capital passa de 115.936.297 para 134.575.629 ON. A soma confere: 115.936.297 + 18.639.332 = 134.575.629.
  - Trecho (1350804): "a verificação da subscrição privada e integralização das 18.639.332 (dezoito milhões, seiscentas e trinta e nova mil, trezentas e trinta e duas) novas ações ordinárias ora emitidas".
  - Total depois (1350804): "dividido em 134.575.629 (cento e trinta e quatro mil, quinhentas e setenta e cinco e seiscentas e vinte e nove) ações ordinárias". O documento escreve "mil" por "milhões".
  - Crédito e primeiro pregão: o documento não traz nenhum dos dois. O Aviso (1350801) diz apenas: "As novas Ações somente poderão ser negociadas pelos respectivos titulares após 90 (noventa) dias contados desta data (data da Conversão)". Deixei `data_das_acoes` vazio.
- **Os outros quatro documentos de Gafisa não emitem ações:**
  - 1327393: RCA de 16/01/2025, CCB e CRI.
  - 1341762: RCA de 03/07/2019, aditamentos de debêntures simples. A entrega foi em 01/03/2025.
  - 1341844: RCA de 09/12/2021, emissão das debêntures. A entrega foi em 04/03/2025.
  - 1354156: edital da AGO/E de 29/04/2025. A pauta propõe um grupamento 20:1 e "atualizar o valor do capital social para refletir os últimos aumentos de capital realizados dentro do limite do capital autorizado".
- **134.575.629 e os 134.575.620 do FRE 149426:** 134.575.629 / 20 = 6.728.781,45. O FRE 149426 dá 6.728.781, e 6.728.781 × 20 = 134.575.620. A diferença de 9 é só a conta do grupamento 20:1 sobre o total; nenhum documento lido fala das frações.
- **Linha para `fluxos_curados_2_25.csv`:** `saidas/e5al_fluxos_curados_linha_016101.csv`. **Não acrescente esta linha ao arquivo como está: o e04 para**, como o CSV da primeira rodada da E5ak.
  - `confere` e `nao_ocorreu` fazem `float(r["delta_fre"])`, e com `delta_fre` vazio isso dá erro.
  - `substitui` não lê `delta_fre`, mas troca o fluxo do FRE daquela data, e não existe fluxo do FRE para este aumento.
  - Nenhum FRE lido tem fluxo da 016101 depois de 2023-01-03 (`acoes_docs_fluxos` da `_e5ak`), então não há 17.2 para este aumento. Deixei `delta_fre` vazio, sem inventar valor.
  - Para entrar, a linha precisa de outro efeito ou de outro mecanismo, que é uma decisão de regra.
- **Valor certo no fim de cada mês (emitidas ON):**

| Mês | Certo | No pacote (_e5ak) |
|---|---|---|
| 01/2025 | 115.936.297 | 115.936.297 (FRE 144144) |
| 02/2025 | 115.936.297 | 115.936.297 |
| 03/2025 | 134.575.629 | 115.936.297 (falta o aumento de 24/03) |
| 04/2025 | 134.575.629 | 115.936.297 |

  - **Grupamento 20:1:** foi aprovado em 29/04/2025, mas só vale a partir de 16/06/2025 (ex). A data vem do evento da B3 na camada da `_e5ak` (`eventos`: data com 13/06/2025, data ex 16/06/2025, razão 0,05) e do `evento_dia` GRUPAMENTO de 16/06/2025 na `base_diaria`. Então 04/2025 e 05/2025 ficam em 134.575.629, sem grupamento.
  - O ITR de 31/03/2025 (147900) dá 134.576.000, o mesmo valor em milhares.

## C) 012653 (Klabin): bonificação de 2024 e tesouraria de 05/2024

- **Fato Relevante de 16/04/2024 (1222602):** emissão de 561.789.275 ações: 208.172.860 ON e 353.616.415 PN, na razão de 1 para 10. A data-base é 06/05/2024, o ex é 07/05 e o crédito, 09/05.
  - O Fato Relevante não diz se as ações em tesouraria foram bonificadas.
  - O formulário do art. 11 mostra que foram.
- **Formulário do art. 11 de 05/2024 (1290633, versão 2, entregue em 10/10/2024):** só a posição da própria companhia. Não reproduzo dados de pessoas físicas. Foi entregue depois do mês: é prova posterior para 05 e 06/2024.

| | Quantidade |
|---|---|
| Saldo inicial | 20.688.273 Units KLBN11 |
| Dia 6, "Desdobramento/bonificação" | +2.065.804 Units e +9.593 PN |
| Saldo final | 22.754.077 Units e 9.593 PN |

- **Composição da Unit:** 1 ON e 4 PN. Trecho do Fato Relevante: "agrupadas na proporção de 1 (uma) ação ordinária e 4 (quatro) ações preferenciais".
- **A bonificação no formulário não fecha com 10% exatos.**
  - 10% do saldo inicial daria 2.068.827 ON e 8.275.309 PN.
  - O formulário credita 2.065.804 Units e 9.593 PN soltas, o que dá 2.065.804 ON e 8.272.809 PN: 3.023 ON e 2.500 PN a menos.
  - O formulário não explica a diferença e não tem linha de ON soltas. A conta está em `logs/log_a_dados_1.txt`.
  - Mesmo assim, uso o saldo final escrito no formulário.
- **Tesouraria certa no fim de 05/2024:**
  - ON 22.754.077;
  - PN 91.025.901 (4 × 22.754.077 + 9.593).
  - O pacote dá 22.310.228,6 ON e 89.240.914,4 PN: o ITR de 31/03 × 1,1.
  - O saldo inicial do formulário (20.688.273 Units) é maior que a tesouraria do ITR de 31/03/2024 (20.282.026 ON, 81.128.104 PN). A diferença sugere compras em abril, mas não li documento que mostre isso.
- **Tesouraria em 06/2024:** o ITR de 30/06/2024 é a posição do fim do mês: 80.097.982 PN e 20.024.495 ON.
  - Ela cai cerca de 2,73 milhões de Units desde o fim de maio, e esses documentos não dão a causa.
  - O formulário do art. 11 de 06/2024 (1258463, não baixado) mostra o movimento.
  - Nos meses 2024-05 e 2024-06, as linhas de 012653 ficam com `n_eventos_repetidos_tes_PN` = 1 (E5ak).

## Documentos citados que não baixei

- 1367914: ata da AGO/E de Gafisa de 29/04/2025 (grupamento).
- 1258463: formulário do art. 11 de Klabin de 06/2024.

## Depois da leitura (PR 140)

- **O coordenador levou as linhas ao PR 140:**
  - o aumento da 016101 entra por `quantidades_curadas` (ata 1350804, 134.575.629 ON, referência 24/03/2025), sem `delta_fre`;
  - 020362 e 024848 entram por `cancelamentos_curados`;
  - 012653 fica sem correção.
- **Prova:** a E5am (`parte_e5am`) confirmou essas mudanças contra a _r44.
