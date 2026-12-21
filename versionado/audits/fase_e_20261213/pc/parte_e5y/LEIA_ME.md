# E5y: prova do PR 127 (ANTECIPADO_PELA_QUANTIDADE), head 238dcc85

As tentativas bloqueadas no head c6a5e6a1 estão em `LEIA_ME_tentativas_c6a5.md` e `saidas/` (commit 7d622e35).

## Como rodou

- **Código e configuração:**
  - Worktree `C:/motor_execucoes/ff3_fonte_20261213/repo_e5y_238d` (238dcc85).
  - Configs `scripts/v2_25_pacote_pc_e5y2_{ligada,controle}.json`: a config do PR, mudando só `saida`, `insumos_declarados` (no worktree) e `ANTECIPADO_PELA_QUANTIDADE` (true ou false).
- **Rodada** (`scripts/tudo_e5y2.sh`):
  - partiu de cópias limpas da `_e5w`, com 193 arquivos conferidos por sha;
  - rodou `--desde e02`, numa única posse da trava;
  - controle: 964 s, pico de 2,95 GB;
  - ligada: 1.006 s, pico de 3,00 GB;
  - rc = 0 nas duas.
- **Conferências:**
  - a linha 711 passou;
  - nenhuma leitura ficou fora da declaração;
  - a `_e5w` continuou intacta.
- **Saídas** em `saidas2/`:
  - comparação (`log_e5y_comparar_e5y2.txt` e CSVs);
  - acréscimo (`log_e5y_extra_e5y2.txt`, `marcados_detalhe.csv`);
  - casos (`log_q_*.txt`);
  - simulação (`log_simular.txt`, `simulacao_variantes.csv`).
- **Nada foi apagado.**
  - Pastas novas: `ff3_pacote_v2_25_e5y2` e `_e5y2_controle` (385 MB cada), e o worktree `repo_e5y_238d`.
  - As cópias da tentativa anterior, `_e5y` e `_e5y_controle` (358 e 368 MB), ficaram.

## Resultado em uma frase

Das 5 companhias com valor mudado, a regra acerta em 2 (025399 e 016101) e erra em 3 (000094, 021091, 021490).

Os 3 erros têm a mesma causa. Para achar o "anterior", o código percorre os documentos para trás e pula os mais recentes que já têm a mesma quantidade. Esses documentos provam que a quantidade não é nova.

## O que muda (ligada × controle)

- **Tabelas:** 90 comparadas, 16 diferentes; 10 delas só pela ordem das linhas e 6 no conteúdo (emitidas, tesouraria, as duas temporais, capitalização e reconciliação).
- **Documentos que passam a `pos_evento_antecipado_pela_quantidade`:** 22 na tabela de documentos, em 4 companhias (13 FRE, 6 DFP, 3 ITR). A tabela temporal tem mais um, o FRE 149426 da 016101 (ver a revisão no fim).
  - 000094: 8 documentos;
  - 021091: 1;
  - 021490: 12, dos quais 6 em cascata, em 2025;
  - 025399: 1.
- **Posições ITR que vão de pré para pós por causa deles:** 5.
  - 025399 ITR 142510 (esperado);
  - 021490 ITR 136889 e 147077, ON e PN (cascata).
- **Posições de tesouraria que mudam:** 2.
  - 021091 ITR 121172 (dividida por 1,1);
  - 025399 ITR 142510 (base pós).
- **Linhas de capitalização:** 37 mudam, em 5 companhias; em 20 delas o valor muda (`linhas_que_mudam.csv`).

| companhia | linhas (valor) | controle → ligada | veredito |
|---|---|---|---|
| 025399 | 2024-09 | R$ 10,4 mi → **260,5 mi** | certo (FRE 141742, grupamento 25:1, ex 08/10/2024) |
| 025399 | 2024-11 a 2025-02 (4) | −0,60%; voltam ao controle da E5w (2024-11: 250,4 → 248,9 mi) | certo |
| 016101 | 2025-06 e 2025-07 | 7,0 → 140,6 mi; 5,1 → 102,7 mi | certo (continuidade com 141,4 mi em 2025-05; ver abaixo) |
| 000094 | 2014-03 e 2014-04 (mais dez/2013, +0,002%) | −9,63% | **errado** |
| 021091 | 2022-10 e 2022-11; 2022-12 a 2023-02 | −9,09%; +0,33% (tesouraria dividida) | **errado** |
| 021490 | 2024-01 a 03; 2025-02 e 03 | −3,85% | **errado** |

### 016101: ganho no corte, não atribuído pela tabela de documentos

