# Pendências para a próxima versão (registradas em 16/10/2026)

Itens guardados para serem executados juntos, numa só versão nova do painel e da base, por decisão do pesquisador em 16/10/2026. Nada aqui foi aplicado. A base vigente continua a [v11.4](../../data/exports/mestrado_didatico_v11_4_20261016/LEIA_ME_BASE_DIDATICA_V11_4.md).

## 1. Da revisão de desempenho e qualidade (16/10/2026)

Origem: [desempenho](../../data/audits/desempenho_20261016/LEIA_ME.md) e [qualidade](../../data/audits/qualidade_20261016/LEIA_ME.md).

**Correções de dados no painel** (mudam valores; exigem painel novo):
- **Erros de escala:** 70 linhas de 21 empresas com ativo mais de 200 vezes fora da mediana da companhia (62 ITR e 8 DFP; 3 com ativo zero). Hoje nenhuma chega à base, porque outros filtros as retiram. A lista está em `data/audits/qualidade_20261016/saida_v11_4/painel_escala_suspeita.parquet`, e as transições de documento (73, em 17 empresas) em `painel_escala_transicoes.parquet`.
- **Lucro dos controladores:** 2.913 células vazias por divergência de identidade contábil (6.423 contas restritas pela atribuição do lucro), em `painel_identidade_contabil.parquet` e `painel_lacunas_identidade.parquet`.
- **Dicionário do painel:** 189 colunas sem descrição.

**Itens do plano de 16/10 que ficaram parciais:**
- **B2:** levar ao pacote a conferência Yahoo × B3 por janela (hoje ela vive em `montar_alertas_janela_*.py` por versão; o portão só lê a coluna `return_cross_check`).
- **B6:** chamar o portão de qualidade também no `release-panel`.
- **Política de CSV no painel:** chave `csv_outputs` no `panel_release` (painel reapresentado só em Parquet).
- **Orçamento de memória da regeneração** (`memory_budget_gb` com `memory_weights`): exercitar numa rodada real, com os pesos de `data/audits/desempenho_20261016/rodada_completa/registros`.
- **CI** (`.github/workflows/testes.yml`): conferir a primeira execução depois do primeiro envio ao GitHub.

**Desempenho não feito** (com o motivo no LEIA_ME do desempenho):
- **A6:** integração sem gravar o painel longo duas vezes (cerca de 20 min no reapresentado).
- **A7:** grupos de linhas maiores na consolidação (muda os bytes, não o conteúdo).
- **Trilha de cálculo e semente:** deduplicar a trilha (cerca de metade dos bytes) e corrigir a raiz da dependência de semente (ordem de `precision_comparisons`). As duas mudam a trilha de todas as rodadas: só numa versão nova.

**Regra operacional:** nesta máquina, a regeneração roda com 2 processos (`REGEN_WORKERS=2`) ou com orçamento de memória.

## 2. Pendências antigas ainda abertas (levantamento de 16/10/2026 nos registros v11 a v11.4)

As siglas de origem seguem o levantamento: R = `data/audits/revisao_v11*/LEIA_ME.md`; E = evidências da revisão v11; A = relatórios de auditoria independente; IMP = `data/audits/melhorias_20261016/RELATORIO_IMPACTO.md`.

**Retornos e formação:**
- Eletropaulo 30/06/2018 sem decisão (+1 linha se resolvida).
- 16 conferências vindas do FF3: 2 janelas com provento, 2 junções sem razão e 12 continuidades.
- 149 janelas da série B3 com o teste de provento repetido nunca feito (`nao_testado`).
- 10 omissões totais de provento do E03 ainda com o Yahoo (VALE3 2011, KEPL3, SAPR4 ×2, BRAP4 2012, LEVE3 ×2, MULT3, DXCO3 2013, ABEV3 2025), mais 5 diferenças além do provento.
- Fictor 30/06/2024: lucro inflado por IR/CS diferido revertido na DFP seguinte; pede marca ou cenário.
- Rumo 2015–2017: instrumentos a conferir.
- Sensibilidades citadas e nunca criadas: regra completa COTAHIST × Yahoo do E14 (8.886 linhas contra 8.827), direito no piso com banda até 1 pp (12 casos) e Azul 30/09/2025 a −92,62%.
- Manutenção da série B3, sem efeito hoje na base: falsas quebras da regra `marker_breaks` (8), recoleta dos proventos da Fras-le e erros latentes (Klabin, FIQE3, RECV3, IFCM3 2022, VLID3).

