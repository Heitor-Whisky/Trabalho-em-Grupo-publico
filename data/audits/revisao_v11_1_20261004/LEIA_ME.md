# Revisão v11.1 (04/10/2026): resposta à auditoria independente da v11

Esta pasta trata os achados da [auditoria independente de 04/10/2026](../auditoria_independente_v11_20261004/RELATORIO_AUDITORIA_V11.txt) ([achados priorizados](../auditoria_independente_v11_20261004/ACHADOS_PRIORIZADOS.csv)) e gera a [base didática v11.1](../../exports/mestrado_didatico_v11_1_20261004/LEIA_ME_BASE_DIDATICA_V11_1.md). O pesquisador aprovou o plano em 04/10/2026, com todas as recomendações.

**Critérios aprovados que não mudam:** lucro obrigatório, financeiras excluídas, companhias em recuperação judicial incluídas e mínimo de 20 observações só como cenário.

**A regra de toda correção é a mesma da v11:** fonte primária ou evidência mecânica conclusiva, confirmada por um verificador adversarial independente. As versões anteriores não foram alteradas. As chaves novas do programa ficam desligadas por padrão, e as travas confirmam que as configurações antigas reproduzem suas saídas.

## Achados da auditoria e tratamento

| Achado | Classe | Tratamento | Resultado |
|---|---|---|---|
| CVCB3 31/03/2023 (+27,89%) | erro comprovado | E17c: retorno passivo, sem aporte (prioridade intransferível) | +17,7852% (documental) |
| IFCM3 31/12/2024 (+120,26%) | erro comprovado | E17c: critério E10, preço observado do direito IFCM1 | +140,3530%, com `subscricao_banda_maior_1pp` (um tique = 14,25 pp) |
| ONCO3 30/09/2025 (−16,87%) | erro comprovado | E17c: critério E10, sem bônus condicionados a aporte | −19,6968% |
| VVEO3 30/06/2026 (+12,86%) | erro comprovado | E17c: regra do piso | suspensa |
| BRKM3 31/12/2013 e 31/03/2014 (rótulo herdado da BRKM5) | erro comprovado de rótulo e de retorno | alerta refeito por instrumento; E16b | −12,6250% e −12,6287% (série B3); o Yahoo antecipou o ex do dividendo |
| VLID3 31/12/2024 (alerta desatualizado) | erro de rótulo | rótulo pela decisão final do E04 | `yahoo_confirmado` |
| IFCM3 2025 ×4 e ONCO3 31/03/2024 (documentação incompleta) | pendência | E17c | IFCM3 03/2025 e 06/2025 suspensas (piso); IFCM3 09/2025, 12/2025 e ONCO3 03/2024 concordantes |
| As outras janelas com quebra da série B3 sem decisão | pendência | triagem de 114 janelas (E17a, E17b, E17c) | 102 concordantes, 8 documentais, 4 suspensas |
| Celesc CLSC6 → CLSC4 desconectada | pendência comprovada | E19: sucessão na liquidez | entram 30/06, 30/09 e 31/12/2013; 30/09/2013 corrigida pelo E16b (−3,3097%: o Yahoo dobra o JCP com ex na saída) |
| Universo de 486 não é censo | limitação | [conciliação](universo_486_conciliacao/LEIA_ME.md) com a COTAHIST | 430 das 437 não financeiras negociadas; 3 antecessoras fora do alcance |
| Histórico curto (120 companhias abaixo de 20 linhas) | limitação aceita | cenário mantido; impacto documentado | [impacto_minimo_20](../didatico_v11_1_20261004/impacto_minimo_20.json) |
| Hipóteses contábeis (TTM, individual presumido, dívida, arrendamentos) | limitação aceita | marcas por linha e cenários | `sem_individual_presumido`, `sem_ttm_trimestres_aceitos` |
| Originais inadmissíveis no Gretl (5 de FCO, 2 de giro) | ajuste de exportação | NA no `base_gretl` | base_principal guarda o original com a marca |
| `volume_basis` com o rótulo do Yahoo | erro de metadado | rótulo pelo volume usado | `b3_cotahist_financial_volume` |
| "Sobreposições" que são pontas compartilhadas | erro de descrição | relatório separado | 3.715 pontas compartilhadas, 0 sobreposições estritas |
| Restrição do Gretl × cenário reprocessado | esclarecimento | documentado | 8.939 × 8.864 linhas |
| Convenção de proventos (reinvestimento × caixa) | convenção | documentada | ver o LEIA_ME da base |

**Achados novos desta revisão:**
- **AES Tietê (E19-GETI): erro comprovado.** Três fontes independentes o confirmam: o coletor do E19, a conciliação do universo e o verificador. O GETI3 e o GETI4 são ações da AES Tietê S.A. (CVM 18350), enquanto as demonstrações da BR_CVM_018970 até 2015 são as da holding Brasiliana. Aplicou-se a regra já aprovada de não ligar emissores diferentes (a do SMLE3):
  - o GETI3 sai dos candidatos;
  - o TIET4 perde o antecessor GETI4 e passa a valer de 04/01/2016;
  - saem 11 linhas e, por maturação, mais 4 de 2017.
- **Mais seis sucessões de código e três janelas atravessadas (E19).**
- **Cinco erros do Yahoo em quebras da série B3 (E17a e E17b).**

## Temas

