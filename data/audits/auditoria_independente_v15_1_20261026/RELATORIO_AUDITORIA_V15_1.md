# Auditoria independente da v15.1 — 26/10/2026

**Diagnóstico:** a v15.1 resolveu os problemas de lucro e corte temporal identificados na v15. Não encontrei, nos controles desta rodada, erro de dados que impeça as regressões de painel estáticas previstas para o trabalho didático. Recomendo avançar, esclarecendo a convenção contábil e o calendário do Gretl descritos abaixo. A auditoria não alterou a base, o programa ou os critérios oficiais.

| Amostra | v15 | v15.1 |
|---|---:|---:|
| Observações principais | 11.744 | 11.762 |
| Companhias | 351 | 351 |
| Conjunto ampliado | 11.458 | 11.496 |
| Conjunto de mercado | 9.443 | 9.501 |

Formações trimestrais de 30/06/2011 a 30/06/2026, com retorno futuro de três meses. São 60 datas observadas, num painel desbalanceado. Entram 18 observações de companhias já presentes; nenhuma sai. Nas 11.744 chaves comuns, símbolos, preços, datas das janelas e retornos futuros permanecem iguais.

**Correções confirmadas**

- **Iochpe-Maxion, 30/06/2023:** lucro TTM de R$ 7.563.465.000 para **R$ 215.862.000**; ROA de 52,12% para **1,49%**. **Coelce, 31/12/2021:** lucro de R$ 5.135.585.000 para **R$ 467.749.000**; ROA de 49,55% para **4,51%**. Coincidem com os valores corrigidos verificados na auditoria anterior; os documentos já eram conhecidos na formação. Ver [lucros_prioritarios_conferidos.csv](lucros_prioritarios_conferidos.csv).
- **Versões contábeis:** conferi as 2.824 exclusões por substituição antes da primeira formação: identidade do documento, versão superior e datas corretas, sem divergência. O inventário novo é exatamente o anterior menos as 2.825 versões declaradas. Nenhuma versão removida continua citada nos metadados examinados. Na exclusão adicional da Celesc, a formação de dezembro/2021 usa o ITR de junho já conhecido, sem antecipar a correção entregue em março/2022. Ver [2825_versoes_conferidas.csv](2825_versoes_conferidas.csv) e [Celesc](celesc_sem_antecipacao_da_correcao.csv).
- **116 formações da triagem:** valores antes/depois conferem. São 43 com lucro corrigido e 17 apenas com linhagem corrigida; outras 27 mantêm o par original, mas têm outra versão corrigida, com mudança de lucro em uma delas; 29 permanecem iguais. Ver [triagem_116_conferida.csv](triagem_116_conferida.csv).
- **Sinais de mercado:** comparei todas as 11.744 linhas comuns com o cálculo de corte temporal estrito salvo pela auditoria anterior. Momentum, beta CAPM, três betas Fama–French e metadados compartilhados coincidem: zero divergências em 12 colunas. Confirma a resolução do problema que afetava 128 observações de 87 companhias. Ver [corte_estrito_todas_linhas.csv](corte_estrito_todas_linhas.csv).
- **Documentos complementares:** 534.199 referências citam 20.401 documentos; dois estão no catálogo complementar e os demais no inventário. Conferi diretamente nos XML os quatro valores de FCO desses dois documentos, seus períodos e os hashes dos PDFs associados: nenhuma divergência. Ver [fontes_complementares_xml_independente.csv](fontes_complementares_xml_independente.csv). Retifico meu relatório anterior: o documento 73346, CVM 005410, é da **WEG**, não da Gerdau.
- **18 observações recuperadas:** 13 antes excluídas por lacuna interna, três por valor ausente/inválido, uma por escopo misto e uma por disponibilidade temporal. Passam pelos controles estruturais e temporais executados. Ver [relação individual](18_observacoes_recuperadas.csv).

**Verificações independentes**

