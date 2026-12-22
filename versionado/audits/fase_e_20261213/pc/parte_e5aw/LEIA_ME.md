# E5aw: prova do PR 147 (o balanço antigo reapresentado não condena documento mais novo)

## Como foi feita

**Código.** Head 55138dd5, que junta o master (PR 145) ao PR 147. O worktree é `C:/motor_execucoes/wt_e5aw`. A configuração do PC (`scripts/v2_25_pacote_pc_e5aw.json`) é a `v2_25_pacote.json` desse head com as mesmas três diferenças da _r52: espelhos, `insumos_v2_25_largo_r27.csv` (igual ao da _r52) e a pasta de saída. Ela traz `REAPRESENTACAO_ANTIGA_NAO_CONDENA` e as chaves do PR 145 (`ANCORA_COM_QUADRO_ANTERIOR`, `QUANTIDADE_DESMENTIDA_DEPOIS`), todas `true`.

**Referência.** A _r52 (`C:/motor_execucoes/ff3_pacote_v2_25_r52`, só lida). A _r52 rodou só o e04, no e03686b7, sobre a _r51, que também rodou só o e04. As tabelas do e02 da _r52 vêm, portanto, da _r50, no df5bf197 (`NOTA_HEAD.txt` da _r50 e da _r51).
- De df5bf197 a cd7f13d5 (o master antes do PR 147), em `marketdata/ff3` só muda o `e04_capitalizacao.py`. O e02, o `comum.py`, o `config.py` e as outras etapas são iguais.
- De cd7f13d5 a 55138dd5, em `marketdata/ff3` só muda o PR 147: `config.py`, `comum.py`, e02 (+50) e e04 (+10).
- Assim, as diferenças do e02 entre a _r52 e esta rodada vêm só do PR 147. O PR 146 mexe só em `marketdata/live`, que nenhum arquivo de `marketdata/ff3` importa.

**Rodada.** Cópia da _r52 em `C:/motor_execucoes/ff3_pacote_v2_25_e5aw`, depois `cadeia --so-registrar --desde e02_documentos_acoes`, `conferir` e `linhas`.
- A trava foi tomada às 18:35:31, com o PC na tomada (BatteryStatus 2) e mantido acordado.
- A cadeia terminou com saída 0 em 2.753 s; o e02 levou 2.619 s.
- O `conferir` sai com 1, como na E5au, porque compara com a 2.24 (51 tabelas iguais, 32 diferentes, 11 só no pacote). A _r52 não rodou o `conferir`, por isso não há termo de comparação dela.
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

A única tabela que só existe num dos lados é a nova `acoes_docs_livrados_triagem`, na _e5aw (listagem das duas pastas `dados/` em `logs/log_e5aw_contagens.txt`). Tesouraria (todas as tabelas), fluxos, FRE mantido e confirmado, e todas as tabelas grandes ficaram iguais à _r52.

## (1) Documentos livrados

O e02 registra 14 pares documento-espécie livrados (`saidas/livrados_triagem.csv`), que são 13 documentos: o FRE 105171 da 011215 conta em ON e em PN. Pela contagem por script (`logs/log_e5aw_contagens.txt`):
- 12 documentos são livrados na primeira passada (a do `fre_fora`) e 6 na final;
- 5 estão nas duas passadas;
- só na final está o 080152 ITR 115867 v2;
- 9 documentos vão para leitura.

**Livrados na final.** Os cinco primeiros também são livrados na primeira passada; o 080152 ITR 115867 só na final. Nenhum tem outro vizinho que o julgue, e todos vão para leitura por `sem_outro_vizinho`.

| doc | balanço antigo que deixou de condenar | razão |
|---|---|---|
| 016705 PN ITR 130588 v1 (06/2023) | ITR 130585 v2 e ITR 133129 v4 (03/2023) | 210,68 |
| 025160 ON ITR 159285 v1 (03/2026) | DFP 159210 v2 | 521,42 |
| 025720 ON ITR 143987 v1 (09/2024) | ITR 143566 v2 | 0,001 |
| 027057 ON ITR 141447 v1 (06/2024) | DFP 141437 v2 e ITR 141472 v2 | 0,0685 |
| 027626 ON FRE 145130 v6 (02/2025) | ITR 144150 v2 | 197,59 |
| 080152 PN ITR 115867 v2 (03/2022) | DFP 112792 v2 | 0,0005 |

A 025720 vai para leitura também por `razao_de_mil`. Ela foi livrada só no corte de 12/2024 e volta a cair, como `posterior`, a partir de 04/2025. Na tabela final continua descartada (de `contemporanea` passa a `posterior`).

