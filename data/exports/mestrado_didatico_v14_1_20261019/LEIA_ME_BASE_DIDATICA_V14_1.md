# Base v14.1 (19/10/2026)

A base v14.1 consolida a [v14](../mestrado_didatico_v14_20261019/LEIA_ME_BASE_DIDATICA_V14.md) para o trabalho de mestrado, respondendo à [auditoria independente da v14](../../audits/auditoria_independente_v14_20261019/RELATORIO_AUDITORIA_V14.md).
- Configuração: [prepare_didactic_panel_v14_1.json](../../../examples/prepare_didactic_panel_v14_1.json), que herda da v14.
- Painel contábil: [v14.1](../../audits/v14_1_20261019/LEIA_ME.md).
- Formação: [v14.1](../../audits/formacao_v14_1_20261019/LEIA_ME.md).
- A v14 fica preservada.

Continuam como antes:
- lucro obrigatório;
- financeiras excluídas;
- companhias em recuperação judicial incluídas;
- ausências justificadas preservadas;
- nenhuma ausência preenchida com zero.

Nenhum critério foi flexibilizado nesta versão.

## Resumo

| Amostra | v14 | **v14.1 (principal)** | Cenário conjunto dos critérios anteriores |
|---|---:|---:|---:|
| Modelo básico (linhas / companhias) | 11.124 / 346 | **11.124 / 346** | 9.399 / 320 |
| Modelo ampliado, amostra comum | 10.890 | **10.891** | 9.229 |
| Conjunto mercado | 9.001 | **9.002** | 8.149 |
| Primeira formação | 30/06/2011 | 30/06/2011 | 31/03/2013 |

**Decisões do pesquisador (19/10/2026):**
- a v14 continua como base principal;
- o cenário conjunto da auditoria entra como robustez completa, com entrega própria ([mestrado_didatico_v14_1_criterios_anteriores_20261019](../mestrado_didatico_v14_1_criterios_anteriores_20261019)) e estimação própria;
- a regra uniforme da Sinqia é aplicada no motor.

**Trava contra a v14** ([trava_v14_1.json](../../audits/didatico_v14_1_20261019/trava_v14_1.json)):
- nenhuma linha entra nem sai;
- só a linha da Sinqia de 31/03/2022 muda de valor bruto e completa o ampliado e o mercado;
- as cópias winsorizadas mudam só nessa data;
- colunas novas: as duas marcas de units.

## Correções comprovadas

1. **FCO da Sinqia, formação de 31/03/2022.** O documento da observação, o ITR 112664 recebido em 17/03/2022, não traz o total do FCO. O DFP 112710 da mesma referência, recebido em 18/03/2022, traz 50.115 mil.
   - Regra uniforme no motor: um documento posterior da mesma referência supre uma conta ausente do documento fixado, com `result_available_from` = a data real de recebimento (18/03/2022). A base usa o valor porque essa data é anterior à formação.
   - Nada é retroagido ou somado de sublinhas.
   - A regra vale para todo o painel: no PIT ela alcança só a Sinqia e a Estrela de 03/2011, que nenhuma formação usa.
   - Uma primeira forma da regra, que também admitia refilings de referências anteriores, foi descartada pelo comparador e restrita ([registro](../../audits/v14_1_20261019/rodada_1_descartada/LEIA_ME.md)).
2. **Documentação da liquidez.** A v14 escrevia "presença de 0,90 **ou** 6 meses". A regra no código exige presença de pelo menos **90% e** pelo menos **182 dias** de listagem, e só quando nenhum papel da companhia passa na regra principal (95% e um ano).
   - `full_history` quer dizer histórico suficiente **para o nível que escolheu o papel**: no nível flexível, não significa 12 meses completos.
   - O dicionário, a planilha e os LEIA_ME da v14.1 usam a redação correta. Os arquivos da v14 ficam como foram entregues.

## Hipóteses explicitadas (marcas e cenários, sem mudar valores)

- **Capitalização por units** (marca `capitalizacao_unit`, 52 linhas; 41 no conjunto mercado):
  - nos meses em que só a unit negocia, cada ação vale o preço da unit dividido pelas ações da unit (Santos Brasil 18, Taesa 18, Alupar 8, Somos 8). É uma hipótese econômica, não um preço observado da classe;
  - só ln_me e B/M são afetados; os modelos básico e ampliado não os usam. A identificação confere chave a chave com a auditoria;
  - **Alupar** (marca `capitalizacao_unit_alupar`, 8 linhas, 3 no mercado): o procedimento de origem registra a ON cerca de 18% acima de unit/3 e a PN cerca de 9% abaixo. Com as quantidades do documento, o valor das classes fica cerca de 11% acima do da convenção (ln_me 0,10 maior; B/M cerca de 10% menor). A rota do B/M aparece como `reported`, mas o denominador contém a aproximação;
  - **Sensibilidade:** sem essas linhas, os coeficientes de ln_me e B/M quase não mudam (t de B/M 2,30 → 2,29 em MQO e −2,00 → −2,01 em Fama-MacBeth; t de ln_me −4,93 → −4,92 com efeitos fixos). Cenários `sem_capitalizacao_unit` (11.072 linhas) e `sem_capitalizacao_unit_alupar` (11.116).
