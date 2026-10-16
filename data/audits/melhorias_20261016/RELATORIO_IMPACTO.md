# Relatório de impacto: fontes novas e métodos do projeto Fama 3 Fatores (fases 5 e 6, 16/10/2026)

**Decisão do pesquisador:** as fases 5 e 6 só medem e documentam. Nenhuma alternativa foi aplicada, e a base vigente continua a [v11.3.1](../../exports/mestrado_didatico_v11_3_1_20261016/LEIA_ME_BASE_DIDATICA_V11_3_1.md): 9.211 observações, 307 empresas, os mesmos dados da v11.3.

**Como foi medido:** [impacto/medir_impacto.py](impacto/medir_impacto.py) só lê:
- a base;
- os arquivos congelados do projeto Fama 3 Fatores (FF3 v2.23 e v2, na pasta irmã);
- os FCA locais.

Os resultados estão em [impacto/resultados.json](impacto/resultados.json), com uma tabela por medida em `impacto/*.csv`.

**Efeito no ROA:** é o MQO com efeito de data e erro agrupado por empresa (`estimar.py`), no modelo ampliado e na amostra comum. As variáveis novas são winsorizadas a 1%/99% por data. Na base vigente, o coeficiente do ROA é 0,094 (t = 2,76).

## Resumo

| Medida | Resultado | Leitura |
|---|---|---|
| A. Valor de mercado e book-to-market | Cobertura de 9.151 das 9.211 linhas. Correlação de ln(valor de mercado) com ln(ativo) de 0,83. B/M mediano 0,73; 690 linhas com B/M negativo | O ROA continua positivo e significativo com tamanho de mercado e B/M: 0,109 (t = 2,98) no MQO e 0,081 (t = 2,43) no Fama-MacBeth. ln(valor de mercado) tem t = −1,52 e B/M tem t = 0,41 |
| B. Setor por data (FCA) | 580 linhas (6,3%) de 33 empresas têm setor do FCA vigente diferente do setor do cadastro atual. 18 linhas não têm FCA até a data | A diferença se concentra em holdings ("Emp. Adm. Part.") e reclassificações. Pesa no macrossetor e nos efeitos de setor, não na amostra |
| C. Retorno ajustado por fatores (NEFIN) | 8.894 linhas com betas próprios (24 a 60 meses anteriores). Correlação de 0,78 com o retorno bruto. Beta CAPM mediano 1,03 | Com o retorno ajustado pelo CAPM, ROA de 0,093 (t = 2,76). Com o ajustado por Fama-French 3, 0,075 (t = 2,15) no MQO e 0,060 (t = 1,40) no Fama-MacBeth: a relação enfraquece quando se descontam tamanho e valor |
| D. Correções de insumo do FF3 | Os 29 códigos mapeados à mão tocam 118 linhas, e os 3 que também são candidatos aqui apontam para a mesma companhia. Os 88 códigos de eventos B3 coletados pelo FF3 não estão nas coletas daqui; são de 3 empresas da base, com provento dentro de 2 janelas. Das 110 continuidades, 90 são de empresas da base e 78 já são conhecidas na formação. As 26 junções sem razão comprovada tocam 2 janelas | Impacto pequeno e localizado: 2 janelas com provento a conferir, 2 com junção e 12 continuidades a examinar |
| E. Provento que conserva riqueza | 8.214 janelas comparadas. O retorno do FF3 na convenção do Yahoo/B3 bate com o da base em 97,9% delas, dentro de 1 pp. A convenção que conserva riqueza muda o retorno em média 0,006 pp (1% a 99%: −0,17 a +0,23 pp); 23 janelas passam de 1 pp e 3 de 5 pp | Sem efeito material: nas mesmas 8.048 linhas, ROA de 0,084 (t = 2,09) com o retorno da base e de 0,085 (t = 2,09) com a convenção que conserva riqueza |
| F. Universo sem o requisito de 5 anos | 445 empresas negociadas no FF3 (07/2011 a 06/2026); 370 estão no universo daqui e 75 só no FF3 (2.385 meses) | Não é tudo efeito do requisito: há emissores que a base exclui por identidade (a AES Tietê S.A., por exemplo) e companhias sem demonstrações utilizáveis. Medir o ganho exige rodar a cadeia contábil para as 75 |
| G. Primeira entrega pelo ENET | Nenhuma linha da base usa as 9 referências com reapresentação de PL acima de 30% do FF3 | As referências afetadas (dezembro de 2011 a 2012 e de 2020) estão antes da primeira linha de cada empresa na base ou não entram nela. O problema geral (o dado aberto guarda só a última versão) continua documentado |
| H. Deslistagem | 46 janelas no fim da negociação sem retorno observado. O FF3 classifica a saída de 28 delas (OPA, incorporação, troca por ativo listado, falência) | Atribuir −30% ou −100% a essas janelas baixaria a média do retorno de 2,90% para 2,73% ou 2,39%. São 0,5% das linhas; o efeito nos coeficientes depende de regressoras que essas linhas não têm na base |

