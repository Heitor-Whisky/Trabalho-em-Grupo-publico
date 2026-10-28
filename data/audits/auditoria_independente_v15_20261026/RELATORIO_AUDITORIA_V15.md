**Auditoria independente da base v15 — 26/10/2026**

A v15 melhora substancialmente a cobertura histórica, mas ainda precisa de uma correção dirigida antes de ser congelada para os resultados finais. Foram confirmados dois lucros incorretos recuperados de versões originais e uma exceção temporal que afeta os indicadores de mercado de 128 observações. Esses achados justificam ajustes localizados, preservando os ganhos da versão.

A avaliação considera o objetivo didático do mestrado: explicar e prever retornos percentuais futuros, com lucro obrigatório, empresas não financeiras e manutenção das empresas em recuperação judicial. As mudanças de critérios declaradas na v15 foram tratadas como escolhas metodológicas adotadas; esta auditoria não exige restaurar o cenário conjunto dos critérios anteriores.

A entrega oficial e o programa foram apenas lidos. Os arquivos desta pasta contêm os recálculos, as diferenças e as evidências. Os 105 arquivos acompanhados mantiveram o mesmo conteúdo durante a auditoria.

**Ganhos confirmados**

| Medida | v14.1 | v15 | Variação |
|---|---:|---:|---:|
| Observações da base principal | 11.124 | 11.744 | +620 (+5,57%) |
| Companhias | 346 | 351 | +5 |
| Observações completas do conjunto ampliado | 10.891 | 11.458 | +567 |
| Observações completas do conjunto de mercado | 9.002 | 9.443 | +441 |
| Formações internas excluídas, entre a primeira e a última incluída de cada empresa | 1.190 | 859 | −331 (−27,82%) |
| Lacunas internas de beta, dentro das linhas da base | 38 | 4 | −34 |
| Lacunas internas de momentum, dentro das linhas da base | 397 | 389 | −8 |
| Lacunas internas de B/M, dentro das linhas da base | 205 | 218 | +13 |

Entraram 636 linhas e saíram 16. As entradas estavam anteriormente excluídas por indisponibilidade temporal da regressora (197), ausência de demonstração selecionada (152), ponta sem negociação (118), liquidez (70), regressora ausente/inválida (40), instrumento/retorno indisponível (31), escopo misto (22) e lacuna contábil interna (6). Esses números descrevem o motivo anterior da exclusão; não são uma decomposição causal isolada de cada mudança de regra.

O principal avanço está na recuperação de períodos de empresas que já participavam da amostra. As cinco companhias novas somam somente sete observações: Pró Metalurgia, Docas de Imbituba, Sultepa e Dtcom, uma cada; Vigor, três. Nenhuma empresa da v14.1 desapareceu por completo. As 16 saídas estão individualizadas com a nova causa, sem evidência suficiente nesta auditoria para recomendar sua reinclusão automática.

Fontes: [entradas](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/entradas.csv>), [saídas](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/saidas.csv>), [empresas novas](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/empresas_novas.csv>), [recontagem das lacunas](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/lacunas_recontadas.csv>) e [mudanças por variável](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/alteracoes_variaveis.csv>).

**Correção prioritária 1 — versões originais devolveram erros de lucro à base**

A coleta de versões antigas é útil para reconstruir a informação histórica. Entretanto, a primeira versão não deve prevalecer sobre uma correção inequívoca que já estava disponível na data da formação.

| Caso | Formação | Lucro TTM na v15 | TTM com a correção do trimestre identificado | ROA atual → recalculado, mesmo denominador |
|---|---|---:|---:|---:|
| Iochpe-Maxion, referência 1T2023 | 30/06/2023 | R$ 7.563.465.000 | R$ 215.862.000 | 52,12% → 1,49% |
| Coelce, referência 3T2021 | 31/12/2021 | R$ 5.135.585.000 | R$ 467.749.000 | 49,55% → 4,51% |

Na Iochpe, a versão 1, documento 125917, registra R$ 7.348.005.000 de lucro trimestral consolidado. A versão 2, documento 125941, registra R$ 402.000. Ambas foram entregues em 08/05/2023, antes da formação de junho. A v15 usa a primeira no trimestre que compõe o TTM.

Na Coelce, a versão 1, documento 109235, traz R$ 4.750.879.000 para o trimestre. O acumulado de nove meses no próprio documento é R$ 359.282.000, e o de seis meses é R$ 276.239.000: a diferença é R$ 83.043.000. A versão 3, documento 109442, de 04/11/2021, confirma esse lucro trimestral, antes da formação de dezembro.

Conferi diretamente o conteúdo dos dois XML originais e os valores corrigidos nos CSV oficiais da CVM guardados no projeto. Portanto, o leitor reproduziu valores presentes nas versões antigas; o problema está em aceitar e propagar esses valores apesar das correções conhecidas. Não é uma inferência baseada somente no tamanho do lucro.

