# E16c — Janelas novas da GPA (PCAR3) na formação v11.2 pela ligação PN → ON

Revisão v11.2, 06/10/2026. Nada fora desta pasta foi alterado (marketdata/ só foi importado, sem edição).

## Escopo

Duas janelas de 3 meses da GPA (BR_CVM_014826, `provider_symbol` PCAR3.SA, a ON) que passam a existir na formação v11.2 pela ligação PN → ON de 02/03/2020 (E20) e cujo retorno do Yahoo ainda não tinha sido revisado:

| Janela | Período | Yahoo % | Rótulo v11.2 |
|---|---|---:|---|
| 2020-03-31 | 2020-04-01 a 2020-06-30 | +18,0047 | divergente_inconclusivo |
| 2020-12-31 | 2021-01-04 a 2021-03-31 | +233,7142 | sem_comparacao_b3_quebra |

Insumos: `data/audits/formacao_v11_2_20261005/resultado_sem_correcoes` (retornos e painel), `data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet` (328 linhas), a série B3 `PCAR3.B3` de `data/research/serie_b3_20261002` (a formação v11.2 só traz a PCAR4.B3 antes de 02/03/2020), a COTAHIST à vista v11 (`cotahist_vista_v11_20261004`), o Yahoo v11 e as coletas de eventos da B3.

## Resultado

| Janela | Causa | Decisão | Yahoo % | Proposto % | Diferença (pp) | Rótulo sugerido |
|---|---|---|---:|---:|---:|---|
| 2020-03-31 | provento (fator do Yahoo fora de escala) | **b3_series** | +18,0047 | **+11,9772** | −6,03 | corrigido_para_b3 |
| 2020-12-31 | cisão com entrega de ASAI3 sem fator | **documental** | +233,7142 | **+42,5223** | −191,19 | corrigido_documental |

Duas correções em `correcoes.csv`, nenhuma suspensão.

### Artefato comum do Yahoo (a cisão da Sendas)

A barra bruta do Yahoo da PCAR3 antes de 01/03/2021 é a da COTAHIST dividida por uma constante k = 7,5523 (mediana; mínimo 7,5488 e máximo 7,5750 em 2020 a fev/2021). Exemplo: 26/02/2021, R$ 83,00 na COTAHIST e R$ 10,99 no Yahoo; o Yahoo não aplica fator na cisão (1:1 daria ≈ 4,06). Isso afeta as duas janelas de formas diferentes:

- na janela 1 as duas pontas ficam do mesmo lado e o k cancela no retorno, mas o fator de provento do Yahoo de 04/05/2020 sai fora de escala;
- na janela 2 a entrada é dividida por k e a saída não, o que dá +233,7%.

### Janela 1 (2020-03-31): provento, regra do E16

- Aviso aos acionistas de 23/04/2020 e ata da AGO/E da mesma data: dividendos de R$ 155.869.933,33, **R$ 0,582024107 por ação ON**, posição de 30/04/2020, ações ex-dividendos a partir de **04/05/2020** (dentro da janela; fechamento da véspera R$ 66,22). É o **único provento da janela**: a B3 não tem outro com data com na janela (os JCP de 2019 são anteriores) e os três avisos de aumento de capital de 24/03, 14/05 e 29/07/2020 são exercícios de opções do plano (3.774 ações no de 14/05), sem direito de preferência.
- A série B3 do papel (PCAR3.B3, ON, ISIN BRPCARACNOR3) confere com o aviso (R$ 0,582024107; dif/pré-ex 0). O Yahoo aplica fator 1,063173 em 04/05/2020 (6,32% sobre a véspera, contra 0,88% do aviso), equivalente a R$ 3,9347 por ação na escala bruta (6,8 vezes o aviso; dif/pré-ex 5,1e−2, contra o limite de 1e−4) ou R$ 0,5210 na escala do Yahoo. Não confere em nenhuma das duas.
- Série B3 sem quebra, segmento 0 nas duas pontas, volume positivo (1.353.000 e 1.659.700 ações). Pontas: COTAHIST × Yahoo reescalado por k, desvio de 1e−8.
- Decisão **b3_series**: série B3 correta e sem quebra; Yahoo não confirmado. Retorno **+11,9772%** (R$ 70,98 / R$ 63,3879 ajustado). Autoconferência pelos fechamentos oficiais com o provento do aviso reinvestido no ex: R$ 70,98 / R$ 63,95 × 66,22 / (66,22 − 0,582024107) − 1, igual à série a menos de 1e−8. Pela convenção documental do E03b (provento somado à saída) seria +11,9031%; o bruto sem provento, +10,9930%.

### Janela 2 (2020-12-31): cisão, regra do E02

- **Fatos** (fontes primárias): cisão parcial do GPA com entrega das ações da Sendas Distribuidora (**ASAI3**) aos acionistas, **uma ação da Sendas para cada ação do GPA** (fato relevante de 14/12/2020; fato relevante conjunto de 31/12/2020, em que as AGEs aprovam; fato relevante conjunto e comunicado de 19/02/2021). **Data de corte 26/02/2021**; a PCAR3 passa a "ex direito ao recebimento" e a ASAI3 negocia em **01/03/2021**; a distribuição é liquidada em 03/03/2021, dentro da janela.
- **ASAI3 na COTAHIST:** primeiro pregão 01/03/2021 (R$ 71,40; 28.592 negócios); na saída, 31/03/2021, R$ 73,84 (3.853 negócios, R$ 53,76 mi). Número de distribuição constante (100) nos 23 pregões de março; o primeiro provento da ASAI3 é de 28/04/2021, depois da saída.
- **Outras quebras ou proventos:** nenhum. A série B3 da PCAR3 só quebra em 01/03/2021 (CIS RED CAP, sem fator); não há provento em dinheiro da PCAR3 com data com na janela (o seguinte é de 05/05/2021).
- **Cálculo (regra do E02, ativo mantido até a saída):** (33,18 + 1 × 73,84 + 0) / 75,09 − 1 = 107,02 / 75,09 − 1 = **+42,5223%**. Pontas brutas da COTAHIST (entrada 04/01/2021, R$ 75,09, 829.800 ações; saída 31/03/2021, R$ 33,18, 8.195.900 ações), com volume positivo.
- **Decisão documental** (e não suspender): razão publicada antes da saída, ASAI3 com negócio na saída e preço bruto observável.

