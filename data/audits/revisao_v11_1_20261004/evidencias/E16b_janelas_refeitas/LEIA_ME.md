# E16b — Janelas refeitas na v11.1 com divergência Yahoo × B3

Revisão v11.1, 04/10/2026. Nada fora desta pasta foi alterado.

## Escopo

Três janelas de retorno de 3 meses que entram na base ou mudam de rótulo na v11.1, com diferença Yahoo × série de retorno total da B3 acima de 1 pp:

| Janela | Papel | Origem | Yahoo % | Série B3 % | B3 − Yahoo (pp) |
|---|---|---|---:|---:|---:|
| Braskem 31/12/2013 (02/01 a 31/03/2014) | BRKM3.SA | o E14 trocou BRKM5 por BRKM3, mas o rótulo "concordante" veio da BRKM5 | −8,4947 | −12,6250 | −4,13 |
| Braskem 31/03/2014 (01/04 a 30/06/2014) | BRKM3.SA | idem | −16,6049 | −12,6287 | +3,98 |
| Celesc 30/09/2013 (01/10/2013 a 02/01/2014) | CLSC4.SA | entra na base com a sucessão CLSC6 → CLSC4 (E19), que antecipa a maturação | +4,8203 | −3,3097 | −8,13 |

As diferenças conferem com a auditoria independente (`mercado/CASOS.csv` e `mercado/CLSC4_tres_candidatos.json`). Nenhuma das três janelas tem correção na v11 nem nos outros temas da v11.1 (E17a, E17b, E17c, E19).

Insumos:

- a formação v11 sem correções (`data/audits/formacao_v11_20261004/resultado_sem_correcoes`);
- o Yahoo v11;
- a série B3 das 277 (`serie_b3_20261002`), com os eventos vinculados;
- as três coletas de eventos da B3;
- a COTAHIST à vista v11.

## Critérios (os do E16 da v11, sem regra nova)

1. **Regra mecânica da v9.** [diagnosticar.py](diagnosticar.py) é cópia do `diagnosticar.py` do E16, com as mesmas funções e limiares. Só mudam duas coisas:
   - a lista de janelas;
   - o símbolo B3, que sai do `provider_symbol` da janela (BRKM3.SA → BRKM3.B3) e é conferido com o ticker do painel. Assim o Yahoo da BRKM3 não é comparado com a série B3 da BRKM5.
2. **Proventos** (E03, E03b, E04 e E16).
   - Decide o valor do aviso ou da ata do RAD/CVM, por ação, na data ex.
   - Uma fonte confere quando |D_aviso − D_fonte| / fechamento pré-ex ≤ 1e−4.
   - A decisão é `b3_series` se a série confere com todos os eventos da janela, `manter` se só o Yahoo confere e `documental` se nenhuma confere.
   - Um fator de provento do Yahoo dentro da janela, num pregão sem provento documentado, faz o Yahoo não conferir (precedente: E16-13).
3. **Data ex na saída** (E03b). O fechamento de saída já é ex, e quem tinha a ação na data com recebe o provento. O provento, portanto, entra na janela.
   - `b3_series` usa os valores ajustados da série nas pontas. A série reinveste o provento no ex, pelo fator P/(P − D), como o Yahoo.
   - Precedentes do E03b com `b3_series` e ex na saída: LEVE3 2012-09-30, MOVI3 2019-06-30 e CLSC4 2021-12-31.
4. **Pontas.** A conferência das pontas do E16 (`endpoint_check`) acha as seis pontas compatíveis: Yahoo e COTAHIST são iguais, com volume positivo.

## Resultado

| Janela | Causa | Regra v9 | Pontas | Decisão | Yahoo % | Proposto % | Rótulo sugerido |
|---|---|---|---|---|---:|---:|---|
| BRKM3 31/12/2013 | provento em data ex errada no Yahoo | inconclusiva | compatível | **b3_series** | −8,4947 | **−12,6250** | corrigido_para_b3 |
| BRKM3 31/03/2014 | provento em data ex errada no Yahoo | inconclusiva (estrita: corrigir) | compatível | **b3_series** | −16,6049 | **−12,6287** | corrigido_para_b3 |
| CLSC4 30/09/2013 | provento (o Yahoo aplica o dobro) | inconclusiva | compatível | **b3_series** | +4,8203 | **−3,3097** | corrigido_para_b3 |

**Totais:** três `b3_series`, sem suspensão, com três linhas em `correcoes.csv`.

Em `decisoes.csv`, `diferenca_pp` = (retorno_b3 − retorno_yahoo) × 100. Nas três janelas, o proposto é igual ao da série B3.

### Achados

