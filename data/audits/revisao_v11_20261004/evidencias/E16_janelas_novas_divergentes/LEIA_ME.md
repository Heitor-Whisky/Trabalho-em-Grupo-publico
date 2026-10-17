# E16 — Janelas novas da formação v11 com divergência Yahoo × B3

Revisão v11, 04/10/2026. Nada fora desta pasta foi alterado.

## Escopo

São as 17 janelas de retorno de 3 meses de [janelas_novas_divergentes_v11.csv](../../alertas/janelas_novas_divergentes_v11.csv): 13 de 1 a 5 pp e 4 acima de 5 pp. Nenhuma existia na v9. Ou a companhia é nova na v11, ou o papel passou a ser escolhido pela regra de liquidez da COTAHIST. Insumos:

- a formação v11 sem correções (`data/audits/formacao_v11_20261004/resultado_sem_correcoes`);
- o Yahoo v11;
- as séries B3 das 277, das recuperadas e das 32 novas, com os eventos vinculados de cada uma;
- as três coletas de eventos da B3;
- a COTAHIST à vista v11.

## Critérios (os já usados)

1. **Regra mecânica da v9** ([diagnosticar.py](diagnosticar.py)). É cópia de `revisao_v9_20261003/retornos/diagnosticar.py` e `comum.py`, com as mesmas funções e limiares; só os insumos são os da v11.
   - A diferença diária em log se decompõe em ações/barra e provento. A soma reproduz a janela (erro < 1e−9).
   - (a) dias identificados; (b) apoio independente; (c) movimento bruto contra o ruído do papel.
   - Resultado: `corrigir_para_b3`, `yahoo_confirmado` ou `divergente_inconclusivo`, mais a leitura estrita.
   - A v9 só diagnosticava acima de 5 pp. Aqui a regra roda nas 17.
2. **Proventos** (E03, E03b e E04). Decide o valor do aviso ou da ata do RAD/CVM, por ação, na data ex.
   - Uma fonte confere quando |D_aviso − D_fonte| / fechamento pré-ex ≤ 1e−4.
   - Registros da B3 repetidos (mesmo código, valor e data com) são parcelas quando o aviso os atribui à mesma data com (regra 2 do E04).
   - `b3_series` se a série confere com todos os eventos da janela; manter (Yahoo confirmado) se só o Yahoo confere; `documental` se nenhuma confere.
3. **Barra sem evento.** A COTAHIST é o fechamento oficial.
   - Há erro do Yahoo quando a regra da v9 decide `corrigir_para_b3` ou quando a **conferência das pontas** acha a ponta do Yahoo incompatível com o fechamento oficial, com negócio na COTAHIST nessa ponta.
   - A conferência (`endpoint_check` em diagnosticar.py) reescala o Yahoo pela mediana de k = COTAHIST/Yahoo nos pregões negociados nas duas fontes. Limite: max(p95 de |ln k/k mediano|; 0,5%), o mesmo piso da regra da v9 para barra.
   - Ela existe porque a regra da v9 só olha (entrada, saída], e uma barra ruim do Yahoo na entrada fica fora. Precedente: E03b (PETR3 2013, EVEN3 2016).
4. **Subscrição** (E10). Reconstrói-se pelo preço observado do direito quando valem cinco condições:
   - o direito negociou até a saída;
   - a proporção está em documento;
   - um tique × proporção / véspera ≤ p95 do |retorno anormal| (regra iii do E04);
   - o preço não está no piso;
   - não há outra quebra.

   Com fonte Yahoo e diferença acima de 1 pp, a janela recebe `documental`.
5. **Fechamento do plano.** Sem fonte primária ou com evidência ambígua: suspender se o erro do Yahoo é evidente; manter com alerta se não há erro identificado.

## Resultado