#### Divergência com o texto da tarefa (3,25 pp)

O texto da tarefa descreve o valor do ativo distribuído como o fechamento da ASAI3 **no primeiro pregão** em que negociou. A regra do E02, como está em `reconstruir.py`, no LEIA_ME e na verificação independente (e como as 10 linhas do E02 já na base), usa o fechamento **na data de saída** (ativo mantido até a saída, sem reinvestimento); o valor do 1º pregão é só sensibilidade lá. Foi usada a do E02, por consistência com a base. Se a decisão for pelo 1º pregão, o retorno vira **+39,2729%** ((33,18 + 71,40) / 75,09 − 1): basta trocar `exit_adjusted` por 104,58 em `correcoes.csv` e `retorno_proposto` correspondente. Outras sensibilidades: reinvestido na ex (convenção de fator, 1 + 71,40 / 23,33), +79,4184%; bruto sem a distribuição, −55,8130%.

## Conferências

- `apply_return_corrections(retornos, correcoes, strict=True)` sobre `resultado_sem_correcoes/retornos_formacao.parquet`, carregando o CSV e o parquet por `load_return_corrections`:
  - as 2 linhas são aplicadas e o retorno fica igual ao proposto (`b3_series` e `documental`); o original é o do Yahoo, com `status = observed` e negócio nas duas pontas;
  - as demais linhas da formação ficam inalteradas;
  - com as 328 de `correcoes_v11_2.parquet`: nenhuma chave repetida e 330 aplicadas;
  - o `provider_symbol` é o da janela (PCAR3.SA).
- **Documentos:** cada valor, data e razão usados está no texto extraído do protocolo citado (`exigir()` em `decidir.py`; a execução falha se faltar um). O sha256 de cada arquivo em `fontes/` confere com `fontes.json`.
- Detalhes em `resultado.json` (itens → componentes, pontas, escala k, conferência de provento, `conferencia_formacao`).

## Arquivos

- `baixar.py`: baixa uma fonte para `fontes/` e registra em `fontes.json` (url, sha256, bytes, consultado_em UTC, data de disponibilidade, descrição). Baixou os índices IPE de 2020 e 2021.
- `listar_ipe.py`: candidatos do índice IPE da GPA (CVM 14826), `ipe_candidatos.csv`.
- `baixar_documentos.py`: 15 documentos do RAD/CVM em `fontes/` e o texto (pdftotext) em `textos/`.
- `decidir.py`: decisões, valores, conferências. Gera `decisoes.csv`, `correcoes.csv` e `correcoes.parquet` (esquema do `correcoes.csv` do E19), `resultado.json` (itens com id `company_id|formation_date` e `alertas_sugeridos`) e `manifest.json` (sha256 das entradas e saídas).

Para reexecutar, da raiz, em P314, com `PYTHONUTF8=1`:

```
python data/audits/revisao_v11_2_20261005/evidencias/E16c_janelas_novas_instrumentos/baixar.py <url> <arquivo> "<descrição>"   # só para os dois índices IPE (veja fontes.json)
python data/audits/revisao_v11_2_20261005/evidencias/E16c_janelas_novas_instrumentos/listar_ipe.py
python data/audits/revisao_v11_2_20261005/evidencias/E16c_janelas_novas_instrumentos/baixar_documentos.py
python data/audits/revisao_v11_2_20261005/evidencias/E16c_janelas_novas_instrumentos/decidir.py
```

Os índices IPE são `https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_2020.zip` e `..._2021.zip`. O `baixar_documentos.py` não baixa de novo o que já existe.

## Datas

- O retorno corrigido é conhecido na saída da janela (30/06/2020 e 31/03/2021).
- `data_disponibilidade_evidencia`: 23/04/2020 (aviso aos acionistas de dividendos) na janela 1; 19/02/2021 (data de corte, ex e ASAI3) na janela 2. A razão já constava do fato relevante de 14/12/2020, e a ASAI3 só passou a ter preço em 01/03/2021 (antes da saída).
- Consulta às fontes: 06/10/2026 (UTC, em `fontes.json`).

## Pendências

- **Verificação independente.** Falta o `verificacao.json` que `retornos/montar_correcoes_v11_2.py` e `alertas/montar_alertas_janela_v11_2.py` exigem. A decisão da janela 1 repousa no documento (como E16-02, 03, 04 e 06); a da janela 2, na regra do E02.
- **Valor do ativo distribuído** (ver acima): 1º pregão (+39,27%) ou data de saída (+42,52%, usada).
- **Alertas** (`alertas_sugeridos` em `resultado.json` e `rotulo_sugerido` em `decisoes.csv`): 2020-03-31 → `corrigido_para_b3`; 2020-12-31 → `corrigido_documental`.
- As janelas vizinhas da GPA (2020-06-30, 2020-09-30 e 2021-03-31) têm as duas pontas do mesmo lado da cisão e não foram alteradas; a de 2020-09-30 (saída em 04/01/2021) e a de 2020-12-31 (entrada em 04/01/2021) ficam consistentes entre si.
