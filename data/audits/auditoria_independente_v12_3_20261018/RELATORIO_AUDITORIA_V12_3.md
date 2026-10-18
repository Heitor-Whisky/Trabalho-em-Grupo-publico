# Auditoria independente da base v12.3

**Data:** 18/10/2026. **Objeto:** `data/exports/mestrado_didatico_v12_3_20261018` (9.317 linhas, 320 companhias), sua formação (`data/audits/formacao_v12_3_20261018`), a capitalização corrigida do FF3 (`data/research/ff3_capitalizacao_v12_3_20261018`), as análises auxiliares (`data/audits/didatico_v12_3_20261018`), a estimação (`data/audits/estimacao_v12_3_20261018`), a planilha `BASE_ESTUDO_MESTRADO_v12_3.xlsx` e o catálogo `ENTREGA_FINAL/catalogo.json`.

A auditoria só leu esses arquivos. Tudo o que ela produziu está nesta pasta: seis scripts, um por área, e as suas saídas. As regras fixas do estudo e as decisões do pesquisador de 18/10/2026 não foram questionadas; a auditoria só conferiu se elas valem nos arquivos.

Os scripts não importam o código do projeto (`marketdata`) nem os detectores e a trava oficiais. Rode da raiz, nesta ordem:

```
# PowerShell: $env:PYTHONUTF8=1; $env:MKL_THREADING_LAYER='sequential'   (Git Bash: export PYTHONUTF8=1 MKL_THREADING_LAYER=sequential)
python data/audits/auditoria_independente_v12_3_20261018/auditar_estrutura.py
python data/audits/auditoria_independente_v12_3_20261018/auditar_capitalizacao.py
python data/audits/auditoria_independente_v12_3_20261018/auditar_bm.py
python data/audits/auditoria_independente_v12_3_20261018/auditar_setor.py
python data/audits/auditoria_independente_v12_3_20261018/auditar_estimacao.py      (depois de auditar_capitalizacao.py)
python data/audits/auditoria_independente_v12_3_20261018/auditar_entregaveis.py    (roda o gretlcli numa cópia temporária)
```

## Parecer

**O núcleo do estudo está íntegro.** Os modelos básico e ampliado e o retorno principal não mudam em relação à v12.2:
- mesmas linhas;
- 191 colunas protegidas idênticas;
- t idênticos (diferença 0 em 540 coeficientes).

**O conjunto mercado pode ser interpretado, com as ressalvas abaixo.**
- As correções de capitalização da v12.3 conferem com a COTAHIST bruta e com as quantidades do FF3.
- A razão de direitos econômicos só foi aplicada onde a ON não tem preço próprio.
- A regra do B/M vale exatamente como foi decidida.
- O meu detector de sinais, rodado sobre a v12.3, não acha salto que reverte no conjunto mercado.
- A reestimação independente reproduz todos os t publicados até a 11ª casa.

**Ainda há dois erros de origem, ambos de impacto numérico desprezível:**
1. **Iguatemi:** em 12/2021, 03/2022 e 06/2022, a PN sem preço próprio foi avaliada ao preço da ON (R$ 2,73). O preço da unit implica cerca de R$ 7,67 por PN. Por isso, o valor de mercado das três linhas do conjunto mercado está subestimado em 37% a 44%.
2. **Odontoprev 06/2026:** a linha foi restrita com uma justificativa factualmente errada ("sem evento"). Os dados primários mostram uma operação societária com a Bradesco Saúde em maio de 2026.

**Peso nos resultados:** corrigir as três linhas da Iguatemi ou retirar a linha da Odontoprev muda os t em no máximo 0,006. Nenhum dos dois casos altera as conclusões. Recomendo corrigir os dois antes da versão final do texto: a Iguatemi nos números, a Odontoprev na documentação e na marcação do evento.

**Cuidado na leitura econômica do conjunto mercado.** Os sinais do B/M e do ROA não são estáveis entre os estimadores:

