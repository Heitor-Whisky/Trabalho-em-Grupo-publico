# Auditoria do programa antes da rodada inteira (24/12/2026)

Auditoria independente do repositório público no master `c13394a` (depois do PR 200), feita na nuvem, só leitura, em sete frentes paralelas. A pergunta era como as regras funcionam juntas, não cada regra sozinha. Os PRs 208, 209 e 210 estavam abertos.

Cada achado diz como foi verificado: **experimento** (rodou código ou dado real na nuvem), **código** (lido, com arquivo e linha) ou **inferência** (depende de dado que só existe no PC).

## Resumo

- **Nenhuma regra desfaz outra nem conta duas vezes** nos pontos procurados: dívida (filhas, outras obrigações, nota, risco sacado), caixa, EBITDA, eventos de ações, tesouraria, correções de retorno. O caso da Azul não se repete na tabela definitiva da FF3 2.25.
- **O motor contábil, os retornos e os sinais respeitam a data de entrega.** O furo de informação antes da entrega está no valor de mercado: a marca da base cobre só uma parte das correções com prova posterior (achado D1).
- **A rodada, como está escrita, para em nove pontos**, quase todos tarde (depois de formações de horas). Sete se resolvem antes com código pequeno ou com a configuração; dois pedem decisão do pesquisador.
- **Três decisões de regra** foram ao pesquisador em cartão: a marca de prova posterior, a janela com pregão rolado e a Schulz.

## A. O que para a rodada (por ordem de etapa)

| # | Etapa | O que acontece | Verificado por | Conserto |
| --- | --- | --- | --- | --- |
| A1 | F2 | No master, a capitalização da base inteira para em "tesouraria em escala trocada: 13 linhas (2 documentos)": 020990 e 025500. O PR 209 os põe nos conferidos | experimento, com a tabela definitiva e8307ebf | mesclar o PR 209 antes da F2 |
| A2 | F2 | O `--cotahist` tem de ir até 11/2026. Com `cotahist_b3_20261002` para em "as cotações vão até 2026-10 e a tabela até 2026-11" | experimento | apontar o COTAHIST de 26/11/2026 no comando |
| A3 | F3, publicar | A versão 1 do RAD muda células que já tinham valor e eram conhecidas: a trava de não reescrever o passado (`pit_no_rewrite`) não tem isenção para ela e reprova. Com os 13 arquivos de regra, e com todos os 32, o resultado é o mesmo | experimento sintético (`exp_v1_gate.py`); `marketdata/live/update.py:1206-1211, 1333-1399`. Na prova do PC, 5 das 25 versões 1 diferem da guardada em 118 linhas (WEG 1T18, Copel 1T19, 016705 3T23, 006815 DFP 2011, 020648 DFP 2017) | PR de código: isenção para célula que lê versão 1, como a das versões fora. Aparece no `--so-montar` do ensaio |
| A4 | F4, trava | A configuração da cadeia herdada da rodada5 diz amostra esperada 11.771 linhas; a rodada5_base tem 11.704 e 353 companhias. A trava exige o número da base anterior | experimento (parquet da rodada5_base) e `trava.py:1289, 1333` | escrever `{"linhas": 11704, "companhias": 353}` |
| A5 | F4, trava | `trava.pasta_dos_cenarios` herdada é `rodada5_base_cenarios_4`: se a pasta existe, a recontagem para ("grava sempre em pasta nova"); se foi apagada, os cenários da rodada6 nascem com nome de rodada5 | código (`recontar_cenarios.py:51`) | tirar o campo e trocar `sufixo_da_pasta` |
| A6 | F4, mercado | A janela de 30/09/2026 só fecha em 04/01/2027 e a rodada começa em 28/12/2026. Sem `sem_fechar` na configuração, `conferir-formacao-mercado` para depois das duas formações. O CDI e os fatores versionados acabam em 01/10 e 08/09/2026 | código (`mercado.py`) | declarar `sem_fechar: ["2026-09-30"]` (a última formação fica sem retorno) ou rodar a F4 depois de 04/01/2027; trazer CDI e fatores até o último pregão |
| A7 | F4, retornos | 108 das 9.773 correções de retorno são de janela em que o pregão de entrada ou de saída foi rolado (papel sem negócio no dia). A formação seguinte só aceita as datas sem rolagem e para: "Correção de retorno reprovada (datas de entrada e saída)" | experimento sobre a v17 com as séries canônicas (`build_v17.py`, lista em `janelas_ponta_rolada.csv`); 50 companhias, 2011 a 2026 | decisão de regra (cartão) e código |
| A8 | F4, retornos | A linha da PRVI3 (020974, formação 30/09/2015) do registro da saída da bolsa cai em janela sem papel escolhido: a formação para em "Correção de retorno para outro símbolo que o da janela" | experimento, depois de tirar as 108 | código: o passo parar cedo ou mandar a linha a `sem_janela`; ou tirar a linha do registro |
| A9 | F4, retornos | `conferir-formacao-retornos` reprova 34 células legítimas: `beta_months_predecessor` e `beta_months_previous_selection` não estão em `retornos.SIGNAL_COLUMNS` (estão em `sinais.py:37`). São 19 linhas da 024929 e 15 da 026441 | experimento; `retornos.py:74-76` | acrescentar as duas colunas |
| A10 | F4, decisões | A correção de valor da Blue Tech (012319, balanço 03/2020, formação 30/09/2020, dívida de 0 para 4.614.000) muda só o painel da formação. `conferir-decisoes` compara a dívida da base com o painel do release e reprova (`fora_do_painel: 1`). É o último controle da cadeia | experimento na função; `decisoes.py:305-327`; a linha está na amostra da rodada5_base. Não rodei a cadeia inteira | código: a conferência aceitar a célula de `correcoes_valor_acrescentadas.csv` |