- **Braskem: o Yahoo da BRKM3 põe o dividendo de 2013 em 27/03/2014 em vez de 10/04/2014.**
  - **O dividendo.** O aviso aos acionistas de 09/04/2014 (IPE 418936) e a ata da AGO de 09/04/2014 (IPE 427020) dão R$ 0,606188802 por ação ON, PNA ou PNB (R$ 482.593.324,83). O ex é 10/04/2014, e 09/04 é a "Brazilian Record Date".
  - **Na B3.** A COTAHIST tem a marca ex 'D' e muda a distribuição de 110 para 111 em 10/04/2014. A série B3 aplica o valor do aviso nesse pregão.
  - **No Yahoo.** O Yahoo da BRKM3 aplica um fator de 1,047271 em 27/03/2014, equivalente a R$ 0,606188 sobre a véspera de R$ 13,43. É o mesmo valor (dif/pré-ex 5,5e−8), em outra data.
  - **Por que 27/03.** A AGO estava marcada para 26/03/2014. O edital de cancelamento e convocação (IPE 415379, datado de 25/03/2014 e entregue no IPE em 24/03/2014) a adiou para 09/04/2014. O Yahoo pôs o ex no pregão seguinte à data original.
  - **Sem outros proventos.** A proposta da administração (IPE 418023) diz que não houve antecipação de dividendos nem JCP no exercício.
  - **Janela de 31/12/2013.** Não há provento com ex na janela. O retorno é o dos fechamentos oficiais (R$ 16,00 → R$ 13,98, −12,625%), que a série reproduz. O Yahoo (−8,49%) embute um dividendo que ainda não existia.
  - **Janela de 31/03/2014.** O dividendo tem ex dentro da janela, em 10/04. A série B3 confere, e o Yahoo não aplica nada na janela (−16,60%).
  - **Barra do Yahoo em 09/04/2014.** O fechamento do Yahoo é R$ 12,71, já o preço ex teórico (13,32 − 0,606), contra R$ 13,32 na COTAHIST. Não é ponta e não muda o retorno. A regra da v9 o vê como dois termos de ações que se anulam.
  - **Por que o rótulo estava errado.** A BRKM5 do Yahoo tem o fator em 10/04/2014, por isso o rótulo "concordante" valia para a BRKM5. Ele não valia para a BRKM3.
- **Celesc: o Yahoo aplica o dobro do JCP de 02/01/2014.**
  - **O JCP.** A ata do CA de 12/12/2013 (IPE 404704) e o aviso de 13/12/2013 (IPE 404786) dão um único JCP de R$ 49.214.940,00: R$ 1,32440517 por PN e R$ 1,20400470 por ON. Os detentores em 30/12/2013 recebem, e as ações ficam ex "a partir de 31 de dezembro de 2013".
  - **A data ex.** Não houve pregão em 31/12/2013, então o primeiro pregão ex é 02/01/2014, a saída da janela. A COTAHIST marca 'X' e muda a distribuição de 107 para 108. Para a B3, o último dia com é 30/12/2013.
  - **Sem segundo JCP.** O índice IPE não tem outro aviso aos acionistas nem fato relevante da Celesc entregue de 21/09/2013 a 28/02/2014 (`ipe_candidatos.csv`). Isso descarta um segundo JCP com o mesmo ex, a outra leitura possível do dobro do Yahoo.
  - **O provento entra na janela.** O fechamento de saída (R$ 15,99) já é ex, e quem tinha a ação em 30/12 recebe o JCP.
  - **As fontes.** A série B3 confere: fator 18,40 / (18,40 − 1,32440517) = 1,077561. O Yahoo aplica fator 1,168166, equivalente a R$ 2,648810 (2,0000 vezes o aviso).
  - **Janela seguinte.** A janela de 31/12/2013 entra em 02/01/2014. O fator fica na entrada e não a afeta: Yahoo e B3 dão 3,1895%.

### Sensibilidade de convenção (não é a correção)

Pela convenção documental do E03b (provento somado à saída, sem reinvestimento), os retornos seriam:

- **CLSC4 2013-09-30:** (15,99 + 1,32440517) / 17,82 − 1 = **−2,8372%**, contra −3,3097% da série;
- **BRKM3 2014-03-31:** (11,25 + 0,606188802) / 13,49 − 1 = **−12,1113%**, contra −12,6287%.

A correção usa a série B3, que reinveste no ex. É a convenção do Yahoo e de todas as outras janelas da base com ex na saída. Precedente: E03b, CLSC4 2021-12-31 `b3_series`. As duas leituras concordam no essencial: o JCP entra na janela uma vez, não duas.

## Conferências

- **Formação.** `apply_return_corrections(retornos, correcoes, strict=True)` roda sobre `resultado_sem_correcoes/retornos_formacao.parquet`, carregando o CSV e o parquet por `load_return_corrections`.
  - As três linhas são aplicadas, e o retorno fica igual ao proposto.
  - O original é igual ao Yahoo, com `status = observed` e negócio nas duas pontas.
  - O `provider_symbol` é o da janela na formação (BRKM3.SA e CLSC4.SA).
  - As demais linhas ficam inalteradas.
