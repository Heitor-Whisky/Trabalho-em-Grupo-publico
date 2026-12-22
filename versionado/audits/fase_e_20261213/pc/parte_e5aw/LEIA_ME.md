# E5aw: prova do PR 147 (o balanço antigo reapresentado não condena documento mais novo)

## Como foi feita

**Código.** Head 55138dd5, que junta o master (PR 145) ao PR 147. O worktree é `C:/motor_execucoes/wt_e5aw`. A configuração do PC (`scripts/v2_25_pacote_pc_e5aw.json`) é a `v2_25_pacote.json` desse head com as mesmas três diferenças da _r52: espelhos, `insumos_v2_25_largo_r27.csv` (igual ao da _r52) e a pasta de saída. Ela traz `REAPRESENTACAO_ANTIGA_NAO_CONDENA` e as chaves do PR 145 (`ANCORA_COM_QUADRO_ANTERIOR`, `QUANTIDADE_DESMENTIDA_DEPOIS`), todas `true`.

**Referência.** A _r52 (`C:/motor_execucoes/ff3_pacote_v2_25_r52`, head e03686b7, só lida). O e03686b7 é ancestral do 55138dd5. No código, os dois diferem só pelo PR 147 e pela camada `marketdata/live` do PR 146. O PR 146 não toca as etapas da FF3: nenhum arquivo de `marketdata/ff3` importa `marketdata.live`.

**Rodada.** Cópia da _r52 em `C:/motor_execucoes/ff3_pacote_v2_25_e5aw`, depois `cadeia --so-registrar --desde e02_documentos_acoes`, `conferir` e `linhas`.
- A trava foi tomada às 18:35:31, com o PC na tomada (BatteryStatus 2) e mantido acordado.
- A cadeia terminou com saída 0 em 2.753 s; o e02 levou 2.619 s.
- O `conferir` sai com 1, como na _r52 e na E5au, porque compara com a 2.24.
- O `linhas` sai com 0.
- Tudo está em `logs/sob_trava.log` e `logs/e5aw_*.log`.
- Uma primeira tentativa, às 18:23 no head 02577729 e a partir da _e5au, foi parada a pedido depois de uns 25 s (`logs/sob_trava_1823_parada.log`). A cópia incompleta não foi apagada: está em `ff3_pacote_v2_25_e5aw_incompleta_1823`.

**Comparação.** Feita por `scripts/e5aw_comparar.py` (`logs/log_e5aw_comparar.txt`) e `scripts/e5aw_registro.py` (`logs/log_e5aw_registro.txt`), sob `python -m marketdata conferir`. Os arquivos grandes são comparados primeiro pelo sha256. Das 92 tabelas de `dados/` e `camada_dados/dados/`, 85 são iguais e 7 diferem:
- `acoes_docs_emitidas`
- `acoes_docs_emitidas_temporal`
- `acoes_docs_fre_desmentido`
- `acoes_docs_fre_desmentido_so_pela_principal`
- `acoes_docs_quantidade_impossivel`
- `capitalizacao_documental`
- `reconciliacao_quantidades`

A tabela nova é `acoes_docs_livrados_triagem`. Tesouraria (todas as tabelas), fluxos, FRE mantido e confirmado, e todas as tabelas grandes ficaram iguais à _r52.

## (1) Documentos livrados

O e02 registra 14 documentos livrados (`saidas/livrados_triagem.csv`): 13 na primeira passada, a do `fre_fora`, e 6 na final. Destes, 9 vão para leitura.

**Livrados na final e também na primeira.** Nenhum tem outro vizinho que o julgue; todos vão para leitura por `sem_outro_vizinho`.

| doc | balanço antigo que deixou de condenar | razão |
|---|---|---|
| 016705 PN ITR 130588 v1 (06/2023) | ITR 130585 v2 e ITR 133129 v4 (03/2023) | 210,68 |
| 025160 ON ITR 159285 v1 (03/2026) | DFP 159210 v2 | 521,42 |
| 025720 ON ITR 143987 v1 (09/2024) | ITR 143566 v2 | 0,001 |
| 027057 ON ITR 141447 v1 (06/2024) | DFP 141437 v2 e ITR 141472 v2 | 0,0685 |
| 027626 ON FRE 145130 v6 (02/2025) | ITR 144150 v2 | 197,59 |
| 080152 PN ITR 115867 v2 (03/2022) | DFP 112792 v2 | 0,0005 |