**Livrados só na primeira passada.** Isto muda a lista de FRE de comparação da quantidade impossível. O estado final desses documentos é igual na _r52 e na _e5aw. O 011215 FRE 105171 e o 027650 FRE 156248 continuam aceitos. O 016306 ITR 141256 continua descartado como quantidade impossível. O 020648, o 025399 e os dois 080152 continuam descartados como FRE desmentido. Só o FRE 105171 da 011215 provoca descarte novo (ver o item 3).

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

Só a linha da 027626 em 02/2025 muda de valor: de NA na _r52 para 274.643.804,69. Li os documentos do período nos arquivos da CVM que já estão no PC, os insumos do corte de 30/11/2026 (`scripts/e5aw_leitura_027626.py`, `logs/log_e5aw_leitura_027626.txt`, com o sha256 de cada zip). A companhia foi identificada pelo CNPJ do FRE 145130.
- **FRE 145130 v6** (`fre_cia_aberta_2024.zip`, quadro 17.1, referência 31/12/2024, aprovação de 27/09/2024): capital emitido, subscrito e integralizado de 197.585.471 ON e nenhuma PN; R$ 193.219.201,11.
- **DFP de 31/12/2024** (`dfp_cia_aberta_2024.zip`, composição do capital): 197.584.471 ON integralizadas, nenhuma em tesouraria.
- **ITR de 31/03/2025 e de 30/06/2025** (`itr_cia_aberta_2025.zip`): 197.584.471 ON. **ITR de 30/09/2025:** 339.094.779 ON.
- **ITR de 2024** (`itr_cia_aberta_2024.zip`): 03/2024 v2 com 1.000, 06/2024 v1 com 1.000 e 09/2024 v3 com 1. Na tabela do pacote, a escala corrigida (×1000) dá 1.000.000 em 03 e 06/2024, e o 09/2024 é descartado.

O FRE e os ITR/DFP diferem em exatamente 1.000 ações: 197.585.471 contra 197.584.471. Com o que está no PC não sei dizer qual dos dois está certo. A série da _r52 (274.642.414,69) é o preço de 1,39 vezes 197.584.471, o número dos ITR/DFP. A linha nova usa o número do FRE e fica 1.390,00 acima da série (razão 1,000005). As tabelas do pacote mostram o mesmo (`logs/log_e5aw_periodo.txt`).

## (3) Efeitos de segunda ordem

**Quantidade impossível.** Passa de 44 para 52 linhas: 4 saem e 12 entram. Tudo é da 011215, ON e PN:
- O FRE 105171 (05/2021, 18.089 ON e 102.590 PN) foi livrado na primeira passada e virou FRE de comparação.
- Na _r52, os ITR 113724 v2 e 113725 v2 já caíam contra o FRE 95172 (07/2020); agora caem contra o FRE 105171.
- Passam a cair, como `interna_quantidade_impossivel_contra_fre` (escala 10^1), em ON e PN: ITR 113726 v2 (09/2021), DFP 113727 v2 (12/2021), ITR 115058 v1 (03/2022) e ITR 119387 v1 (06/2022). Todos trazem 180.894 ON e 1.025.897 PN.
- Os ITR seguintes (121873, 09/2022, em diante) continuam aceitos com 180.894.

O mecanismo:
- O FRE 105171 está a ×10 dos dois vizinhos.
- Com dois vizinhos, o teste é de ×5; o FRE caía.
- Sem o ITR 113724 v2, reapresentado e anterior, sobra um vizinho só, o DFP 102358 v1, e o teste passa a ser de ×50. A razão de ×10 passa, e o FRE fica.
- O próprio DFP 102358 v1, o vizinho que sobrou, está descartado como quantidade impossível na tabela final, na _r52 e na _e5aw (`logs/log_e5aw_periodo.txt`).

O resultado na tabela final:
- ficam aceitos os FRE com 18.089 ON até 05/2022 e os ITR com 180.894 a partir de 09/2022, sem evento entre eles;
- a companhia tem só um grupamento de 10 para 1, em 06/06/2016 (razão 0,1 nos eventos);
- qual quantidade está certa fica **indeterminado** com o que está no PC: a diferença é exatamente a razão desse grupamento.

Os 8 descartes novos vêm todos de um livramento que só acontece na primeira passada. Na final, o FRE 105171 não é julgado pelo balanço antigo. Decidir se a regra deve valer também na primeira passada fica com o coordenador. A 011215 só tem linhas de capitalização até 04/2017, e nenhuma linha muda.

**FRE desmentido.** Passa de 424 para 423. O FRE 115813 (05/2022) da 011215 deixa de ser desmentido, porque a prova (ITR 119387) caiu como quantidade impossível. A `acoes_docs_fre_desmentido_so_pela_principal` troca 2 linhas, também da 011215 (cortes de 05/2022 e 05/2023).

