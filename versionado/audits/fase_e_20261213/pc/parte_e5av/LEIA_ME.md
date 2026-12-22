# E5av: triagem por vizinhos com reapresentação de referência anterior

Esta parte só mede. Nenhuma linha de código mudou, e a _e5au (`C:/motor_execucoes/ff3_pacote_v2_25_e5au`) foi só lida. A capitalização foi recalculada pelo e04 do head 3754cf8b numa cópia (`C:/motor_execucoes/ff3_pacote_v2_25_e5av_medicao`, 363 MB). As leituras pesadas passaram por `python -m marketdata conferir` (teto de 4 GB), e o e04 rodou sob a trava, sempre fora das rodadas da FF3. A espera pelas r49, r50 e r51 aparece nos logs.

## O mecanismo

A triagem do e02 julga cada documento (quantidade de ações emitidas, normalizada pelos eventos) contra os vizinhos na ordem de entrega. Um ITR ou DFP reapresentado (versão maior que 1) chega meses depois, com o balanço de uma data antiga. Quando essa reapresentação é entregue depois de um aumento de capital, ela fica ao lado de documentos com referência posterior ao aumento e os faz parecer errados.

A regra medida é esta. Para o documento julgado, a reapresentação de ITR ou DFP com data de referência efetiva anterior à dele deixa de contar como vizinha. Na variante principal, `pular`, o vizinho passa a ser o próximo documento elegível na ordem de entrega. Na variante `ausente`, aquele lado fica sem vizinho.

O FRE reapresentado ficou de fora. As versões do FRE são as entregas mensais do mesmo formulário, e não um balanço antigo. Uma primeira tentativa com esse FRE incluído encostou no teto de 4 GB, porque quase todo FRE virava vizinho excluído.

## Controle

- `scripts/e5av_triagem.py` refaz a triagem em memória em cada corte em que a companhia tem estado novo: 32.441 cortes (companhia × corte) e 2.735.760 julgamentos.
- A reprodução da regra atual dá **0 divergências** contra `acoes_docs_emitidas_temporal`. Contra a tabela final `acoes_docs_emitidas` também dá 0, em 55.777 julgamentos.
- O quadro 17.1 desatualizado não está gravado no pacote e por isso não foi reproduzido. Com 0 divergências, ele não pesou em nenhum desses julgamentos.
- O e04 rodado na cópia sem mudança regrava 9 tabelas de `dados/`, iguais às da _e5au (`logs/log_e5av_controle.txt`). Os 34 arquivos de saída do `linhas` também são idênticos. Só mudam os logs, o manifest e o rastro de aberturas.

## (1) Descartes com uma reapresentação anterior como vizinha

Em todos os cortes, 91 documentos são descartados pela triagem (1.213 estados). Desses, 7 documentos de 6 companhias (70 estados) têm como vizinha uma reapresentação de referência anterior (`saidas/q1_descartes_com_reapresentacao_vizinha.csv`):

| companhia | doc | ref. | vizinha que pesa |
|---|---|---|---|
| 016705 PN | ITR 130588 v1 | 06/2023 | ITR 130585 v2 (03/2023, entregue em 21/08/2023) |
| 025160 ON | ITR 159285 v1 | 03/2026 | DFP 159210 v2 (12/2025) |
| 025720 ON | ITR 143987 v1 | 09/2024 | ITR 143566 v2 (06/2024) |
| 027057 ON | ITR 141447 v1 | 06/2024 | DFP 141437 v2 (12/2023) e ITR 141472 v2 (03/2024) |
| 027626 ON | FRE 145130 v6 | 02/2025 | ITR 144150 v2 (03/2024) |
| 027626 ON | ITR 143809 v3 | 09/2024 | ITR 144150 v2 (03/2024) |
| 080152 PN | ITR 115867 v2 | 03/2022 | DFP 112792 v2 (12/2021) |

## (2) Triagem refeita sem essa vizinha

- **Variante `pular`:** 4 documentos passam a sobreviver (65 estados) e 6 passam a cair (57 estados), em 7 companhias (`saidas/q2_mudancas_pular.csv`). Na tabela final mudam 8 (`saidas/final_mudancas.csv`).
- **Variante `ausente`:** 6 sobrevivem, 5 caem e 10 estados mudam só a evidência (`saidas/q2_mudancas_ausente.csv`).

## (3) Capitalização (variante `pular`)

Os resultados estão em `logs/log_e5av_comparar.txt` e `saidas/controle_x_regra_nova_linhas_que_mudam.csv`:

