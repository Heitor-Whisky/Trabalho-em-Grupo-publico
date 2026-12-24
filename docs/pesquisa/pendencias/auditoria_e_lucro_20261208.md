# Auditoria de 08/12/2026 e identidade do lucro

Parte das [pendências abertas](../PENDENCIAS_PROXIMA_VERSAO.md). Revisto em 24/12/2026: o relato das medições já encerradas saiu daqui e está no histórico deste arquivo (`git show bb01d0c2:docs/pesquisa/pendencias/auditoria_e_lucro_20261208.md`).

## 0p. Estresse da base de 08/12/2026: o que a rodada inteira nova corrige

### Auditoria independente de 08/12/2026 (PRs 1 a 10)

Leitura cética de tudo o que entrou em 07 e 08/12/2026. Relatório: https://claude.ai/artifact/7fcZ5URrfFfdHr95Lht2DE. **Todos os achados estão corrigidos ou decididos**, e o que muda valor passa a valer na rodada inteira nova:

| Achado | Como ficou |
| --- | --- |
| 1. O EBITDA divulgado de último recurso era apagado pela receita da integração | Corrigido em `analytical_contract` |
| 2. Preparo sem `--quebras-receita` desligava regras em silêncio | O preparo para; a reprodução da v17 pede `--contratos-v17` |
| 3. Divulgado sem conferência de tamanho | **Decidido (08/12, "Faixa pela D&A das fontes"):** o divulgado menos o EBIT fica entre metade da menor e o dobro da maior D&A das fontes; fora, NA com causa |
| 4. Controle da tesouraria em escala trocada cego no meio de uma sequência | Corrigido. **Piso decidido em 08/12: 2% das emitidas.** O erro no sentido contrário foi lido na conferência T2 |
| 5. Causas sem mapa nas lacunas | Corrigido |
| Acumulado do conflito de rotas sem trava | Medido na E2 e decidido em 13/12 (abaixo) |
| Caixa operacional fora da rota da DRE | Decidido em 08/12: segue à parte |
| 7. Detector da companhia-veículo cego ao ativo zero ou ausente | Três decisões de 13/12, em [contas_e_versoes.md](contas_e_versoes.md) |
| Conflito de divulgados por igualdade exata, visão reapresentada e digest do catálogo | Tolerância de 0,5%; PRs 88 e 95 |
| 9. Erro provado sem a data da prova | Feito, abaixo |
| Classe sem negócio com direitos econômicos; gatilho do aumento de capital | Programados, em [liquidez_da_classe.md](liquidez_da_classe.md) e [quantidade_de_acoes.md](quantidade_de_acoes.md) |

### Lucro de doze meses e rotas (A3)

O motor escolhia a rota do TTM de cada variável sozinha, e em 20 linhas de 9 companhias o lucro não fechava com LAIR, IR e descontinuadas (o caso da Estrela em 2022). Decisões do pesquisador, já programadas:

- **08/12/2026, "Mesma rota para os quatro":** hoje contida na [rota única da DRE](dre_rota_unica.md). O controle `identidade_lucro_ttm` do portão de qualidade lista o que não fechar.
- **08/12/2026, "Preferir o acumulado":** quando o acumulado e a soma dos trimestres discordam além da tolerância, entra o acumulado, marcado.
- **13/12/2026, desempate na visão reapresentada:** o ITR seguinte decide, e a soma só vence se ele a confirmar. **"Só com anual da DFP original"** e **"Manter só o anual original":** com o anual refeito, o acumulado fica. Código em `marketdata/live/next_document.py` (PR 91).

**Fica para depois da rodada, no computador:** contar as linhas com rotas misturadas (EBIT pela soma e lucro pelo acumulado; 55 de 182 linhas na medição m1b). É só contagem, não muda regra. Das 49 células em que a soma vence, 47 são de 2026 e voltam ao acumulado quando a DFP de 2026 chegar.

### Erro provado com a data da prova (achado 9)

**Decidido (13/12/2026, "Corrige, com a data da prova" e "O último documento citado"):** a correção fica no mês, porque a quantidade de ações é um fato do mês, e a data da entrega do último documento citado é gravada, para o estudo poder filtrar. Quem investia no mês não tinha essa informação em 278 das 830 linhas mensais medidas então.

**Feito em 24/12/2026:** a base leva a marca `capitalizacao_prova_posterior`, verdadeira quando a capitalização da linha foi corrigida por documento entregue depois do mês. Ela entra no passo da capitalização da cadeia (`marketdata/cadeia_base/capitalizacao.py`), com controle próprio, sem mexer no fecho de imports da rodada. A data exata continua na tabela da capitalização (`erro_provado_data_prova`). **Ampliado em 24/12/2026** (auditoria do programa, achado D1; pesquisador, cartão "Marcar todas, numa coluna só"): a marca lia só o registro do erro provado (13 meses no ensaio com a FF3 2.25 definitiva), e a FF3 corrige outros 702 com documento posterior ao mês. A marca passa a cobrir todos (`PROOF_COLUMNS`), e o recibo grava `capitalizacao/prova_posterior.csv`, com as colunas que marcaram e a data da prova mais tardia. O FRE mantido por informação posterior marca sempre, sem o teste da data (revisão independente do PR 213: na 023574, de 11/2019 a 03/2020, a data gravada era a de um ITR que não confirmava o número).

### Bateria de estresse de 08/12/2026 (A1 a A4)

Relatório: https://claude.ai/artifact/Cynsqh2RaLMVdyDrXqTKx1. A1 e A2 estão em [contas_e_versoes.md](contas_e_versoes.md); A4, em [quantidade_de_acoes.md](quantidade_de_acoes.md). **Menores, a olhar na lista de controles da rodada nova:** Brasilagro 2023-03 com `cfo_assets_pct` bruto não conhecido na formação e `model_all_known_at_signal` verdadeiro; Ybyrá 2023-03 e 2023-06 com PL maior que o ativo; ativo zero na Belora e na Revee; giro vazio da Padtec 2017-03 com receita positiva; `return_extreme_review` não marca quedas.
