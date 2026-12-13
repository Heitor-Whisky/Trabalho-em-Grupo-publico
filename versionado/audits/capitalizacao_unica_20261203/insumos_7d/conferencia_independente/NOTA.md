# Conferência independente da frente 7d (29/11/2026)

Refiz as contas das fontes com código próprio (`conferir.py`, sem `marketdata`, `medir.py` ou `medir_casos.py`). Foi só leitura, sem download e sem mudar dado. Só abri os dois scripts depois de medir a cobertura, quando 16 variantes minhas não reproduziram a divisão do FRE. **A conferência da divisão final não é cega:** a regra veio de `medir.py` (estado `ausente`, sem Capital Autorizado). Os tickers, a lista de pregões e os FRE citados eu já tinha medido antes. A conta de 411 documentos e os grupos 17, 11 e 5 vieram depois da leitura.

Em `conferencia.csv`, 35 linhas confirmadas, 1 a corrigir e 2 não verificáveis. Uma linha do CSV pode juntar vários números, e parte delas confere pontos que o LEIA_ME cita só de passagem. O que ele não traz está em `complementos.csv` (8 linhas).

## Uma linha por afirmação

**1. Valor de mercado**
- As 8 linhas da tabela (8 × 6 números): **confirmada**. A coluna "com valor" saiu igual antes de eu ler `medir.py`.
- Divisão "só no índice" e "com tabela": **confirmada**, com a regra explícita. Só conta a quantidade de capital emitido, subscrito ou integralizado. Contar Capital Autorizado, que não é ação emitida, muda os grupos (em 2012-03, de 16 e 18 para 5 e 29). O LEIA_ME deveria dizer isso.
- 31 de 222 e 177 de 222: **confirmada**.
- "20 de 180" do plano: **não verificável**. Não achei o texto original nos `.md` de `docs` e `data/audits`.
- 37 linhas (4, 2, 27 e 4) e 353 no total: **confirmada**.
- Das 33 até 2012-03, 17, 11 e 5: **confirmada**. As causas das 5 estão em `conferencia.csv`.
- 34 de 316 acima de 15%: **confirmada** com o valor documental como base. São 33 com a série como base e 34 pelo logaritmo.
- 411 documentos e 192 companhias; 112 e 44 desde 2011-06: **confirmada**.
- Que o RAD traga a quantidade: hipótese também aqui. Nenhum pacote foi aberto.
- Complemento, o mecanismo: nos dados abertos, a tabela de capital do FRE quase só existe para a **última versão de cada companhia no ano**. Em 2010, são 651 de 2.783 documentos, e os 651 são a última versão; em 2011, 672 de 672; em 2012, 667 de 669. As versões anteriores ficam só no índice. Isso explica de onde vem o grupo "só no índice", mas não prova que o RAD traga a quantidade.
- Complemento: nas 76 linhas companhia-mês "com tabela", só 8 têm a quantidade na última versão entregue. Nas outras 68, ela está só numa versão anterior. Isso ajuda na triagem, mas não prova a causa.
- Complemento: em 2012-06, 012696 está sem FRE, 014176 só no índice, e 020516 e 022365 com tabela. São classificações, não causas.

**2. Centro-Atlântica (015369)**
- Quantidades e capital do FRE 2108, e R$ 8,2 por milhão: **confirmada**.
- 21 pregões com fator 1 e 1 com fator 1.000.000: **confirmada**. Os arquivos originais de 2010 e 2016 trazem o mesmo fator do parquet nos 15 pregões desses anos. Não abri os originais dos outros anos.
- "O volume não decide": **confirmada**. A razão fica entre 1,0000 e 1,0057, e a conta bate por construção.
- "Preço por milhão com o fator errado no arquivo": **corrigir** a redação, porque o "fator errado" é uma hipótese entre outras.
  - A favor do preço por milhão: o aumento de 11/10/2016 saiu a R$ 18,01 por milhão (R$ 0,00001801 por ação no FRE 65138). O de 29/04/2010 aparece como "16,29 por Unidade", mas valor dividido por quantidade dá 16,29 por **milhão**. São preços de emissão, não de pregão.
  - Contra trocar só o fator: os 32 negócios de 26/10/2016 somariam R$ 0,047, e os 21 pregões, R$ 0,11. É implausível, mas há um negócio real de R$ 1,50 em 21/11/2016. Talvez a quantidade também esteja em milhões. Nenhuma das duas está provada. **As duas dão o mesmo preço por ação (preço ÷ 1.000.000) e o mesmo valor de mercado.** A diferença só afeta volume e liquidez.
  - Complemento: em 2016-09, o valor de mercado é 400.728 vezes o patrimônio de 30/06/2016 com fator 1, e 0,40 vez com preço por milhão. A escala por milhão é provável, mas não provada.