A winsorização não resolve a origem do erro: os ROAs usados após o tratamento ainda ficam em 48,97% e 48,48%. Os dois casos não recebem a marca de escala suspeita. Os TTM recalculados acima substituem apenas o trimestre identificado, sem regenerar o restante da base.

O que precisa melhorar: rever a seleção e o reaproveitamento de versões já corrigidas antes da formação, reconciliar valores trimestrais com acumulados e recalcular as variáveis e os limites afetados. Depois, refazer as estimações dependentes desses dados.

A triagem ampliada localizou 116 formações, de 61 companhias, com diferenças materiais entre contas de lucro de documentos referenciados na linhagem e versões posteriores já conhecidas. Essa lista contém revisões legítimas e documentos que podem ter servido apenas à conferência; não representa 116 erros comprovados nem autoriza substituição automática.

Evidências: [dois casos prioritários](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/lucros_correcao_prioritaria.csv>), [contas e versões](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/iochpe_coelce_contas.csv>), [XML originais e hashes](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/evidencia_xml_lucros_originais.json>), [CSV corrigidos e hashes](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/evidencia_csv_lucros_corrigidos.json>) e [triagem das revisões conhecidas](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/triagem_revisoes_lucro_conhecidas.csv>).

**Correção prioritária 2 — informação posterior à formação nos sinais de mercado**

A configuração v15 ativa `known_at_rolled_exit`. Essa opção permite usar o diagnóstico da janela anterior quando ela termina depois da formação, normalmente no primeiro pregão seguinte. O diagnóstico depende do retorno completo dessa janela, inclusive seu preço de saída.

Reproduzi os sinais das 11.744 linhas sem divergências e, em uma cópia de cálculo, desliguei somente essa exceção. O resultado foi:

- 128 observações de 87 companhias com mudança em pelo menos um indicador;
- 87 valores de momentum e 116 betas CAPM alterados, contando mudanças entre valor disponível e ausente;
- 567 células alteradas ao incluir os três betas Fama–French;
- 160 janelas admitidas com saída posterior à formação, 151 materiais; a diferença de datas chega a quatro dias corridos.

Exemplo: para PCAR3 em 30/09/2023, entra o diagnóstico da janela encerrada em 02/10/2023. O beta CAPM é 1,0667 na v15 e 1,2581 com o corte estrito. Os valores alternativos demonstram o efeito da regra; não são, por si sós, uma certificação de que toda a série alternativa está economicamente correta.

O que precisa melhorar: respeitar a data efetiva de conhecimento do diagnóstico ou reconstruir a correção a partir de eventos comprovadamente conhecidos até a formação. Se a decisão econômica ocorrer em outra data, essa data precisa ser explícita e consistente em toda a análise. Não basta considerar que o trimestre já terminou.

Isso exige recalcular momentum, betas, retornos ajustados por fatores, limites e amostras dependentes. Não exige excluir automaticamente as 128 linhas da base contábil principal.

Evidências: [efeito por célula](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/sinais_efeito_corte_temporal.csv>), [janelas com conhecimento posterior](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/diagnosticos_apos_formacao.csv>) e [resumo do experimento](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/resultado_sinais_temporais.json>). O experimento reutiliza o calculador do projeto para isolar a regra; não constitui validação independente de todos os eventos societários.

**Acertos nas novas regras e pendências de rastreabilidade**

A tolerância de até três pregões nas pontas passou na conferência independente: 130 linhas utilizam deslocamento, sendo 64 na entrada e 74 na saída, com oito nas duas pontas. Recalculei a escolha do pregão mais próximo, o número de sessões, o retorno da ação, o Ibovespa e o CDI nas datas efetivas, sem divergência. As 118 entradas por motivo anterior de ponta indisponível são parte dessas 130 linhas. Não encontrei sobreposição estrita entre retornos consecutivos; existem 5.162 contatos no mesmo dia entre pontas.

A marca de equivalência de escopo contábil aparece em 29 linhas e tem cenário próprio sem essas linhas. As evidências dessas linhas usam a comparação dos trimestres consolidados com seus valores individuais, dentro da tolerância adotada. Isso é uma hipótese metodológica documentada; não classifiquei todas essas linhas como erros. Também não identifiquei momentum válido começando antes do início da ocorrência do papel.

O rastreamento de 93.637 dependências contábeis admissíveis produziu 233.571 referências documentais. Entre as referências mapeadas, nenhuma tem data posterior à formação. Contudo, cinco referências a dois documentos de FCO/ativo, da Vale e da Gerdau, não foram encontradas no inventário `documents_v15.parquet` nem nas três tabelas de contas candidatas consultadas. É necessário completar ou corrigir a linhagem, ou apontar o catálogo complementar pertinente. Essa ausência isolada não comprova que os cinco valores estejam errados.