| Regressora | MQO com efeito de data | Efeitos fixos | Fama-MacBeth |
|---|---:|---:|---:|
| B/M | +1,71 | +1,71 | −1,92 |
| ROA | 2,60 | 1,63 | 0,36 |

Além disso, `ln_me` e `ln_assets` competem entre si: no Fama-MacBeth, os t são −2,12 e +2,25.

## Achados

Classes: **erro** (corrigir), **ressalva** (limitação a documentar), **conforme**.

### 1. Estrutura e trava (`auditar_estrutura.py`)

**C1 – conforme. Mesmas linhas e mesmo núcleo.**
- Na v12.3 e na v12.2, as chaves (company_id, formation_date) são as mesmas: 9.317 linhas, 320 companhias, nenhuma chave duplicada e nenhuma chave a mais em qualquer lado.
- Só duas colunas são novas: `capitalizacao_direitos_economicos` e `capitalizacao_corrigida`.
- As 191 colunas protegidas não têm nenhuma diferença. Elas cobrem retornos, pontas, fundamentos básicos e ampliados e as cópias winsorizadas, momento, betas, retornos CAPM/FF3, fatores, `complete_basico`, `complete_ampliado`, `split` e o setor do FCA.
- As colunas de snapshot de fonte também não mudam.
- Evidência: `resultado_estrutura.json`, `estrutura_colunas_diferentes.csv`.

**C2 – conforme. Diferenças só nas colunas permitidas.**

| Coluna | Linhas diferentes |
|---|---:|
| `bm_winsor_w25` | 1.207 |
| `bm_winsor` | 949 |
| `bm` | 722 |
| `bm_admissible` | 704 |
| `complete_mercado` | 525 |
| `sector`, `macro_sector` | 180 cada |
| `market_value`, `ln_me` | 98 cada |
| `ln_me_available_from`, `ln_me_known_at_signal`, `bm_available_from`, `bm_known_at_signal` | 14 cada |

- `ln_me` difere exatamente onde `market_value` difere.
- O `bm` só difere onde o PL é ≤ 0 ou onde o valor de mercado mudou.
- `bm_winsor` difere em mais linhas porque os limites por data foram recalculados sobre a população nova; isso é esperado.
- As 98 linhas de valor de mercado alterado se dividem em 7 com quantidade corrigida, 77 pela razão de direitos econômicos e 14 restritas (nulas).
- O conjunto mercado vai de 8.530 a 8.005 linhas. Nenhuma linha entra; saem 525.

**C3 – conforme. Formação.**
- `painel_formacao` v12.3 contra v12.2: 18.299 linhas com as mesmas chaves; só `market_value` difere, em 118 linhas.
- O conteúdo de `retornos_formacao` é idêntico.

**R1 – ressalva (rastreabilidade).** As 14 linhas com valor de mercado restrito não têm marca própria na base. Delas, 9 estavam no conjunto mercado da v12.2.
- Elas só se reconhecem pelo `market_value` nulo, cruzando com `correcoes_capitalizacao.csv`.
- Não há cenário para elas, ao contrário das marcas `capitalizacao_corrigida` (7 linhas) e `capitalizacao_direitos_economicos` (77).
- `bm_available_from` e `bm_known_at_signal` mudam só nas 14 restritas, não nas linhas com PL ≤ 0. É só metadado; não tem efeito, porque o `bm` fica nulo.
- Evidência: `estrutura_market_value_restrito.csv`.

### 2. Capitalização (`auditar_capitalizacao.py`)

**C4 – conforme. CSN Mineração 03/2026 (×10).**
- CMIN3 fechou a R$ 4,95 em 31/03/2026 (COTAHIST). Com 5.426,7 milhões de ações, isso dá R$ 26,86 bilhões, igual à base.
- O valor da v12.2 era de R$ 268,6 bilhões, com 54,3 bilhões de ações.
- Os meses vizinhos sem correção ficam coerentes: R$ 29,55 bilhões em 02/2026 e R$ 22,93 bilhões em 06/2026.
- Evidência: `cap_cotahist_conferencia.csv`.