- **Junto com as correções da v11.** As 307 linhas de `retornos/correcoes_v11.parquet` e as 3 deste tema não repetem chave, e as 310 são aplicadas. Também não há chave em comum com `correcoes.csv` do E17a, E17b, E17c e E19.
- **Autoconferência.** O retorno é recalculado pelos fechamentos oficiais das pontas (COTAHIST) com os proventos do aviso reinvestidos no ex. A diferença para a série é menor que 1e−9.
- **Documentos.** Cada valor por ação e data ex usada está no texto extraído do protocolo citado (`TRECHOS` em decidir.py; a execução falha se faltar um). O sha256 de cada arquivo em `fontes/` confere com `fontes.json`.
- **Detalhes.** Ficam em [tmp/conferencia_formacao.json](tmp/conferencia_formacao.json) e em `resultado.json` (itens → evidencias).

## Arquivos

- [listar_ipe.py](listar_ipe.py): candidatos do índice IPE da CVM, a partir de cópias locais de outros temas (sha256 em `ipe_indices.json`). Gera `ipe_candidatos.csv`.
- [baixar_documentos.py](baixar_documentos.py): baixa os 8 documentos do RAD/CVM para `fontes/`, com o texto em `textos/` e o registro em `fontes.json` (url, sha256, bytes, consulta, data de entrega).
- [diagnosticar.py](diagnosticar.py): regra da v9 e conferência das pontas. Grava em `tmp/` (`janelas.parquet`, `termos.parquet`/`.csv`, `dias.parquet`, `diagnostico.csv`).
- [decidir.py](decidir.py): decisões, valores e conferências. Gera:
  - `decisoes.csv`, com as colunas company_id, formation_date, ticker, retorno_yahoo, retorno_b3, retorno_proposto, diferenca_pp, causa, decisao, rotulo_sugerido, documento e motivo;
  - `correcoes.csv` e `correcoes.parquet`, no esquema exato do E03b;
  - `resultado.json`, com itens de id `company_id|formation_date` e `alertas_sugeridos`;
  - `tmp/conferencia_formacao.json`;
  - `manifest.json`.

Para reexecutar, da raiz, em P314, com `PYTHONUTF8=1`:

```
python data/audits/revisao_v11_1_20261004/evidencias/E16b_janelas_refeitas/listar_ipe.py
python data/audits/revisao_v11_1_20261004/evidencias/E16b_janelas_refeitas/baixar_documentos.py
python data/audits/revisao_v11_1_20261004/evidencias/E16b_janelas_refeitas/diagnosticar.py
python data/audits/revisao_v11_1_20261004/evidencias/E16b_janelas_refeitas/decidir.py
```

O `baixar_documentos.py` não baixa de novo o que já está em `fontes.json`.

## Datas

- O retorno corrigido é conhecido na saída da janela.
- `data_disponibilidade_evidencia` é a data de entrega do documento primário:
  - CLSC4: 13/12/2013;
  - BRKM3: 09/04/2014.
- Na BRKM3 de 31/12/2013, o aviso é posterior à saída. O edital de 24/03/2014, anterior a ela, já punha a AGO, e portanto o ex, depois da saída. O retorno vem dos fechamentos oficiais.

## Pendências

- **Verificação independente.** Como no E16, falta a verificação adversarial: o `verificacao.json` que `retornos/montar_correcoes_v11_1.py` e `alertas/montar_alertas_janela_v11_1.py` exigem.
- **Base das decisões.** As três repousam em documento (aviso e ata), como os proventos do E16 (E16-02, 03, 04 e 06).
  - A regra da v9 fica `divergente_inconclusivo` nas três. Na BRKM3 de 31/03/2014, a leitura estrita dá `corrigir_para_b3`.
  - O teste do movimento bruto não separa as fontes nesses dias: o ruído do papel tem p95 de 4 a 6%.
- **Formação v11.1.** A conferência rodou na formação v11 sem correções, como pedido. O `montar_correcoes_v11_1.py` exige a janela na formação v11.1 sem correções, com o mesmo `provider_symbol` (BRKM3.SA e CLSC4.SA). É preciso reconferir quando ela existir. A sucessão CLSC6 → CLSC4 do E19 é de 2012 e não deve mudar o papel da janela de 30/09/2013.
- **BRKM3.** Outras janelas da BRKM3 fora destas duas não foram revistas aqui. A barra do Yahoo em 09/04/2014 não é ponta de nenhuma janela da formação v11.
- **Alertas** (`alertas_sugeridos` em resultado.json e `rotulo_sugerido` em decisoes.csv): as três janelas passam a `corrigido_para_b3`.