- 6 linhas mudam, todas mensais; nenhuma linha de formação muda. Só 1 linha muda de valor.
- **016705, 10 e 11/2023:** a PN passa do FRE 128640 v3 ao ITR 130588 v1, com a mesma quantidade (116.574.000). O valor fica igual (9.477.466.200 e 9.503.112.480; razão 1).
- **027626, 02/2025:** a ON passa do ITR 141002 v1 (1.000.000) ao ITR 143809 v3 (1.000). O me_documental vai de 1.390.000 a 1.390 (razão 0,001). A série é 274.642.414,69, e a linha já era alerta antes (0,0051) e continua alerta depois.
- **080152, 08 a 10/2022:** a PN passa do ITR 119936 v1 ao ITR 115867 v2, com a mesma quantidade (1.000). O me_documental é NA antes e depois.
- Alertas mensais: 919 → 919. Alertas de formação: 83 → 83. Nenhum some e nenhum é novo.
- NA novas: 0. NA que somem: 0.
- A `reconciliacao_quantidades` troca 11 pares por 10.
- Nas companhias 022055, 025720, 027057 e 027650 o estado de documentos muda, mas nenhuma linha da capitalização muda.

## (4) Qual valor concorda com o documento do próprio período

As listas por companhia estão em `logs/log_e5av_periodo.txt`.

| companhia | documento que muda | concorda com o período | regra nova |
|---|---|---|---|
| 016705 PN | ITR 130588 (06/2023), 116.574.000, passa a sobreviver | ITR 06/2023 v2 e v5 (133130, 139530), FRE 128640 e ata 1087964: 116.574.000 | **certa** |
| 027057 ON | ITR 141447 (06/2024), 134.172.428, passa a sobreviver | FRE 139338 (28/06/2024) e os FRE e ITR seguintes: 134.172.428 | **certa** |
| 025720 ON | ITR 133319 (03/2023), 46.000, passa a cair | o ITR 06/2022 e os ITR e DFP de 06/2023 em diante: 46.000.000 (o ITR 09/2022 v2 e o DFP 12/2022 v2, entregues em 12/2023, dizem 46.000) | **certa** pela maioria |
| 025720 ON | ITR 139317 v2 (03/2024) e 143566 v2 (06/2024), 46.000.000, passam a cair | ITR e DFP de 2023 a 2025: 46.000.000 | errada |
| 025720 ON | ITR 143987 (09/2024), 46.000, passa a sobreviver | DFP 12/2024 e ITR 2025: 46.000.000 | errada |
| 022055 ON | ITR 141728 (06/2024), 68.568.000, passa a cair | FRE 138308 (05/2024) e 139689 (07/2024): 68.568.582 | errada |
| 027626 ON | ITR 143809 v3 (09/2024), 1.000, passa a sobreviver | ITR 06/2024 e 03/2024 e DFP 12/2023: 1.000.000; DFP 12/2024 e FRE 02/2025: 197.584.471 e 197.585.471 | errada (nenhum dos dois concorda com o FRE de 02/2025) |
| 027650 ON | ITR 147824 v2 (03/2025), 115.000, passa a cair | DFP 148369 v2 (12/2024): 115.081 | errada |
| 080152 PN | ITR 119936 (06/2022), 1.000, passa a cair | ITR 03/2022 e 09/2022 e DFP 12/2022: 1.000 | errada |

Dos 10 documentos que mudam, a regra nova acerta em 3: o da 016705, o da 027057 e o ITR 133319 da 025720. Erra nos outros 7.

Quando a reapresentação sai da vizinhança, o próximo vizinho fica mais longe no tempo e às vezes é de outra escala (×1.000 na 025720 e na 027626) ou vem depois de um evento (022055: FRE 140567 de 08/2024 com 513.456.043). Isso derruba documentos corretos.

Na capitalização, a regra nova não muda valor certo na 016705, porque o FRE e o ITR têm a mesma quantidade. Na 027626, ela troca um valor que já estava errado (1.000.000) por outro mais errado (1.000).

## Pessoas físicas

Esta parte não leu texto de ata, aviso ou PDF, só as tabelas do pacote. A conferência foi feita por `parte_e5au/scripts/e5au_conferir_pf.py`, com a lista montada na E5au (171 nomes, fora do repositório) e o padrão de CPF, em todos os arquivos desta pasta. O resultado está em `logs/log_e5av_conferir_pf.txt`.

## Arquivos

- **scripts:**
  - `e5av_triagem.py`: controle e itens (1) e (2); grava os estados refeitos.
  - `sob_trava_e5av_e04.py` e `v2_25_pacote_pc_e5av_medicao.json`: e04 e `linhas` na cópia, controle e regra nova.
  - `e5av_comparar.py`: item (3).
  - `e5av_periodo.py`: item (4).
- **logs:**
  - `log_e5av_triagem_1` a `3`: as tentativas encerradas pelo teto. A 1ª e a 2ª filtravam uma tabela por corte; a 3ª incluía o FRE reapresentado.
  - `log_e5av_triagem_4`: a medição.
  - os logs do e04, do controle, da comparação e do período.
- **saidas:** os CSV citados. Os parquets refeitos e a cópia do pacote ficaram em `C:/motor_execucoes/fase_e_20261214/e5av` e `C:/motor_execucoes/ff3_pacote_v2_25_e5av_medicao`. Não apaguei nada; a cópia ocupa 363 MB.