Dois riscos de parada que só o ensaio mede:

- **Terceiro valor nas 66 correções novas.** `add_corrections` só aceita o valor original ou o novo. Com `debt_in_other_obligations` ligada, a dívida da Pomifrutas (03 e 09/2018) pode sair do motor com um terceiro valor, e a cadeia para em `configurar-base`. Rodar `add_corrections` a seco contra o painel novo logo depois da F3.
- **Linha que muda de elegibilidade sem nome de regra** na trava (documento novo ou versão 1 sem marca): cairia em `sem_nome_de_regra`.

Regra de execução: **a configuração da cadeia entra na identidade dos recibos.** Corrigir o JSON no meio invalida tudo, e as etapas recusam pasta existente. A `config/cadeia_base/rodada6_base.json` não existe no master; convém escrevê-la agora, final, e rodar `plano` nela. Um rascunho que passa no `plano` está em `rodada6_base_literal.json` (com os defeitos A4 e A5 ainda dentro, de propósito).

## B. O roteiro contra o código

- **O bloco de comandos da F4 não tem o passo dos sinais** (`configurar-sinais`, duas formações, `conferir-formacao-sinais`, `prepare-estimation`, `conferir-sinais`), e o "Pronto quando" não cita `sinais/conferencia.json`. Quem seguir o texto não gera base errada: `configurar-decisoes` e `copiar` param. O `plano` imprime a ordem certa (43 comandos): usar a saída dele.
- **A base 4.1 parte de `base_sinais`**, não de `base_retornos` como diz o roteiro (`copiar.py`, `test_cadeia_duas_bases.py:152`).
- **`cadeia_antiga` herdada** ainda lista pastas da rodada4 e da rodada3: o controle de insumo velho não procura as da rodada5.
- **`conferir_fase_f.py` sai sempre com código 0** e não confere os campos `<...>`, a trava, a amostra, a declaração dos retornos nem `series_canonicas.json`. Falta `config/cadeia_base/rodada6_retornos_declaracao.json`.
- **O piso de disco só é conferido no preparo** (52 GB no completo, 35 GB nos outros). `rodar`, que escreve cerca de 27 GB, não confere. O preflight da cadeia pede só 10 GB.
- **Terceiro preparo sem `--safra-guardada`.** A prova no PC usou a safra de 24/11/2026. Sem ela, versão 1 de documento entregue depois da v17 pode sair com a causa `sem_versao_guardada`, sem parar. Conferir no recibo `fora.sem_versao_guardada`.
- **`--versoes-fora` no segundo preparo não tem guarda:** sem a opção, a safra devolve as versões retiradas da Smart Fit em silêncio. O roteiro tem a opção; conferir no recibo.
- **Os três preparos saem do mesmo commit,** com as regras do B5 já no master. Nada compara o código de `rodar` com o do preparo.
- Textos velhos: "18.941 arquivos" (são 30.934, iguais aos da rodada definitiva); `descricao` de `v2_25_pacote.json`.

