# Base v15.2 (26/10/2026)

A v15.2 consolida a base do estudo a partir da [auditoria independente da v15.1](../../audits/auditoria_independente_v15_1_20261026/RELATORIO_AUDITORIA_V15_1.md). A auditoria confirmou as correções da v15.1; esta rodada conclui os ajustes de descrição, calendário e período, sem reconstrução.

**Nenhuma linha, valor ou limite de winsorização muda** em relação à [v15.1](../mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md), que fica intacta. A [trava](../../audits/didatico_v15_2_20261026/trava_v15_2.json) confere a igualdade célula a célula e falha com qualquer diferença.

- Painel contábil e formação: os da v15.1, sem mudança ([painel](../v15_1_20261026/manifest.json), [formação](../../audits/formacao_v15_1_20261026/formacao_v15_1.json)).
- Configuração: [prepare_didactic_panel_v15_2.json](../../../examples/prepare_didactic_panel_v15_2.json), que herda da v15.1.
- Scripts: [didatico_v15_2_20261026](../../audits/didatico_v15_2_20261026/LEIA_ME.md); estimação em [estimacao_v15_2_20261026](../../audits/estimacao_v15_2_20261026/LEIA_ME.md).
- Critérios mantidos: lucro obrigatório, financeiras excluídas, companhias em recuperação judicial incluídas, ausências preservadas (nenhuma preenchida com zero) e as demais regras da v15.1.

| Amostra | v15.1 | **v15.2** |
|---|---:|---:|
| Básico (linhas / companhias) | 11.762 / 351 | **11.762 / 351** |
| Ampliado | 11.496 | **11.496** |
| Mercado | 9.501 | **9.501** |
| Períodos do painel no Gretl | 60 (2011T4 comprimido) | **61 (2011T4 vazio)** |

## O que mudou

| Ponto | Mudança |
|---|---|
| 1. Revisões contábeis | A convenção está descrita com precisão e medida. A justificativa genérica da v15.1 foi corrigida (errata abaixo). Nova marca `revisao_conhecida_nao_usada` e cenário `sem_revisao_conhecida_nao_usada` |
| 2. Calendário do Gretl | `abrir_no_gretl.inp` preserva os trimestres civis, com 2011T4 como período vazio |
| 3. Período e cobertura | Recomendação de período principal desde 2012, com o impacto medido (marca `formacao_2011`, amostra `desde_2012` na estimação). Companhias com poucas observações classificadas. Nenhuma exclusão nova |
| 4. Documentação | Dicionário harmonizado, leitura do fora da amostra corrigida, errata da v15.1 e dois caminhos errados da planilha da v15.1 corrigidos |

Programa: uma chave opcional nova, `dictionary_overrides` em [estimation_preparation.py](../../../marketdata/services/estimation_preparation.py), com teste. Ela substitui campos de uma entrada do dicionário em vez de criar uma segunda entrada; sem a chave, nada muda nas versões anteriores.

## 1. Revisões contábeis: primeiro divulgado ou última versão disponível

**Convenção da base (mantida).** O documento da observação é sempre a versão mais recente entregue à CVM até a data de formação. Já cada trimestre anterior do TTM é o valor aceito no documento em que ele foi a observação: o primeiro divulgado. Quando uma versão posterior desse documento já tinha sido entregue antes da formação, ela não substitui o trimestre.

**A alternativa também é conhecida na data.** Usar em cada formação a última versão disponível só usaria informação entregue até a formação. Nos 226 pares da auditoria, a revisão já era conhecida na formação examinada. Exemplo: na Tecnosolo, em 30/06/2012, fica o R$ 1.151 mil da v1, embora a v2, com R$ 6.935 mil, tenha sido entregue em 09/04/2012.

A afirmação da v15.1 de que trocar o valor "usaria informação posterior" está errada para esses casos. A escolha entre as duas convenções é metodológica, não a correção de uma antecipação.

**Erro comprovado ou escolha metodológica** ([classificação dos 226 pares](../../audits/didatico_v15_2_20261026/classificacao_226_pares_v15_2.csv)):

