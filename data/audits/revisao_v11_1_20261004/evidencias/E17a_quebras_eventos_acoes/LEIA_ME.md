# E17a — Quebras da série B3 por evento em ações sem registro

Revisão v11.1, 04/10/2026. Nada fora desta pasta foi alterado.

## Escopo

São as 74 janelas de retorno de 3 meses (46 companhias) do grupo `acoes` de [janelas_triagem.csv](../../triagem/janelas_triagem.csv). Em todas, a série de retorno total da B3 quebra com `break_reason = unrecorded_stock_event` (bonificação, grupamento ou desdobramento sem registro na B3), e nenhum tema decidiu a janela.

- IFCM3 2025-09-30 fica com o tema E17c. Ela aparece em `decisoes.csv` como `remetida_E17c`, sem linha de correção.
- Restam 73 janelas tratadas aqui.

## Método

1. **Evento na data da quebra.** O diagnóstico ([diagnosticar.py](diagnosticar.py)) usa a COTAHIST à vista v11: mudança de `dist_number`, marca ex B/G no `share_spec` e razão de escala dos preços brutos, `(P_véspera − D) / P_dia`. Ele mede também o fator de ações aplicado pelo Yahoo, pela mediana de k = COTAHIST / fechamento do Yahoo em 5 pregões antes e depois.
2. **Documento.** A proporção e a data ex vêm do aviso, do fato relevante ou da ata no RAD/CVM.
   - Os documentos foram localizados pelo índice IPE ([listar_ipe.py](listar_ipe.py), com as cópias locais dos outros temas; sha256 em `ipe_indices.json`).
   - Foram baixados 208 documentos ([baixar_documentos.py](baixar_documentos.py)), com 45,9 MB, em `fontes/`, registrados em `fontes.json` (url, sha256, consulta UTC, data de disponibilidade = entrega no IPE). O texto extraído está em `textos/`.
   - [eventos_documentados.py](eventos_documentados.py) guarda, por janela, o evento, a razão, os protocolos e os trechos literais. [decidir.py](decidir.py) confere cada trecho no texto do protocolo e o sha256 de cada arquivo; a execução falha se um deles não conferir.
   - Cada quebra precisa ter um evento documentado ou ser marca remanescente.
3. **Ligação da série B3** pela convenção documental do E03b:

   retorno = (P_saída × ações acumuladas + proventos em dinheiro somados em caixa, por ação possuída na data com, sem reinvestimento) / P_entrada − 1

   - P são os fechamentos brutos da COTAHIST nas pontas.
   - As ações acumuladas somam os eventos registrados pela B3 na janela e os documentados nas quebras.
   - Os proventos vêm da B3. Quando o documento dá outro valor, vale o documento: CMIG3 2021 e 2022 e TRIS3 2025.
   - Também se calculam a ligação reinvestida (a convenção do Yahoo) e a decomposição diária da diferença em ações/barra e provento, como na v9. A soma dos dias reproduz a diferença em log (erro < 1e−9). Detalhe em `tmp/dias.csv`.
4. **Decisão** (critérios do projeto):
   - |dif| ≤ 1 pp: `concordante`, Yahoo mantido;
   - acima de 1 pp: dia e causa pela decomposição e pela fonte primária, com decisão `documental`, `manter` (`yahoo_confirmado`) ou `suspender`.

   Na documental, as pontas são os fechamentos brutos da COTAHIST, com volume positivo nas duas.

## Resultado

| Decisão | Janelas | Rótulo sugerido |
|---|---:|---|
| concordante | 69 | concordante |
| documental | 4 | corrigido_documental |
| manter | 0 | — |
| suspender | 0 | — |
| remetida_E17c | 1 | — |

**Eventos.** Há 33 bonificações, 10 desdobramentos (com marca B) e 27 grupamentos. Em 3 janelas não há evento novo. Todas as 73 têm a proporção em documento, e a regra "proporção inferida da escala, sem documento" não foi usada.