## C. Regras juntas: o que foi procurado e não achado

- **Dívida.** Ordem: caixa, filhas, outras obrigações, nota, risco sacado (`balance_evidence.apply`). A linha já somada por uma chave não entra por outra. Cruzadas as 2.880 linhas das três medições com as três políticas: nenhuma em duas.
- **Caixa.** A aplicação não conta duas vezes.
- **EBITDA.** A chave da linha só no acumulado e o juiz foram tratados juntos. Resta o último recurso: com a D&A da DFC vazia, a faixa de plausibilidade fica só com a da DVA (baixo; o roteiro já pede a lista).
- **DRE.** As travas são refeitas em cada preparo, já com as regras curadas. Regra curada só passa à versão 1 com a mesma linha e o mesmo valor.
- **FF3 2.25.** As 51 chaves exigidas estão ligadas e lidas. Tesouraria não sai duas vezes. Em 560 saltos de quantidade, nenhum fator repetido em três meses nem vai e volta.
- **Retornos.** Registro, direitos, B3, parcelas e correções antigas: nenhum par soma o mesmo valor. O passo dos sinais, simulado sobre a v17, sai limpo (11.412 momentos mudam, 473 acima de 0,01).

## D. Achados de valor e de método

| # | Gravidade | Achado | Verificado por |
| --- | --- | --- | --- |
| D1 | Alto | **Prova posterior sem marca.** A FF3 2.25 corrige a quantidade de 681 linhas mensais com documento entregue depois do mês (FRE desmentido, tesouraria pela posição seguinte, leitura corrigida e outras) e marca isso na tabela. A base só lê a marca do registro do erro provado (13 linhas). Nas formações da rodada5_base seriam 161 linhas de 103 companhias; em 160 a regressora aparece como conhecida, e nenhum controle vê. O LIMITES e o dicionário prometem que o filtro basta | experimento (tabela definitiva; contagem refeita por mim) e `cadeia_base/capitalizacao.py:49` |
| D2 | Alto | **Schulz (014664).** A PN fica fora do conjunto, a linha tem uma classe só, e a regra da classe quase sem negócio não a mede. A ON vale pelo último negócio isolado: 06 a 08/2021 saem a R$ 9,6 bi contra R$ 1,9 bi em 05/2021; 10 e 11/2026 a R$ 5,4 bi contra R$ 1,6 bi. São 14 meses, e 4 formações que eram vazias ganham esses valores | experimento (conferido por mim na tabela do ensaio) |
| D3 | Médio | **Renova (021636).** Meses fora do registro (10 e 11/2015, 05/2016) ficam ao preço parado da ON, ao lado de meses corrigidos pela unit: R$ 6,7 bi contra R$ 2,7 bi. Pede mais linhas no registro, não regra | experimento |
| D4 | Médio | **Provento que a B3 não registra.** Das 9.595 janelas que passam à B3, 118 diferem do Yahoo em mais de 1 ponto e 11 em mais de 5 (SYNE3 09/2021, CLSC4 03/2015, DXCO3 09/2021, TIMS3 03/2023, UNIP6 06/2017, GFSA3 09/2013). Ler as 11 antes da rodada. **Lidas em 28/12/2026:** dez estão certas na B3; a da DXCO3 não tinha a bonificação de 10%, que entrou ([leitura](../janelas_yahoo_b3_20261228/LEIA_ME.md)) | experimento |
| D5 | Médio | **Risco sacado em fornecedores.** O preparo só traz as linhas do documento quando o nome casa com `words`; o nome que só vale dentro de fornecedores (RD Saúde desde 12/2025) fica de fora, e a coluna sai vazia. Some se o documento vier pela safra. Olhar a 005258 no ensaio | experimento sintético; `live/ingest.py:169-173` |
| D6 | Médio | **Safra de 24/11/2026.** A rodada6 parte da v17 mais a safra nova; a rodada5 tinha a de 24/11. Documento entregue entre 25/09 e 24/11 e reapresentado depois só será conhecido pela reapresentação. Pequeno para a 4.0, relevante para a 4.1. Opção: um preparo a mais com a safra de 24/11 | inferência |
| D7 | Médio | **A FF3 2.25 não tem teste de truncamento:** refazer uma amostra de datas só com os documentos até a data e exigir que toda diferença tenha marca de prova posterior | código |
| D8 | Baixo | 65 linhas de formação, de 37 companhias, mudam mais de 2 vezes contra a rodada5 (`base_r5_x_nova_2x.csv`): ler na F4. Iguatemi 10 e 11/2021 (início da regra da unit). `roic_proxy` com duas definições. Uma regressora bruta não conhecida no sinal (BrasilAgro 03/2023). Correções de valor sem conferência de data no código | experimento e código |

