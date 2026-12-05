# Quantidade de ações de 2011 a 2019: base viva contra o FRE aberto (29/11/2026)

Compara a quantidade de ações usada no valor de mercado da base viva (`viva_20261125_auditoria`, release `bloco8_3`) com o Formulário de Referência (FRE) dos dados abertos da CVM. Só mede: nada foi corrigido.

## O FRE não é uma fonte independente em todas as linhas

A quantidade vem do último FRE, ITR ou DFP conhecido na data, mais os eventos aplicados pelo motor do FF3 (`ff3_capitalizacao_auditoria_20261128`). Na ON, o FRE é a origem registrada de 2.933 das 5.652 linhas. Por isso, os grupos são separados:

- **`origem_FRE`:** confere a leitura, a versão e os eventos, não a fonte. Em 2.429 das 2.891 comparações, é o mesmo documento da ON ou da PN.
- **`origem_ITR_DFP`:** outro formulário, mas da mesma companhia. A independência é parcial.
- **`corrigida`:** linhas com correção da v17 ou da auditoria. A correção muda `me_documental`, não as quantidades. Só há uma quantidade calculada quando existe uma única classe emitida e com preço. Em `classe_pn_fora_da_soma`, valem as quantidades originais.
- **`origem_mista_ou_revista`** (por exemplo, atas) e **`sem_documento_de_origem`.**

## Fontes e limite das versões

- 11 ZIPs `fre_cia_aberta_2010.zip` a `_2020.zip`, 84.512.584 bytes, baixados de `dados.cvm.gov.br` com a autorização do Heitor. SHA-256 em `fontes/SHA256SUMS.txt`, conferido pelo script. Leitura com `python -I`, dentro dos ZIPs, sem executar nada.
- A tabela `capital_social` traz as ações ON, PN e total por tipo de capital, com a data de aprovação. O índice traz a entrega de cada versão.
- **Em geral, as tabelas só guardam uma versão por companhia e ano; o índice lista todas.** Em 96,5% das comparações, já havia uma versão mais nova na data, mas sem tabela (`versao_mais_nova_sem_tabela`). A mediana entre a entrega do FRE comparado e a formação é de 205 dias. Muitas diferenças vêm dessa defasagem.

## Regra

- **Ações emitidas com ações emitidas:** `emitidas_ON + emitidas_PN`, já com os eventos, contra o capital do FRE, que inclui a tesouraria.
- **Sem informação do futuro:** só FREs com tabela e entregues até a formação, pelo código da CVM do documento da linha. Vale o ano de referência mais recente e, depois, a entrega mais recente. Dentro do documento, vale a última posição aprovada até a formação. Na mesma data, a ordem é Emitido, Integralizado e Subscrito. O capital autorizado não entra. Nenhuma entrega ou aprovação usada é posterior à formação.
- **Triagem, com informação posterior:** os eventos de todos os anos e o capital aprovado até a formação em qualquer FRE só ajudam a explicar as diferenças acima de 15%. `confirma_o_FRE` não prova erro na base: há FREs que repetem um número desatualizado por anos ou informam só a última emissão. `confirma_a_usada` também não é prova independente.
- **Evento conhecido:** só reconcilia se todos os eventos da janela, ou um deles, levarem a quantidade do FRE a até 15% da usada. Ter um evento na janela não basta.

## Resultado

| Grupo | Comparadas | Iguais | Até 1% | Acima de 15% | Companhias acima |
|---|---:|---:|---:|---:|---:|
| origem FRE | 2.891 | 2.550 | 2.633 | 169 | 72 |
| origem ITR/DFP | 2.603 | 1.124 | 2.201 | 235 | 77 |
| corrigida | 30 | 25 | 27 | 3 | 2 |
| mista ou revista | 19 | 1 | 1 | 18 | 10 |
| **Total** | **5.543** | **3.700** | **4.862** | **425** | **112** (sem repetir) |

Das 5.652 linhas, 109 não foram comparadas: 52 tinham FRE entregue, mas nenhuma tabela utilizável; 8 não tinham FRE entregue; e 49 não tinham quantidade usada (19 corrigidas e 30 sem documento de origem).