**C5 – conforme. A razão de direitos econômicos só foi aplicada onde a ON não tem preço próprio.**

| Companhia | Meses corrigidos | Período | Razão | Meses corrigidos com preço próprio da ON |
|---|---:|---|---:|---:|
| Gol | 122 | 2016-04 a 2026-05 | 35 | 0 |
| Azul | 92 | 2018-05 a 2025-12 | 75 | 0 |
| Track & Field | 72 | 2020-11 a 2026-10 | 10 | 0 |

- Em todos os meses corrigidos, a ON estava avaliada ao preço da PN no v12.2.
- Na Azul e na Track & Field, não sobra mês com ON sem preço que não tenha sido corrigido.
- Na Gol, os 59 meses de 2011-05 a 2016-03 não foram corrigidos. São anteriores ao início da regra do pesquisador, o desdobramento das ON de 04/2016; antes dele, as quantidades eram próximas: 141,7 milhões de ON e 139,3 milhões de PN.
- No lote-padrão (BDI 02) da COTAHIST de 2010 a 2026, não há nenhum negócio de GOLL3 nem de TFCO3. AZUL3 só negocia a partir de 20/04/2026, depois do último mês corrigido.
- A COTAHIST corrobora a razão da Gol:
  - o desdobramento de 2016-04 multiplicou as ON por 35,5;
  - na conversão de 2018-05, saíram 34,0 ON por PN criada.
- A conta q × preço da PN, com a razão, reproduz a base exatamente (razão 1,000):
  - Gol: R$ 1,19 bilhão em 06/2016 e R$ 12,87 bilhões em 12/2019;
  - Azul: R$ 19,90 bilhões em 12/2019;
  - Track & Field: R$ 1,64 bilhão em 12/2022.
- As 37 linhas marcadas da Gol e as 25 da Azul têm todas PL ≤ 0. Nenhuma está no conjunto mercado. As 15 linhas da Track & Field estão todas lá, como diz o LEIA_ME.
- Evidência: `cap_direitos_economicos.csv`, `resultado_capitalizacao.json` (`direitos_economicos_ff3`, `gol_eventos_quantidade`, `cotahist_sessoes_por_papel`).

**C6 – conforme. Restrições com causa confirmada.** As restrições de Veste, Infracommerce e Usiminas se confirmam nos dados primários:

| Caso | Evidência |
|---|---|
| Veste 03/2023 | Grupamento com troca de código: LLIS3 R$ 1,73 em 08/02/2023, VSTE3 R$ 12,93 em 09/02/2023, ISIN novo |
| Infracommerce 12/2025 e 03/2026 | IFCM3 ×20,2 em 07/11/2025 |
| Usiminas 09/2016 | O documento 58324 traz só 197,5 milhões de ON (a emissão nova) e zero PNA, contra 502,7 milhões de ON e 484,7 milhões de PNA antes e 702,7 milhões de ON e 524,0 milhões de PNA depois |

Observação: nesses casos o valor foi anulado em vez de corrigido. É uma escolha conservadora e não um erro, mas tira linhas do conjunto mercado que poderiam ser recuperadas com a quantidade certa.

**E1 – erro (baixo impacto). Iguatemi 12/2021, 03/2022 e 06/2022: PN avaliada ao preço da ON.**
- Nesses meses, o FF3 marca a PN como `estimada_PN` e a avalia pelo preço da ON (IGTI3, R$ 2,73, 2,64 e 2,31).
- A unit IGTI11 é composta de 1 ON + 2 PN. A composição confere quando a IGTI4 passa a negociar: em 28/12/2023, 3,00 + 2 × 10,70 = 24,40, contra 24,38 da unit.
- Pela unit, a PN vale R$ 7,67, 8,90 e 7,84 nessas datas.

