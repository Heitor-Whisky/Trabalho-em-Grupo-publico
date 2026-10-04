# E12: Fictor/Atom (CVM 015423) e a cisão da Atom Educação (CVM 027677)

Revisão v11, fase 1 (evidências). Nada fora desta pasta foi alterado.

## Conclusão

O regime Atom (31/03/2017 a 10/12/2024) tem duas fases:

| Período | Atividade preponderante | Classificação | Decisão |
|---|---|---|---|
| até 30/03/2017 (Inepar Telecom) | holding de telecomunicações paralisada, sem receita, em RJ do grupo Inepar | sem atividade | excluir |
| exercícios de 2017 e 2018 | mesa proprietária (day trade, arbitragem, títulos, crédito) com capital próprio | **financeira** | excluir |
| exercícios de 2019 a 10/12/2024 | educação e publicações do segmento financeiro; mesa residual | **não financeira** | **incluir por `company_periods`** |
| desde 11/12/2024 (Fictor, depois FASA; RJ desde 17/04/2026) | holding de proteína animal, novo negócio | fora da continuidade | excluir |

**Regra de classificação:** em cada exercício, a parcela financeira é medida na DRE consolidada como (receitas financeiras 3.06.01 + ganhos de capital líquidos positivos fora de 3.06.01) / (receita de venda 3.01 + essas receitas). O exercício é financeiro quando essa parcela passa de 50%.

| Exercício | 2017 | 2018 (DFP v3) | 2019 | 2020 | 2021 | 2022 | 2023 | 9M2024 |
|---|---|---|---|---|---|---|---|---|
| Parcela financeira (%) | 100,0 | 51,1 | 5,6 | 11,1 | 4,3 | 5,9 | 10,3 | 3,0 |

- **2018 nos ITRs:** 100% no 1T18, 99,6% no 2T18 e 64,1% no 3T18.
- **FRE 2018, item 7.2:** "principal foco operações de daytrade e arbitragem", com 80% das receitas esperadas dessas operações.
- **De 2019 a 2024:** a parcela financeira fica entre 1,2% e 32,2% nos 18 ITRs acumulados; o máximo é o 1T20.

**Proposta:**

```json
{"company_id": "BR_CVM_015423", "start": "2020-06-30", "end": "2024-12-10"}
```

O texto do `reason` está em `resultado.json`.

- **`start` em 30/06/2020:** é a primeira formação com demonstração PIT de 2019 em diante. A DFP 2019 v2 e os ITRs de 2019 v2 foram entregues em 22/05/2020; o ITR 1T20, em 25/05/2020.
  - As versões que sobreviveram nos dados abertos dos ITR 2T17 a 3T19 e das DFP 2017 e 2018 foram entregues entre 26/04/2019 e 22/05/2020. Por isso, nenhuma formação de 31/12/2017 a 31/03/2020 tem demonstração com até 200 dias.
  - Um `start` em 30/06/2018 dá as mesmas 13 linhas na regra principal. Mas, no cenário sem limite de idade, ele daria 21 linhas, usando os ITR de 2018 (exercício financeiro).
  - Um `start` em 31/03/2017 contaria o ITR 1T17 na maturidade e daria 16 linhas.
- **`end` em 10/12/2024:** é o último pregão de ATOM3 com direito às ações da Atom Educação. A janela da formação de 30/09/2024 sai em 02/01/2025 e contém três eventos: a AGE de 17/10, quando ATOM3 subiu de 2,48 para 4,05; o ex-cisão de 11/12, uma distribuição sem fator; e a troca de código e ISIN para FICT3 em 19/12. Qualquer `end` entre 30/09/2024 e 01/01/2025 dá as mesmas linhas.

**Estimativa:** 13 linhas brutas, de 30/06/2021 a 30/06/2024. Com o fator 0,938 da round14, ficam 12,2 calibradas.
- **Regra usada:** a da round14, com demonstração de até 200 dias, presença de pelo menos 95% no ano anterior e maturidade de 4 datas dentro do período.
- **Presença de ATOM3:** 100% em todas as 17 datas do período.
- **Por que fica abaixo das 15 a 22 linhas do plano:** a disponibilidade PIT explicada acima.

**Leitura estrita:** se qualquer operação com capital próprio contar como financeira, a companhia rende 0 linhas. Isso fica como sensibilidade.