- **Ativo anterior individual** (marca `ativo_anterior_individual`, 52 linhas de 22 companhias, hipótese da v14): mantida e marcada; o cenário conjunto a exclui.
- **Liquidez flexível** (marca `liquidez_flexivel`, 412 linhas, escolha do pesquisador da v14): o volume financeiro diário mediano dessas linhas é de R$ 135 mil, contra R$ 6,04 milhões na base inteira. Elas acrescentam papéis pouco negociados.

## Histórico e composição da amostra

Três medidas diferentes ([historico_v14_1.py](../../audits/didatico_v14_1_20261019/historico_v14_1.py), [por companhia](../../audits/didatico_v14_1_20261019/historico_por_companhia_v14_1.csv)):

| Medida | Conhecida na formação? | Regra que a usa | Na v14.1 |
|---|---|---|---|
| Tempo de listagem (`formation_date − occurrence_start`) | sim | liquidez: um ano, ou 182 dias no nível flexível | 141 linhas com menos de 365 dias |
| Histórico disponível (`prior_eligible_formations`) | sim | maturação da v13 (4), só no cenário conjunto e em `com_maturacao_4` | 1.286 linhas com menos de 4; 2.542 com menos de 8 |
| Observações finais da companhia (`company_rows_main`) | não (ex post) | nenhuma; só descreve o painel | 32 companhias com menos de 8 (125 linhas); 223 com 20 ou mais |

- **Companhias novas da v14:** das 26 (112 linhas), 23 têm menos de oito observações finais. Nenhuma está no cenário conjunto.
- **O que a flexibilização faz:** acrescenta sobretudo linhas jovens (sem 4 formações anteriores) e papéis pouco líquidos.
- **Regra de maturação × painel final:** a regra de 4 formações anteriores não garante, por si, um número mínimo de linhas finais. O mínimo ex post (`minimo_8_obs`: 10.999 linhas; `minimo_16_obs`, `minimo_20_obs`) é só descritivo.
- **Distribuição:** é preciso declarar no texto o que o estudo considera histórico suficiente. A comparação abaixo mostra o efeito.

## Comparação conjunta com os critérios anteriores

O cenário conjunto da auditoria (`criterios_anteriores`) combina:
- a maturação de 4 formações elegíveis anteriores, recontada só com as linhas que passam nas outras regras;
- a liquidez da v13 (95% e um ano, sem o nível flexível);
- a exclusão do ativo anterior individual;
- as correções da v14 e da v14.1 (JSL, candidatos, contexto restrito, Sinqia).

Resultado: 9.399 linhas e 320 companhias, as mesmas chaves que a auditoria exportou e as 9.368 da v13 mais 31. Ele foi estimado com os próprios limites de winsorização ([comparação](../../audits/estimacao_v14_1_20261019/comparacao_criterios_anteriores.csv), [resumo](../../audits/estimacao_v14_1_20261019/resumo_comparacao.json)).

Estatística t, retorno de 3 meses, grade principal (v14.1 principal → cenário conjunto):

| Regressora | Conjunto | MQO com efeito de data | Fama-MacBeth | Efeitos fixos de companhia e data |
|---|---|---:|---:|---:|
| ROA | básico | 4,20 → 2,66 | 2,86 → 2,55 | −0,34 → −1,01 |
| ROA | ampliado | 3,83 → 2,61 | 3,06 → 2,60 | 0,54 → 0,01 |
| FCO/ativo | ampliado | 2,06 → 1,97 | 0,69 → 0,33 | 0,79 → 0,53 |
| Tamanho (ln ativo) | básico | 0,86 → 0,55 | 0,61 → 0,50 | −4,79 → −3,99 |
| Momento | mercado | 4,19 → 3,67 | 2,59 → 2,19 | 2,65 → 2,55 |
| B/M | mercado | 2,30 → 2,41 | −2,00 → −1,99 | 2,27 → 2,38 |
| ln valor de mercado | mercado | −1,46 → −0,96 | −2,15 → −2,02 | −4,93 → −4,42 |

- **Sinais:** nenhum sinal se inverte entre as duas amostras numa regressora com t significativo.
- **ROA:** a significância nos modelos sem efeito fixo de companhia continua nos critérios anteriores, mas menor. O ganho da v14 vem em boa parte das linhas jovens e pouco líquidas.
- **Momento e B/M:** pouco mudam.
- **Fora da amostra** (108 especificações cada): nenhum modelo bate a média histórica de forma relevante. O máximo do R² é +0,0013 na principal e −0,0001 no cenário conjunto.

## Cobertura temporal