| Formação | Base | Pela COTAHIST (unit) | Razão base / COTAHIST |
|---|---:|---:|---:|
| 12/2021 | R$ 3,07 bilhões | R$ 4,86 bilhões | 0,63 |
| 03/2022 | R$ 2,97 bilhões | R$ 5,24 bilhões | 0,57 |
| 06/2022 | R$ 2,59 bilhões | R$ 4,60 bilhões | 0,56 |

- Em 09/2022, o FF3 passa a usar o preço próprio da PN, e o valor de mercado salta para R$ 5,22 bilhões sem evento (a COTAHIST dá R$ 5,31 bilhões). O resíduo de ln ME é de cerca de 0,7, abaixo do limiar do detector, e por isso o salto não foi apanhado.
- As três linhas estão no conjunto mercado. O `ln_me` está subestimado em 0,46 a 0,57, e o B/M superestimado de 1,6 a 1,8 vezes.
- A correção de escala da v12.3 nessas linhas (de 7,65 bilhões para 765 milhões de ON) está certa; o erro que resta é o preço da PN.
- **Efeito na estimação:** com o valor pela unit (B/M nos limites da data), o maior |Δt| no conjunto mercado é 0,006.
- **Correção sugerida:** avaliar a PN pela unit ((IGTI11 − IGTI3)/2) nesses meses, ou restringir as três linhas.
- Evidência: `cap_cotahist_conferencia.csv`, `resultado_estimacao.json` (`sensibilidade_iguatemi_unit_*`).

**E2 – erro (documentação; efeito numérico desprezível). Odontoprev 06/2026: a restrição se justifica, mas a evidência registrada é falsa.**

A evidência gravada em `corrigir.py` (EXAMINED), `classificacao.csv` e no LEIA_ME da formação diz: "2,92 bilhões de ON contra 545 milhões, sem evento registrado, sem o preço acompanhar e sem mudança do ativo". Os dados primários mostram uma operação societária:
- **Nome:** na COTAHIST, o nome do pregão muda de ODONTOPREV para BRADSAUDE em 04/05/2026.
- **Código e ISIN:** em 05/05/2026, ODPV3 vira SAUD3, com ISIN novo (BRSAUDACNOR9). O preço segue contínuo: R$ 15,25 em 30/04 e R$ 15,93 em 05/05.
- **Balanço:** no painel contábil v12, o ITR de 30/06/2026 traz ativo de R$ 41,71 bilhões e PL de R$ 18,71 bilhões, contra R$ 2,12 bilhões e R$ 1,43 bilhão em 31/03/2026.
- **Quantidade:** a de 2,92 bilhões continua nos documentos seguintes (até o 160104).

Leitura:
- A quantidade é, muito provavelmente, a real da companhia combinada. O valor de mercado de R$ 42,0 bilhões em 30/06/2026 (2,92 bilhões × R$ 14,38 da SAUD3) é coerente com ela.
- O que não fecha é o valor de mercado posterior à operação contra o PL e os fundamentos de 31/03/2026, anteriores a ela. Anular o valor de mercado continua defensável, mas pelo motivo errado.
- A mesma linha de 06/2026 continua nos modelos básico e ampliado sem `evento_societario` nem `quebra_comparabilidade`. O retorno de julho a setembro de 2026 é o da companhia combinada, e os fundamentos são os da Odontoprev antes da operação.
- A janela da linha de 03/2026 (01/04 a 30/06/2026) também atravessa a operação. O preço é contínuo, então o retorno não está errado, mas a linha deve entrar na mesma nota de evento.
- O setor do FCA na data continua "Serviços médicos". Vale confirmar no FCA seguinte se a companhia combinada continua não financeira.
- **Efeito:** retirar a linha muda os t do básico em no máximo 0,007.
- **Correção sugerida:**
  - reescrever a evidência;
  - marcar o evento na linha de 06/2026 (cenário `sem_quebra_comparabilidade`);
  - registrar a operação no LEIA_ME.
- Evidência: `resultado_capitalizacao.json` (`odontoprev_*`), `cap_cotahist_conferencia.csv`, `resultado_estimacao.json` (`sensibilidade_odontoprev_*`).