| Classe | Critério | Onde fica |
|---|---|---|
| Erro comprovado | O próprio documento prova o erro: versão substituída antes da primeira formação depois da sua entrega; trimestre que não fecha com o próprio acumulado, corrigido pela versão seguinte com o mesmo acumulado; escala trocada (valores 1000 vezes fora) | Sai do painel (v15 e v15.1: 283 versões de escala trocada, 2.824 substituídas antes da primeira formação, 1 de trimestre que não fecha) |
| Escolha metodológica | Reapresentação que muda o acumulado, sem essa prova | O valor fica como primeiro divulgado e é marcado |

- **Os 226 pares** (65 formações de 29 companhias) são todos escolha metodológica.
  - 149 pares são ITR de 2T ou 3T: o teste do trimestre se aplica e não acha erro.
  - 77 são ITR de 1T ou DFP, em que esse teste não se aplica.
  - Nenhum tem escala trocada. A revisão mediana é de 25% do lucro acumulado, e 8 pares trocam de sinal.
- **Alcance na base** ([por linha](../../audits/didatico_v15_2_20261026/revisoes_conhecidas_por_linha_v15_2.csv), [resumo](../../audits/didatico_v15_2_20261026/revisoes_conhecidas_v15_2.json)):
  - 347 das 11.762 linhas (3,0%), de 142 companhias, usam em alguma regressora contábil um trimestre de versão já revisada antes da formação; 182 delas pelo lucro.
  - Marca `revisao_conhecida_nao_usada`. Um documento antigo só conta quando a versão mais recente não está também na linhagem; se estiver, o antigo foi só conferência.
  - Das 65 formações dos pares, 63 recebem a marca. As outras 2 já usam a versão revisada na v15.1: a 021636 em 2012-09 e a PRIO em 2020-09, cuja observação mudou na v15.1.
- **Peso da escolha** ([revisoes_efeito_v15_2.json](../../audits/didatico_v15_2_20261026/revisoes_efeito_v15_2.json)): sem as 347 linhas, em 228 especificações:
  - nenhum coeficiente significativo troca de sinal, e a maior mudança de t é 0,49;
  - só `ln_me` no MQO de mercado, já na fronteira, cruza 5% (t de −1,83 para −2,02, retorno e excesso sobre o Ibovespa);
  - o ROA fica estável (MQO básico 4,85 → 4,91; Fama-MacBeth básico 2,95 → 2,99).
- **Proposta, não aplicada:** adotar a última versão disponível exigiria mudar a regra dos trimestres aceitos no motor PIT e refazer a rodada contábil. Com esse peso medido, não se justifica nesta rodada. Fica como decisão do pesquisador.

## 2. Calendário do Gretl

O `time_id` do CSV já é o trimestre civil (ano × 4 + trimestre − 1: 2011T2 = 8045, 2012T1 = 8048). O problema estava na montagem do painel: `setobs firm_id time_id --panel-vars` cria um período só para cada valor presente. Assim 2011T4 (8047), sem observação, sumia, e um passo entre 2011T3 e 2012T1 valia dois trimestres.

A v15.2 grava na entrega `calendario_gretl.csv`, com uma linha vazia para cada trimestre do calendário sem observação: só `firm_id` (de uma companhia da base) e `time_id`. O `abrir_no_gretl.inp` faz `append` dessa linha antes de `setobs`. A posição fica NA, como as demais lacunas estruturais da grade, e `input_rows` conta só as 11.762 observações.

Conferido no Gretl 2026b ([gretl_v15_2.json](../../audits/didatico_v15_2_20261026/gretl_v15_2.json)):
- 61 períodos com 351 unidades (21.411 posições); o índice do painel (`$obsminor`) é igual ao trimestre civil em todas as linhas observadas;
- o passo de `time_id` é 1 em todo par defasado observado;
- 11.215 pares de defasagem e 11.215 de diferença do ROA, iguais aos contados no CSV pelo trimestre civil;
- nenhuma defasagem de um trimestre em 2012T1 (cai em 2011T4, vazio), e nenhuma posição vazia tem valor (nada preenchido com zero);
- as contagens da v15.1 (linhas, conjuntos, marcas B2 e B3) e das marcas novas (6 e 347) são iguais às da base.

Modelos estáticos não mudam. O cuidado vale para defasagens, diferenças e métodos sensíveis à distância temporal.

## 3. Período principal e companhias com poucas observações

