# Base didática v8: ITR 2026, empresas que saíram da bolsa e CDI (03/10/2026)

**Esta é a base didática oficial**, adotada em 03/10/2026. Ela é a [v7](../mestrado_didatico_v7_20261002/LEIA_ME_BASE_DIDATICA_V7.md) com três acréscimos:
1. **o ITR 2026 no painel contábil** ([v10f](../v10f_20261002/LEIA_ME_V10F.md)). Em 30/06/2026, 166 das 168 linhas passam a usar o 1º trimestre de 2026, e não mais o DFP 2025;
2. **retornos para os papéis sem série no Yahoo**, quase todos de empresas que saíram da bolsa ou mudaram de código. Eles vêm de uma série de retorno total montada com as cotações oficiais da B3 (COTAHIST) e os proventos publicados pela B3;
3. **o CDI**, com o retorno livre de risco da janela e o retorno em excesso ao CDI.

As regras e definições da [v6](../mestrado_didatico_v6_classe_on_20261002/LEIA_ME_BASE_DIDATICA_V6.md) continuam valendo: datas de formação comuns, papel ON > PN > Unit com liquidez de 95%, modelos básico e ampliado, maturação de 4 trimestres, winsorização por data e divisão temporal.

Abra [base_gretl.csv](base_gretl.csv) no Gretl ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta. A saída do gretlcli está em [saida_gretl.txt](saida_gretl.txt): 7.380 linhas, 7.269 na amostra comum e 982 com retorno da série B3.

| | v7 | v8 |
|---|---:|---:|
| Datas de formação | 54 (03/2013 a 06/2026) | 54 (03/2013 a 06/2026) |
| Observações / companhias | 6.378 / 187 | **7.380 / 230** |
| Amostra comum (modelo ampliado) | 6.285 | **7.269** |
| Construção (até 2019) / teste (2020 em diante) | 2.580 / 3.798 | **3.252 / 4.128** |
| Linhas com retorno da série B3 | — | 982 (construção 656, teste 326) |

## 1. Empresas que saíram da bolsa: o viés de sobrevivência diminui

O Yahoo só tem série para papéis que ainda existem. Na v7, 132 papéis de 93 companhias, quase todos de empresas que saíram da bolsa, incorporadas ou com código trocado, ficavam sem retorno. Isso favorecia as sobreviventes.

**Como é montada a série da B3:**
- **Preços:** cotações diárias oficiais da B3 (COTAHIST), sem ajuste.
- **Proventos em dinheiro:** dividendos, JCP, rendimentos e restituições de capital, das páginas públicas da B3.
- **Eventos em ações:** desdobramentos, grupamentos e bonificações.
- **Convenção:** a mesma do fechamento ajustado do Yahoo.
- **Eventos sem valor ou fator conhecido:** cisão, subscrição, incorporação, evento em ações ou provento em dinheiro que a B3 não registra mas que a COTAHIST marca. Nesses casos a série é interrompida e o retorno da janela fica indisponível, sem estimativa.
- **Detalhes, conferências e validação:** [séries de retorno total da B3](../../research/serie_b3_20261002/LEIA_ME.md).

**Validação contra o Yahoo.** Nas 7.344 janelas da v7 com as duas fontes (215 papéis):
- correlação de 0,9987 entre os retornos trimestrais;
- 97,2% das janelas com diferença de até 1 ponto percentual e 99,5% com até 5;
- em todas as janelas trimestrais dos 263 papéis com retorno nas duas fontes, 96,0% e 99,4%;
- as maiores diferenças são, em geral, ajustes que o Yahoo não faz, como a restituição de capital em dinheiro.

**Na base:**
- **Volume:** são 982 linhas com retorno da série B3, de 47 companhias (56 papéis), das quais 43 não estavam na v7. Entre elas estão BRF, Santos Brasil, Enauta, RNI, EDP, BR Properties, BR Malls, Cia. Hering, CESP, TIM Participações, Iguatemi e Lojas Americanas. Lista em [companhias_recuperadas.csv](../../audits/didatico_v8_20261002/comparacao_v7_v8/companhias_recuperadas.csv).
- **Distribuição no tempo:** as linhas B3 caem ao longo do tempo, de 88 em 2013 e 111 em 2014 para 23 em 2025 e 1 em 2026, como se espera de empresas que saíram.
- **Retornos:** são parecidos com os do Yahoo. Média trimestral de 3,8% contra 3,4% e desvio-padrão de 24,4 contra 26,7 pontos.

**Efeitos indiretos, todos pela mesma regra:**
- **21 linhas novas do Yahoo, de 7 companhias:** Copel, Pão de Açúcar, Suzano, Cogna, Embpar, Casas Bahia e Iguatemi. Essas companhias negociaram antes num papel que o Yahoo não tem mais, como CPLE6, PCAR4, SUZB5, KROT11 e BTTL4. Com a série da B3, esses trimestres anteriores passam a contar para a maturação de 4 trimestres.
- **Papel mais negociado em 5 companhias:** o retorno do papel mais negociado (`ret3m_vol_pct`) muda em 101 linhas da Copel, Telefônica, Vale, Eletrobras e Casas Bahia. A versão winsorizada (`ret3m_vol_w`) muda em mais linhas, porque o corte transversal de cada data ganhou as linhas B3. O papel mais negociado era uma classe que saiu da bolsa (CPLE6, VIVT4, VALE5, AXIA6, VVAR11), invisível para a v7.