**Contábil e motor** (exigem rodada contábil):
- Escopo individual no nível do operando: 20 linhas de 7 companhias candidatas a cenário; CSU, EMAE e Mills.
- Lucros nulos do E07: 31 formações NA e tarefas de motor (rota fiscal para exercício em março, tolerância a divergências imateriais, metadado da Camil, comparativos da Cemig 3T21).
- Pendências do E06 (CelgT, Bemobi, ITR 2026 da TIM, giro da Padtec) e da Padtec no E05.
- Curadoria de comparabilidade parcial: 245 saltos de ativo sem curadoria, 56 alcançando linhas da base (181 linhas).

**Universo e metodologia** (decisões do pesquisador):
- Requisito de 5 anos de DFP/ITR olha para o futuro: 75 companhias negociadas fora do universo (2.385 meses no FF3).
- Valor de mercado, book-to-market e retorno ajustado por fatores (NEFIN): medidos e não aplicados. Com o ajuste Fama-French 3, o ROA perde força (t = 2,15 no MQO e 1,40 no Fama-MacBeth).
- Momento e beta como regressoras: citados e nunca medidos.
- Regra de predominância acima de 50% da Fictor como precedente para os 11 emissores "Sem Setor Principal".

**Documentação:**
- VARIANTES_PIT_RESTATED.md e LACUNAS_INTERNAS.md citam números da v10.
- docs/pesquisa/LEIA_ME.md para na v11.3.
- Os LEIA_ME dos temas E16 e E17 ainda dizem "falta verificação independente", que já existe.

**Fora de alcance agora:** a amostra não pode avançar no tempo antes de 2027. A formação de 30/09/2026 só tem retorno completo em janeiro de 2027, e o ITR do 3T26 sai em novembro.

## 3. Decisões do pesquisador para a v12 (16/10/2026)

Entram todos numa só versão nova do painel e da base, a ser planejada antes da execução:
1. Os pontos da seção 1: escala, lucro dos controladores, dicionário do painel, B2, B6, CSV do painel e orçamento de memória.
2. **Valor de mercado, book-to-market e fatores.**
   - As ações em circulação são extraídas aqui (`marketdata/sources/cvm/parser_shares.py`), pelas regras do FF3: tesouraria, ON/PN da capa, capa desatualizada, escala ×1000 do ITR, defasagem.
   - Tamanho de mercado e B/M entram como regressoras.
   - O retorno ajustado por CAPM e Fama-French 3, com os fatores do NEFIN atualizados, entra como dependente alternativa.
3. **Momento (12-1) e beta (24 a 60 meses)**, conhecidos na formação.
4. **Pendências de retorno:**
   - Eletropaulo 2018;
   - as 16 conferências do FF3;
   - as 149 janelas sem teste de provento;
   - as 10 omissões de provento do E03;
   - a marca da Fictor 2024;
   - as três sensibilidades prometidas.
5. **Motor contábil e infraestrutura:**
   - escopo individual por operando;
   - lucros nulos do E07;
   - curadoria dos 56 saltos que alcançam a base;
   - raiz da dependência de semente;
   - trilha de cálculo deduplicada;
   - integração sem dupla gravação.
6. **Universo: mudar a regra.** O requisito ex post de 5 anos de DFP/ITR é trocado por um critério conhecido na formação, e as 75 companhias negociadas fora do universo atual entram na cadeia contábil. Isso muda a amostra principal e todas as comparações com a v11.

**A definir no plano:**
- o critério novo do universo (por exemplo, o histórico conhecido até a data, junto com a maturação de quatro observações anteriores que já existe);
- as coletas novas (COTAHIST e Yahoo das 75, fatores do NEFIN posteriores a 03/07/2026);
- a ordem das rodadas (motor e painel, formação, base);
- as travas contra a v11.4, com a diferença de amostra explicada por causa.