**Concordantes.** Em 51 janelas a diferença fica abaixo de 0,1 pp; em 13, entre 0,1 e 0,5 pp; em 5, entre 0,5 e 1 pp.
- A maior é ROMI3 2020 (−0,95 pp). Na convenção reinvestida ela cai a 0,00 pp: a diferença vem só de somar o JCP de R$ 1,00 em caixa.
- Também ficam perto de 1 pp:
  - ALUP3 2023 (−0,90; reinvestida −0,26) e DEXP3 2020 (−0,88; reinvestida 0,00);
  - COGN3 2014 (−0,65): o provento de 04/07/2014 no Yahoo fica cerca de 0,6% do preço acima do da B3;
  - RENT3 2013 (−0,54): barras do Yahoo fora da COTAHIST.

**As 4 correções** (`correcoes.csv`, tipo `documental`):

| Janela | Yahoo % | Proposto % | Dia e causa |
|---|---:|---:|---|
| CMIG3 2022-03-31 | 4,64 | **−0,95** | 02/05/2022: o fator de ações do Yahoo (1,30) confere. O fator de provento equivale a R$ 1,5533 = 2 × R$ 0,59741792736 × 1,3, isto é, dividendo contado duas vezes e por ação bonificada. O aviso dá R$ 0,5974 por ação antiga, sem direito das bonificadas. |
| RIAA3 2019-03-31 | −11,19 | **−12,59** | 02/05/2019: o desdobramento 1:8 confere. O Yahoo aplica 8 × R$ 0,3312 = R$ 2,65. A ata dá R$ 0,3312 por ação antes do desdobramento (R$ 20.663.760 para 62,4 milhões de ações), valor que a B3 registra. |
| EGIE3 2018-09-30 | 28,79 | **25,38** | 13/11/2018: o aviso dá dividendo intermediário de R$ 1,0000000000 por ação, valor que a B3 registra; o Yahoo aplica cerca de R$ 1,98. A bonificação de 25% (12/12) e o JCP (27/12, R$ 0,4865626949) conferem. |
| CPFE3 2015-03-31 | −8,11 | **−4,31** | 30/04/2015: o Yahoo não aplica a bonificação de 3,194510783% (k fica em 1,025076 antes e depois do ex). As barras do Yahoo desviam da COTAHIST em até 2% em vários pregões, inclusive nas pontas (+0,39% na entrada, −0,52% na saída). |

## Achados

- **Marca remanescente, sem evento novo.** A marca B de um evento que a B3 registrou continua nos pregões seguintes. No ex de um provento em dinheiro, a regra da série lê a marca como evento sem registro e quebra a série. Casos:
  - RADL3 25/09/2020: desdobramento 1:5 de 21/09;
  - SHUL4 22/04/2021: bonificação de 100% de 16/04, esta sem registro;
  - SHUL4 20/04/2022: bonificação de 100% de 14/04;
  - TRIS3 29/12/2025: bonificação de 0,30007897757 de 15/12.

  Nos quatro, a razão registrada pela B3 confere com o documento.
- **Deliberação diferente da proposta.** O fator certo está na ata ou no aviso de aprovação, e o Yahoo confere com eles:
  - RCSL4 2017: proposta de 2:1, a AGE de 24/10/2017 aprovou 2,5:1;
  - LLIS3 2017: proposta de 8:1, aprovado 7:1;
  - HRTP3 2014: proposta de 30:1, aprovado 10:1;
  - OIBR3 2023: proposta de 50:1, aprovado 10:1;
  - PDGR3 2025: fator retificado para 125:1;
  - RADL3 2023: a data ex foi corrigida para 22/05/2023.
- **Proventos em parcelas contados a menos pela série B3.** A série soma só parte das parcelas registradas:
  - CMIG3 03/05/2021, dividendo de R$ 0,6117: soma metade;
  - CMIG3 02/05/2022, dividendo de R$ 0,5974, e 27/06/2022, JCP de R$ 0,1604: soma metade em cada um;
  - TRIS3 29/12/2025, R$ 0,4282343726 em 3 parcelas: soma duas.

  Com o valor do documento, CMIG3 2021 e TRIS3 concordam com o Yahoo. Janelas que usassem a série B3 nesses pregões herdariam o erro (o mesmo padrão do E03b e do E16).
- **Proventos no mesmo ex do evento.** As bonificadas não recebem, e o valor é por ação antiga em CMIG3, ALUP3, GUAR3 e SLCE3 2019 (R$ 1,894109 por ação antes do desdobramento, R$ 0,947055 depois).
  - Na SHUL4 2021, o dividendo complementar (ex em 22/04) é por ação já bonificada (R$ 0,038403561), como a B3 registra.
