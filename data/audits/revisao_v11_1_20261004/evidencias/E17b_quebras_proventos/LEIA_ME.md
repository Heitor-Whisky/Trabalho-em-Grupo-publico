# E17b — Quebras da série B3 por provento em dinheiro sem registro

Revisão v11.1, 04/10/2026. Nada fora desta pasta foi alterado.

## Escopo

São as 30 janelas de retorno de 3 meses da base v11, em 8 companhias, com `grupo = "dinheiro"` em [janelas_triagem.csv](../../triagem/janelas_triagem.csv). Nenhum tema anterior as decidiu.

Em todas, a série de retorno total da B3 quebra com `break_reason = unrecorded_cash_event`. A regra é a de `marketdata/services/b3_total_return.py`: há mudança do número de distribuição na COTAHIST num pregão com marca ex de dinheiro (D, J ou R), e nenhum provento da B3 está ligado a esse pregão. Sem a série, a formação usa o Yahoo sem conferência (`sem_comparacao_b3_quebra`).

## Método

1. **Eventos** ([montar_alvos.py](montar_alvos.py)). Para cada janela, o script reúne os eventos de (entrada, saída]:
   - as quebras, com a data com igual ao pregão anterior negociado;
   - os proventos e os eventos em ações ligados à série B3.

   Cada evento traz a barra da COTAHIST à vista v11 no ex e no pregão anterior (marca ex, número de distribuição e fechamento pré-ex) e os registros brutos das três coletas da B3. Saída: [alvos.csv](alvos.csv), com 49 eventos.
2. **Documentos** ([listar_ipe.py](listar_ipe.py) e [baixar_documentos.py](baixar_documentos.py)). Os candidatos vêm do índice IPE da CVM, pelas cópias locais da revisão v11 (sha256 em `ipe_indices.json`). A janela de busca é a do E03b: de 100 dias antes da data com até 5 dias depois, ou até 60 dias depois para avisos e fatos relevantes.
   - Foram baixados 80 documentos do RAD/CVM para [fontes/](fontes/), registrados em [fontes.json](fontes.json) com URL, sha256, consulta UTC e data de entrega na CVM.
   - O texto extraído está em [textos/](textos/).
3. **Decisão** ([decidir.py](decidir.py)).
   - **Valor do documento.** Decide o valor por ação detida na data com, na data ex. A data com documentada tem de ser o pregão anterior ao ex na COTAHIST.
   - **Trechos conferidos.** Cada valor, razão e data ex usados está no texto do protocolo citado (`trechos` em `EVENTOS`). A execução falha se faltar um trecho.
   - **Série B3 ligada** (convenção documental do E03b). Os proventos entram em caixa, sem reinvestimento:
     `(fechamento bruto da saída × ações acumuladas + Σ D_i × ações na data com_i) / fechamento bruto da entrada − 1`.
     Para diagnóstico também se calcula a variante reinvestida no ex, a convenção da série oficial, que é a do Yahoo.
   - **Conferência do Yahoo por evento.** O provento implícito é `D_Y = P_pré × (1 − r_antes/r_ex)`, com `r = ajustado/fechamento`. Confere se `|D_doc − D_Y| / P_pré ≤ 1e-4`.
   - **Contagem de fatores.** O número de fatores de provento do Yahoo na janela é comparado com o de proventos documentados.
   - **Conferência das pontas.** É a do E16, adaptada aos eventos em ações. Compara `k = COTAHIST/Yahoo` com o k esperado pelos eventos em ações documentados. O limite é max(p95 do ruído; 0,5%) em log.
   - **Regra de decisão.**

     | Diferença ligado − Yahoo | Situação | Decisão | Rótulo sugerido |
     |---|---|---|---|
     | ≤ 1 pp | qualquer | manter | `concordante` |
     | > 1 pp | erro do Yahoo identificado com a fonte primária | `documental` | `corrigido_documental` |
     | > 1 pp | Yahoo confere com a fonte | manter | `yahoo_confirmado` |
     | > 1 pp | sem fonte, ou evidência ambígua com erro evidente | `suspend` | — |

     Na decisão `documental`, as pontas são os fechamentos brutos da COTAHIST, com volume positivo nas duas.

