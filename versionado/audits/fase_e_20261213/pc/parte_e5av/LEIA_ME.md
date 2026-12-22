# E5av: triagem por vizinhos sem a reapresentação de referência anterior

Esta parte só mede; nenhuma linha de código mudou. A _e5au (`C:/motor_execucoes/ff3_pacote_v2_25_e5au`) foi só lida.

A capitalização foi recalculada pelo e04 do head 3754cf8b numa cópia, `C:/motor_execucoes/ff3_pacote_v2_25_e5av_medicao` (363 MB). Para isso usei a configuração `config/ff3/v2_25_pacote_pc_e5av_medicao.json`, criada em `C:/motor_execucoes/wt_e5au` e não versionada lá; ela é igual à da E5au, salvo a pasta de saída.

As leituras pesadas passaram por `python -m marketdata conferir`, com teto de 4 GB. O e04 rodou sob a trava, sempre fora das rodadas da FF3; a espera pelas r49, r50 e r51 está nos logs.

## O mecanismo

A triagem do e02 julga a quantidade de ações emitidas de cada documento, normalizada pelos eventos, contra o vizinho anterior e o seguinte na ordem de entrega.

Um ITR ou DFP reapresentado (versão maior que 1) chega meses depois com o balanço de uma data antiga. Se é entregue depois de um aumento de capital, fica ao lado de documentos com referência posterior ao aumento e os faz parecer errados.

Regra medida: para o documento julgado, a reapresentação de ITR ou DFP com data de referência efetiva anterior à dele deixa de contar como vizinha. Duas variantes:
- `pular`: o vizinho passa a ser o próximo documento elegível na ordem de entrega;
- `ausente`: aquele lado fica sem vizinho.

**Limitar a regra a ITR e DFP foi escolha minha.** As versões do FRE são as entregas mensais do mesmo formulário, e não um balanço antigo. A tentativa que incluía o FRE reapresentado foi encerrada pelo teto de 4 GB (`logs/log_e5av_triagem_3.txt`), e a contagem com o FRE não foi feita.

## Controle

- `scripts/e5av_triagem.py` refaz a triagem em memória em cada corte em que a companhia tem estado novo: 32.441 cortes (companhia × corte) e 2.735.760 julgamentos.
- A regra atual reproduzida dá **0 divergências** contra `acoes_docs_emitidas_temporal`. Contra a tabela final `acoes_docs_emitidas` também dá 0, em 55.777 julgamentos.
- O quadro 17.1 desatualizado não está gravado no pacote e não foi reproduzido. Com 0 divergências, ele não pesou em nenhum julgamento.
- O e04 na cópia, sem mudança, regrava 9 tabelas de `dados/`, todas iguais às da _e5au (`logs/log_e5av_controle.txt`). Os 34 arquivos de saída do `linhas` também são idênticos; só mudam os logs, o manifest e o rastro de aberturas.
- Os estados refeitos chegaram ao e04: os 10 documentos da variante `pular` têm estado temporal diferente do original.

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

- **`pular`:** 4 documentos passam a sobreviver (65 estados) e 6 passam a cair (57 estados), em 7 companhias (`saidas/q2_mudancas_pular.csv`). Na tabela final mudam 8 (`saidas/final_mudancas.csv`).
- **`ausente`:** 6 sobrevivem (44 estados) e 5 caem (45 estados; 017493 conta duas vezes, ON e PN do mesmo ITR). Além disso, 10 estados mudam só a evidência (`saidas/q2_mudancas_ausente.csv`, `saidas/final_mudancas_ausente.csv`).

## (3) Capitalização

As duas variantes passaram pelo e04 e pelo `linhas`.

Variante `pular` (`logs/log_e5av_comparar.txt`, `saidas/controle_x_regra_nova_linhas_que_mudam.csv`):
- 6 linhas mudam, todas mensais; nenhuma de formação.
- **016705, 10 e 11/2023:** a PN passa do FRE 128640 v3 ao ITR 130588 v1, com a mesma quantidade (116.574.000). O valor não muda (razão 1).
- **027626, 02/2025:** a ON passa do ITR 141002 v1 (1.000.000) ao ITR 143809 v3 (1.000). O me_documental vai de 1.390.000 a 1.390 (razão 0,001). A série é 274.642.414,69; a linha já era alerta e continua.
- **080152, 08 a 10/2022:** a PN passa do ITR 119936 v1 ao ITR 115867 v2, com a mesma quantidade (1.000). O me_documental é NA antes e depois.
- Alertas: 919 → 919 mensais e 83 → 83 de formação. NA novas: 0; NA que somem: 0.

