# Índice da entrega, evidências e reprodução

## Entrega para avaliação

Pasta canônica: [`data/audits/fechamento_ab_20260918`](../data/audits/fechamento_ab_20260918).

- Consulta: [`COMPARACAO_AB_FECHADA.xlsx`](../data/audits/fechamento_ab_20260918/comparison/COMPARACAO_AB_FECHADA.xlsx).
- Painéis A/B: `comparison/painel_A` e `comparison/painel_B`, em Parquet e CSV, com políticas separadas.
- Dados longos, definições e linhagem: `A_release/analytical_long.parquet` e `B_release/analytical_long.parquet`.
- Dicionário: `comparison/dicionario.parquet`; glossário: `comparison/glossario.json`.
- Seleção: `comparison/empresas_277.parquet`, `selecao_etapas.json`, `excluidas_60.parquet`, `exclusoes_pendencias.parquet` e `instrumentos_historicos.parquet`.
- Cobertura: `comparison/cobertura_*`, `disponibilidade.parquet` e `composicao_conjuntos.parquet`.
- Alterações deste fechamento: `comparison/before_after_cells.*`, `evidence_changes.*` e `closure_validation.json`.
- Integridade: `MANIFESTO_FECHAMENTO.json`, `reuse_certificate.json`, configurações e relatórios de validação.

O Excel reúne consultas legíveis. Os Parquet preservam dados completos e rastreabilidade. O EBITDA divulgado importado continua limitado a Suzano/2023. ROIC estrito, proxy e research continuam distintos. Retornos Yahoo e seus alertas não foram revalidados economicamente pela limpeza.

## Cadeia que deve permanecer disponível

| Camada | Função e motivo de retenção |
|---|---|
| `fechamento_ab_20260918` | Entrega atual, recálculo seletivo e documentação de fechamento |
| `politicas_ab_20260918/A_release` e `B_release` | Partições de origem verificadas e comparação antes/depois; usadas na retomada seletiva |
| `painel_validado_v4` e `painel_candidato_v5` | Baselines, controles e dados congelados; usados em verificações e comparação |
| Demais painéis da extração do mestrado | Histórico das correções, linhagem e documentos da construção; não usar como entrega corrente |
| `data/research/round3` a `round11` | Fontes locais, identidade/seleção, contabilidade tratada, documentos, dicionários, eventos, preços e indicadores; dependências atravessam rodadas |
| `data/exports/mestrado_20260916_200025` | Extração original, snapshots e associações Yahoo, B3, preparação de janelas e retornos congelados |
| `data/raw`, geração ativa e `database` | Funcionamento do extrator e das consultas genéricas |
| Código, testes, exemplos, dependências e ambientes | Funcionamento, instalação e reprodução |

As bases não foram movidas para uma pasta de “arquivo morto”, pois isso quebraria referências internas. A separação entre atual, histórico e suporte é feita por este catálogo. Não se presume que todas as gerações antigas sejam inúteis: a geração ativa é definida por `data/current.json`, não por ordem alfabética.

## Histórico documental resumido

1. Referência externa e identidade: [rodada 2](../docs/REFERENCE_ROUND2.md).
2. Extração real: [rodada 3](../docs/REFERENCE_ROUND3.md) e [auditoria local 4](../data/research/round4_audit/REFERENCE_ROUND4.md).
3. Tratamento e seleção congelada: [rodada 5](../data/research/round5/REFERENCE_ROUND5.md).
4. Trimestres e disponibilidade: [rodada 6](../data/research/round6/REFERENCE_ROUND6.md).
5. Liquidez e piloto de eventos: [rodada 7](../data/research/round7/REFERENCE_ROUND7.md) e [fontes/2025, rodada 8](../data/research/round8/REFERENCE_ROUND8.md).
6. Indicadores e convenções: [rodada 9](../data/research/round9/REFERENCE_ROUND9.md) e [rodada 10](../data/research/round10/REFERENCE_ROUND10.md).
7. Extrator e Yahoo: [rodada 11](../data/research/round11/REFERENCE_ROUND11.md).
8. Auditoria pública: [comparação](../data/audits/comparacao_publica_20260917/RELATORIO_COMPARATIVO.md) e [correções AUD-01 a AUD-04](../data/audits/correcoes_comparativas_20260917/RELATORIO_CORRECOES.md).
9. Rotas TTM: [revisão](../data/audits/revisao_rotas_ttm_20260917/RELATORIO_REVISAO_TTM.md) e [revisão de cobertura](../data/audits/revisao_cobertura_ttm_ebitda_20260917/RELATORIO_REVISAO_COBERTURA.md).
10. Evidência documental: [piloto](../data/audits/piloto_evidencia_documental_20260918/RELATORIO_PILOTO_DOCUMENTAL.md) e [avaliação do contrato](../data/audits/avaliacao_contrato_20260918/RELATORIO_AVALIACAO_CONTRATO.md).
11. [Comparação A/B](../data/audits/politicas_ab_20260918/RELATORIO_POLITICAS_AB.md) e [fechamento técnico](../data/audits/fechamento_ab_20260918/RELATORIO_FECHAMENTO_AB.md).

Os relatórios originais permanecem intactos. Referências históricas às seis execuções A/B abortadas descrevem tentativas da época: seus Parquet foram descartados com autorização em 18/09/2026. A justificativa, configuração, checkpoint e hash de cada arquivo descartado permanecem consultáveis. Esses checkpoints históricos não autorizam retomar tentativas obsoletas nem misturar suas saídas à entrega.

## Manutenção

[Relatório da limpeza](../data/maintenance/organizacao_20260918/RELATORIO_ORGANIZACAO.md) · [Inventário removido](../data/maintenance/organizacao_20260918/deletion_inventory.csv).

Não houve migração de dados, recálculo, mudança metodológica, novo filtro ou substituição de painel. Uma limpeza maior de bases comparadoras exigiria primeiro eliminar e validar suas dependências; ela não foi presumida segura.