- **2011:** só 5 formações de 2011 na principal (30/06 e 30/09/2011). A primeira formação é de 30/06/2011, e 2011 não forma o ativo médio do ano anterior (não há ITR de 2010 nos dados abertos). 2012 tem cerca de 600 linhas.
  - Cenário `sem_formacoes_2011`: 11.119 linhas, exatamente as 5 a menos.
  - No cenário conjunto, a primeira formação é de 31/03/2013.
  - Convém começar a leitura em 2012.
- **NEFIN:** a safra de 18/10/2026 termina em 08/09/2026. Em 19/10/2026 o arquivo publicado pelo NEFIN é o mesmo (mesmo sha256), sem safra nova.
  - As 213 linhas com saída depois do fim dos fatores ficam sem retorno ajustado por CAPM e FF3.
  - O corte efetivo dos retornos ajustados é a janela que termina até 08/09/2026.
  - Atualizar quando o NEFIN publicar.

## Validações

- Painel:
  - piloto A = A0 do código final;
  - comparador v14.1 × v14 sem célula sem causa;
  - release sem mudança inesperada;
  - cópia conferida por sha256.
- Formação: papéis, seleção e retornos idênticos aos da v14.
- Base:
  - trava sem linha nova ou removida;
  - o cenário conjunto confere chave a chave com o da auditoria;
  - as marcas de units conferem com as 52 chaves da auditoria.
- Exportações: Gretl executado nas duas entregas, sem erro.
- Testes: suíte completa, 1.032 testes.

## Limitações restantes

| Caso | Situação |
|---|---|
| Eventos não registrados na série B3 (JBS, LAME3, BRPR3, BLUT3) | Os proventos da JBS de 2020 a 2025 não estão na API da B3; sem evidência, a quebra continua |
| Pontas sem negócio na data exigida | Definição do retorno; mantida |
| Beta com menos de 24 meses; sucessões não verificadas | Não se reduz o mínimo nem se emendam emissores para aumentar contagens |
| ROA tardios cuja primeira versão só existe nos metadados da CVM | Não se retrodata |
| B/M ausente com PL não positivo (908 linhas) | Definição da principal (Fama-French); preserva as companhias em recuperação judicial na base contábil |
| Fatores NEFIN depois de 08/09/2026 | Sem safra nova |
| Capitalização por units | Hipótese marcada; a confirmação dos preços de cada classe exigiria uma fonte que não está no projeto |

## Decisão pendente para o texto

Qual amostra o texto do trabalho usa como principal:
- **a v14.1** (11.124 linhas, critérios de 19/10/2026: sem maturação, liquidez flexível, ativo anterior individual marcado);
- **ou o cenário conjunto** (9.399 linhas: históricos consistentes com 4 formações anteriores, liquidez da v13, sem a hipótese de escopo).

Os dados das duas estão prontos e estimados com os próprios limites. Pelo objetivo declarado de trabalhar com históricos consistentes, o cenário conjunto é o ponto de partida mais coerente para a principal. A v14.1 é a robustez com mais companhias. A escolha é do pesquisador.

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

Painel contábil e formação: ver os LEIA_ME do [painel v14.1](../../audits/v14_1_20261019/LEIA_ME.md) e da [formação v14.1](../../audits/formacao_v14_1_20261019/LEIA_ME.md). Depois:

```
python data/audits/didatico_v14_1_20261019/preparar_metadados_v14_1.py
python data/audits/didatico_v14_1_20261019/montar_marcas_v14_1.py
python data/audits/didatico_v14_1_20261019/gerar_config_v14_1.py
python -m marketdata prepare-estimation examples/prepare_didactic_panel_v14_1.json
python -m marketdata prepare-estimation examples/prepare_didactic_panel_v14_1_criterios_anteriores.json
python data/audits/didatico_v14_1_20261019/trava_v14_1.py
python data/audits/didatico_v14_1_20261019/historico_v14_1.py
python data/audits/didatico_v14_1_20261019/gerar_abrir_no_gretl_v14_1.py
python data/audits/didatico_v14_1_20261019/gerar_abrir_no_gretl_v14_1.py conjunto
python data/audits/estimacao_v14_1_20261019/estimar_v14_1.py data/exports/mestrado_didatico_v14_1_20261019 data/audits/estimacao_v14_1_20261019/v14_1
python data/audits/estimacao_v14_1_20261019/estimar_v14_1.py data/exports/mestrado_didatico_v14_1_criterios_anteriores_20261019 data/audits/estimacao_v14_1_20261019/criterios_anteriores
python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v14_1_20261019 data/audits/estimacao_v14_1_20261019/v14_1_mesma_amostra
python data/audits/estimacao_v14_1_20261019/comparar_v14_1_criterios_anteriores.py
python data/audits/didatico_v14_1_20261019/montar_gerador_excel_v14_1.py && python data/audits/didatico_v14_1_20261019/gerar_excel_estudo_v14_1.py
```