Nas 425 diferenças: em 319, um evento do FRE reconcilia; em 61, há um evento no FRE que não reconcilia; em 7, só há evento do motor; e em 38 não há evento conhecido. Parte destas se explica por outra leitura do FRE (`outra_leitura_do_FRE`). Nenhuma foi marcada como possível diferença de escala de 1.000 ou 1.000.000. Escalas de 10 ou 100 não são testadas, porque também aparecem em grupamentos e desdobramentos.

**Para revisar: 36 linhas, de 17 companhias** (`revisar` nos CSVs), 34 com valor de mercado. São as diferenças sem evento que reconcilie, sem confirmação posterior da quantidade usada, sem outra linha atual ou soma de linhas do FRE que a explique e fora da relação de direitos econômicos de 35 para 1. Uma linha **mais antiga** com o mesmo valor não tira o caso da lista, porque indica o uso de uma posição substituída. A lista é para revisão, não de erros. O filtro também pode deixar erros de fora, inclusive entre as 319 reconciliadas.

## Casos abertos na comparação (antes da revisão por documentos)

A revisão mais abaixo substitui as conclusões desta seção: Hapvida, Neoenergia e Cosan Logística (30/06/2016) têm erro provado.

- **Hapvida (024392), 30/06/2019: evidência forte de erro.** Usada: 280.000.000, posição de 2016 no FRE 82581 (entregue em 02/05/2019). O mesmo FRE traz 671.958.573, posição de 21/05/2018. O ITR 2T19, posterior, também. Valor de mercado: cerca de R$ 11,0 bi, em vez de 26,5 bi.
- **Neoenergia (015539), 31/12/2019: evidência forte de erro.** Usada: 1.993.387.248, do FRE de 2012 mais eventos. O FRE 82385, entregue em 25/04/2019, traz 1.213.797.248. Valor de mercado: cerca de R$ 49,6 bi, em vez de 30,2 bi. O mesmo número segue em 31/03/2020, fora deste período; lá, a triagem de 28/11 já mostrava 1.213,8 milhões no documento seguinte. A curadoria da v17 manteve 12/2019 como `nao_examinado`.
- **Cosan Logística (023485), 30/06/2016: erro provável.** Usada: 263.636.364 = 1.054.545.455 / 4. O número do FRE parece ser só o aumento. O grupamento vai a 365.100.567, a quantidade usada na formação seguinte. Se valer essa quantidade, o valor de mercado vai de R$ 1,03 bi a 1,43 bi. Falta o documento entregue até a data que prove isso. Nas outras duas linhas marcadas, a usada parece certa.
- **Explicados por problema no FRE ou regra conhecida:** 006211 (só a emissão), 020168 (FRE sem o grupamento) e 019569 (35 ON para 1). Os valores acima são estimativas com ações emitidas e o preço da linha: não descontam ações em tesouraria e não são correções.

Naquele momento, as outras linhas marcadas ainda não tinham sido julgadas com documentos. A Profarma (020346) também tem erro provado na revisão.

## Arquivos

- `comparacao.csv`: 5.652 linhas. `diferenca` é usada / FRE − 1.
- `acima_15pct.csv`: 425 linhas, da maior para a menor razão.
- `comparar_capital.py`: refaz os CSVs. Para se eles já existirem; para repetir, use outra pasta de saída.

## Proposta de controle permanente

1. **Guardar a história.** Salvar o ZIP do FRE do ano a cada atualização, com data e SHA-256, como nas safras de ITR e DFP. A CVM pode trocar a tabela, e isso evita perder versões daqui em diante. Para o passado, os pacotes do RAD das versões sem tabela seriam outra etapa, com autorização.
2. **Juntar as posições por companhia e data.** Usar FRE (cada linha), ITR e DFP, com data do capital, entrega, classe, tipo e documento. Para cada formação, usar só o que foi entregue até a data.
3. **Regras separadas, cada uma com seu motivo:**
   - posição substituída por outra mais nova no mesmo documento (Hapvida);
   - documento mais antigo, quando um FRE, ITR ou DFP mais novo, entregue até a data, traz outra quantidade (Neoenergia);
   - evento com data anterior ou igual à posição usada, ou aplicado a uma linha que traz só a emissão (Cosan Logística);
   - diferença de escala, com confirmação em outro documento;
   - diferença acima de 15% que os eventos não reconciliam. Para linhas com origem no FRE, o ITR ou a DFP é o documento de comparação, e vice-versa.
