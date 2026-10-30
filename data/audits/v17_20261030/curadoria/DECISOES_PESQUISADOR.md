# Decisões do pesquisador no ponto de parada da Fase 2 (30/10/2026)

| Tema | Decisão |
|---|---|
| FCO marcado pela ponte | **Três níveis.** (1) Substituir pela ponte as 32 linhas em que ela confere com o reapresentado, com erro de até 1,5 pp do ativo. (2) NA, com marca, nas 12 em que nenhum valor conhecido na data está certo. (3) Manter os 20 falsos positivos e as 3 linhas da AGRO3. Cenário com os valores antigos como robustez. |
| Janelas do E10 | Suspender KLBN4 2013-09, ENEV3 2014-03 e PRIO3 2014-09, com a regra das 56 já suspensas. |
| Sucessões | Cadastrar nos sinais e na liquidez. |
| GPA 2020-12-31 | Manter +42,52%, com cenário em +39,27%. |

**Por que a ponte substitui.** O TTM atual soma trimestres de bases diferentes depois de uma reclassificação do DFC. A ponte (exercício anterior + acumulado corrente − comparativo do mesmo documento) fica em base única e só usa documentos conhecidos na formação. Contra o reapresentado, nas 35 reclassificações reais, a ponte ganha em 30, e o erro mediano vai de 7,7 pp para 0,0 pp do ativo. Nos 20 falsos positivos, ela nunca ganha. Evidência em `fco/medir_substituicao.py` e `fco/medicao_substituicao.csv`.

**A declarar no texto.** O valor substituído respeita o corte de informação, mas a escolha das linhas usa o reapresentado, que é informação posterior. Isso é validação curada, não regra mecânica.

**Decisões anteriores:** `docs/pesquisa/PLANO_V17.md`.
