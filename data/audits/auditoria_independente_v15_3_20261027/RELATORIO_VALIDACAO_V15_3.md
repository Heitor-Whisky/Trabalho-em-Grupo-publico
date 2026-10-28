# Validação independente da v15.3 — 27/10/2026

**Conclusão:** a base mais recente é a v15.3. Está apta para o estudo didático de regressão em painel, dentro das convenções e limitações documentadas. Não encontrei novo erro numérico bloqueante nos controles executados. As correções de escala e do calendário foram confirmadas, assim como os cálculos dos novos erros-padrão nas especificações principais. Resta uma correção objetiva na descrição da escolha de versões contábeis.

A auditoria apenas leu as entregas oficiais. Scripts, logs e resultados próprios foram gravados nesta pasta; nenhum dado ou código de produção foi alterado.

**Amostra conferida**

| Item | Base completa | Recorte desde 2012 |
|---|---:|---:|
| Observações principais | 11.762 | 11.756 |
| Companhias | 351 | 350 |
| Conjunto ampliado | 11.496 | 11.490 |
| Conjunto de mercado | 9.501 | 9.501 |

A base completa tem formações de 30/06/2011 a 30/06/2026 e retornos futuros de três meses. A amostra desde 2012 começa em 31/03/2012; retira as seis linhas de 2011 e uma companhia que só aparece naquele ano. É um recorte disponível e recomendado na documentação, não uma exclusão aplicada à entrega completa.

As chaves são idênticas nas versões v15.1, v15.2 e v15.3. A passagem para v15.2 não alterou os valores anteriores: acrescentou as marcas de 2011 e de revisão conhecida não utilizada. Na passagem para v15.3, apenas seis colunas mudaram, nas quantidades declaradas. Lucros, retornos, datas, indicadores de cobertura e seleção das empresas foram preservados. Evidência: [resultado_mudancas.json](resultado_mudancas.json).

**1. Escala do valor de mercado — correção confirmada**

As oito observações corrigidas são Allpark, Quero Quero e D1000 em 2021T1; Allied em 2021T4 e 2022T1; Terra Santa Propriedades em 2022T1; Automob em 2025T4 e 2026T1.

- Seis valores de mercado foram multiplicados por 1.000; os dois da Automob foram divididos por 100.
- `ln_me` muda pelo logaritmo do fator e B/M pela relação inversa. Todas as identidades conferem.
- Os valores corrigidos concordam com a série B3 presente no insumo, com divergência relativa máxima de aproximadamente 0,030%. Essa comparação corrobora a correção, mas não equivale a reler todos os documentos primários.
- Nenhuma das oito linhas pertence ao conjunto de mercado, por ausência de beta. Ainda assim, a correção altera os percentis do B/M nas cinco datas afetadas: 22 valores winsorizados a 1/99 e 37 a 2,5/97,5.
- Na fonte mensal, confirmei os 127 meses de 11 companhias e a aritmética de quantidade, valor da classe e valor total. Somente `q_ON`, `me_ON` e `me_documental` mudaram, nas chaves declaradas. Na formação, somente `market_value` muda, em 39 linhas; esquema, chaves e demais colunas são iguais.
- Os sete saltos de escala apontados entre formações deixam de aparecer. Permanece o salto da Viver em 2019T2, que a entrega relaciona a aumento de capital em RJ; não foi reaberta sua verificação documental nesta rodada.

Evidências: [oito linhas](8_linhas_valor_mercado.csv), [127 meses](127_meses_capitalizacao.csv), [39 formações](39_linhas_formacao.csv), [mudanças por coluna](mudancas_por_coluna_v15_2_v15_3.csv) e [saltos após descontar o retorno](saltos_capitalizacao_apos_retorno.csv).

**2. Calendário e importação no Gretl — resolvidos**

Executei o script oficial no Gretl 2026b. Código de saída zero, com 351 unidades e 61 trimestres, incluindo 2011T4 vazio. A grade tem 21.411 posições, das quais 11.762 são observações reais. As demais são lacunas estruturais.

Conferi independentemente no CSV os 11.215 pares válidos de defasagem do ROA; o Gretl encontra o mesmo número de defasagens e diferenças. Não há salto temporal indevido, defasagem atravessando 2011T4 ou valor preenchido em posição vazia no controle executado. Evidência: [gretl.log](gretl.log).

**3. Consistência dos arquivos e dados — aprovada nos controles executados**