**C7 – conforme. Detector próprio sobre os valores de mercado da v12.3.** Regras aplicadas:
- resíduo |Δln ME − ln(1 + retorno da janela anterior)| > 1 entre formações separadas por exatamente 3 meses;
- salto que reverte em uma ou duas formações;
- ME > 10 vezes o ativo;
- B/M positivo < 0,05;
- ME repetido com o preço mudando.

| Sinal | v12.2 | v12.3 |
|---|---:|---:|
| Saltos que revertem | 16 | 1 (Recrusul 12/2025, fora do conjunto mercado) |
| ME > 10 vezes o ativo | 22 (17 no conjunto mercado) | 5 (nenhum no conjunto mercado) |
| Resíduo > 1 no conjunto mercado | 39 | 9 |

- Os 9 resíduos que sobram no conjunto mercado têm todos destino "mantido" na classificação oficial: aumentos e conversões documentados da Casas Bahia (2025), Oi, Azevedo & Travassos e Allos, eventos registrados da Telebras e da Lupatech, TELB3 ilíquida com negócio real e Recrusul.
- Na Lupatech 06/2015, o resíduo de 3,40 vem do aumento de 157,6 milhões para 4,70 bilhões de ações em 04/2015, no documento 45915 de 10/04/2015 (ln 29,8 = 3,39), e não do grupamento citado no motivo. A linha está certa; o texto do motivo é impreciso.
- Evidência: `cap_sinais_v12_3.csv`, `resultado_capitalizacao.json`.

**R2 – ressalva. 20 linhas do conjunto mercado com B/M positivo abaixo de 0,05 ficaram sem destino na classificação oficial.**
- O sinal de nível oficial exige 4 linhas ou mais por companhia.
- Exemplos: Bombril 12/2024 (0,002), Telebras 12/2019 (0,008), Ecorodovias 03/2021 (0,009), Suzano 12/2020 (0,018).
- Nenhuma tem resíduo de ln ME > 1. Parecem valorizações altas ou PL positivo pequeno, não erro de quantidade.
- Convém citá-las como inspecionadas.
- Evidência: `cap_sinais_mercado_sem_destino.csv`.

**R3 – ressalva. A convenção do preço emprestado entre classes vai além das ON.**
- Nas linhas da base, 38 companhias (540 linhas, 353 no conjunto mercado) têm alguma classe sem preço próprio avaliada pelo preço de outra (`estimada_*` no FF3).
- Destas, 24 companhias (247 linhas, 152 no conjunto mercado) são ON avaliadas ao preço da PN, fora de Gol, Azul e Track & Field.
- Nos meses em que as duas classes negociam, a razão mediana de preços se afasta de 1 em vários casos: Schulz (PN/ON 0,21), Dohler 0,60, Metisa 0,61, EMAE 0,63, Eucatex 0,72, Eletrobras PNA 1,78, Equatorial Pará PNB 1,57 e Copel PNA 1,43.
- O LEIA_ME declara a limitação só para as "classes ON de outras companhias". Convém estendê-la às PN e citar a Iguatemi (E1) como o caso em que há preço de unit para corrigir.
- Evidência: `cap_classes_preco_emprestado.csv`, `cap_on_sem_preco_outras.csv`.

**C8 – conforme. Enjoei e Livetech.** Nas linhas da base, a razão ME/ativo fica entre 0,36 e 0,91 (Enjoei, 15 linhas) e entre 0,10 e 0,19 (Livetech, 12 linhas), sem sinal. Isso é coerente com a limitação declarada: a escala em milhares fica antes da entrada na base.

### 3. Regra do B/M (`auditar_bm.py`)