- "Falta um documento da B3": **continua valendo**. Dentro do que procurei, não achei esse documento.
- Complemento, evidência contrária: cinco FRE (14578, 26593, 37376, 41433 e 73852) dizem "Reais por ação". O volume trimestral bate com o COTAHIST em 7 trimestres e difere em 2 (2T12: 400 contra 1.120; 3T12: 200 contra 881). Como a empresa também chamou de "por Unidade" um preço por milhão, esse rótulo não resolve.
- 2016-06 e 2016-09 (R$ 631 e 641 trilhões) e 2016-12 (R$ 315 milhões): **confirmada**.
- Complemento, 2016-06: o preço é estimado em R$ 3,00, e o último pregão até a data foi em 06/11/2013, 967 dias antes. Que o preço venha desse pregão é inferência. Corrigir a escala não o torna recente. A quantidade vem do FRE 56253. Em 2016-09 e 2016-12, vem do ITR 58702.
- 367.645.433.926.725 ON no FRE 65138, e FRE 60113 sem tabela: **confirmada**.
- Complemento, 2016-12: o DFP 63566 (24/03/2017) já traz essa quantidade, arredondada, e a visão de dezembro o usa. O ITR 60933 saiu em 14/11/2016, antes da formação. Ele e o FRE 60113 precisam ser lidos antes de decidir, e nenhum foi aberto aqui. A referência do ITR é 30/09/2016, antes do aumento, então pode não trazer a quantidade nova.
- Nenhuma linha na base, `market_value_reference` na mesma escala em outras datas, e 9 símbolos com mais de um fator (mercado à vista): **confirmadas**. Os outros 8 símbolos não foram examinados.

**3. AES Tietê (018350)**
- 1.484 pregões cada e um ISIN por símbolo, e TIET a partir de 2016: **confirmada**. A ficha em `docs/conhecimento` começa em 2011-01-03, mas o COTAHIST tem pregão desde 2010-01-04.
- Valor de 2012-06 a 2015-12, nas 15 formações uma a uma; na base, só falta 2012-03: **confirmada**.
- Primeira quantidade mensal no FRE 16450 (25/04/2012), só índice nas seis datas e zero no FRE 8339: **confirmada**.

**4. Ticker**
- 7.653 e 7.961 nulas; 1.959 de 8.675; 1.975 de 8.719; 1.002 com a mesma raiz; exemplos PETR e GUAR/RIAA: **confirmada** nos dois painéis.
- Um ticker por referência não tem resposta única: **confirmada**, mas é raro. 44 referências servem a mais de uma formação, e só 2 delas têm mais de um ticker.
- 1.957 de 8.668: **não verificável**. Testei 1.480 contagens em 182 colunas da v17, um filtro por vez (`filtros_1957.csv`). Só um filtro bate exatamente: `exit_traded_b3_3m` falso, uma vez por referência, que tira 7 referências. Ele aparece duas vezes no CSV, como igual a falso e como diferente de verdadeiro. Essa coluna marca quando só a B3 comprova o fim do retorno e não tem relação com ticker. Com tantas tentativas, e outros filtros quase batendo, o acerto pode ser coincidência. Não deve entrar na documentação como explicação. Comparei também `ticker` com `v10d_ticker` dentro da formação v17. Sem os valores herdados, saem de novo 1.975 de 8.719 e 1.959 de 8.675. Com eles, 2.176 de 9.230 e 2.158 de 9.184. Pelas bases didáticas da v15 à v17 (na v15, 8.676 referências), também não saem os números.