- **Na tabela de documentos nada muda:** o FRE 149426 (11/06/2025, ON 6,73 mi) já é `pos_evento_antecipado_confirmado` nas duas rodadas.
- **O que muda é a tabela temporal** (`acoes_docs_emitidas_temporal`, 401 → 400 linhas). No corte de junho de 2025, a confirmação ainda não existia: ela vem do ITR de 14/08.
  - No controle, o FRE vale como sem evento, e o grupamento é aplicado outra vez (q = 334.789).
  - Na ligada, a regra nova o pega pela quantidade.
- Por isso o comparador deu "sem atribuição".

## Por que os 3 falsos positivos acontecem (lidos um a um)

| companhia | documento marcado | anterior usado pelo código | anterior mais recente (pulado) | o que é a diferença |
|---|---|---|---|---|
| 000094 | DFP 35273 (12/2013), FRE 35315, ITR 37386, FRE 36484 (ON e PN) | FRE 31493 (18/09/2013), 10,78 mi | FRE 33283 (27/11/2013), **11,84 mi, igual** | A quantidade é a base **antes** da bonificação de 10,66% (ex 15 e 20/05/2014). Prova: o total ON+PN do FRE 38070 (21/05/2014), 13.929.056, é o total da DFP 2013 (12.587.262) × 1,106599, com diferença de 11 ações. A troca entre ON e PN é conversão. |
| 021091 | ITR 121172 (09/2022), 760,96 mi | ITR 109262 (09/2021), 691,78 mi | ITR 118744 (06/2022), **760,96 mi, igual** | A bonificação de dezembro de 2021 (691,78 → 760,96, × 1,1, entre o ITR de 09/2021 e o FRE de 24/12/2021) **não está no ledger**. O ITR de 09/2022 está antes da bonificação de 2022 (ex 21/12/2022). |
| 021490 | FRE 133297, DFP 134463, FRE 133723 (ON e PN), mais 6 em 2025 | ITR 129910 (06/2023), 596,96 mi | FRE 131424 (10/2023), **620,83 mi, igual** | O ITR de 06/2023 está **desatualizado**: repete a quantidade de antes da bonificação de 4% de 18/04/2023, enquanto os FRE de abril a junho de 2023 já trazem 620,83. Em 2025, a cascata faz o ITR 136889, que ficou pós, servir de anterior. |

**Corrigido na revisão (fim do arquivo):** a 000094 **é** um aumento de capital real que coincide com a bonificação a 0,78%. A 021091 tem um salto de 10% sem evento e sem fluxo; dizer que é bonificação não está provado.

### Simulação sobre o controle (`scripts/e5y_simular.py`, sem cascata)

| variante | regra | documentos marcados |
|---|---|---|
| A | como o código | 16, em 4 companhias (as 22 marcações menos as 6 da cascata) |
| B | só o anterior mais recente, como o comparador do `alinhar_base` | **1, só o 025399** |
| C | B, testando cada evento da janela | 1 |

Na variante B os 3 falsos positivos somem e o 025399 fica. **A revisão mostra que B perde o 016101; a variante proposta passa a ser a D (fim do arquivo).**

Não simulei a tabela temporal. O 016101 (no corte, o anterior mais recente é o FRE 148981) provavelmente continua pego, mas isso não está provado.

## Casos pedidos

- **025399:**
  - 09/2024 = R$ 260,5 mi (esperado ≈ 260 mi);
  - 11/2024 a 02/2025 voltam ao controle antigo, sem os +0,60% (248,9 mi em 11/2024);
  - a tesouraria de 57.112 entra na base pós.
- **011975: não é pega.** O anterior do FRE 84053 é o FRE 66085, de 30/05/2017, a 727 dias: fora da janela de 400.
  - A linha **mensal** de 12/2018 já é R$ 98,46 mi no controle e na ligada (FRE 66085, 9 mi ON).
  - Os 19,7 mi da E5x são a linha de **dezembro de formação**, do FRE 84053 (1,8 mi, pós-grupamento). Ela fica como está.
- **011258: não é pega pela regra nova.**
  - Na tabela de documentos, o FRE 3744 (09/12/2010) já é `pos_evento_antecipado_confirmado` (D35), com data efetiva 23/01/2011. O dezembro de formação de 2010 já dá R$ 1,80 bi.
  - As linhas **mensais** estão erradas: 2010-12 dá R$ 180 mil e 2011-01 dá R$ 203 mil, contra os esperados de ≈ 1,80 bi e ≈ 2,03 bi.
  - No corte, o FRE ainda não estava confirmado (a confirmação vem com o FRE 4484, de 28/01/2011). Ele vale como sem evento, e o grupamento é aplicado de novo em janeiro.
  - A regra nova não o pega porque não há documento anterior com quantidade: o 3744 é o primeiro da série desde 06/2009.
  - É o mesmo mecanismo do 016101, sem o documento anterior.