## Resultado

| Decisão | Rótulo | Janelas |
|---|---|---:|
| manter | concordante | 29 |
| documental | corrigido_documental | 1 |
| manter | yahoo_confirmado | 0 |
| suspender | — | 0 |

| E17b | Janela | Quebra | Tipo | Yahoo % | Ligado % | Dif. pp | Dif. reinvestido pp | Decisão |
|---|---|---|---|---:|---:|---:|---:|---|
| 01 | KLBN4 31/12/2013 | 25/03/2014 | marca residual | −1,98 | −2,02 | −0,03 | −0,01 | concordante |
| 02 | FRAS3 31/03/2017 | 05/05 e 23/06/2017 | sem registro | 4,18 | 4,17 | −0,00 | +0,02 | concordante |
| 03 | FRAS3 30/09/2017 | 20/12/2017 | sem registro | −2,39 | −2,50 | −0,11 | +0,01 | concordante |
| 04 | FRAS3 31/03/2018 | 28/06/2018 | sem registro | −16,15 | −16,11 | +0,04 | +0,01 | concordante |
| 05 | FRAS3 30/09/2018 | 17/12/2018 | sem registro | 25,14 | 24,97 | −0,17 | +0,01 | concordante |
| 06 | FRAS3 31/03/2019 | 06/05/2019 | sem registro | −2,18 | −2,02 | +0,17 | +0,01 | concordante |
| 07 | FRAS3 30/06/2019 | 29/07/2019 | sem registro | −2,61 | −2,58 | +0,03 | +0,00 | concordante |
| 08 | FRAS3 30/09/2019 | 17/12/2019 | sem registro | 37,05 | 36,65 | −0,40 | +0,01 | concordante |
| 09 | TOTS3 31/03/2020 | 04/05/2020 | marca residual | 55,47 | 55,42 | −0,06 | −0,00 | concordante |
| 10 | CSMG3 30/09/2020 | 26/11/2020 | marca residual | 17,17 | 16,38 | −0,79 | +0,00 | concordante |
| 11 | FRAS3 30/09/2020 | 21/12/2020 | sem registro | 84,70 | 84,39 | −0,31 | +0,01 | concordante |
| 12 | FRAS3 31/03/2021 | 19/04/2021 | sem registro | 0,59 | 0,55 | −0,04 | +0,00 | concordante |
| 13 | FRAS3 30/06/2021 | 23/07/2021 | sem registro | 10,29 | 10,38 | +0,09 | +0,00 | concordante |
| 14 | FRAS3 30/09/2021 | 22/12/2021 | sem registro | −4,39 | −4,41 | −0,02 | +0,00 | concordante |
| 15 | FRAS3 31/03/2022 | 19/04/2022 | sem registro | −32,06 | −32,00 | +0,06 | +0,00 | concordante |
| 16 | FRAS3 30/06/2022 | 20/07/2022 | sem registro | 29,00 | 28,77 | −0,23 | +0,00 | concordante |
| 17 | FRAS3 30/09/2022 | 22/12/2022 | sem registro | −26,53 | −26,42 | +0,11 | +0,00 | concordante |
| 18 | FRAS3 30/06/2023 | 21/07/2023 | sem registro | 25,59 | 25,15 | −0,44 | +0,01 | concordante |
| 19 | FRAS3 30/09/2023 | 21/12/2023 | sem registro | 3,51 | 3,55 | +0,05 | +0,01 | concordante |
| 20 | FRAS3 31/03/2024 | 23/04/2024 | sem registro | 10,27 | 10,21 | −0,06 | +0,00 | concordante |
| 21 | ROMI3 31/03/2024 | 02/04/2024 | marca residual | −14,41 | −14,43 | −0,02 | −0,00 | concordante |
| 22 | FRAS3 30/06/2024 | 23/07/2024 | sem registro | 5,64 | 5,64 | +0,00 | +0,00 | concordante |
| 23 | FRAS3 30/09/2024 | 20/12/2024 | sem registro | −0,28 | −0,28 | +0,00 | +0,00 | concordante |
| 24 | TASA3 31/03/2025 | 08/05/2025 | marca residual | −0,52 | −0,45 | +0,07 | −0,00 | concordante |
| 25 | FRAS3 30/06/2025 | 07/07/2025 | sem registro | −14,46 | −14,23 | +0,23 | −0,00 | concordante |
| 26 | ENGI3 30/09/2025 | 28/11/2025 | marca residual | 3,47 | 3,54 | +0,07 | −0,00 | concordante |
| 27 | FRAS3 30/09/2025 | 17/12/2025 | sem registro | 8,92 | 8,85 | −0,08 | +0,00 | concordante |
| 28 | KLBN3 30/09/2025 | 18/12/2025 | marca residual | 11,32 | 10,91 | −0,41 | +0,00 | concordante |
| **29** | **BLAU3 31/12/2025** | 06/01/2026 | marca residual | **−25,68** | **−3,40** | **+22,28** | +22,30 | **documental** |
| 30 | FRAS3 30/06/2026 | 17/07/2026 | sem registro | 11,87 | 11,74 | −0,13 | +0,00 | concordante |