4. **Fila, nunca correção automática.** Uma exceção guarda o documento, o SHA-256 e a quantidade, e só vale enquanto eles não mudarem. Um caso novo, sem explicação, vai para a fila. Um documento posterior pode dar prioridade ao caso, mas nunca vira valor do passado.
5. **Bloqueio em fases.** Primeiro, rodar só como aviso. Depois de revisar as 36 linhas e medir os falsos alertas, bloquear a publicação só nas regras confiáveis: posição substituída no mesmo documento e documento antigo com outro mais novo já entregue. O limite de 15% continua como triagem.
6. **Testes.** Hapvida e Neoenergia têm de ser encontradas. 006211 e 020168 não podem ser tratadas como erro só porque o FRE diverge. A 019569 precisa respeitar a relação de 35 para 1. A Cosan Logística (30/06/2016) também tem de ser encontrada: a prova está na revisão abaixo.

## Revisão das 36 linhas por documentos (29/11/2026)

`revisao_36.csv` traz as 36 linhas marcadas e mais uma: a Neoenergia em 31/03/2020 (`na_lista_36` falso). **Nada foi corrigido na capitalização.**

**Regra:** a da auditoria de 28/11/2026. Entre os documentos entregues até a formação (o próprio dia conta), vale a posição de capital mais recente: a data de referência do ITR ou da DFP, a data do capital no FRE ou a data do ato no IPE. Documentos posteriores só servem para conferir. Se o documento mais recente estiver em milhares, vale a quantidade exata de outro já entregue, desde que bata com ele em milhares. O valor de mercado soma, por classe, as ações em circulação vezes o preço da linha.

| Veredito | Linhas da lista | Companhias |
|---|---:|---|
| Erro provado | 29 | Manguinhos 009989 (11), Renova 021636 (5), Profarma 020346 (2), Viver 020702 (2), e 1 cada: Hapvida, Neoenergia, Cosan Logística (30/06/2016), Blue Tech 012319, Usiminas 014320, PDG 020478, JHSF 020605, Minerva 020931 e Brasil Pharma 022500 |
| Base certa | 6 | Recrusul 012572 (2), Cosan Logística (30/09 e 31/12/2016), João Fortes 007811 e Contax 019100 |
| Sem prova | 1 | Marisa 022055, que já está sem valor de mercado e fica assim |

Quatro das 29 linhas com erro estão no conjunto mercado (`complete_mercado`): Profarma (2), JHSF e Renova (31/12/2018). A da Usiminas não tem valor de mercado na base. O valor novo no CSV é só um cálculo, e incluí-lo seria outra decisão. A linha adicional da Neoenergia também tem erro provado.

Notas:
- **Homologação:** na JHSF e na Brasil Pharma, só as datas dos formulários manteriam a quantidade antiga. A ata do IPE, entregue antes da formação, prova a homologação. No FRE, a data do capital pode ser a da aprovação, e não a da homologação.
- **Blue Tech:** a ata usada pela curadoria traz ON e PN, mas a curadoria só atualizou a ON.
- **PDG:** a v17 manteve a linha porque o FRE citado foi entregue depois. O FRE 80200, de 18/01/2019, já traz 8.066.955 ações depois do grupamento. A DFP 2018 ainda traz 80.669 mil, antes do grupamento; com ele, dá o mesmo número. A quantidade precisa estar na mesma base do preço.
- **Manguinhos:** as linhas até 31/03/2018 usam 67.692 mil ON, dos formulários em milhares. Nas de 2019, vale a quantidade exata (67.691.629).
- **Renova:** a ata de 21/11/2018 traz 32.980.524 ON e 8.739.200 PN; as DFPs e os ITRs seguintes, 32.980.224 e 8.739.500. O total é o mesmo (41.719.724). A troca de 300 ações entre as classes não foi explicada. O ITR 78706 tem mais de um bloco de capital, o leitor o recusou e ele não é prova.
- **Usiminas:** os avisos trazem ON, PNA e PNB. O ITR traz a tesouraria de PN sem a classe, e o cálculo a põe toda em PNA. A classe da tesouraria muda o valor em menos de R$ 4 mil. A ata 524468 é uma imagem, não foi lida e não é prova.
- **Contax:** a base certa se refere às ações emitidas. A tesouraria usada (13.583) difere da DFP 2016 (68.083), o que mudaria o valor em 1,3%. Isso fica para decidir à parte.
- **João Fortes:** a prova é a nota 28 da DFP 2017, da curadoria da v17, que não foi relida. O ITR seguinte confirma a quantidade.

