# Auditorias e correções

Cada pasta registra uma etapa: configurações, rodadas, travas e decisões. A entrega vigente é a **v10g** ([catálogo](../../ENTREGA_FINAL/catalogo.json), [LEIA_ME](../exports/v10g_20261003/LEIA_ME_V10G.md)), e a base didática oficial é a **v9** ([LEIA_ME](../exports/mestrado_didatico_v9_20261003/LEIA_ME_BASE_DIDATICA_V9.md)).

## Releases da v10

| Pasta | Conteúdo | Papel hoje |
|---|---|---|
| `v10g_20261003` | Insumos contábeis das 58 companhias recuperadas na [round14](../research/round14/LEIA_ME.md) (anexos `*_v10g` de contas, documentos e controles, com as linhas da v10f primeiro e intactas), configurações das etapas, piloto de 11 companhias e verificação da rodada das 335 contra a v10f (PIT, reapresentado e ICPC 09). As rodadas gravaram em `C:\motor_execucoes`, uma área só de passagem; as saídas finais estão nesta pasta (`pit/`, `restated/`, `icpc09/`), conferidas pelo sha256, e as configurações em `desempenho_20261003/configs/run_*_v10g.json`. [LEIA_ME](v10g_20261003/LEIA_ME.md) | **Rodadas vigentes** (PIT, reapresentado e ICPC 09 da entrega v10g) |
| `formacao_v9_20261003` | Formação v8 sobre o painel v10g, com os candidatos, os preços do Yahoo e as séries da B3 das recuperadas, em duas passadas: sem correções (insumo da revisão) e com as 23 correções de retorno. As linhas das 277 são idênticas às da v8, exceto nas janelas corrigidas e na proveniência. [LEIA_ME](formacao_v9_20261003/LEIA_ME.md) | Insumo da base didática v9 |
| `revisao_v9_20261003` | Pontos 1 e 4 do [plano da v9](../../docs/pesquisa/PLANO_BASE_V9_ADIADO.md): divergências Yahoo × B3 decididas por consenso entre a regra mecânica e a verificação independente (23 correções: 20 nas 277 e 3 nas recuperadas) e alertas de proventos e de fontes por janela. [LEIA_ME](revisao_v9_20261003/LEIA_ME.md) | Insumo da formação e da base didática v9 |
| `didatico_v9_20261003` | Metadados de linhagem v10g, gerador da configuração v9, travas (formações v5–v8 e bases v4–v8 idênticas com o código novo), comparação v8 × v9 e log do Gretl. [LEIA_ME](didatico_v9_20261003/LEIA_ME.md) | Insumo e verificação da base didática v9 |
| `v10f_20261002` | ITR 2026 anexado aos insumos congelados; rodadas `pit_completo2` e `restated_completo2` (lacunas, manifestos e painéis largos; o painel longo e as partições saíram na [limpeza de 04/10/2026 (b)](../maintenance/limpeza_20261004b/LEIA_ME.md), e o piloto e as etapas intermediárias na [de 03/10/2026](../maintenance/limpeza_20261003/LEIA_ME.md)) e `icpc09_completo2` completa; integração e reintegração com gravação limitada em memória (equivalência no piloto em `teste_integracao/`). [LEIA_ME](v10f_20261002/LEIA_ME.md) | Insumos da v10g (contas, documentos, controles e configurações); `pit_completo2/lacunas_final` é a base da trava da v10g; `icpc09_completo2` é a referência da conferência ICPC 09 das 277. As conferências PIT e reapresentada das 277 na v10g ficam só em registro. |
| `desempenho_20261003` | Desempenho do motor: a rodada PIT completa caiu de 136 min de cômputo para 43 min, com conteúdo idêntico à v10f; trilha por referência (contratos `+lineage-ref` em `contratos/`), cerca de 8 vezes menor. Inclui a amostra de 20 companhias, o executor, os indicadores de progresso e as ferramentas de comparação, verificação e medição. As rodadas pesadas gravam em `C:\motor_execucoes`, só de passagem: as saídas finais vêm para o projeto e o resto é apagado. [LEIA_ME](desempenho_20261003/LEIA_ME.md) | Código e regras vigentes para gerar novas bases (v10g em diante); configurações e locais das rodadas da v10g |
| `formacao_v8_20261002` | Formação v7 sobre o painel v10f, com a série de retorno total da B3 para os papéis sem Yahoo (132 papéis com série; 64 com algum retorno observado) e o CDI. [LEIA_ME](formacao_v8_20261002/LEIA_ME.md) | Insumo da base didática v8 |
| `didatico_v8_20261002` | Metadados de linhagem v10f, gerador da configuração v8, travas (formações v5/v6/v7 e bases v4–v7 idênticas com o código novo) e comparação v7 × v8. | Insumo e verificação da base didática v8 |
| `contrato_por_observacao_20261002` | Contrato de dependências por observação: 554 companhia-rodadas idênticas às da v10d; pico de 14,9 para 7,2 GB. [LEIA_ME](contrato_por_observacao_20261002/LEIA_ME.md) | Verificação do código vigente do contrato |
| `formacao_v7_20261002` | Formação v6 estendida até 30/06/2026, com a marca de datas além do painel e o papel mais negociado como alternativa. [configuração](formacao_v7_20261002/formacao.json) | Insumo da base didática v7 |
| `didatico_v7_20261002` | Travas (formações v5/v6 e bases v4/v5/v6 idênticas com o código novo) e comparação v6 × v7. | Verificação da base didática v7 |
| `formacao_v6_20261002` | Candidatos por classe (planilha de referência, 51 linhagens de renomeação validadas), liquidez pelo Yahoo na data de formação, escolha ON > PN > Unit e retornos com Ibovespa. [configuração](formacao_v6_20261002/formacao.json) | Insumo da base didática v6 |
| `didatico_v6_20261002` | Travas de regressão (formação v5 e bases v4 e v5 idênticas com o código novo) e comparação v5 × v6. | Verificação da base didática v6 |
| `formacao_v5_20261002` | Painel de formação por datas comuns e retornos trimestrais a partir dos preços do Yahoo (13.714 companhia-datas, 60 datas). [configuração](formacao_v5_20261002/formacao.json) | Insumo da base didática v5 |
| `didatico_v5_20261002` | Metadados de linhagem das regressoras da v5 e trava de regressão da v4 com o código novo (12 tabelas idênticas). | Insumo e verificação da base didática v5 |
| `didatico_v4_20261002` | Metadados de disponibilidade do crescimento em base única para a base didática v4. [script](didatico_v4_20261002/preparar_metadados.py) | Insumo da base didática v4 |
| `v10e_20261002` | Validação externa: leitura independente com o GetDFPData2 sobre os mesmos ZIPs (0 inexplicadas) e amostra de 166 valores no Status Invest (0 inexplicadas). [LEIA_ME](v10e_20261002/LEIA_ME.md) | Evidência de validação da v10d |
| `v10d_20261001` | Catálogo de rótulos v2, dicionários e contrato v10d, rodadas `pit_completo` e `restated_completo` (lacunas, manifestos e painéis largos; a linhagem e as partições saíram na [limpeza de 03/10/2026](../maintenance/limpeza_20261003/LEIA_ME.md)), trava e reclassificações, `executar_limitado.py` | Registro da entrega v10d (PIT e reapresentado); `pit_completo/lacunas_final` é a base da trava da v10f; contrato `dependency_contract_v10d.json` e `executar_limitado.py` continuam em uso pela v10f. As etapas intermediárias e a linhagem duplicada da regeneração saíram na limpeza de 02/10/2026. |
| `v10c_20261001` | Variante reapresentada (configurações), etapa ICPC 09 (`icpc09_completo`) | ICPC 09 usado pela entrega v10d; a rodada reapresentada foi removida e substituída pela da v10d |
| `v10b_20260930` | DFP 2010 como histórico, catálogo de datas v2, documentos e contas candidatas v10b, `completo2` | **Insumos vigentes** (documentos, controles, contas das etapas básica e legada); de `completo2` ficaram só a sinalização de lacunas (`lacunas_final`, base da trava PIT) e os manifestos; a linhagem saiu na [limpeza de 02/10/2026](../maintenance/limpeza_20261002b/LEIA_ME.md) |
| `v10a_20260929` | Corte adiado, crescimento entre observações, ano fiscal fora de dezembro; política B v10a e contrato v10a | Política de comparabilidade vigente (`policy_B_v10a.json`) |