## Acréscimo da revisão

1. **Datas** (`marcados_detalhe.csv`, com `data_aprovacao` do evento e `ipe_evento_data` para cada documento marcado):
   - 17 dos 22 foram entregues antes da menor das duas datas: todos os da 021091 e da 021490, mais o DFP e o FRE 35315 da 000094 (ON e PN);
   - 15 não têm data de aprovação no ledger, mas todos têm a data do IPE;
   - o 025399 (FRE de 16/09) foi entregue depois do IPE, de 28/08.
2. **|ln razão| < 0,15:** são 21 dos 22 (todos menos o 025399). Li cada um, na tabela acima.
   - Nenhum é aumento com dinheiro, e os três são falsos positivos.
   - A 000094 é a base pré-bonificação. O ln de −0,78% vem de comparar com um FRE de setembro de 2013, anterior a uma mudança de capital em outubro e novembro, e não com o documento mais recente.
3. **011975, FRE 84053:** não é pego (727 dias). A linha de 12/2018 fica como está.
4. **Depois da data ex:**
   - **010456, 04/2013:** a razão não é aplicada duas vezes nesta rodada (219,64 mi = 199,68 × 1,1).
     - O FRE 25197 (22/03/2013) tem a quantidade de antes, e a regra acerta ao não marcá-lo.
     - A marca da E5x vinha de um anterior de 2012 que atravessa a bonificação daquele ano.
     - A linha de 2013-03 (5,09 bi) está certa.
   - **012653, 03/2014:** o outro fator é o **desdobramento 5:1, com ex em 25/03/2014** (B3), um dia antes da bonificação de 1,0892 (ex 26/03).
     - A cadeia calcula 345,1 × 5 × 1,0892 = 1.879,5 mi emitidas; tirando a tesouraria de 166,7 mi, ficam 1.712,8 mi.
     - Como o FRE 34021/34988 já tem a bonificação, o certo seria 345,1 × 5 = 1.725,5 mi emitidas.
     - Mas o FRE seguinte (36017, de 01/04/2014) traz 1.684,9 mi (−2,4%). Não fecho o valor sem ler o documento.
5. **Dois eventos na janela:** nenhum documento marcado tem dois.
   - O primeiro evento é a razão de o 012653 escapar: na janela do FRE 34021, o primeiro evento é o desdobramento.
   - Testar cada evento (variante C) também não o pega, porque na véspera da bonificação o desdobramento já entra no fator acumulado.

## Regra proposta (igual para todas as companhias, sem decidir)

- **R1:** o anterior é só o documento mais recente com quantidade, entregue até o documento em exame, como no comparador do `alinhar_base`. Se ele já tem a mesma quantidade (a 1%), o documento não é antecipado.
- **R2:** um documento marcado não serve de prova de base para os seguintes. Isso já vale para o comparador; falta impedir a cascata pré → pós (021490 ITR 136889).
- **R3:** o caso sem anterior (011258) e o caso com anterior a mais de 400 dias (011975) ficam como estão, com a causa registrada. Pegá-los exigiria outra prova: preço, ata ou um FRE posterior à data ex.
- **Achados à parte:**
  - falta no ledger a bonificação de dezembro de 2021 da 021091;
  - o ITR 06/2023 da 021490 está desatualizado;
  - o fator do 012653 em 03/2014 continua aberto.

## Revisão (segundo commit): o que muda no que está acima

`scripts/e5y_revisao.py`, saída em `saidas2/log_e5y_revisao_e5y2.txt` e `simulacao_variante_D.csv`.

1. **A tabela temporal tem 23 documentos marcados, em 5 companhias.** São os 22 da tabela de documentos mais o FRE 149426 da 016101, marcado no corte de 30/06/2025 a 31/08/2025.
   - Nenhum fica fora da lista abaixo.
   - O 016101 foi entregue em 11/06, antes do ex de 16/06. A aprovação e o IPE não foram consultados para ele.
   - Na janela do 016101 há 1 evento: grupamento de 20:1.