**C9 – conforme. O B/M é nulo exatamente quando deve ser.**
- O `bm` é nulo em 765 linhas, exatamente as esperadas: 711 com PL < 0 e 75 com valor de mercado nulo, com sobreposição de 21. Nenhuma linha tem PL = 0 nem PL nulo.
- Fora delas, `bm = PL / valor de mercado` sem diferença.
- `bm_winsor` e `bm_winsor_w25` são o `bm` limitado pelos limites gravados de cada data. Nas 54 datas, 1%/99% e 2,5%/97,5% não têm nenhuma divergência.
- `bm_admissible` coincide com `bm` presente. A marca `patrimonio_negativo` coincide com PL < 0 (711 linhas).
- O `complete_mercado` refeito (ampliado e `ln_me`, `bm_winsor`, `mom_pct_winsor` e `beta_capm_winsor` finitos) não difere em nenhuma linha.
- `complete_basico` e `complete_ampliado` são idênticos aos da v12.2.

**C10 – conforme. O efeito só aparece no conjunto mercado e está quantificado.**
- Saem 525 linhas: 516 por PL ≤ 0 (49 companhias) e 9 por valor de mercado restrito. Não entra nenhuma.
- Outras 195 linhas com PL ≤ 0 já estavam fora do conjunto mercado na v12.2.
- No conjunto mercado da v12.2, havia 516 B/M negativos (mínimo −392,8). A variância do `bm_winsor` cai de 84,3 para 2,27, e o mínimo passa a 0,013.
- O "691" do LEIA_ME é o número de linhas com PL negativo e B/M calculado na v12.2. Na base, há 711 linhas com PL < 0; as outras 20 já tinham valor de mercado nulo.
- Evidência: `resultado_bm.json`, `bm_saidas_mercado.csv`.

**R4 – ressalva. O numerador do B/M é o PL total, com os minoritários.**
- O dicionário define o numerador como "patrimônio líquido total". O painel não traz o PL dos controladores (`equity` = `equity_total` em todas as linhas).
- Em holdings com minoritários grandes, o B/M fica inflado. Exemplo: Metalúrgica Gerdau 12/2015, com B/M de 51,5 (winsorizado, 43,3), PL de R$ 33,7 bilhões e valor de mercado de R$ 0,65 bilhão. O valor de mercado confere com a COTAHIST: GOAU3 R$ 1,51, GOAU4 R$ 1,66.
- A convenção de Fama-French usa o PL dos controladores. Vale declarar a diferença.

### 4. Setor por predominância (`auditar_setor.py`)

**C11 – conforme. As afirmações conferem nos textos das demonstrações.** As tabelas de segmento foram localizadas pelo rótulo, e as contas refeitas:

| Companhia e exercício | Segmento predominante | Conta | Participação | Afirmado |
|---|---|---|---:|---:|
| CSU 2025 (nota 29, consolidado) | CSU Pays | 390.486 / (390.486 + 233.043) | 62,63% | 62,6% |
| Dexxos 2019 (nota 26) | Químico | 515.986 / 797.719; Químico + Tubos = total | 64,68% | 64,7% |
| Embpar 2020 (nota 29) | Veículos pesados (Scania) | 323.328 / 453.812; Florestal 130.484 + 323.328 = total, o que valida a leitura da tabela desalinhada pela extração | 71,25% | 71,2% |

- O setor só mudou nas 6 companhias de `periodos_setor.json`, em 180 linhas, todas dentro dos períodos. Nenhuma linha mudou fora deles.
- Embpar: só mudam 4 linhas, de 06/2021 a 03/2022, porque a companhia não tem linhas na base de 06/2022 a 03/2024.
- Atom/Fictor: mudam as 13 linhas de 06/2021 a 06/2024.
- `setor_fca_na_data` e `macrossetor_fca_na_data` não mudam. O macrossetor é único por setor.
- Evidência: `resultado_setor.json`, `setor_linhas_por_periodo.csv`, `estrutura_setor_alterado.csv`.

**R5 – ressalva. Os anos intermediários são inferidos.** A evidência examina três exercícios por companhia (o primeiro, o do meio e o último); os anos entre eles são inferidos. Os números de linha citados na evidência valem para a numeração do `sed` ou do editor. O Python `splitlines` conta separadores de página e dá outros números: CSU 4529 em vez de 4412/4439. Isso não muda o conteúdo.