| E16 | Janela | Causa | Regra v9 | Pontas | Decisão | Yahoo % | Série B3 % | Proposto % |
|---|---|---|---|---|---|---:|---:|---:|
| 01 | LUPA3 31/12/2011 | barra | corrigir | entrada incompatível | **b3_series** | −36,01 | 11,84 | **11,84** |
| 02 | EUCA4 30/09/2012 | provento | inconclusiva | compatível | **b3_series** | 10,53 | 7,83 | **7,83** |
| 03 | GRND3 30/09/2012 | provento | inconclusiva | compatível | **b3_series** | 18,20 | 20,48 | **20,48** |
| 04 | LIGT3 30/09/2012 | provento | inconclusiva | compatível | **b3_series** | −3,48 | −2,39 | **−2,39** |
| 05 | GFSA3 31/03/2013 | barra | corrigir | saída incompatível | **b3_series** | −27,38 | −26,33 | **−26,33** |
| 06 | SHUL4 30/09/2013 | provento | inconclusiva | compatível | **b3_series** | −3,46 | −2,36 | **−2,36** |
| 07 | HOOT4 30/09/2014 | barra | corrigir | saída incompatível | **b3_series** | −20,75 | −22,64 | **−22,64** |
| 08 | LUPA3 30/09/2014 | barra | corrigir | entrada incompatível | **b3_series** | −87,93 | −50,00 | **−50,00** |
| 09 | HOOT4 31/12/2014 | barra | inconclusiva | entrada incompatível | **b3_series** | −7,14 | −4,88 | **−4,88** |
| 10 | PDGR3 31/12/2015 | barra | inconclusiva | compatível | **manter** (alerta) | 172,73 | 173,94 | **172,73** |
| 11 | DASA3 31/03/2016 | barra | inconclusiva | saída incompatível | **b3_series** | 7,86 | 5,97 | **5,97** |
| 12 | IFCM3 30/06/2022 | subscrição | corrigir | — | **documental** | 23,84 | 16,09 | **18,98** |
| 13 | IFCM3 30/09/2023 | fator do Yahoo sem evento | corrigir | — | **b3_series** | 27,46 | 25,36 | **25,36** |
| 14 | ONCO3 30/06/2025 | barra | corrigir | saída incompatível | **b3_series** | −38,55 | −36,15 | **−36,15** |
| 15 | FIQE3 30/09/2025 | provento + bonificação | corrigir | — | **documental** | 34,07 | 25,63 | **31,85** |
| 16 | WDCN3 30/09/2025 | barra | corrigir | entrada incompatível | **b3_series** | −27,62 | −29,00 | **−29,00** |
| 17 | RECV3 31/12/2025 | provento | inconclusiva | compatível | **manter** (Yahoo confirmado) | 40,50 | 35,85 | **40,50** |

**Totais:** 13 `b3_series`, 2 `documental` e 2 mantidas, sem suspensão. São 15 linhas em `correcoes.csv`.

### Achados

- **Barras paradas do Yahoo nas pontas** (volume 0 no Yahoo, negócio na COTAHIST):
  - LUPA3 2011 e 2014: fechamento antigo repetido por semanas, de R$ 7,97 e R$ 0,58 contra R$ 4,56 e R$ 0,14;
  - HOOT4 em 02/01/2015: R$ 0,42 contra R$ 0,41. É a saída de uma janela e a entrada da seguinte, e as duas recebem a mesma decisão;
  - DASA3 em 30/06/2016: R$ 11,49 contra R$ 11,30;
  - WDCN3 em 01/10/2025: o Yahoo repete o último fechamento do LVTC3 no primeiro pregão do código novo.
- **Barras fora do nível** (sem ser paradas): GFSA3 em 01/07/2013 (R$ 2,865 contra R$ 2,91) e ONCO3 em 30/09/2025 (R$ 3,1952, fora da grade de tique, contra R$ 3,32).
- **Proventos**:
  - **EUCA4:** um único JCP de R$ 0,190493 na ata; o Yahoo aplica o dobro.
  - **GRND3 e SHUL4:** o Yahoo rebaixa o fechamento da véspera e não aplica fator. É uma omissão do provento.
  - **LIGT3:** o Yahoo aplica 0,73 dos R$ 0,908.

  Nos quatro casos, a série B3 confere com o documento.