### Linhas vizinhas, fora das 36 e ainda sem veredito

- **Manguinhos, 31/03/2020:** repete a quantidade errada da formação anterior.
- **Renova, 31/03/2020:** repete as 873.950 PN.
- **PDG, 31/12/2018:** usa 49.192.557, mas o FRE 78701, entregue em 06/11/2018, traz 80.669.550. Em 30/09/2018, falta verificar o que já estava entregue.
- **Viver, 31/03/2017 a 31/03/2018 (4 linhas):** repetem 3.414.193. Falta verificar os documentos de cada data.

A comparação inicial não as marcou (algumas são de 2020, fora do período). Isso confirma que a lista de 36 não é completa. O controle precisa rever toda a companhia quando um erro é provado e usar os FREs de cada data, porque o ZIP aberto quase sempre traz só uma versão.

### Arquivos da revisão

- `revisao/scripts`: `listar.py` (RAD, para se houver captcha), `baixar.py`, `baixar_ipe.py`, `ler.py` (cópia do leitor de 28/11) e `decidir.py`. Este confere entrega, SHA-256, quantidade, texto das atas e valor atual. Ele para se algo não bater e não sobrescreve o CSV. Os vereditos foram escritos à mão; a nota 28 da João Fortes não é conferida pelo script.
- `revisao/fontes`: 136 documentos do RAD (`fontes.json`), 8 PDFs e 4 índices do IPE (`fontes_ipe.json`), com SHA-256. Tudo foi baixado da CVM com a autorização do Heitor, e nada foi executado. O leitor recusou um dos 136 (ITR 78706). Os dois primeiros PDFs da Blue Tech vieram incompletos e foram substituídos. O script agora exige `%%EOF` no fim.
- `revisao/composicao_documentos.csv`: as quantidades lidas, uma linha por documento.

## Linhas vizinhas das 13 companhias (29/11/2026)

As 13 companhias com erro provado têm 523 linhas na base viva fora de `revisao_36.csv`. A triagem (`revisao/triagem_vizinhas.csv`) compara a quantidade usada com o último ITR/DFP entregue até a formação e com o seguinte (diferença de 1%): 398 iguais aos dois, 123 diferentes de um ou dos dois, 2 sem quantidade usada. As 125 últimas precisam de decisão; diferença não é prova de erro.

**Limites da triagem.** Uma mudança desfeita entre os dois documentos não aparece, nem um ato societário posterior ao último formulário. Os dados abertos não trazem escala, então a escala de algumas leituras é estimada. Quatro ITRs têm mais de um bloco de capital, e a leitura deles não serve de prova.

**Decididas (8, todas pedidas):** PDG 30/09 e 31/12/2018, Manguinhos e Renova 31/03/2020, Viver 31/03, 30/06 e 30/09/2017 e 31/03/2018. As 8 são erro provado e estão em `revisao_36.csv` com `na_lista_36 = false`. As 37 linhas anteriores não mudaram (cópia em `revisao/revisao_36_antes_vizinhas.csv`). Atos societários (IPE) entregues até a formação decidiram a Renova (conversão de ON em PN registrada em 24/03/2020) e deram as quantidades exatas da Viver. Na PDG, o fato relevante de 12/12/2018 mostra que o preço de 28/12/2018 é anterior ao grupamento.