São 22 janelas da Fras-le com provento realmente sem registro na B3 e 8 janelas com marca residual.

### Achados

**Fras-le (22 janelas, 23 proventos).**
- **Sem registro na B3.** A coleta da B3 (`eventos_b3_20261002`) só traz proventos da FRAS até 27/06/2002, embora o emissor conste como ok. Por isso todo JCP ou dividendo posterior quebra a série.
- **Documentos.** Os 23 proventos estão nas atas de CA (JCP), nas atas de AGO (dividendos) e nos avisos e fatos relevantes. O valor bruto por ação, a data com e a data ex de cada um constam do texto.
- **Yahoo.** Aplica um fator por provento, exatamente nas datas ex, e nenhum outro na janela.
  - O valor confere com o documento em 21 dos 23 proventos.
  - Os outros dois ficam no limite: 23/06/2017 (R$ 0,12284 contra R$ 0,12330, 1,0e-4 do pré-ex) e 06/05/2019 (R$ 0,18789 contra R$ 0,18860, 1,4e-4).
- **Diferenças.** Pela convenção documental, as diferenças vão de −0,44 a +0,23 pp. Na variante reinvestida, todas ficam em até 0,02 pp.
- **FRAS3 31/03/2022.** A oferta restrita de abril de 2022 (R$ 12,00 por ação) deu direito de prioridade aos acionistas.
  - O fato relevante reapresentado de 31/03/2022 diz: "Não será admitida a negociação ou cessão, total ou parcial, do Direito de Prioridade".
  - O acionista que não subscreveu não recebeu nenhum ativo, como no precedente E16-13. O Yahoo não aplica fator e a COTAHIST não tem marca S, então não há ajuste.
  - O dividendo de 19/04/2022 (R$ 0,08720190) já vem ajustado às novas ações.

**Marca residual (8 janelas: KLBN4, TOTS3, CSMG3, ROMI3, TASA3, ENGI3, KLBN3 e BLAU3).** Nenhuma tem provento na data da quebra.
- A marca D ou J do pregão é resíduo do provento anterior. A COTAHIST mantém a marca por alguns pregões: ela já estava no pregão anterior e nasceu com a sua própria mudança de distribuição no ex do provento.
- A mudança de distribuição da quebra é a do evento em ações (bonificação ou desdobramento). Esse evento está registrado na B3 e ligado à série, e o documento o confirma com a mesma razão e a mesma data.

  | Janela | Provento que deixou a marca (ex) | Evento em ações (ex) |
  |---|---|---|
  | KLBN4 31/12/2013 | dividendo de 21/03/2014 | desdobramento 1:5 em 25/03 |
  | TOTS3 31/03/2020 | dividendo de 28/04/2020 | desdobramento 1:3 em 04/05 |
  | CSMG3 30/09/2020 | dividendo extraordinário de R$ 6,4877 em 20/11/2020 | desdobramento 1:3 em 26/11 |
  | ROMI3 31/03/2024 | JCP de 01/04/2024 (pregão de entrada) | bonificação de 5% em 02/04 |
  | TASA3 31/03/2025 | dividendo de 30/04/2025 | bonificação de 10% em 08/05 |
  | ENGI3 30/09/2025 | dividendo de 27/11/2025 | bonificação de 10% em 28/11 |
  | KLBN3 30/09/2025 | dividendos intercalares de 16/12/2025 | bonificação de 1% em 18/12 |
  | BLAU3 31/12/2025 | dividendos de 19/12/2025 (antes da janela) | bonificação de 30% em 06/01/2026 |