A 025720 vai para leitura também por `razao_de_mil`. Ela foi livrada só no corte de 12/2024 e volta a cair, como `posterior`, a partir de 04/2025. Na tabela final continua descartada (de `contemporanea` passa a `posterior`).

**Livrados só na primeira passada.** Isto muda a lista de FRE de comparação da quantidade impossível.

| doc | balanço antigo | vizinho que sobrou (razão) | leitura |
|---|---|---|---|
| 011215 ON e PN FRE 105171 v1 (05/2021) | ITR 113724 v2 | DFP 102358 v1 (0,1) | não |
| 016306 ON ITR 141256 v1 (06/2024) | ITR 139225 v2 | FRE 141334 v3 (10,0) | não |
| 020648 ON FRE 115478 v10 (05/2022) | DFP 113384 v2 e ITR 115584 v2 | nenhum | `sem_outro_vizinho` |
| 025399 ON FRE 146843 v5 (05/2025) | DFP 147940 v3 | FRE 146842 v11 (26,11) | não |
| 027650 ON FRE 156248 v19 (04/2026) | DFP 156134 v2 | ITR 157630 v1 (0,0847) | não |
| 080152 PN FRE 116436 v1 (05/2022) | ITR 115867 v2 | nenhum | `sem_outro_vizinho` |
| 080152 PN FRE 148438 v1 (05/2025) | ITR 148388 v2 | nenhum | `sem_outro_vizinho` |

## (2) Lista para leitura e linhas que a usam

Os 9 documentos para leitura são os 6 da final, mais o 020648 FRE 115478 e os 080152 FRE 116436 e 148438. Na capitalização, 6 linhas usam âncora livrada, e todas estão marcadas para leitura (`saidas/linhas_com_ancora_livrada.csv`):
- 016705, 10 e 11/2023 (PN);
- 027626, 02/2025 (ON);
- 080152, 05 a 07/2022 (PN).

Só a linha da 027626 em 02/2025 muda de valor: de NA na _r52 para 274.643.804,69. Os documentos do período, segundo as tabelas do pacote, já no PC (`logs/log_e5aw_periodo.txt`):
- DFP 146049 (12/2024): 197.584.471 ON;
- FRE 145130 v6 (28/02/2025): 197.585.471;
- ITR 147926 (03/2025): 197.584.471;
- FRE 148989 (05/2025): 197.585.471.

Todos concordam com o FRE livrado. A série de 02/2025 (274.642.414,69) dividida pelo preço (1,39) também dá 197,6 milhões. O valor anterior a essas datas, 1.000.000 ON (ITR 141002, 06/2024), vem antes de uma mudança da quantidade que o próprio pacote já registra. Na _r52, essa mudança tirava a linha como `quantidade_desmentida_por_documento_posterior`, com prova no DFP 146049.

## (3) Efeitos de segunda ordem

**Quantidade impossível.** Passa de 44 para 52 linhas: 4 saem e 12 entram. Tudo é da 011215, ON e PN:
- O FRE 105171 (05/2021, 18.089 ON e 102.590 PN) foi livrado na primeira passada e virou FRE de comparação.
- Na _r52, os ITR 113724 v2 e 113725 v2 já caíam contra o FRE 95172 (07/2020); agora caem contra o FRE 105171.
- Passam a cair, como `interna_quantidade_impossivel_contra_fre` (escala 10^1), em ON e PN: ITR 113726 v2 (09/2021), DFP 113727 v2 (12/2021), ITR 115058 v1 (03/2022) e ITR 119387 v1 (06/2022). Todos trazem 180.894 ON e 1.025.897 PN.
- Os ITR seguintes (121873, 09/2022, em diante) continuam aceitos com 180.894.
- A companhia tem um grupamento de 10 para 1 em 06/06/2016 (razão 0,1 nos eventos). Os FRE trazem a quantidade depois do grupamento; os ITR trazem 10 vezes mais. Qual dos dois está certo fica **indeterminado** com o que está no PC: a diferença é exatamente a razão do grupamento.
- A 011215 só tem linhas de capitalização até 04/2017. Nenhuma linha muda.