**Limitações que continuam:**
- **Deslistagem no meio da janela:** quando a empresa deixa de negociar durante a janela (saída da bolsa ou incorporação), o retorno dessa última janela não é imputado.
- **Proventos repetidos:** em 21 linhas B3 (7 papéis) há na janela um provento que a B3 lista duas vezes. A série conta uma vez; se forem parcelas, o retorno está subestimado.

## 2. O ITR 2026 e a data de 30/06/2026

| | v7 | v8 |
|---|---|---|
| Demonstração usada | referência 31/12/2025 (167 DFP e 2 ITR) | ITR do 1º trimestre de 2026 em 166 linhas |
| Linhas | 169 | 168 |
| Idade mediana da informação | 181 dias | 91 dias |

**As duas linhas que seguem em 2025:**
- **São Martinho:** o ano fiscal termina em março, então o último ITR é o de dezembro de 2025.
- **Grupo Toky:** não havia entregue o ITR do 1º trimestre até 30/06/2026.

**Marca de horizonte:** `beyond_horizon` deixa de valer em todas as linhas, e o cenário `sem_datas_alem_do_painel` passa a ser igual ao principal.

**Datas anteriores:** a informação contábil não muda, porque os valores PIT das referências até 2025 são idênticos aos da v10d.

## 3. CDI

| Coluna | Conteúdo | Média | Mediana | Desvio-padrão |
|---|---|---:|---:|---:|
| `cdi3m_pct` (`risk_free_pct`) | CDI acumulado na janela, da entrada até a véspera da saída, com taxas diárias do Banco Central ([série](../../research/cdi_bcb_20261002/LEIA_ME.md)) | 2,4% | 2,7% | 0,9 |
| `exccdi3m_pct`, `exccdi3m_w`, `exccdi3m_w25` (`excess_rf_pct`) | Retorno menos CDI, original e winsorizado por data | 1,1 ponto | −1,4 | 26,5 |

São alternativas à dependente oficial (`ret3m_w`), como o excesso ao Ibovespa. Nenhuma linha fica sem CDI.

## 4. Cenários

[sensibilidade.csv](sensibilidade.csv):

| Cenário | Observações |
|---|---:|
| main | 7.380 |
| crescimento TTM no corte | 7.380 |
| sem maturação | 8.306 |
| ampliado obrigatório | 7.252 |
| sem exigir volume nos extremos | 7.417 |
| idade máxima de 120 dias | 7.072 |
| referências 2012–2024 | 6.424 |
| sem datas além do painel | 7.380 |
| papel por volume disponível | 7.376 |
| **sem retornos da série B3** (novo) | **6.377 / 187 companhias** |

O cenário `sem_retornos_b3` volta essencialmente à amostra da v7. A diferença de uma linha está em 30/06/2026, que agora usa o ITR 2026.

**Uso sugerido:**
- Estime os modelos com `ret3m_w` e repita sem as linhas B3: no Gretl, `smpl price_source != "b3_cotahist_total_return" --restrict`, ou use a série `b3` criada pelo script. Essa restrição deixa 6.398 linhas. O cenário `sem_retornos_b3` deixa 6.377, porque também refaz a maturação como se a série da B3 não existisse: tira as 21 linhas do Yahoo que só atingiram 4 trimestres anteriores graças a ela.
- Se as conclusões se mantiverem, a recuperação das empresas que saíram da bolsa não as determina. Se mudarem, o viés de sobrevivência importava.

## 5. Colunas novas

- **`price_source`:** fonte do preço da janela, `yahoo_chart_adjusted_close` ou `b3_cotahist_total_return`.
- **`cdi3m_pct` e `exccdi3m_*`:** ver a seção 3.
- **`yahoo_symbol`:** passa a ter também os símbolos `<ticker>.B3` das séries da B3.

## Comparação com a v7

Detalhes em [resumo.json](../../audits/didatico_v8_20261002/comparacao_v7_v8/resumo.json).

- **Linhas mantidas:** 6.377 das 6.378 linhas da v7 continuam na v8, com o mesmo papel e o mesmo retorno.
- **Linha que sai:** uma, em 30/06/2026.
- **Linhas que entram:** 1.003, sendo 982 da série B3 e 21 do Yahoo pela maturação.
- **Colunas que mudam nas linhas mantidas até 31/03/2026:** além das winsorizadas (o corte transversal de cada data ganhou linhas), só as da alternativa "papel mais negociado" (`alt_*`, `return_volume_first_pct`), as do papel elegível de outra classe (`best_other_class_*`) e a contagem de candidatos elegíveis (`eligible_count`), pelo efeito descrito na seção 1. Nas 168 linhas de 30/06/2026 mudam também a demonstração e as variáveis contábeis (seção 2).

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
# painel v10f: ver data/audits/v10f_20261002/LEIA_ME.md e data/exports/v10f_20261002/entregar.py
& $py data/research/eventos_b3_20261002/coletar_eventos.py
& $py data/research/serie_b3_20261002/construir.py
& $py data/audits/formacao_v8_20261002/candidatos/preparar_candidatos_v8.py
& $py -m marketdata.services.formation_panel data/audits/formacao_v8_20261002/formacao.json
& $py data/audits/didatico_v8_20261002/preparar_metadados.py
& $py data/audits/didatico_v8_20261002/gerar_config_v8.py
& $py -m marketdata prepare-estimation examples/prepare_didactic_panel_v8.json
```

**Travas.** Com o código desta versão, as configurações antigas reproduzem as suas saídas oficiais, comparando todas as tabelas Parquet de cada saída ([travas](../../audits/didatico_v8_20261002/travas/resultado.json)):
- formações v5, v6 e v7: 3 a 4 tabelas cada;
- bases v4, v5, v6 e v7: 26 a 29 tabelas cada.