- É um falso positivo da regra das séries (ver Pendências).
- **TASA3.** O aviso de 07/05/2025 só parcela em três vezes o mesmo dividendo de R$ 0,20268361310; não é provento novo.
- **CSMG3 (−0,79 pp).** A diferença é só de convenção: um dividendo de 12,3% do preço é reinvestido pelo Yahoo, e na variante reinvestida a diferença é de 0,00 pp.
  - O Yahoo não tem a barra de 20/11/2020 e aplica o fator na barra de 19/11 (data com). Isso não afeta a janela.
- **KLBN3.** Os dividendos intercalares são de R$ 0,18238868899 por ação, pagos em quatro parcelas iguais.
  - A B3 registra quatro registros de R$ 0,0455971722, mas a série B3 somou dois (R$ 0,09119434449), porque os iguais contam uma vez.
  - O Yahoo aplica o valor inteiro e confere com o documento.

**BLAU3 31/12/2025 (E17b-29): documental, de −25,68% para −3,40%.**
- A causa não é provento: é a barra de entrada do Yahoo.
  - Em 02/01/2026 o Yahoo traz R$ 13,91, o fechamento bruto, sem o ajuste da bonificação de 30% (3 novas para cada 10, base 05/01/2026, ex 06/01/2026).
  - Os pregões vizinhos estão ajustados: 30/12/2025 (R$ 10,8077 × 1,3 = R$ 14,05 da COTAHIST) e 05/01/2026 (R$ 11,2231 × 1,3 = R$ 14,59).
  - Com k = 1 na entrada, contra 1,3 esperado, o retorno do provedor mede a bonificação como perda de 23%.
- O JCP de 24/03/2026 (R$ 0,07576250819 por ação já bonificada) confere no Yahoo e na B3.
- A série B3 tem segmentos 0 e 1 nas pontas, por causa da quebra, então `b3_series` não se aplica.
- Valor documental: (10,26 × 1,3 + 0,07576250819 × 1,3) / 13,91 − 1 = **−3,4041%**.
  - Entrada: COTAHIST_A2026.ZIP, linha 72, 300.000 ações. Saída: linha 109982, 334.900 ações.
  - Reinvestido no ex: −3,3860%.
- Documentos: aviso 1462052, ata do CA 1462036 e fato relevante 1462056 (29/12/2025), e ata do CA 1491658 com o aviso 1491661 (18/03/2026).
- A evidência está disponível em 18/03/2026, e o retorno é conhecido na saída (31/03/2026).

## Conferências

- **Formação.** `apply_return_corrections(retornos, correcoes, strict=True)` roda sobre `data/audits/formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet` (só leitura), com o CSV e o parquet carregados por `load_return_corrections`.
  - A linha é aplicada, e o retorno fica igual ao proposto (−3,4041%).
  - `return_original` é igual ao Yahoo (−25,6815%), com `status = observed` e negócio nas duas pontas. As demais linhas ficam inalteradas.
  - Junto com as 307 linhas de `retornos/correcoes_v11.parquet`, não há chave repetida e são 308 aplicadas.
  - Não há chave em comum com as correções já gravadas na v11.1 (`E17c_subscricoes_auditoria/correcoes.csv`).
  - Detalhe em [tmp/conferencia_formacao.json](tmp/conferencia_formacao.json).
- **`provider_symbol`** é o da janela na formação v11 (BLAU3.SA). As colunas e a ordem são as do `correcoes.csv` do E03b; `correction_type = documental`.
- **Documentos.** O sha256 de cada arquivo em `fontes/` confere com `fontes.json`, e todos os trechos citados estão nos textos extraídos.
- **Série B3 × documento.** Os proventos e eventos em ações ligados pela B3 nas 8 janelas de marca residual conferem com os documentos. A exceção é a meia contagem da KLBN3 em 16/12/2025.