**Decididas depois (6):** Manguinhos 31/12/2015 e 31/03/2016, Usiminas 30/06/2016 (na amostra de mercado), Viver 30/09 e 31/12/2016 e Minerva 31/03/2012 (linha que estava vazia). São 5 erros provados e 1 `base_certa` (Viver 30/09/2016, diferença de 0,002% por fração do grupamento, com tolerância só nessa linha). As 45 linhas anteriores não mudaram (cópia em `revisao/revisao_36_45linhas.csv`). `revisao_36.csv` tem 51 linhas. O comunicado 492818 da Manguinhos (27/11/2015) não foi obtido: o RAD devolveu, duas vezes, uma página HTML vazia, sem captcha.

**Decididas por último (120):** as outras 111 linhas da triagem (73 erros provados, 37 `base_certa` e 1 `sem_prova`, a Renova em 30/09/2012) e 9 em que só a tesouraria difere mais de 0,1% (9 erros provados). As decisões estão em `revisao/scripts/decisoes_vizinhas.py`, e `decidir.py` confere todas. `revisao_36.csv` tem 171 linhas: as 37 antigas, sem mudança, e 134 vizinhas (95 erros provados, 38 `base_certa` e 1 `sem_prova`). A Neoenergia está entre as 37; por isso o CSV tem 135 linhas com `na_lista_36 = false`. Cópias: `revisao/revisao_36_51linhas.csv` e `revisao_36_162linhas.csv`. A única linha alterada depois de gravada foi a PDG em 31/03/2023 (tesouraria).

**Regras das 120.**
- Diferença de até 0,1% no valor é `base_certa`; acima disso, com prova, `erro_provado`. As linhas anteriores seguem as regras antigas. Sem preço nenhum, o valor fica vazio, mesmo com a quantidade provada (Renova em 31/12/2012 e 31/03/2013).
- A data do capital no FRE pode ser a da aprovação. Vale o ato de homologação entregue até a formação. Por isso, a PDG em 30/06/2015 perde o aumento homologado em ata entregue em 01/07/2015, e a Blue Tech em 31/12/2012 fica certa.
- Tesouraria: ato que informa a posição numa data; depois, a posição mais recente (no FRE, `DataUltimaAlteracao` ou `UltimaAlteracao`; no ITR/DFP, a data de referência); sem data no FRE, o documento entregue por último. `datas_tesouraria.py` comparou as datas das linhas decididas antes das 9. Foi assim que apareceu o zero de 19/09/2013 repetido nos FREs da Minerva. Essa ordem é minha leitura de "tesouraria vem do documento mais recente". Só pela entrega, mudariam PDG 31/03/2023 e Minerva 31/12/2016 e 30/06/2017.
- Alguns ITRs informam as ações já sem a tesouraria (PDG 3T12, Usiminas 2T19): descontar de novo conta a tesouraria duas vezes.

**Checagem.** `decidir.py --tudo` lista todas as falhas sem gravar. Com 9 decisões erradas de propósito, uma por tipo de conferência, as 9 foram recusadas. Novos tipos de prova: `aberto` (ITR/DFP dos dados abertos, com o sha256 do ZIP anual), `lido` (ata só com imagem, lida na tela: o script não confere o texto) e `indice` (só o registro no índice de IPE).

**Limites.**
- `propor_vizinhas.py` é uma proposta com sinais, não um veredito. A triagem de 398 linhas iguais usa só dois formulários e tolerância de 1%: não vê mudança desfeita entre eles nem ato posterior.
- A tesouraria das 523 foi triada só com ITR/DFP. Nas linhas sem decisão, nenhum FRE foi lido para isso, e um FRE com posição mais recente pode mudar o valor. Ficaram fora 4 leituras recusadas e 2 linhas sem quantidade usada (as 2 depois decididas). A Hapvida e a PDG com grupamento foram decididas com a tesouraria na base certa.
- Um ato com assunto genérico pode ter escapado. Não foram obtidos: 492818 e 394119 (o RAD devolveu página vazia, sem captcha), 351714 e 361488 (arquivos .doc, não baixados).
- Renova, 2014 a 2016: sem preço por classe, a base usa um só preço para ON e PN. O preço pode ser o da unit, que reúne mais de uma ação. É uma questão de preço, não conferida aqui.