- **RECV3:** o fato relevante dá R$ 1,023968, em três parcelas de 0,341323/0,341323/0,341322. A série B3 contou duas, porque as duas iguais viram uma. O Yahoo está certo.
- **FIQE3:**
  - Em 30/12/2025, dividendos de R$ 0,566404454 por ação, em seis parcelas de 2026 a 2028. As ações bonificadas não recebem.
  - No mesmo dia, bonificação de 10,229824%: a versão reapresentada do aviso e da ata corrige os 10,488971% da primeira.
  - A série B3 soma uma vez cada valor repetido e fica com metade (R$ 0,283202).
  - O Yahoo divide o total pelo fechamento já ajustado, o que equivale a R$ 0,6243 por ação antiga.
  - Nenhuma das fontes confere. Documental: (4,89 × 1,10229824 + 0,042480334 + 0,566404454) / 4,55 − 1 = **31,85%**.
- **IFCM3 2022:**
  - Subscrição privada de 28,3749772539% a R$ 5,01, ex em 17/08/2022. A COTAHIST mudou a distribuição sem marca ex, e a série B3 ignorou o direito (16,09%). O Yahoo embute um fator teórico de 6,47% (23,84%).
  - O direito IFCM1 negociou até 12/09/2022, com último preço de R$ 0,50.
  - Gates do E10: tique × proporção / véspera = 0,04% contra p95 de 9,12%; banda de um tique de 0,06 pp; fora do piso.
  - Documental: (5,70 + 0,2837497725 × 0,50) / 4,91 − 1 = **18,98%**.
- **IFCM3 2023:**
  - O Yahoo aplica 1,66% em 06/12/2023 sem evento na B3.
  - O fato relevante de 07/12/2023 descreve uma oferta pública com exclusão do direito de preferência e prioridade sem negociação nem cessão ("Não será admitida a negociação ou cessão…").
  - Os bônus de subscrição vão só para quem subscreveu. Nenhum ativo foi ao acionista que não subscreveu, e a série B3 é o retorno dele.
- **PDGR3:** a saída do Yahoo equivale a R$ 4,50 contra R$ 4,52 (−0,44% em log). Fica abaixo do piso de 0,5% e não é barra parada. O volume do Yahoo é nulo em toda a janela, por efeito do ajuste dos grupamentos. A diferença passa de 1 pp só pelo nível do retorno (+173%). Sem erro identificado: mantém o Yahoo, com alerta.

## Conferências

- **Formação.** `apply_return_corrections(retornos, correcoes, strict=True)` roda sobre `resultado_sem_correcoes/retornos_formacao.parquet`, carregando o CSV e o parquet por `load_return_corrections`.
  - As 15 linhas são aplicadas, e o retorno fica igual ao proposto.
  - O original é igual ao Yahoo, com `status = observed` e negócio nas duas pontas. As demais linhas ficam inalteradas.
  - Junto com as 292 linhas de `retornos/correcoes_v11.parquet`: nenhuma chave repetida e 307 aplicadas.
  - Detalhe em [tmp/conferencia_formacao.json](tmp/conferencia_formacao.json).
- **Autoconferência das 13 b3_series.** O retorno também é calculado pelos fechamentos oficiais das pontas, com os proventos do aviso reinvestidos no ex. Diferença máxima de 1e−15 (`autoconferencia_b3` em decisoes.csv).
- **Documentos.** Cada valor por ação, proporção e data ex usado está no texto extraído do protocolo citado (`TRECHOS` em decidir.py; a execução falha se faltar um). O sha256 de cada arquivo em `fontes/` confere com `fontes.json`.
- **`provider_symbol`** de cada linha é o da janela na formação v11. A ordem das colunas é a do `correcoes.csv` do E03b.

## Arquivos