## Insumos das rodadas vigentes (não mover nem apagar)

As configurações da v10d apontam para estas pastas anteriores:

- `flexibilidade_fundamentos_B_20260926`: dicionários base das etapas e a política de comparabilidade registrada nelas; a rodada usa `v10a_20260929/policy_B_v10a.json`.
- `heranca_escopo_final_B_20260926`: política de herança de escopo (`scope_policy.json`) e regras de controle documental.
- `consistencia_series_B_20260926`: contas e evidência documentais (`documentary_accounts`, `documentary_evidence`) e o contrato de dependências da integração.
- `politicas_ab_20260918`: valores divulgados (`disclosed_values`).
- `continuidade_fundamentos_B_20260918`, `recuperacao_cobertura_B_20260926`, `fundamentos_abrangente_B_20260918` e `lacunas_fundamentos_B_20260918`: evidência de precisão documentada (`precision_evidence`). Além disso, `continuidade_fundamentos_B_20260918/excel_aux_mestrado` alimenta a aba Empresas do Excel.

Antes de mover ou apagar qualquer pasta aqui, procure o nome dela nas configurações vigentes (`data/audits/v10g_20261003/*.json` e `data/audits/desempenho_20261003/configs/*_v10g.json`, que ainda leem insumos da v10f, v10d, v10b e anteriores; e `data/audits/v10f_20261002/*.json`) e nos manifestos. Ver também [retenção](../../docs/operacao/RETENCAO.md).

## Bases de comparação

- `lacunas_v9_20260929`: censo de lacunas da v9 (linha de base da v10a).
- `comparacao_publica_20260917`: comparação pública anterior, com o código de ferramentas externas (GetDFPData2, brasa, brFinance, Global-Data-Finance); os resultados foram retirados em limpezas.

## Histórico

`aderencia_didatica_20260927`, `avaliacao_contrato_20260918`, `consistencia_mestrado_20260926`, `correcao_fundamentos_B_20260918`, `correcoes_comparativas_20260917`, `fechamento_ab_20260918`, `fundamentos_basicos_B_20260918`, `heranca_escopo_B_20260926`, `piloto_evidencia_documental_20260918`, `revisao_cobertura_ttm_ebitda_20260917`, `revisao_rotas_ttm_20260917`, `validacao_academica_v9_20260926` e `configs` registram etapas anteriores à v10. A descrição de cada uma está nos relatórios dessas etapas e em [docs/CATALOGO.md](../../docs/CATALOGO.md).

Limpezas e o que foi retirado: [data/maintenance](../maintenance/README.md).