- Nenhuma duplicata de empresa/formação ou falha estrutural nos testes executados de lucro obrigatório, fórmulas, denominadores, liquidez e disponibilidade temporal.
- 970 limites de winsorização recalculados, todos coincidentes.
- CSV, Parquet e mapeamento Gretl consistentes. Planilha com as mesmas chaves e nenhuma divergência nas 1.046.818 células comparadas, dentro das tolerâncias registradas nos scripts.
- 136 verificações de hash aprovadas: 106 referências no manifesto da base e 30 verificações complementares de formação, capitalização, painel, arquivos adicionais e dois scripts de origem. A contagem é de verificações, podendo repetir arquivos presentes em mais de um manifesto.
- 67 testes dirigidos passaram, abrangendo sinais de mercado, eventos, datas comuns, indicadores, agrupamento dos erros-padrão, checagem de escala e atualização do dicionário. Não foi reexecutada toda a suíte histórica.

Evidências: [estrutura](resultado_estrutura.json), [planilha](resultado_excel_estudo.json), [manifestos complementares](manifestos_complementares.csv), [testes principais](testes.log) e [testes adicionais](testes_escala_dicionario.log).

**4. Estimação — cálculos confirmados, ganho preditivo não demonstrado**

Reestimei 76 coeficientes das especificações principais de MQO com efeito de data e efeitos fixos, nos conjuntos básico, ampliado e mercado, tanto na amostra completa quanto desde 2012. Usei decomposição QR, somas de influência agrupadas e absorção iterativa dos efeitos, sem importar as funções de estimação do projeto. Coeficientes, erros-padrão por data, erros-padrão por companhia e data e valores-p coincidem dentro das tolerâncias registradas.

A conferência reproduz a convenção finita declarada de n−k, inclusive na regressão transformada por efeitos fixos. Os valores-p publicados usam aproximação normal. Não foi feita uma comparação entre todas as convenções alternativas de correção para amostras finitas.

No MQO básico, amostra completa, o t do ROA passa de aproximadamente 4,85 com agrupamento por companhia para 3,17 com agrupamento duplo. No conjunto mercado, os t duplos de B/M e FCO/ativo são aproximadamente 1,14 e 1,86. Assim, a correção de inferência importa para a interpretação, embora os coeficientes não mudem por causa dela.

Também reconferi 3.060 cortes temporais, 36 vetores de previsão e 360 métricas da comparação na mesma amostra, sem divergência material. Maior diferença nas previsões: 2,98 × 10⁻¹⁴.

Na grade de 2.304 especificações, 82 têm R² fora da amostra positivo e o máximo é 0,004732. Isso não sustenta a alegação de capacidade preditiva relevante. Os resultados devem ser apresentados como achados do estudo, sem selecionar modelos por significância ou pelo melhor resultado entre muitas tentativas.

Evidências: [inferência independente](inferencia_independente.csv), [resultado da inferência](resultado_inferencia.json) e [previsões e métricas](resultado_estimacao.json).

**5. Pendência objetiva: a descrição da versão da observação ainda tem quatro exceções**

O dicionário atual, nas entradas `formation_date` e `filing_version`, afirma que o documento da observação é a versão mais recente entregue até a formação. A mesma afirmação aparece no LEIA_ME da v15.2, herdado pela v15.3, e em `docs/pesquisa/VARIANTES_PIT_RESTATED.md`. Ela não é verdadeira para estas quatro observações:

| Companhia | Formação | Documento usado | Versão posterior já entregue |
|---|---|---|---|
| Tecnosolo | 30/06/2012 | DFP 2011 v1, 15860 | v2, 16052, em 09/04/2012 |
| Blue Tech | 31/03/2018 | ITR 3T2017 v1, 70553 | v2, 71636, em 21/02/2018 |
| Marisa | 30/06/2024 | DFP 2023 v1, 134807 | v2, 135845, em 22/04/2024 |
| Grupo Toky | 30/06/2026 | DFP 2025 v1, 155969 | v2, 158838, em 01/06/2026 |

Todas já têm `revisao_conhecida_nao_usada = true`; portanto, o cenário existente as alcança. A marca totaliza 347 linhas, conforme declarado. O problema constatado é a descrição absoluta, que restringe a exceção aos trimestres anteriores do TTM, quando também há documento da própria observação conservado em versão anterior.

**Ação necessária:** harmonizar dicionário, LEIA_ME e guia do método com a seleção efetivamente aplicada e registrar a justificativa desses quatro casos. Não é motivo, por si só, para substituir seus números, excluir observações ou reconstruir o painel. Se a intenção for impor a versão mais recente em todas as formações, isso exige decisão metodológica separada.

Evidência completa: [documento_observacao_nao_e_ultima_versao.csv](documento_observacao_nao_e_ultima_versao.csv).

**Encaminhamento recomendado:** concluir essa correção documental, adotar explicitamente o recorte principal desde 2012 e decidir como apresentar a inferência por companhia e data. Preservar a base completa e os cenários existentes. Não encontrei justificativa para outra reconstrução ampla. Permanecem as limitações já documentadas de cobertura, hipóteses contábeis, eventos e indicadores opcionais; esta auditoria não certifica cada fonte histórica nem prova maximização absoluta da amostra.