- [diagnosticar.py](diagnosticar.py): regra da v9 e conferência das pontas. Grava em `tmp/` (`janelas.parquet`, `termos.parquet`/`.csv`, `dias.parquet`, `diagnostico.csv`).
- [listar_ipe.py](listar_ipe.py): candidatos do índice IPE, com cópias locais e sha256 em `ipe_indices.json`. Gera `ipe_candidatos.csv`.
- [baixar_documentos.py](baixar_documentos.py): 27 documentos do RAD/CVM em `fontes/`, com o texto em `textos/` e o registro em `fontes.json` (url, sha256, bytes, consulta, data de entrega).
- [decidir.py](decidir.py): decisões e valores. Gera:
  - `decisoes.csv` (as 17);
  - `correcoes.csv` e `correcoes.parquet`;
  - `resultado.json` (itens com id, company_id, ticker, data_formacao, decisao, achado, valor_original, valor_proposto e evidencias);
  - `manifest.json`.

Para reexecutar, da raiz, em P314, com `PYTHONUTF8=1`:

```
python data/audits/revisao_v11_20261004/evidencias/E16_janelas_novas_divergentes/diagnosticar.py
python data/audits/revisao_v11_20261004/evidencias/E16_janelas_novas_divergentes/listar_ipe.py
python data/audits/revisao_v11_20261004/evidencias/E16_janelas_novas_divergentes/baixar_documentos.py
python data/audits/revisao_v11_20261004/evidencias/E16_janelas_novas_divergentes/decidir.py
```

O `baixar_documentos.py` não baixa de novo o que já está em `fontes.json`.

## Datas

- O retorno corrigido é conhecido na saída da janela.
- `data_disponibilidade_evidencia`:
  - nas janelas por documento, é a data de entrega do documento primário;
  - nas janelas de barra, é a saída, quando o fechamento oficial das pontas já existe.

## Pendências

- **Verificação independente.** Feita depois deste texto: [verificacao.json](verificacao.json), 17 itens (17 confirmado). Nota de 17/10/2026 (v12): o texto original dizia que ela faltava. Base de cada decisão:
  - regra da v9 e conferência das pontas, que concordam: E16-01, 05, 07, 08, 14 e 16;
  - só a conferência das pontas, com a regra da v9 inconclusiva: E16-09 e E16-11;
  - documento: E16-02, 03, 04, 06, 15 e 17;
  - E10: E16-12;
  - regra da v9 e documento: E16-13. O E10 não tem precedente de oferta prioritária numa janela.
- **Alternativas pela leitura literal.** São as três decisões que estendem as regras.
  - **E16-09 (HOOT4 2014-12-31) e E16-11 (DASA3):** pela regra da v9 sozinha ficariam `divergente_inconclusivo` e manteriam o Yahoo (−7,14% e 7,86%). A correção repousa só na conferência das pontas: barra parada do Yahoo, com volume 0, contra negócio na COTAHIST.
  - **E16-13 (IFCM3 2023):** pela leitura literal do E10 (Yahoo com fator teórico e direito sem preço observável) seria `suspend`. A decisão `b3_series` repousa no documento: o direito de prioridade é intransferível e, por isso, não tem valor para o acionista que não subscreve.
- **E16-10 (PDGR3):** mantido com alerta `divergencia_1_5pp`.
- **Alertas** (`alertas_sugeridos` em resultado.json):
  - as corrigidas passam a `corrigido_para_b3` ou `corrigido_documental`;
  - RECV3 passa a `yahoo_confirmado`.
- **FIQE3:** os dividendos são pagos de 2026 a 2028. A convenção (E03b) soma o valor declarado na saída, sem desconto.
- **Série B3 errada fora destas janelas.** Ela também erra em outros pregões das mesmas companhias:
  - parcelas repetidas da FIQE3 e da RECV3, contadas pela metade ou a menos;
  - subscrição da IFCM3 em 17/08/2022, sem ajuste.

  Janelas que usem a série B3 nesses pregões herdariam o erro. Na formação v11 essas janelas usam o Yahoo.
- **LUPA3 2014:** as duas pontas estão em BDI 58 (01/10/2014 e 02/01/2015), aceito com alerta nas recuperadas, como no E04. O alerta `bdi58_na_janela` continua valendo.