## O que entrou no pacote (fase 5)

- **`marketdata/sources/snapshot_http.py`:** cliente das coletas de pesquisa.
  - Guarda cada resposta como veio, com sha256 em manifesto, e retoma sem repetir consultas.
  - Respeita o `Retry-After` dos erros 429 e espera mais nos 5xx.
- **`marketdata/sources/b3/listed_companies.py`:** proventos em dinheiro e eventos em ações da B3, com a regra de emissor das coletas desde a v8. Conferido ao vivo: os mesmos 42 proventos da coleta guardada para dois emissores.
- **`marketdata/sources/bcb/sgs.py`:** séries do SGS do Banco Central, ano a ano. Conferido ao vivo: o CDI de 2025–2026 tem as mesmas 440 datas e os mesmos valores.
- **`marketdata/evidence/`:** registro de fontes primárias (`fontes.json`, com tipo conferido pelos bytes e sha256), extração de texto e contrato do `verificacao.json`. A conferência das fontes dos temas E16c, E20 e E21 deu 88 arquivos, todos íntegros e nenhum fora do registro.
- **`marketdata/services/sector_history.py`:** setor e situação do emissor por data a partir do histórico do FCA (medida B).

O valor de mercado (A) e os fatores (C) foram medidos com os arquivos do FF3. Para entrarem na base, as ações em circulação precisariam vir das demonstrações daqui, com a data de conhecimento e as regras do FF3:
- ações líquidas de tesouraria;
- ON e PN trocadas na capa do documento;
- capa desatualizada;
- escala ×1000 do ITR;
- defasagem de 135 dias.

E os fatores do NEFIN precisariam de uma versão posterior a 03/07/2026. Essa é uma decisão de método para uma versão nova da base.

## Decisões de método que ficam com o pesquisador (fase 6)

1. **Convenção de provento:** a medida E mostra diferença desprezível nas janelas trimestrais da base. Não há razão empírica para trocar.
2. **Universo:** o requisito de 5 anos de DFP/ITR olha para o futuro (viés de sobrevivência). A medida F mostra 75 empresas negociadas fora do universo; o efeito real só aparece rodando a cadeia contábil para elas.
3. **Versão contábil na data:** sem efeito nas 9 reapresentações conhecidas. Uma recuperação ampla pelo ENET seria um projeto à parte.
4. **Deslistagem:** 46 janelas. A sensibilidade de −30% e −100% muda pouco a média; pode virar cenário numa versão nova.
5. **Variáveis do FF3 como regressoras ou como variável dependente:**
   - o ROA resiste a tamanho de mercado e B/M;
   - perde força como preditor do retorno ajustado por Fama-French 3 (t = 2,15 no MQO, 1,40 no Fama-MacBeth);
   - esse resultado é o mais relevante para a interpretação do estudo.

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
python data/audits/melhorias_20261016/impacto/medir_impacto.py
```