### 5. Estimação (`auditar_estimacao.py`)

**Convenções do código próprio:**
- MQO com dummies de data e erro agrupado por companhia (CR1, com o fator G/(G−1)·(N−1)/(N−K));
- efeitos fixos de companhia e de data por projeções alternadas;
- Fama-MacBeth com Newey-West de 1 defasagem (peso 1/2).

**C12 – conforme. Os 57 t do principal foram reproduzidos.** São básico, ampliado e mercado, nos três estimadores (1%/99%, variante base, amostra completa, dependente retorno). O maior |Δt| é 9 × 10⁻¹², e os n conferem.

| Conjunto e regressora | MQO com efeito de data | Efeitos fixos | Fama-MacBeth |
|---|---:|---:|---:|
| Básico: ROA | 2,87 | — | 2,54 |
| Mercado: ROA | 2,60 | 1,63 | 0,36 |
| Mercado: `ln_me` | −1,61 | −5,15 | −2,12 |
| Mercado: B/M | 1,71 | 1,71 | −1,92 |
| Mercado: momento | 3,38 | 2,34 | 2,19 |
| Mercado: beta | 0,04 | 0,05 | 0,22 |

Todos coincidem com o LEIA_ME. Evidência: `estimacao_comparacao_oficial.csv`.

**C13 – conforme. Básico e ampliado idênticos à v12.2.** Os 540 coeficientes com par na v12.2 têm Δt = 0 e Δcoef = 0. As amostras novas (`sem_preco_abaixo_1`, `sem_direitos_economicos` e `sem_capitalizacao_corrigida`) não existem na v12.2.

**C14 – conforme. A grade de robustez está completa e coerente.**
- Estão presentes as 7 variantes (base, `mesmas_linhas_mercado`, `bm_com_pl_negativo`, `convencao_ff3`, `limiar_3pp`, `limiar_5pp_recalculado`, `limiar_10pp`) e a winsorização 2,5%/97,5% nos três conjuntos. Nenhum t é nulo.

| Variante | n |
|---|---:|
| `mesmas_linhas_mercado` | 8.005 |
| `bm_com_pl_negativo` | 8.521 |
| `convencao_ff3` | 8.005 |
| Limiares (3, 5 e 10 pp) | 8.005 |

- Maior |Δt| contra a base no conjunto mercado: 0,07 (`convencao_ff3`), 0,03 (10 pp), 0,02 (5 pp recalculado), 0,01 (3 pp).
- Reproduzidos de forma independente:
  - B/M com PL negativo: t de 0,08 no MQO;
  - básico sem papéis abaixo de R$ 1: 9.144 linhas, ROA com t de 2,81 e 2,77;
  - básico com 2,5%/97,5%: t de 4,26 e 2,70;
  - básico nas linhas do conjunto mercado: t de 2,60 e 1,21.
- Na mesma amostra, o Diebold-Mariano de ampliado × mercado no MQO agrupado dá p de 0,689 sobre 4.506 previsões (era 0,037 na v12.2).
- Fora da amostra:
  - o conjunto mercado no MQO agrupado vai de −4,52% para −0,96%;
  - o maior R² da principal (amostra completa, 1%/99%, variante base) é −0,13%.
- Evidência: `estimacao_grade_robustez.csv`, `estimacao_variantes_mercado_t.csv`, `resultado_estimacao.json`, `resultado_entregaveis.json`.

**R6 – ressalva (interpretação).** No conjunto mercado, os coeficientes mudam com o estimador:
- o B/M é positivo no MQO e nos efeitos fixos (1,71) e negativo no Fama-MacBeth (−1,92; sem Newey-West, −1,70);
- o ROA cai de 2,60 para 0,36 no Fama-MacBeth;
- `ln_assets` (+2,25) e `ln_me` (−2,12) se compensam no Fama-MacBeth.

Não se deve ler o B/M como prêmio de valor sem mostrar essa divergência.