- Zero duplicatas e nenhuma falha nos controles executados de lucro obrigatório, denominadores, fórmulas, liquidez e disponibilidade temporal.
- 970 limites de winsorização recalculados, todos coincidentes. Zero sobreposições estritas de retorno; 5.183 contatos entre pontas de janelas.
- 124 hashes conferidos: 105 da base, 17 do painel e dois extras do selo; todos corretos.
- CSV, Parquet e mapeamento Gretl consistentes. Planilha de estudo: mesmas chaves e nenhuma diferença nas 1.046.818 células comparadas, dentro das tolerâncias numéricas dos scripts.
- Importação no Gretl 2026b com código de saída zero: 11.762 observações válidas. As 21.060 posições da grade incluem lacunas estruturais, não novas observações reais.
- 29 testes dirigidos passaram; não foi reexecutada toda a suíte histórica.
- 3.060 cortes temporais da estimação, 36 vetores de previsão e 360 métricas reconferidos, sem divergência material. Maior diferença nas previsões: 1,42 × 10⁻¹⁴.

Resultados: [estrutura](resultado_estrutura.json), [estimação](resultado_estimacao.json), [planilha](resultado_excel_estudo.json), [refinamentos](resultado_refinamentos.json) e [Gretl](gretl.log).

**Pontos restantes e ações proporcionais**

| Ponto | Evidência e recomendação |
|---|---|
| Descrição das revisões contábeis | Os 226 pares classificados como revisão posterior à primeira formação já tinham revisão conhecida na formação específica da triagem. Tecnosolo em 30/06/2012 mantém R$ 1.151.000 da v1, embora a v2 com R$ 6.935.000 tenha sido entregue em 09/04/2012. A v1 era a informação de 31/03/2012. Explicitar a convenção de preservar o originalmente divulgado; corrigir a afirmação genérica de que qualquer revisão usaria informação futura. Atualizar todos os valores seria outra decisão metodológica, não correção automática. |
| Calendário do Gretl | O CSV conserva códigos trimestrais corretos, mas a importação monta 60 períodos e comprime 2011T4, sem observações. Um passo entre 2011T3 e 2012T1 equivale a dois trimestres. Antes de usar defasagens, diferenças ou métodos sensíveis à distância temporal, preservar esse trimestre como lacuna estrutural ou utilizar o recorte contínuo desde 2012. Não foi encontrado par de ROAs efetivamente observados atravessando o salto; os modelos estáticos conferidos não são invalidados. |
| Cobertura | 2011 tem seis observações. Há 30 companhias com menos de oito linhas finais, somando 110 linhas; 108 têm menos de 20. Descrever essas limitações e distinguir tempo de listagem de quantidade de observações utilizáveis. Um recorte desde 2012 é opção simples para a apresentação principal. Não recomendo exclusão automática dessas empresas nem restaurar critérios já retirados pelo projeto. |
| Interpretação econômica | O maior R² fora da amostra é 0,004732; apenas 79 de 2.088 especificações são positivos. Isso não demonstra capacidade preditiva relevante. Manter marcas e sensibilidades existentes, comparar modelos na mesma amostra e evitar escolher resultados por significância. |

Evidências das ressalvas: [revisões já conhecidas](revisoes_posteriores_primeira_formacao_ja_conhecidas.csv), [teste de calendário](verificar_calendario_gretl.inp) e [log do calendário](calendario_gretl.log).

**Limite da conclusão:** os controles demonstram coerência e ganho de cobertura sob os critérios adotados. Não certificam economicamente todas as fontes nem provam maximização absoluta do universo histórico. Não foi refeita a pesquisa documental de cada empresa anteriormente excluída. As hipóteses contábeis e de eventos já sinalizadas continuam sendo limitações documentadas.

**Recomendação:** usar a v15.1 como versão de trabalho, ajustar a descrição das revisões e tratar o calendário caso sejam empregados operadores temporais no Gretl. Esta rodada não justifica uma nova reconstrução ampla da base.