## Arquivos

- [montar_alvos.py](montar_alvos.py): janelas e eventos. Grava `tmp/janelas.parquet`, `tmp/eventos.parquet` e `alvos.csv`.
- [listar_ipe.py](listar_ipe.py): candidatos do índice IPE. Grava `ipe_candidatos.csv` e `ipe_indices.json`.
- [baixar_documentos.py](baixar_documentos.py): 80 documentos do RAD/CVM em `fontes/`, com o texto em `textos/` e o registro em `fontes.json`. Não baixa de novo o que já está registrado.
- [decidir.py](decidir.py): grava
  - [decisoes.csv](decisoes.csv) (as 30), com as colunas da tarefa primeiro e depois as de diagnóstico;
  - [correcoes.csv](correcoes.csv) e `correcoes.parquet` (1 linha);
  - [resultado.json](resultado.json) (itens com id, company_id, ticker, data_formacao, decisao, achado, valor_original, valor_proposto e evidencias);
  - `tmp/conferencia_formacao.json` e `manifest.json`.

Para reexecutar, da raiz, em P314, com `PYTHONUTF8=1`:

```
python data/audits/revisao_v11_1_20261004/evidencias/E17b_quebras_proventos/montar_alvos.py
python data/audits/revisao_v11_1_20261004/evidencias/E17b_quebras_proventos/listar_ipe.py
python data/audits/revisao_v11_1_20261004/evidencias/E17b_quebras_proventos/baixar_documentos.py
python data/audits/revisao_v11_1_20261004/evidencias/E17b_quebras_proventos/decidir.py
```

## Datas

- O retorno corrigido é conhecido na saída da janela.
- `data_disponibilidade_evidencia` é a maior data de entrega à CVM dos documentos primários dos eventos da janela.
- Algumas atas de CA da Fras-le foram entregues depois da saída da janela:
  - protocolo 572513, de 19/06/2017, entregue em 25/07/2017;
  - protocolo 633718, de 22/06/2018, entregue em 24/07/2018.

  Ficam registradas como estão; essas janelas são mantidas.

## Pendências e limitações

- **Regra das séries B3.** A regra de `marker_breaks` abre segmento quando a marca de dinheiro já estava no pregão anterior e a mudança de distribuição é explicada por um evento em ações ligado à barra. As 8 quebras de marca residual são esse falso positivo. Corrigir a regra exigiria reconstruir as séries, o que está fora desta pasta.
- **Fras-le.** Uma nova coleta dos proventos da FRAS na B3 ligaria a série em todas as janelas da companhia (36 pregões quebrados em FRAS3.B3), não só nestas 22.
- **Klabin, 16/12/2025.** A série B3 fica com metade dos dividendos intercalares. Janelas que usem a série nesse pregão herdariam o erro; na formação v11, a KLBN3 usa o Yahoo.
- **BLAU3.** O erro é de evento em ações (barra de entrada do Yahoo), não de provento. A janela está no grupo "dinheiro" porque a quebra é a marca D residual.
  - A triagem atribui um único grupo por janela, então o E17a (grupo ações) não tem esta chave.
  - As correções já gravadas na v11.1 foram conferidas sem chave em comum.
  - Rótulo sugerido: `corrigido_documental`.
- **Verificação independente.** Feita depois deste texto: [verificacao.json](verificacao.json), 30 itens (30 confirmado). Nota de 17/10/2026 (v12): o texto original dizia que ela faltava.
- **Limite por evento.** Duas conferências do Yahoo ficam no limite de 1e-4 (FRAS3 23/06/2017 e 06/05/2019). Elas não mudam a decisão, porque as janelas diferem em 0,00 e +0,17 pp.
- **TOTS3.** A ata dá R$ 0,13 por ação (arredondado; total de R$ 24.816.612,56). A B3 registra R$ 0,13014413, que confere dentro da tolerância. A série ligada usa o valor do documento, e o efeito é inferior a 0,001 pp.