## E. O que a fase F lê no PC

A tabela completa, com a etapa e a prova, está em [pc_lido_pela_fase_f.md](pc_lido_pela_fase_f.md). A regra para a limpeza: só apagar o que está na terceira parte dela ("não lido, com prova"). Da `vivo_rodada5`:

- **Lido, não apagar:** `pit/reintegrado/analytical_long.parquet`; `partitions/` e `integration_partitions/` das duas visões (o `atribuir` para se faltarem); `configs/` inteiro e as listas de documentos que `run_pit.json` e `run_restated.json` citam.
- **Não lido (por leitura do código, não por execução):** `icpc09/`, `*/lacunas*/`, `publicacao/`, `restated/reintegrado/analytical_long.parquet`, os dois `analytical_wide.parquet`.
- **Não sei:** o resto de `insumos/` e `*/regeneracao/` (só lida se faltar `integration_partitions`).

Fora dela, também não apagar: `vivo_rodada5_base/formacao` e `camadas`, `data/audits/rodada5_base_20261212`, `data/live/bases/viva_20261125_rodada5`, `data/live/rodada5`, `data/audits/v17_20261030`, as 205 tabelas liberadas, `ff3_pacote_v2_25`, `itr_dfp_versao1_rad_20261208`, os COTAHIST de 2010 a 2025, `rad_versoes_20261024/pacotes`, a safra de 24/11/2026. `rodada5_base_cenarios_4` só depois do A5.

## F. O que não foi verificado

- Nada rodou no PC. Contagens do painel e da base novos só a rodada dá.
- A parte C da capitalização (precisa do FRE e do patrimônio do PC).
- A memória da etapa `camadas` (B4).
- `complete_alerts` do PR 208 (falta a tabela de alertas na nuvem): é o ponto dele mais provável de parar tarde.
- O interior de cada regra do e02 e do e04 linha a linha; `recalcular_marcas` com a capitalização nova; a regra do veículo além das revisões dos PRs 88 e 92.
- Um achado de uma frente foi descartado na conferência: a lista de arquivos de regra da publicação tem 13, não 6.

## Arquivos

Nesta pasta: `pc_lido_pela_fase_f.md`, `janelas_ponta_rolada.csv`, `exp_v1_gate.py`, `prova_posterior_ensaio_ff3_2_25.csv` (os 715 meses que a marca ampliada cobre no ensaio da base inteira com a FF3 2.25 definitiva, com as colunas que marcaram e a data da prova) e `fre_so_confirmado_depois_sem_marca.csv` (os 3 meses, da 020990 de 01 a 03/2022, em que um documento posterior só confirma o FRE e nada entregue até o mês o desmentia: ficam sem marca). Os demais arquivos de trabalho estão em `/mnt/project-files/auditoria_programa_20261224`.

## Decisões do pesquisador (cartões de 24/12/2026, 21:32 e 21:33 UTC)

- D1: "Marcar todas, numa coluna só". Feito em `marketdata/cadeia_base/capitalizacao.py` (`PROOF_COLUMNS`). O FRE mantido por informação posterior marca sempre (`ALWAYS`; revisão independente do PR 213, A1): os 5 meses da 023574, de 11/2019 a 03/2020, entram.
- A7: "B3, nas datas roladas". No PR do tópico da fase F.
- D2: "Aplicar, pelo preço da líquida". Feito em `marketdata/live/capitalizacao.py` (`_com_a_classe_somada`, `_estrutura_e_liquidez`); a prova das linhas que saem da trava está em [schulz](schulz/LEIA_ME.md).