Variante `ausente` (`logs/log_e5av_comparar_ausente.txt`, `saidas/controle_x_regra_nova_ausente_linhas_que_mudam.csv`):
- 6 linhas mudam, todas mensais.
- **016705, 10 e 11/2023:** a mesma troca de documento da `pular`, com o mesmo valor.
- **027626, 02/2025:** a ON passa ao FRE 145130 v6 (197.585.471), que sobrevive. O me_documental vai de 1.390.000 a 274.643.804,69 (razão 197,585). A série é 274.642.414,69, e **o alerta some**.
- **080152, 05 a 07/2022:** só muda `emitidas_do_mesmo_documento`. O me_documental é NA antes e depois.
- Alertas: 919 → 918 mensais e 83 → 83 de formação. NA novas: 0; NA que somem: 0.

Nas duas variantes, nas companhias 022055, 025720, 027057 e 027650 (e também 017493, 025160 e 027570 na `ausente`), o estado dos documentos muda, mas nenhuma linha da capitalização muda:
- 025720 tem 7 linhas no total, nenhuma entre 10/2023 e 04/2025;
- nas outras, o documento que muda não é o escolhido pelo e04 em nenhuma das duas rodadas.

**O que esta medição não cobre:**
- Só a triagem final foi refeita. A primeira passada do e02 (os FRE que saem antes da regra da quantidade impossível) e os descartes que dependem dela (quantidade impossível, FRE desmentido) ficaram como na _e5au. O mesmo vale para `corroboracao` e `utilizavel_desde`. Com a regra no e02, esses descartes também poderiam mudar.
- A `reconciliacao_quantidades` muda junto: 11 pares saem e 10 entram na `pular`. A diferença líquida na `ausente` é de 3 linhas (81.125 → 81.122).

## (4) Qual valor concorda com o documento do próprio período

Critério: só conta como **documentado** quando um FRE não descartado do mesmo período traz a quantidade. Quando só há ITR e DFP que discordam entre si (escala ×1.000, reapresentação) ou o FRE do período está descartado, o caso fica **indeterminado**, com a causa. As listas estão em `logs/log_e5av_periodo.txt` e `logs/log_e5av_periodo_ausente.txt`.