**FRE mantido e confirmado, corroboração, `utilizavel_desde`, tesouraria e fluxos.** Nenhuma mudança. Na `acoes_docs_emitidas` só mudam descartado, evidência, as razões ln e `q_normalizada`, em 17 documentos.

**Estados temporais.** Mudam 16 documentos: 10 da 011215, mais 016705, 025160, 025720, 027057, 027626 e 080152 (`saidas/dif_acoes_docs_emitidas_temporal.csv`).

**Documento novo descartado pela triagem.** Nenhum (contagem por script em `logs/log_e5aw_contagens.txt`).
- Na tabela final, nenhum documento é descartado como `contemporanea` ou `posterior` na _e5aw sem estar descartado na _r52. O contrário acontece com 2: o 016705 ITR 130588 e o 027057 ITR 141447.
- Nos estados temporais, a busca por igualdade de `estado_desde` acha um caso: o 025720 ITR 143987, `posterior` desde 04/2025. Na _r52, o mesmo documento estava descartado como `contemporanea` num único estado, de 12/2024 a 11/2025, que cobre esse período. Não é descarte novo; é o estado da _r52 dividido em dois.
- Os únicos descartes novos são os 8 de quantidade impossível da 011215, descritos acima.

**`reconciliacao_quantidades`.** Passa de 81.131 para 81.126 linhas. Por companhia, as diferenças são só da 011215 (10 linhas só na _r52 e 4 só na _e5aw), da 016705 (1 e 1) e da 027057 (1 e 2).

## (4) Linhas da capitalização que mudam

São 6, todas mensais; nenhuma de formação (`saidas/r52_x_e5aw_linhas_que_mudam.csv`).

| linha | o que muda | causa |
|---|---|---|
| 016705 2023-10 e 2023-11 | a PN passa do FRE 128640 v3 ao ITR 130588 v1, com a mesma quantidade (116.574.000); me_documental igual (9.477.466.200 e 9.503.112.480) | ITR 130588 livrado do ITR 130585 v2 |
| 027626 2025-02 | ON 1.000.000 (ITR 141002) → 197.585.471 (FRE 145130); me_documental NA → 274.643.804,69; série 274.642.414,69 (razão 1,000005); `causa_sem_valor` `quantidade_desmentida_por_documento_posterior` → nenhuma | FRE 145130 livrado do ITR 144150 v2 |
| 080152 2022-05 a 2022-07 | só `emitidas_do_mesmo_documento` (True → False); me_documental NA antes e depois | ITR 115867 v2 livrado do DFP 112792 v2 |

## (5) NA e alertas

- NA novas: 0. NA que somem: 1 (027626 02/2025).
- Alertas (me_documental contra a série, limite 2): 886 → 886 mensais e 82 → 82 de formação; nenhum some e nenhum é novo. A base é a _r52. As contagens da E5av (919 → 918 e 83) eram contra a _e5au, que é outra base; não atribuo causa à diferença entre as duas. A 027626 02/2025 era NA na _r52, por isso não contava como alerta; agora tem valor, e a razão é 1,0.

## Fora do esperado

Duas coisas:
- Os 8 descartes novos por quantidade impossível da 011215 (4 ITR/DFP × ON e PN), vindos do FRE 105171 livrado só na primeira passada. Não mudam nenhuma linha.
- Na 027626, o FRE livrado e os ITR/DFP do período diferem em 1.000 ações (197.585.471 contra 197.584.471). A linha usa o número do FRE.

O resto bate com o esperado:
- 027626 02/2025 com 197.585.471 ON e 274.643.804,69, sem alerta;
- 016705 10 e 11/2023 com o mesmo valor;
- nenhum documento novo descartado pela triagem;
- formações sem mudança;
- nenhuma NA nova.

## Pessoas físicas

Esta parte não leu texto de ata, aviso ou PDF. Leu tabelas dos pacotes e os CSV de capital dos zips da CVM, dos quais publica só quantidades e datas. A conferência usou `parte_e5au/scripts/e5au_conferir_pf.py`, com a lista montada na E5au (171 nomes, fora do repositório) e o padrão de CPF, em todos os arquivos desta pasta (`logs/log_e5aw_conferir_pf.txt`).

## Ficou no PC

Não apaguei nada:
- o worktree `C:/motor_execucoes/wt_e5aw`, no 55138dd5, com a configuração e o arquivo de insumos não versionados;
- o pacote `C:/motor_execucoes/ff3_pacote_v2_25_e5aw`;
- a cópia incompleta `ff3_pacote_v2_25_e5aw_incompleta_1823`;
- as saídas em `C:/motor_execucoes/fase_e_20261214/e5aw`.