Dos 105 hashes conferidos, dois divergem do manifesto: `dicionario.csv` e `sensibilidade.csv`. Os arquivos numéricos principais conferem. O registro de integridade precisa ser atualizado após a finalização da entrega, e as colunas novas devem ser reconhecidas corretamente pela trava: o relatório atual ainda lista três como inesperadas.

Evidências: [pontas recalculadas](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/pontas_b2_recalculadas.csv>), [escopo contábil](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/escopo_b3_casos.csv>), [documentos não mapeados](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/documentos_componentes_nao_mapeados.csv>) e [manifesto conferido](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/manifesto_conferido.csv>).

**Limitações que devem ser declaradas, sem abrir outra reconstrução ampla**

O intervalo nominal vai de 30/06/2011 a 30/06/2026, mas a cobertura inicial é pequena: quatro empresas em junho de 2011, duas em setembro e nenhuma em dezembro. Há 60 datas de formação observadas. A cobertura aumenta para 170 empresas em março de 2012. Essa fragilidade de 2011 já existia na v14.1; não deve ser apresentada como uma série ampla e contínua desde 2011.

Persistem 30 companhias com menos de oito observações finais e 110 com menos de vinte. Isso não é igual a tempo de listagem nem a histórico conhecido antes da previsão. As regras adotadas devem ser descritas separadamente; não proponho restaurar automaticamente filtros retirados na v15. O ganho predominante de períodos nas empresas já presentes é mais relevante que o aumento de cinco nomes.

O crescimento de B/M ausente precisa ser interpretado junto da restrição de patrimônio não positivo. Essas ausências não devem ser preenchidas com zero. O mesmo vale para os demais faltantes justificados. O número de células contábeis faltantes pode aumentar quando a recuperação de versões antigas revela incompatibilidades antes ocultas.

As revisões desta auditoria não esgotam a certificação econômica de todos os preços, proventos e demonstrativos. A redução de lacunas está demonstrada; a afirmação de que a amostra foi absolutamente maximizada não foi comprovada por uma reavaliação documental de todas as empresas excluídas.

Fontes: [cobertura por formação](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/cobertura_por_formacao.csv>), [histórico por empresa](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/historico_por_empresa.csv>) e [períodos internos excluídos](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v15_20261026/periodos_internos_excluidos_v15.csv>).

**Verificações técnicas e implicação para a estimação**

Não encontrei duplicatas, lucro obrigatório ausente, valores obrigatórios não finitos, ativo não positivo, retorno abaixo de −100%, violação dos critérios de liquidez adotados, demonstração com mais de 200 dias, divergências nas fórmulas básicas nem erros nos 970 limites de winsorização recalculados. Isso valida a estrutura e a aritmética, não o conteúdo econômico de todo valor de origem.

CSV e Parquet conferem. O Excel de estudo tem 11.744 linhas e 91 colunas, com 1.045.216 células comparadas e nenhuma divergência. O Gretl importou 11.744 observações, com 11.458 no conjunto ampliado e 9.443 no de mercado; sua grade estrutural de 21.060 posições não representa observações adicionais ou imputação. A importação foi testada, não uma nova estimação no Gretl.

Foram concluídos 33 testes direcionados, todos aprovados: 26 sobre sinais de mercado/leitura RAD e sete sobre pontas de retorno. Uma execução mais ampla foi interrompida após não concluir os testes de escopo; ela não foi contada como aprovação da suíte completa. Passar nos testes de implementação não invalida a crítica à regra temporal que esses testes reproduzem.

A auditoria das estimações reproduziu 3.060 cortes temporais, 360 métricas e 36 vetores reestimados, sem divergência relevante. O maior erro numérico das previsões reestimadas foi aproximadamente 6,3 × 10⁻¹⁴. Esses testes confirmam que os resultados entregues correspondem aos dados e às regras usados; não corrigem os dois problemas substantivos identificados.

Nas especificações de retorno bruto, amostra completa, winsorização de 1%/99% e mínimo histórico zero, os nove modelos/conjuntos têm R² fora da amostra negativo. O maior R² entre as 2.088 especificações entregues é 0,00486; ele não demonstra ganho preditivo robusto e não deve orientar novas mudanças da base para elevar significância.

Minha recomendação é preservar a v15 como ponto de partida, corrigir a seleção de versões e o corte temporal dos sinais, fechar a rastreabilidade e então regenerar as saídas afetadas. O trabalho pode avançar com uma base razoavelmente boa; os problemas comprovados acima merecem tratamento porque são delimitados e alteram variáveis usadas na regressão.

Arquivos principais consultados: [base v15](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/exports/mestrado_didatico_v15_20261025/base_principal.csv>), [descrição da entrega](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/exports/mestrado_didatico_v15_20261025/LEIA_ME_BASE_DIDATICA_V15.md>) e [Excel de estudo](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/BASE_ESTUDO_MESTRADO_v15.xlsx>). Os recálculos e evidências desta auditoria estão na mesma pasta deste relatório.