**R7 – ressalva (documentação).** O LEIA_ME diz que os R² positivos fora da amostra aparecem "só no Fama-MacBeth". Isso vale para o dependente retorno, mas não para os outros:
- com o dependente CAPM, o MQO agrupado também é positivo (até 0,09% nas mesmas linhas do conjunto mercado e 0,03% com 2,5%/97,5%);
- na amostra `sem_preco_abaixo_1`, há um R² positivo não citado (0,07%, Fama-MacBeth, ampliado, retorno).

Os valores citados para o retorno conferem: 0,55%, 0,13% e 0,12%.

### 6. Entregáveis (`auditar_entregaveis.py`)

**C15 – conforme. A planilha confere com a base.** A aba Base tem 9.317 linhas e 78 colunas, com as mesmas chaves. As 708.092 células comparadas, depois de normalizar sim/não e construção/teste, não têm nenhuma divergência. A aba Resultados traz n de 9.317, 9.132 e 8.005.

**C16 – conforme. Gretl.** O `abrir_no_gretl.inp` existe e foi rodado de novo com o `gretlcli`, numa cópia temporária. A saída é 0, sem erro, com:
- INPUT_ROWS = 9.317 e USABLE_ROWS = 9.317;
- COMMON_SAMPLE_ROWS = 9.132;
- MARKET_SET_ROWS = 8.005;
- PRICE_BELOW_1_ROWS = 173;
- CAP_ECONOMIC_RIGHTS_ROWS = 77.

As colunas de mercado e de setor do `base_gretl` conferem com a base, sem divergência. Evidência: `gretl_reexecucao.txt`.

**C17 – conforme. Catálogo e manifesto.**
- No catálogo, as chaves `didactic_base`, `estimation_results`, `same_sample_comparison`, `study_workbook` e `formation_panel` apontam para caminhos v12.3 que existem. O status é `current_v12_3`.
- Os 71 hashes do manifesto da entrega conferem.
- O CSV e o parquet da base são equivalentes nas colunas novas e nas de mercado.

**C18 – conforme. Números do LEIA_ME.**
- Contagens: 9.317 linhas, 320 companhias, 9.132 no ampliado, 8.005 no conjunto mercado (8.530 na v12.2), 173 abaixo de R$ 1, 77 linhas com direitos econômicos (15 no conjunto mercado, todas da Track & Field) e 7 corrigidas.
- Sinais: 167 = 29 + 15 + 14 + 109.
- Motivos dos mantidos: 13, 17, 23, 52 e 4.
- Os t citados também conferem (C12 e C14).

**R8 – ressalva (documentação menor).** A aba Apresentação da planilha data a base de "17/10/2026"; a base e o LEIA_ME são de 18/10/2026.

**Observação.** O git mostra `ENTREGA_FINAL/ATUAL/ABRIR_EXCEL.cmd` como modificado sem commit. O conteúdo já aponta para a `BASE_ESTUDO_MESTRADO_v12_3.xlsx`, e o `git diff` não mostra mudança de texto (provavelmente só o fim de linha).

## Recomendações, por prioridade

1. **E1 – Iguatemi:** avaliar a PN pela unit nas três formações de 12/2021 a 06/2022, ou restringi-las. Depois, refazer a trava.
2. **E2 – Odontoprev:**
   - corrigir a evidência em `corrigir.py`, `classificacao.csv` e no LEIA_ME da formação;
   - registrar a operação com a Bradesco Saúde;
   - marcar a linha de 06/2026 como quebra de comparabilidade (evento conhecido na formação).
3. **Documentação (R1, R3, R4, R6, R7, R8):**
   - marcar as 14 linhas restritas;
   - estender a limitação do preço emprestado às PN;
   - declarar que o B/M usa o PL total;
   - mostrar a divergência dos sinais entre os estimadores;
   - precisar a frase sobre os R² positivos;
   - acertar a data da planilha.

As saídas desta auditoria estão listadas em `PARECER_CONSOLIDADO.json`.