2. **A variante B perde o 016101.** O anterior mais recente no corte é o FRE 148981 (30/05/2025), com 115,9 mi. Vezes 0,05 dá 5,80 mi, contra 6,73 mi no documento: não casa. O código acha o ITR 147900 (03/2025, 134,6 mi × 0,05 = 6,73 mi).
   - **Variante D:** anda para trás como o código, mas não marca se algum documento pulado já tem a mesma quantidade do documento (a 1%).
   - Simulada sobre o controle, incluindo o FRE 149426 no estado do corte, a D marca **2 documentos: 025399 FRE 141742 e 016101 FRE 149426.** Os 15 documentos de 000094, 021091 e 021490 caem; cada um tem pelo menos um documento pulado com a mesma quantidade.
   - **A regra proposta passa a ser a D, no lugar da R1.**
3. **000094 é um aumento de capital real.** O quadro 17.2 do FRE 38070 registra:
   - aumento de 1.056.961 ON e 66.578 PN em 19/11/2013, com IPE de 28/10/2013 e razão implícita de 1,098;
   - antes dele, 280.885 PN em 11/09/2013.
   - É esse aumento que leva de 10,78 a 11,84 mi entre o FRE 31493 e o FRE 33283. A regra o confunde com a bonificação de 1,1066 (diferença de 0,78%). É o falso positivo que a revisão temia.
   - A base dos documentos de 2013-12 a 2014-04 é a de antes da bonificação. Prova: o total do FRE 38070 é o total da DFP 2013 × 1,106599.
4. **021091 em 2021: não está provado que é bonificação.**
   - Entre o ITR 09/2021 (691,78 mi) e o FRE de 24/12/2021 (760,96 mi), o salto é de exatos 10%.
   - Não há evento no ledger nem fluxo no 17.2 lido; o único fluxo é o de 23/12/2022.
   - A razão exata e as bonificações anuais de 10% da companhia (2013, 2014, 2022) sugerem bonificação, mas fica como achado, não como prova.
   - O falso positivo de 2022 não depende disso: o ITR 06/2022, com a mesma quantidade, prova que o de 09/2022 é anterior ao evento.
5. **011258 confirmado nas linhas:**
   - 2010-12 usa o FRE 3744 com base `sem_evento_no_intervalo` e data efetiva 09/12/2010;
   - em 2011-01 esse mesmo documento recebe 1 evento (`n_eventos_ON` = 1, q = 8.869,6);
   - no corte, a confirmação D35 ainda não existe.
6. **012653: o −2,4% fecha como conversão ON→PN.**
   - 345,10 mi × 5 + 600,86 mi × 5 = 4.729,8 mi.
   - O FRE 36017 traz 1.684,9 + 3.044,9 = 4.729,8 mi (iguais nos 5 dígitos que a tabela mostra).
   - Para 2014-03, o certo é ON emitidas = 1.725,5 mi (sem a bonificação de novo). Com a mesma tesouraria (166,7 mi) e o mesmo preço (2,30), a linha passa de 10,94 bi para **≈ 10,59 bi**.
7. **Acréscimo (1), conclusão:** "entregue antes da aprovação ou do IPE" marca 17 das 21 linhas falsas e não marca o 025399. Mas deixa passar 4 da 000094 (ITR 37386 e FRE 36484, ON e PN) e marcaria também o 016101 (entregue antes da data ex). Não serve como regra sozinho.

### Conciliação com os 12 documentos da E5x

| E5x | nesta rodada | motivo |
|---|---|---|
| 025399 FRE 141742 | marcado, certo | grupamento antecipado |
| 000094 (4 documentos) | marcados, errados | aumento real em 19/11/2013 (item 3) |
| 011975 FRE 84053, ON e PN | não marcados | anterior a 727 dias |
| 012653 FRE 34021 e 34988 | não marcados | o primeiro evento da janela é o desdobramento |
| 010456 FRE 25197, ON e PN | não marcados, certo | quantidade anterior à bonificação de 2013; o anterior da E5x atravessava a de 2012 |
| 021091 FRE 35472 (2014) | não marcado, certo | 605,06 mi é a quantidade anterior à bonificação de 23/04/2014 (o FRE de 30/04 traz 665,57 = × 1,1) |

**Estimativas da E5x retiradas** (o controle está certo):
- 000094 2014-04 (≈ 225 mi; fica 249 mi);
- 010456 2013-03 (≈ 4,63 bi; fica 5,09 bi);
- 021091 2014-03 (≈ 6,34 bi; fica 6,97 bi).

**Continuam sem correção:**
- 011975 dez/2018 (dezembro de formação) e 05/2019 (19,7 e 5,3 mi);
- 012653 2014-01 a 03 (≈ 10,59 bi em 2014-03);
- 011258, linhas mensais de 2010-12 e 2011-01.