| companhia | documento (variante) | muda para | período | regra nova |
|---|---|---|---|---|
| 016705 PN | ITR 130588, 06/2023, 116.574.000 (as duas) | sobrevive | FRE 128640 (27/06/2023), ITR 06/2023 v2 e v5 e ata 1087964: 116.574.000 | **certa** (documentado) |
| 027057 ON | ITR 141447, 06/2024, 134.172.428 (as duas) | sobrevive | FRE 139338 (28/06/2024) e os FRE seguintes: 134.172.428 | **certa** (documentado) |
| 027626 ON | FRE 145130, 02/2025, 197.585.471 (`ausente`) | sobrevive | DFP 12/2024 e ITR 03/2025: 197.584.471; série de 02/2025 / preço = 197,6 milhões | **certa** (documentado) |
| 025160 ON | ITR 159285, 03/2026, 6.249.033.484 (`ausente`) | sobrevive | FRE 156537 (30/04/2026, não descartado): 6.253.033.484 (diferença de 0,06%); o FRE 155215 (10/03/2026, 6.240.998.128) também está descartado na triagem | **certa** (documentado) |
| 022055 ON | ITR 141728, 06/2024, 68.568.000 (`pular`) | cai | FRE 138308 (29/05/2024) e 139689 (17/07/2024): 68.568.582 | **errada** (documentado) |
| 025720 ON | ITR 133319 (03/2023, 46.000) cai; 139317 v2 e 143566 v2 (46.000.000) caem; 143987 (09/2024, 46.000) sobrevive (`pular`; na `ausente`, 133319 e 143566 caem e 143987 sobrevive) | — | sem FRE no período; ITR e DFP alternam 46.000 e 46.000.000 (×1.000) | indeterminado (escala) |
| 027626 ON | ITR 143809 v3, 09/2024, 1.000 (`pular`) | sobrevive | sem FRE no período; os ITR de 03 e 06/2024 dizem 1.000.000 (×1.000); em 02/2025 nenhum dos dois concorda com o FRE 145130 | indeterminado (escala); na linha de 02/2025 a `pular` piora o valor |
| 027650 ON | ITR 147824 v2, 03/2025, 115.000 (`pular`) | cai | DFP 148369 v2 (12/2024, reapresentado): 115.081; FRE 146824 (05/2025): 1.017.115 | indeterminado (o FRE seguinte discorda dos dois) |
| 080152 PN | ITR 119936 (06/2022) cai na `pular`; ITR 115867 v2 (03/2022) sobrevive na `ausente`; ambos 1.000 | — | ITR e DFP de 2022: 1.000; os FRE do período (2.814.667) estão descartados como desmentidos | indeterminado (só ITR) |
| 017493 ON e PN | ITR 143027, 09/2024, 815.000 e 1.470.000 (`ausente`) | cai | ITR 06/2024 v2: igual; DFP 12/2024: 815 e 1.470; FRE 02/2025: 913 e 1.646 | indeterminado (escala) |
| 027570 ON | ITR 142342, 09/2024, 1.000.000 (`ausente`) | cai | ITR de 2024: 1.000.000; DFP 12/2024: 149.000; FRE 04/2025: 149.409 | indeterminado (escala ou evento) |

Com prova documental, a regra nova acerta em 4 casos:
- 016705 e 027057, nas duas variantes;
- 027626 FRE e 025160, só na `ausente`.

Erra em 1 caso, o da 022055, só na `pular`. Os demais ficam indeterminados.

Na `pular`, tirar a reapresentação faz o próximo vizinho ficar mais longe no tempo. Às vezes ele é de outra escala (×1.000) ou vem depois de um evento (022055: FRE 140567 de 08/2024, com 513.456.043). Na `ausente` isso não acontece, porque o lado fica vazio e o documento passa a ser julgado só pelo outro vizinho, com o limite de ×50.

Na capitalização, a `ausente` corrige a única linha cujo valor muda (027626 02/2025) e tira um alerta. A `pular` piora essa mesma linha.

## Pessoas físicas

Esta parte não leu texto de ata, aviso ou PDF, só tabelas do pacote. A conferência usou `parte_e5au/scripts/e5au_conferir_pf.py`, com a lista montada na E5au (171 nomes, fora do repositório) e o padrão de CPF, em todos os arquivos desta pasta (`logs/log_e5av_conferir_pf.txt`): 0 achados.

## Arquivos

- **scripts:**
  - `e5av_triagem.py`: controle e itens (1) e (2). Grava os estados refeitos; a variante gravada vem de `E5AV_REGRA`, que por padrão é `pular`.
  - `sob_trava_e5av_e04.py` e `v2_25_pacote_pc_e5av_medicao.json`: e04 e `linhas` na cópia (controle, `regra_nova` = `pular` e `regra_nova_ausente`).
  - `e5av_comparar.py`: item (3).
  - `e5av_periodo.py`: item (4).
- **logs:**
  - `log_e5av_triagem_1` a `3`: tentativas encerradas pelo teto. A 1ª e a 2ª filtravam uma tabela por corte; a 3ª incluía o FRE reapresentado.
  - `log_e5av_triagem_4`: a medição. `log_e5av_triagem_5_ausente`: a mesma medição, gravando a variante `ausente`.
  - logs do e04, do controle, das comparações e do período.
- **saidas:** os CSV citados.
- **Fora da pasta:** os parquets refeitos e as saídas do e04 ficaram em `C:/motor_execucoes/fase_e_20261214/e5av`, e a cópia do pacote em `C:/motor_execucoes/ff3_pacote_v2_25_e5av_medicao` (363 MB). Não apaguei nada.