**Recomendação: período principal desde 31/03/2012, com a base completa preservada.** Os argumentos ([periodo_desde_2012_v15_2.json](../../audits/didatico_v15_2_20261026/periodo_desde_2012_v15_2.json)):
- **Cobertura:** 2011 tem 6 observações (4 em 30/06 e 2 em 30/09) e nenhuma em 31/12. O ativo médio exige o balanço de um ano antes, e os ITRs de 2010 não estão nos dados abertos.
- **Winsorização:** é feita por data. Com 4, 2 e 1 linhas elegíveis nas datas de 2011, os percentis 1 e 99 são o mínimo e o máximo, e nada é cortado. A Pró Metalurgia (em liquidação extrajudicial), em 30/06/2011, entra com patrimônio sobre ativo de −12.423% e ROA de −265%, contra percentis 1% de −277% e −48% na base inteira. Desde 2012 o menor corte transversal tem 163 linhas.
- **Modelos:** o Fama-MacBeth já não usa as datas de 2011 (menos observações que o mínimo do corte transversal). Começar em 2012 alinha os três modelos.
- **Impacto:**
  - perdem-se 6 linhas (básico 11.756, ampliado 11.490, mercado igual) e uma companhia, a Pró Metalurgia, que só aparece em 2011;
  - em 228 especificações, nenhuma troca de significância a 5% e nenhuma troca de sinal significativa;
  - a maior mudança de t é 1,48, no MQO do básico, sobretudo pela linha da Pró Metalurgia (as outras cinco têm valores comuns): patrimônio sobre ativo vai de −1,44 a 0,04 e o ROA de 4,85 a 4,26;
  - Fama-MacBeth e conjunto mercado não mudam;
  - fora da amostra (teste desde 2020), as 108 especificações comparáveis têm o mesmo R² máximo (+0,00015) e os mesmos 2 positivos.
- **Como usar:** cenário `sem_formacoes_2011` em `sensibilidade.csv` (existe desde a v14.1; não foi criado outro), amostra `desde_2012` na estimação e, no Gretl, `smpl ano_2011 == 0 --restrict`.

**Poucas observações finais não é o mesmo que listagem curta** ([por companhia](../../audits/didatico_v15_2_20261026/companhias_poucas_observacoes_v15_2.csv), [resumo](../../audits/didatico_v15_2_20261026/companhias_poucas_observacoes_v15_2.json)). Cada companhia com menos de 20 linhas é medida de três formas: as formações em que tinha papel listado no período, o histórico disponível na primeira linha e as causas de exclusão das formações em que estava listada e não entrou.

| Linhas finais | Companhias (linhas) | Listagem curta no período (menos de 8 formações listadas) | Listada por mais tempo, com exclusões | Causa dominante das exclusões |
|---|---:|---:|---:|---|
| Menos de 8 | 30 (110) | 8 | 22 | Liquidez abaixo do limiar (16) |
| De 8 a 19 | 78 (1.169) | 0 | 78 | Histórico de liquidez incompleto (37), liquidez abaixo do limiar (23), regressora ausente ou inválida (12) |

O "histórico de liquidez incompleto" quer dizer que o histórico do papel é menor que a janela de liquidez exigida: um ano, ou 182 dias no nível flexível, em geral logo depois da listagem. É um efeito do histórico do papel dentro de uma listagem longa, não da quantidade final de linhas. Nenhuma dessas condições exclui linhas: os mínimos de 8 e de 20 observações continuam só como cenários de sensibilidade.

## 4. Desempenho fora da amostra

Teste em janela expansiva desde 2020, contra a média histórica ([resumo](../../audits/didatico_v15_2_20261026/comparacao_resultados_v15_2_v15_1.json)).

- **Grade inteira:** 83 das 2.304 especificações (3,6%) têm R² fora da amostra positivo.
  - O maior é **+0,0047**, uma redução de 0,47% no erro quadrático da média histórica: Fama-MacBeth, FF3, ampliado, winsorização 2,5/97,5, mínimo de 20 linhas.
  - A mediana é −0,0073, e o percentil 95 é −0,0004.
- **Especificações principais** (retorno de 3 meses, 1/99, base, sem mínimo de treino): o R² é negativo em todos os modelos e conjuntos, de −0,0012 (MQO, básico e ampliado) a −0,13 (efeitos fixos, mercado). O acerto de sinal fica entre 49% e 51%.
- **Leitura:** valores tão perto de zero não mostram capacidade preditiva relevante sobre a média histórica. As associações dentro da amostra (por exemplo, o ROA no básico, com t de 4,8 no MQO com efeito de data e 3,0 no Fama-MacBeth, e −0,6 com efeitos fixos de companhia) descrevem o painel e não viram previsão útil. Compare modelos nas mesmas observações (`v15_2_mesma_amostra`) e não escolha especificações pela significância.