| Tema | Assunto | Itens | Verificação | Decisão aplicada |
|---|---|---:|---|---|
| [E17a](evidencias/E17a_quebras_eventos_acoes/LEIA_ME.md) | Quebras da série B3 por evento em ações sem registro (bonificação, desdobramento, grupamento) | 74 | 74 confirmados | 69 concordantes; 4 documentais (CMIG3 2022, RIAA3 2019, EGIE3 2018, CPFE3 2015); 1 remetida ao E17c |
| [E17b](evidencias/E17b_quebras_proventos/LEIA_ME.md) | Quebras da série B3 por provento em dinheiro sem registro | 30 | 30 confirmados | 29 concordantes; BLAU3 2025-12-31 documental (−3,4041%) |
| [E17c](evidencias/E17c_subscricoes_auditoria/LEIA_ME.md) | Subscrições e as quatro janelas da auditoria | 11 | 11 confirmados | 3 documentais, 4 suspensas, 4 concordantes |
| [E19](evidencias/E19_sucessoes_codigos/LEIA_ME.md) | Sucessões de código na mesma companhia | 7 + 3 janelas + GETI | todos confirmados | 6 ligadas na liquidez; AES Tietê não; 3 janelas `succession_documental`; GETI retirado |
| [E16b](evidencias/E16b_janelas_refeitas/LEIA_ME.md) | Janelas refeitas por instrumento ou novas com divergência | 3 | 3 confirmados | BRKM3 ×2 e Celesc 2013-09-30 pela série B3 |

Triagem das janelas: [triagem/montar_triagem.py](triagem/montar_triagem.py) e [janelas_triagem.csv](triagem/janelas_triagem.csv). São as janelas da base v11 com `sem_comparacao_b3_quebra` sem decisão, mais as quatro da auditoria.

## Programa (chaves novas, desligadas por padrão, com testes)

- **Formação** ([formation_panel.py](../../../marketdata/services/formation_panel.py)):
  - `inputs.liquidity_successions` (`liquidity_successions`): antes da data da sucessão, o símbolo novo é medido nos pregões do antecessor e a sua história começa na validade dele. Falha se faltar o candidato ou os pregões do antecessor; o manifesto registra os pregões emprestados;
  - `liquidity_volume_basis_label`;
  - o tipo de correção `succession_documental` (price source `documental_code_succession`), que a preparação aceita com saída depois do fim da ocorrência do código antigo.
- **Preparação** ([estimation_preparation.py](../../../marketdata/services/estimation_preparation.py)):
  - `inputs.row_flags` (marcas por linha, para os `scenario_flags` e o Gretl);
  - `gretl_export.inadmissible_originals_as_na`;
  - `overlap_report = "split"`.
- **Alertas:** o [construtor v11.1](alertas/montar_alertas_janela_v11_1.py) só herda o alerta da v9 quando a janela é a mesma e tira o rótulo da decisão final verificada: sugestões dos temas E16, E17 e E16b e lista explícita, item a item, para E02, E03b, E04 e E10.

## Saídas

| Pasta | O que tem |
|---|---|
| [evidencias/](evidencias) | Os temas acima, cada um com coleta, fontes (sha256), `verificacao.json` e `verificacao.md` |
| [retornos/](retornos) | [montar_correcoes_v11_1.py](retornos/montar_correcoes_v11_1.py): `correcoes_v11_1.parquet` (325 = 307 da v11 + 18 novas) e `decisoes_retorno_v11_1.csv` (inclusive as 102 mantidas) |
| [alertas/](alertas) | `alertas_janela_v11_1.parquet`, `rotulos_por_decisao_v11_1.csv` (124), `janelas_refeitas_v11_1.csv` (94), `janelas_para_revisao_v11_1.csv` (0) e `alertas_comparabilidade_v11_1.csv` (434) |
| [hipoteses/](hipoteses) | `marcas_hipoteses_v11_1.csv` e o resumo por variável e hipótese |
| [universo_486_conciliacao/](universo_486_conciliacao) | Conciliação das 486 com os 608 códigos da COTAHIST |
| [travas/](travas) | [rodar_travas.py](travas/rodar_travas.py): formações v5 a v9, v11-a e v11 e bases v4 a v9, v11-a e v11 idênticas às oficiais. A exceção é a v11-a sem correções, cuja saída oficial é anterior à entrada da Fictor nos insumos; [conferir_v11a_sem_correcoes.py](travas/conferir_v11a_sem_correcoes.py) mostra que só a Fictor e a proveniência do arquivo de séries mudam |
| [../formacao_v11_1_20261004](../formacao_v11_1_20261004) | Formação v11.1: sucessões, candidatos com a correção GETI, configurações e resultados |
| [../didatico_v11_1_20261004](../didatico_v11_1_20261004) | Configuração, trava v11 → v11.1, impacto do mínimo de 20 e script do Gretl |

## Para decisão do pesquisador (não aplicado)

1. **Três conversões de PN em ON com a ON já listada:** UGPA4 → UGPA3 (17/08/2011), ELPL4 → ELPL3 (27/11/2017) e PCAR4 → PCAR3 (02/03/2020).
   - **O que se ganharia:** liquidez para cerca de 4 formações cada.
   - **O que exige:** uma regra própria. A ON antiga negociava pouco antes da troca, e a sucessão só poderia valer a partir da data da troca.
2. **Direito no preço mínimo com banda até 1 pp:** hoje é tratado como preço observado e fica fora de `sem_subscricoes_incertas`, como na v11. Incluir esses casos no cenário é uma escolha de sensibilidade.
3. **Convenção na saída:** Celesc 30/09/2013 com o JCP reinvestido no ex (série B3, −3,31%) ou em caixa (−2,84%).
4. **Coletas a refazer, sem efeito na base:**
   - os proventos da Fras-le na B3 (a coleta parou em 2002);
   - a regra de quebra das séries B3, que tem falsos positivos de marca D/J/B residual, apontados pelo E17a e pelo E17b.