**Downloads, situação final.** 630 documentos (622 + 8 FREs para a tesouraria), todos com sha256 e ZIP conferidos, e 4 leituras recusadas. Na mesma noite, o download de formulários voltou: `baixar_com_espera.py` baixou os 108 FREs que faltavam. São 81 IPEs e 16 índices. O texto abaixo conta o começo.

**Downloads.** Em 29/11, o RAD respondeu aos 109 pedidos de FRE com status 200 e uma mensagem de 297 bytes: `DownloadDocumento.svc is unavailable`. Nenhum foi registrado. Um dos 109 (Minerva, 13692) existe em `C:/motor_execucoes/fre_2010_2012_20261129`, com o sha256 do registro de lá; foi copiado para `revisao/fontes/020931/13692.zip` e registrado por `registrar_local.py` (registro anterior em `revisao/fontes/fontes_antes_13692.json`). São 514 documentos, e as 513 leituras anteriores não mudaram. `baixar.py` agora para na primeira resposta que não é ZIP. `baixar_indices_ipe.py` baixou os índices de IPE que faltavam (há 16, de 2011 a 2026), e `acrescentar_ipe.py` acrescentou 14 IPEs ao registro (22 ao todo) (cópia anterior em `revisao/fontes/fontes_ipe_antes_vizinhas.json`). Não use `baixar_ipe.py` para isso: ele reescreve o registro só com a própria lista.

## Regra da tesouraria aplicada às 171 linhas (30/11/2026)

O pesquisador escolheu "data de posição". A regra vale para todas as companhias: a ata que informa a posição numa data; senão, o documento com a data de posição mais recente; sem data no FRE, o documento entregue por último; sempre só documentos entregues até a formação. Ela está no início de `revisao/scripts/decidir.py` e `decisoes_vizinhas.py`. Não achei, em nenhum branch, um arquivo próprio de regras da capitalização. Nada foi aplicado à capitalização.

`revisao/scripts/regra_tesouraria.py` compara a regra com as decisões (`revisao/regra_tesouraria.csv`; antes da mudança, `regra_tesouraria_antes.csv`). Candidatos: o último ITR/DFP e o último FRE entregues até a formação. Das 171 linhas, 5 seguem uma ata, 2 são `sem_prova` e as outras 164 foram comparadas. **4 linhas mudaram, e só a Contax muda de veredito** (as outras 167 são iguais byte a byte; cópia anterior em `revisao/revisao_36_171linhas.csv`):

| Linha | Tesouraria antes | Tesouraria depois | Efeito no valor calculado |
|---|---:|---:|---|
| Contax 31/03/2017 (das 36) | 13.583 | 68.083 | −1,3% (R$ 27,2 → 26,8 milhões): `base_certa` → `erro_provado` |
| Cosan Logística 30/09/2016 (das 36) | 1.213.150 | 1.085.650 | +0,035%: segue `base_certa` |
| Cosan Logística 31/12/2016 (das 36) | 1.060.650 | 1.085.650 | −0,007%: segue `base_certa` |
| Usiminas 31/03/2022 (amostra de mercado) | 22.460.124 | 22.136.448 | +0,026%: segue `base_certa` |

Nas `base_certa`, `valor_de_mercado_depois` continua o da base (diferença abaixo de 0,1%). Minerva 31/12/2016 e 30/06/2017 e PDG 31/03/2023 já seguiam a regra. As 36 ficam com 30 erros provados, 5 `base_certa` e 1 `sem_prova`; isso substitui a contagem da seção da revisão das 36.

**FRE sem data.** Em 129 linhas, o FRE não traz a data da tesouraria. A leitura aplicada, a explicada ao pesquisador, usa o documento entregue por último. A outra (o documento com data vence) mudaria 12 linhas: em 5, trocaria a quantidade do FRE por zero do ITR (Hapvida 30/06/2023 e Cosan Logística em 4 datas) e, na Hapvida em 30/06/2025, usaria um número de antes do grupamento (dividido por 15, dá o mesmo).