## Validações

- **Reprodução da v15.1** ([comparacao_resultados_v15_2_v15_1.json](../../audits/didatico_v15_2_20261026/comparacao_resultados_v15_2_v15_1.json)):
  - 4.584 especificações dentro da amostra, 2.088 fora e 360 na mesma amostra são iguais às da v15.1 (maior diferença de t: 1,2e-10);
  - entram 456 especificações dentro e 216 fora, das amostras novas.
- **Trava:** mesmas chaves e nenhuma célula diferente na base, na base do Gretl, no estado por companhia e data e nos 970 limites de winsorização. No dicionário, 2 entradas novas e 4 harmonizadas, sem duplicata. Nos cenários, 1 novo e nenhum retirado.
- **Dicionário harmonizado:** `formation_date`, `net_income_total_ttm`, `filing_version` (a convenção do primeiro divulgado) e `signal_period_id` (o calendário civil e a lacuna de 2011T4).
- **Selo** ([selo_v15_2.json](../../audits/didatico_v15_2_20261026/selo_v15_2.json)): as 71 saídas e os 34 insumos da base e os 17 arquivos do painel v15.1 conferem byte a byte; os arquivos escritos depois do manifesto (Gretl, calendário, este LEIA_ME) têm o sha256 registrado.
- **Planilha:** [BASE_ESTUDO_MESTRADO_v15_2.xlsx](../../../BASE_ESTUDO_MESTRADO_v15_2.xlsx), com a convenção, o período, o calendário e as poucas observações nas abas Critérios e Limitações. O painel continua em `PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx`.

## Errata da v15.1 (só a docstring de um script mudou; nenhum dado ou entrega da v15.1 foi editado)

| Onde | O que dizia | Correção |
|---|---|---|
| [LEIA_ME da base v15.1](../mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md), limitações | Trocar pelo número revisado "usaria informação posterior" | Nos casos em que a revisão foi entregue antes da formação, não usaria: é escolha metodológica (seção 1) |
| [LEIA_ME de v15_1_20261026](../../audits/v15_1_20261026/LEIA_ME.md) | "a versão revisada depois da sua primeira formação fica: é revisão legítima" | A versão fica pela convenção do primeiro divulgado; legítima quer dizer sem erro comprovado, não que a revisão fosse desconhecida |
| `rastreabilidade_documental_v15_1.py`, docstring | Referências de FCO/ativo "da Vale e da Gerdau" | O documento 73346 (CVM 005410) é da **WEG**. A docstring foi corrigida (o script não tem hash registrado e o código não mudou); o LEIA_ME da v15.1 já dizia WEG, e a auditoria da v15.1 retificou o seu relatório |
| Planilha da v15.1, aba Limitações | Curadoria em `data/audits/v15_1_20261026/c2/` e robustez em `estimacao_v15_1_20261026/v15` | `data/audits/v15_20261024/c2/` e `estimacao_v15_2_20261026/v15_2` (corrigidos na planilha da v15.2) |
| Planilha da v15.1, leitura | "N especificações superam a média histórica" | R² positivo não é superar a média de forma relevante: o maior é +0,0047 (seção 4) |

## Decisões metodológicas ainda propostas

1. **Período principal desde 2012** (recomendado). A base completa fica, e a escolha é do pesquisador.
2. **Última versão disponível em cada formação**, no lugar do primeiro divulgado (não recomendado nesta rodada). Exigiria mudar a regra dos trimestres aceitos e refazer a rodada contábil, para um efeito medido pequeno.
3. Itens já abertos: B5 (rota acumulada do documento corrente) e os casos documentais pendentes da v15.

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

```
sh data/audits/didatico_v15_2_20261026/rodar_base_v15_2.sh
python data/audits/didatico_v15_2_20261026/selar_entrega_v15_2.py
```

O primeiro comando roda as revisões conhecidas, as marcas, a configuração, a preparação, a trava, o Gretl, a estimação, as comparações, a planilha e o selo. A preparação recusa uma entrega existente: afaste a pasta antes de rodar de novo. O segundo comando sela de novo, para registrar o sha256 deste LEIA_ME.