**FRE desmentido.** Passa de 424 para 423. O FRE 115813 (05/2022) da 011215 deixa de ser desmentido, porque a prova (ITR 119387) caiu como quantidade impossível. A `acoes_docs_fre_desmentido_so_pela_principal` troca 2 linhas, também da 011215 (cortes de 05/2022 e 05/2023).

**FRE mantido e confirmado, corroboração, `utilizavel_desde`, tesouraria e fluxos.** Nenhuma mudança. Na `acoes_docs_emitidas` só mudam descartado, evidência, as razões ln e `q_normalizada`, em 17 documentos.

**Estados temporais.** Mudam 16 documentos: 10 da 011215, mais 016705, 025160, 025720, 027057, 027626 e 080152 (`saidas/dif_acoes_docs_emitidas_temporal.csv`).

**Documento novo descartado pela triagem.** Nenhum. Os únicos descartes novos são os 8 de quantidade impossível da 011215, descritos acima.

**`reconciliacao_quantidades`.** Passa de 81.131 para 81.126 linhas.

## (4) Linhas da capitalização que mudam

São 6, todas mensais; nenhuma de formação (`saidas/r52_x_e5aw_linhas_que_mudam.csv`).

| linha | o que muda | causa |
|---|---|---|
| 016705 2023-10 e 2023-11 | a PN passa do FRE 128640 v3 ao ITR 130588 v1, com a mesma quantidade (116.574.000); me_documental igual (9.477.466.200 e 9.503.112.480) | ITR 130588 livrado do ITR 130585 v2 |
| 027626 2025-02 | ON 1.000.000 (ITR 141002) → 197.585.471 (FRE 145130); me_documental NA → 274.643.804,69; série 274.642.414,69 (razão 1,000005); `causa_sem_valor` `quantidade_desmentida_por_documento_posterior` → nenhuma | FRE 145130 livrado do ITR 144150 v2 |
| 080152 2022-05 a 2022-07 | só `emitidas_do_mesmo_documento` (True → False); me_documental NA antes e depois | ITR 115867 v2 livrado do DFP 112792 v2 |

## (5) NA e alertas

- NA novas: 0. NA que somem: 1 (027626 02/2025).
- Alertas (me_documental contra a série, limite 2): 886 → 886 mensais e 82 → 82 de formação; nenhum some e nenhum é novo. A 027626 02/2025 era NA na _r52, por isso não contava como alerta; agora tem valor, e a razão é 1,0.

## Fora do esperado

Uma única coisa: os 8 descartes novos por quantidade impossível da 011215 (4 ITR/DFP × ON e PN), vindos do FRE 105171 livrado na primeira passada. Eles não mudam nenhuma linha. O resto bate com o esperado:
- 027626 02/2025 com 197.585.471 ON e 274.643.804,69, sem alerta;
- 016705 10 e 11/2023 com o mesmo valor;
- nenhum documento novo descartado pela triagem;
- formações sem mudança;
- nenhuma NA nova.

## Pessoas físicas

Esta parte não leu texto de ata, aviso ou PDF, só tabelas dos pacotes. A conferência usou `parte_e5au/scripts/e5au_conferir_pf.py`, com a lista montada na E5au (171 nomes, fora do repositório) e o padrão de CPF, em todos os arquivos desta pasta (`logs/log_e5aw_conferir_pf.txt`).

## Ficou no PC

Não apaguei nada:
- o worktree `C:/motor_execucoes/wt_e5aw`, no 55138dd5, com a configuração e o arquivo de insumos não versionados;
- o pacote `C:/motor_execucoes/ff3_pacote_v2_25_e5aw`;
- a cópia incompleta `ff3_pacote_v2_25_e5aw_incompleta_1823`;
- as saídas em `C:/motor_execucoes/fase_e_20261214/e5aw`.