## Quem ainda usa a coluna `ticker` do painel

O fecho foi calculado pela árvore de imports, sem importar o pacote (`fecho_leitores.csv`, sete raízes). A réplica bate com o que `tests/test_code_identity.py` espera para `formation_panel` (sem rodar o teste) e inclui `marketdata/api.py` e `__init__.py`, como diz o `CLAUDE.md`. A busca foi por texto em `marketdata`, `ui`, `scripts`, `tests` e em parte de `data`. Acessos montados em tempo de execução podem ter escapado.

| Onde | O que faz | Fecho de imports |
|---|---|---|
| `marketdata/services/formation_panel.py:53, 99, 107, 111, 958, 1118` | `MARKET` pede a coluna na linha 99. Sem ela, a formação para. Depois vira `v10d_ticker`, que também está em `base_principal` | **dentro** de `formation_panel` |
| `marketdata/services/panel_release.py:379, 408-411, 470` | carrega e compara as colunas anteriores. O modelo do Excel (aba Painel) tem o campo `ticker`, e a entrega para se ele faltar | **dentro** de `panel_release`, uma das raízes em `marketdata/live/incremental.py:31` |
| `marketdata/live/symbols.py:29` | lista de símbolos; `montar.py:90-91` (`data/research/simbolos_bloco8_20261126`) passa o painel | fora das sete |
| `data/audits/instrumento_20261031/gerar_tickers_b3.py:29-30` | lê os rótulos do painel da v17 | fora das sete |
| `ui/app_pages/11_explorar.py:13` | `ticker` está entre as colunas preferidas, e o painel é um dos dados da tela | fora das sete |
| `tests/test_live_symbols.py:37-38`, `tests/test_formation_panel.py:9, 181`, `tests/test_fundamentals.py:28, 241-245` | testes com `ticker` em painéis sintéticos ou que conferem a recusa da coluna | não se aplica |

Não leem os valores: `marketdata/fundamentals/columns.py:14` só classifica o nome, `reader.py:149` recusa a coluna e `instruments.py` usa outras fontes. `estimation_preparation.py:151` lê o painel da **formação**, e o `ticker` da linha 289 é o da formação. Esse arquivo está dentro do próprio fecho. `research_gate.py:548` carrega o painel inteiro, mas as partes que li não usam a coluna. Em `return_crosscheck.py`, o `ticker` vem do painel da formação (chave com `formation_date`). Em `api.py`, `research_run.py`, `reference_service.py`, `instrument_candidates.py`, `liquidity.py`, `universe_review.py`, `export_service.py`, `company_service.py`, `financial_service.py` e `market_service.py`, só vi as linhas da busca, sem achar leitura do painel contábil. Não abri esses arquivos inteiros.

**Consequência:** a proposta 4 não é só tirar a coluna. Se ela sair antes de ajustar `formation_panel`, `panel_release`, o modelo do Excel, `symbols.py` e os testes, a formação e a entrega param. Os dois primeiros mudam a identidade das rodadas cujas raízes os incluem. Não testei essa remoção.

## Limites

- Não abri pacote do RAD, FRE, ITR ou DFP. Os documentos citados vêm dos índices e das tabelas dos ZIPs do FRE, da capitalização e do painel.
- O fator no arquivo original só foi conferido nos pregões de 2010 e 2016.
- Não rodei teste nem pipeline, nem abri a linhagem. Os quatro CSVs e o script ficam nesta pasta.
- Na exploração, enviei algumas chamadas em paralelo, e pode ter havido mais de um processo Python ao mesmo tempo, contra a regra da tarefa. Não vi erro de memória. As rodadas finais do script foram uma por vez.
- A contagem de filtros inclui formas iguais (igual a falso e diferente de verdadeiro), então as tentativas distintas são menos de 1.480.
- A pasta está em `/data/`, que o git ignora. Para versionar, é preciso `git add -f`.
- `data/live/bloco8_3/orientacoes.json:68` ainda diz 7.653 de 19.229, mas no painel do `bloco8_3` são 7.961 de 19.537. Não mudei o arquivo.