**Setor das linhas recuperadas:** `Emp. Adm. Part. - Sem Setor Principal`, com macro-setor `Holdings sem setor principal`. É o setor do FCA vigente de 2017 v6 a 2024 v2. O setor atual do cadastro, `Emp. Adm. Part. - Alimentos` (Consumo), é anacrônico para essas linhas.

## Cisão da Atom Educação (027677)

| Data | Evento | Fonte |
|---|---|---|
| 17/10/2024 | AGE aprova a cisão, a alienação de controle e o novo objeto social | ITR 3T24; FRE 2024 v4, item 1.12 |
| 18/10/2024 | Registro da Atom Educação na CVM | FCA |
| 30/11/2024 | Data contábil da cisão citada na DFP 2024 (nota 1); diverge do FRE | DFP 2024 |
| 11/12/2024 | Cisão efetiva e controle transferido | FRE 015423 2024 v4, itens 1.1, 1.12 e 1.14; FRE 027677 2024 v5, item 1.12 |
| 11/12/2024 | Ex-cisão de ATOM3 (dist 106 → 107; 3,85 → 2,85) e primeiro pregão de ATED3 (1,57) | COTAHIST |
| 19/12/2024 | Primeiro pregão de FICT3 | COTAHIST |

A Atom Educação continua excluída: tem menos de 5 anos de ITR e DFP. Ela não é encadeada à 015423.

## Fontes

As fontes estão em `fontes/`, registradas em `fontes.json` com sha256. As 36 foram conferidas na retomada, e nenhum download novo foi feito nela.
- **RAD/ENET:** DFP de 2018 a 2024, ITR 3T24, FRE de 2018 a 2024 da 015423 e FRE 2024 da 027677.
- **Dados abertos da CVM:** FRE e FCA de 2016 a 2026.

Também foram lidos, sem gravar nada fora desta pasta:
- `data/research/round5/canonical` (DRE e datas de entrega);
- `data/research/cotahist_vista_v11_20261004`;
- o calendário da formação v9;
- o fator de calibração em `round14/resumo.json`.

## Scripts

Rodar da raiz do projeto, nesta ordem:
1. `baixar.py` e `baixar_rad.py` (downloads, já feitos);
2. `extrair_fre.py` (tabelas FRE/FCA);
3. `extrair_textos.py` e `extrair_fre_textos.py` (PDF → `textos/`; precisam do Python do Anaconda base, que tem PyMuPDF);
4. `analisar.py` (composição, documentos, pregões e estimativa);
5. `setor_periodo.py` (setor por período, datas e entregas do FCA);
6. `gravar_resultado.py` (`resultado.json`).

## Tabelas (`tabelas/`)

- `composicao_resultado_anual.csv`, `composicao_resultado_itr_acumulado.csv`, `dre_composicao_todos_escopos.csv`
- `setor_por_periodo.csv`, `datas_cisao_controle.csv`, `fca_indice_entregas.csv`, `documentos_015423_entrega_cvm.csv`
- `estimativa_linhas_por_data.csv` (5 cenários) e `estimativa_linhas_resumo.csv`
- `pregoes_tickers_cotahist.csv`, `pregoes_em_torno_da_cisao.csv`, `manifest_analise.json`

## Limitações e pendências

- **Decisão do pesquisador:** a classificação depende de adotar a regra de predominância acima de 50%.
- **Precedente:** a mesma verificação deve valer para os 11 emissores da referência com setor "Sem Setor Principal".
- **Fases seguintes:** a 015423 não está no painel v10g nem nas 335. As linhas exigem a rodada contábil v11 (fase 5) e a coleta de mercado de ATOM3 (fase 4); o número final depende dos filtros de indicadores e de retorno.
- **Lucro do 1T24:** inclui IR/CS diferido de 20.049 mil, revertido na DFP 2024. A linha de 30/06/2024 precisa de alerta ou de sensibilidade.
- **FCA:** os dados abertos guardam só a última versão de cada ano. Em todas as versões que sobreviveram de 2017 a 2024, o setor é "Sem Setor Principal".
- **Receitas de 2018:** na DFP 2018, parte da linha "publicações educacionais e atividades de mesa" é educação. A parcela de 51,1% pode estar superestimada, mas o FRE 2018 confirma que a atividade preponderante era a mesa.