- **Razão de escala.** Não serve como proporção quando o preço está no piso do tique, por exemplo LUPA3 2015 (0,0034 contra 0,002) e PDGR3 2025 (0,0141 contra 0,008). Ela só identifica o evento; a proporção vem do documento.

## Conferências

- **Formação.** `apply_return_corrections(retornos, correcoes, strict=True)` roda sobre `resultado_sem_correcoes/retornos_formacao.parquet` (só leitura), carregando o CSV e o parquet por `load_return_corrections`.
  - As 4 linhas são aplicadas, e o retorno fica igual ao proposto.
  - O original é igual ao Yahoo, com `status = observed` e negócio nas duas pontas. As demais linhas ficam inalteradas.
  - Junto com as 307 linhas de `revisao_v11_20261004/retornos/correcoes_v11.parquet`: nenhuma chave repetida e 311 aplicadas.
  - Detalhe em `tmp/conferencia_formacao.json`.
- **Esquema.** As colunas e a ordem são as do `correcoes.csv` do E03b. O `provider_symbol` é o da janela na formação v11.
- **Documentos.** O sha256 de cada arquivo usado confere com `fontes.json`, e todos os trechos citados estão nos textos.
  - Quatro atas digitalizadas não têm texto extraído (FJTA4 447141, GPCP3 792538, RSID3 446825, VIVR3 679306). Nenhuma é fonte de trecho: cada uma dessas janelas tem outro documento com o texto.

## Arquivos

- `decisoes.csv`: as 74 janelas. Traz evento, proporções documentada e de escala, fator do Yahoo, retornos ligado e reinvestido, diferença, decisão, rótulo, documentos, motivo, dias relevantes e evidência.
- `correcoes.csv` / `correcoes.parquet`: as 4 correções documentais.
- `resultado.json`: itens com id, company_id, ticker, data_formacao, decisao, achado, valor_original, valor_proposto e evidencias, mais o resumo e a conferência.
- `fontes.json`, `fontes/` e `textos/`; `ipe_candidatos.csv` e `ipe_indices.json`.
- `tmp/`:
  - `janelas.parquet`, `quebras.parquet` e `barras.parquet` (diagnóstico);
  - `dias.csv` (decomposição diária);
  - `trechos_candidatos.txt` (leitura auxiliar);
  - `baixar.log`;
  - `conferencia_formacao.json`.
- `manifest.json`: sha256 das entradas, do código, das saídas e das fontes.

## Como reexecutar (da raiz, P314, `PYTHONUTF8=1`, um processo por vez)

```
python data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes/diagnosticar.py
python data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes/listar_ipe.py
python data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes/baixar_documentos.py
python data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes/trechos_candidatos.py
python data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes/decidir.py
```

O `baixar_documentos.py` não baixa de novo o que já está em `fontes.json`. O `trechos_candidatos.py` é só auxiliar de leitura.

## Limitações

- **Verificação independente.** Feita depois deste texto: [verificacao.json](verificacao.json), 74 itens (74 confirmado). Nota de 17/10/2026 (v12): o texto original dizia que ela faltava.
- **Proventos conferidos com documento.** Só nas 4 janelas corrigidas e nas que precisaram de diagnóstico (CMIG3 2021, TRIS3 2025). Nas concordantes, os proventos são os da B3. Um erro da B3 compensado por um erro igual do Yahoo passaria despercebido.
- **Convenção.** A documental soma os proventos em caixa até a saída, sem desconto nem reinvestimento (E03b). Na CMIG3 2022 a diferença para a convenção reinvestida é de 0,2 pp.
- **Fechamentos oficiais.** A CPFE3 2015 também usa os fechamentos oficiais nas pontas. Parte da correção (cerca de 0,9 pp) vem das barras do Yahoo fora da COTAHIST, e não só da bonificação omitida.
- **Datas.** O retorno corrigido é conhecido na saída da janela. `data_disponibilidade_evidencia` é a entrega do último documento cujo valor entra no retorno, e a execução confere que ela não passa da saída. Nas correções:
  - CMIG3: 15/06/2022 (aviso do JCP);
  - EGIE3: 18/12/2018 (nova data ex do JCP);
  - RIAA3: 30/04/2019;
  - CPFE3: 29/04/2015.
