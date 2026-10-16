# E16b — Verificação adversarial independente

Revisão v11.1, 04/10/2026. Esta verificação gravou só `verificacao.json` e este arquivo. Não houve mudança de valor nem de tipo, por isso não há `correcoes_verificadas.csv`.

## Parecer

Nenhuma das três decisões foi refutada: as três são **confirmadas** como `b3_series`, com os valores de `correcoes.csv`.

| Janela | Papel | Yahoo % | Final % | Veredito | Causa confirmada |
|---|---|---:|---:|---|---|
| BR_CVM_004820 2013-12-31 | BRKM3.SA | −8,4947 | **−12,6250** | confirmado | O Yahoo aplica em 27/03/2014 o dividendo cujo ex é 10/04/2014 |
| BR_CVM_004820 2014-03-31 | BRKM3.SA | −16,6049 | **−12,6287** | confirmado | O Yahoo omite na janela o dividendo de ex em 10/04/2014 |
| BR_CVM_002461 2013-09-30 | CLSC4.SA | +4,8203 | **−3,3097** | confirmado | O Yahoo aplica o dobro do JCP de ex em 02/01/2014 (a saída) |

## O que foi conferido, sem reusar os scripts do coletor

- **Documentos.**
  - O sha256 dos 8 arquivos de `fontes/` confere com `fontes.json`.
  - Extraí o texto com PyMuPDF, sem usar `textos/`.
  - Rebaixei do RAD 410416, 415379, 418023, 418936 e 404704, todos com sha256 idêntico. Para 427020, 404786 e 419532 o RAD devolveu uma página vazia. O conteúdo deles repete o de documentos idênticos: 404704 traz os mesmos termos de 404786, e 418936 traz o mesmo valor de 427020.
  - **Braskem.**
    - O edital 415379 adia a AGO de 26/03/2014 para 09/04/2014. Ele é datado de 25/03 e tem entrega em 24/03 no índice IPE.
    - O índice IPE também lista, em 21/03/2014, o comunicado "Alteração do Calendário de Eventos" (415224, não aberto: o RAD devolveu página vazia).
    - A proposta 418023 (Anexo 9-1-II) dá R$ 0,606188802 e diz que não houve antecipação de dividendos nem JCP.
    - O aviso 418936 dá R$ 0,606188802 por ON, PNA ou PNB, com ex a partir de 10/04/2014 e Brazilian Record Date em 09/04.
    - A ata 427020 dá R$ 482.593.324,83, ou R$ 0,606188802 por ação.
  - **Celesc.** A ata do CA 404704 e o aviso 404786 dão um único JCP de R$ 49.214.940,00, a R$ 1,32440517 por PN e R$ 1,20400470 por ON. Os detentores são os de 30/12/2013, com ex a partir de 31/12/2013.
- **COTAHIST v11.**
  - BRKM3: "ON N1" e distribuição 110 de 02/01 a 09/04/2014, sem nada em 27/03. "ON ED N1" e 110→111 só em 10/04.
  - CLSC4: não houve pregão em 31/12/2013. Em 02/01/2014, "PN EX N2" e 107→108; de 03/01 em diante, "PN EJ N2", isto é, só juros.
  - A marca "EX" de 02/01/2014 é a do primeiro pregão do ano e aparece em dezenas de papéis.
- **Eventos B3** (as quatro coletas).
  - BRKM: só o DIVIDENDO de 0,606188802, com último dia com em 09/04/2014. Nenhum outro evento de 06/2013 a 12/2014.
  - CLSC4: um só JCP PN de 1,32440517 (com 30/12/2013). O seguinte é de 30/04/2014, fora da janela.
  - Os eventos vinculados da série batem com isso.
- **Índice IPE.**
  - Celesc, de 01/09/2013 a 28/02/2014: um único aviso de provento.
  - Braskem, de 01/11/2013 a 15/07/2014: só 418936 e 419532, que muda apenas o ex dos ADRs.
- **Série B3 (`serie_b3_20261002`).** Nas três janelas há um único segmento, sem quebra, e as pontas ajustadas, volumes e segmentos são os de `correcoes.csv`.
- **Yahoo v11.**
  - BRKM3.SA: fator 1,047271 em 27/03/2014, igual a R$ 0,606188 sobre 13,43, e nada na janela de 2014-03-31.
  - BRKM5.SA: o fator está na data certa, 10/04/2014. É daí que veio o rótulo "concordante" herdado.
  - CLSC4.SA: fator 1,168166, igual a R$ 2,648810 = 2 × 1,32440517.
  - CLSC3.SA: R$ 2,408009 = 2 × 1,20400470. A duplicação é do Yahoo, nas duas classes, e não um segundo JCP.
- **Recálculo** pelos fechamentos oficiais, com o provento do aviso reinvestido no ex:
  - 13,98/16,00 − 1 = −12,6250%;
  - (11,25/13,49) × 13,32/(13,32 − 0,606188802) − 1 = −12,6287%;
  - (15,99/17,82) × 18,40/(18,40 − 1,32440517) − 1 = −3,3097%.

  A diferença máxima para o CSV é de 2e−16.
- **Formação v11.1** (`formacao_v11_1_20261004/resultado_sem_correcoes`).
  - As três janelas existem com o mesmo `provider_symbol` (BRKM3.SA e CLSC4.SA), as mesmas datas e o Yahoo de `decisoes.csv`, com status `observed`.
  - `apply_return_corrections(..., strict=True)`, com o CSV e o parquet carregados por `load_return_corrections`, aplica as 3 linhas. As outras 17.686 ficam inalteradas.
  - `theme_rows("E16b_janelas_refeitas")` de `retornos/montar_correcoes_v11_1.py` aceita as 3 linhas com este `verificacao.json`.
  - Não há chave em comum com as 307 correções da v11 nem com E17a, E17b, E17c ou E19.

## Convenção da CLSC4 (ex na saída)

O fechamento de saída (02/01/2014) já é ex, e quem tinha a ação em 30/12 recebe o JCP, que portanto entra na janela uma vez. A escolha `b3_series` segue o precedente do E03b: com ex na saída e a série conferindo, a decisão foi `b3_series` em LEVE3 2012-09-30, MOVI3 2019-06-30 e CLSC4 2021-12-31. A CLSC4 2023-06-30 ficou documental só porque a série errou. O E16-02 (EUCA4, JCP único dobrado pelo Yahoo) também ficou `b3_series`.

Pela convenção documental, o retorno seria **−2,8372%** (+0,47 pp). Aqui ela coincide com o retorno exato do pregão ex, (P_ex + D)/P_pré. A diferença é só o fator P/(P − D) aplicado no pregão de saída, e o precedente desempata. A sensibilidade fica registrada.

Na BRKM3 2014-03-31, a alternativa documental seria −12,1113%. Na 2013-12-31 não há provento, e as duas convenções coincidem.

## Observações (sem efeito no valor)

- A janela seguinte da CLSC4 (2013-12-31) entra em 02/01/2014, já ex: Yahoo = B3 = 3,1895%, sem dupla contagem.
- Na BRKM3 2013-12-31, o aviso (09/04/2014) é posterior à saída. O retorno vem dos fechamentos oficiais e é conhecido na saída. O edital, entregue antes da saída, já punha a AGO depois dela.
- Rótulo de alerta sugerido para as três: `corrigido_para_b3`.
