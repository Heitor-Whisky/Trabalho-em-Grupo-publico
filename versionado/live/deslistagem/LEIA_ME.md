# Registro da saída da bolsa (B1, decisões E1 de 13/12/2026)

`registro_deslistagem.csv` é o registro que `marketdata.services.return_rules.delisting_corrections` lê (`return_rules.REGISTRY`). São 61 linhas: 57 das 65 janelas da [fila de 08/12/2026](../../audits/deslistagem_20261208/LEIA_ME.md) e três de 23/12/2026 que a fila não tinha (Petz, formação 2025-12-31; AES Brasil, formação 2024-09-30; e a JSL antiga, formação 2020-06-30, trocada uma por uma pela SIMH3 da Simpar), e a da EMAE, de 30/12/2026 (formação 2026-09-30, trocada por 1,3195 SBSP3; último pregão em 23/10/2026). As outras 8 janelas não são saída: ATOM3 mudou de código para FICT3, seis `confirmar_saida` continuam negociando e BISA3 negociou até o próprio dia da saída da janela (02/01/2015; retirada em 23/12/2026). Os documentos foram levantados no PC em 13/12/2026 (`versionado/audits/fase_e_20261213/pc/parte_e1` no branch `claude/fase-e-medicoes-20261213`, PDFs em `C:/motor_execucoes/deslistagem_docs_20261213`). `decisoes_e1.csv` traz, por janela, o trecho do documento, as alternativas e as datas. Esse arquivo foi escrito antes das decisões de 13/12. Por isso, as observações de Magnesita, Biosev e GOL ainda dizem `sem_documento`, e as das trocas mistas dizem que o dinheiro "fica de fora". O que vale é o registro.

`candidatas_20261223.csv` traz sete janelas com documento lido que ainda não estão no registro: falta a regra precificar cada uma com a série da B3 do ativo recebido.

## Colunas

As de `REGISTRY_COLUMNS`, mais as opcionais de `OPTIONAL_COLUMNS`:

- `tipo`:
  - `dinheiro`: OPA ou resgate em dinheiro.
  - `dinheiro_alternativo`: o padrão da saída é um ativo sem preço em bolsa nenhuma, e vale a alternativa em dinheiro documentada (decisão 3, como ficou depois do C1). É o caso da Biosev e da GOL, cujas ações recebidas (Hédera e GLA) são de capital fechado.
  - `troca`: ações da incorporadora, com ou sem parte em dinheiro.
  - `sem_valor`: o último negócio, marcado.
  - `sem_documento`: NA com causa.
- `valor_dinheiro`: o dinheiro por ação, na escala do último fechamento. Numa troca, é a parte em dinheiro, que a regra soma às ações (decisão 1).
- `relacao_troca` e `simbolo_incorporadora`: o primeiro ativo recebido. `relacao_troca_2` e `simbolo_incorporadora_2`: o segundo, quando houver (decisão 4).
- `moeda`, `cambio_brl` e `cambio_documento`: um valor em outra moeda (padrão BRL) precisa da taxa em reais e do documento dela.
- `relacao_externo`, `ativo_externo`, `preco_externo`, `moeda_externo`, `cambio_externo`, `data_externo` e `fonte_externo` descrevem um ativo recebido que só negocia em outra bolsa (decisão C1 do pesquisador, 13/12/2026: "cotação de fora, se houver").
  - O ativo vale o fechamento de lá na saída da janela (o último pregão até a saída, no máximo 7 dias antes) vezes o câmbio do dia, com a fonte gravada.
  - Os proventos dele dentro da janela não entram.
  - Uma troca em que nada do que se recebe negocia na B3 vira `opa_cash_exit`, porque são só valores documentados e o volume B3 é exigido só na entrada.
  - A Magnesita é esse caso: R$ 19,85 mais 0,1998 ação da RHI Magnesita N.V., em Londres.
- `direito_relacao`, `direito_data_ex`, `direito_preco`, `direito_data_preco` e `direito_fonte` (23/12/2026): o direito de subscrição que o primeiro ativo recebido distribui dentro da janela.
  - Vale a relação por ação vezes o último fechamento do direito até a saída da janela, a mesma conta das outras janelas da base (E10). O dinheiro dele fica parado.
  - Só explica a quebra da série na data ex dele. Qualquer outra quebra segue recusada.
  - Usam: Lojas Americanas (AMER1) e Locamerica (RENT1).
- `ativo_desde` e `ativo_desde_documento` (23/12/2026): o dia em que a ação nova passa a valer, quando o documento diz que ela não recebe um provento que as ações antigas da incorporadora ainda recebem. É o caso da Anhanguera: as ações da Kroton emitidas na troca ficaram fora do dividendo com ex em 04/07/2014.
- `provento_final` e `provento_final_documento` (23/12/2026): o provento da ação que saiu com data com no último pregão dela. Ele já está dentro de `valor_dinheiro`; a coluna diz quanto, para a montagem das séries conferir com o registro da B3. Usam: Locamerica, Notre Dame Intermédica e Hermes Pardini.
- `ressalva`: o que o valor não prova (23/12/2026), acrescentado à evidência da correção. A Somos (022551) entra a R$ 24,76, que é o teto: R$ 22,32 à vista mais até R$ 2,44 retidos e contingentes. O valor da IGB (006815) não inclui a parcela contingente da oferta. A AES Brasil (025640) entra pela opção padrão da troca, e a opção em dinheiro daria outro retorno.

## Como a regra avalia a troca

Cada ativo recebido vale a relação de troca vezes o fechamento no primeiro pregão dele no último dia da companhia ou depois (decisão 2: ação nova que só estreia no pregão seguinte), vezes o retorno total dele até a saída da janela. Uma troca de código da incorporadora dentro da janela é seguida pela linhagem da série B3 (`source_ticker`). Se a série da sucessora começa no código da ação que saiu (ABEV3 em AMBV3), esses pregões não contam como os primeiros da ação nova. O dinheiro fica parado até a saída da janela, sem juros.

## O que a regra recusa

A regra recusa:

- uma companhia que ainda negocia na saída da janela;
- uma linha sem documento, sem valor ou com um ativo pela metade (relação sem símbolo, ou o contrário);
- um ativo recebido sem série com pregão na saída;
- uma série que quebra.

**Uma linha recusada derruba o registro inteiro.** Por isso, o registro só entra numa rodada quando `registry_pending` está vazio e a medição precifica todas as linhas. A evidência grava o dia e o volume do primeiro pregão de cada ativo recebido, e a medição lista quantos dias se passaram entre o último pregão e esse dia.

## Preenchimentos feitos no PC (13/12/2026)

`return_rules.registry_pending` não acusa pendência. `test_versioned_registry_is_complete` exige isso.

- **Magnesita (BR_CVM_020842), C1:** a saída da janela da formação de 31/12/2018 é 01/04/2019 (retornos da formação da rodada5_base).
  - Preço: o fechamento da RHI Magnesita (RHIM.L) na LSE em 01/04/2019, 4.650 pence, ou seja, £ 46,50 (histórico do Yahoo; a LSE cota em pence).
  - Câmbio: a PTAX de venda da libra de 01/04/2019, boletim de fechamento, R$ 5,0847 (serviço Olinda do BCB, `CotacaoMoedaDia`).
  - Os dois JSON ficam em `C:/motor_execucoes/deslistagem_docs_20261213/BR_CVM_020842/externo/`; os links e os sha256 estão em `fonte_externo`.
  - Valor recebido por ação: R$ 19,85 + 0,1998 × 46,50 × 5,0847 = R$ 67,09.

- **Biosev (BR_CVM_022845):** a opção de venda era de US$ 2,00.
  - O FR de 08/04/2021 (protocolo 852127) manda converter pela taxa de venda do Banco Central do dia útil anterior a cada pagamento. O pagamento sai em parcelas, a primeira até 10 dias úteis depois do fechamento da opção, e nenhum documento dá a data.
  - Por isso a data é **convenção**: a PTAX de venda do último pregão (14/05/2021), R$ 5,27010, do serviço Olinda do BCB (`CotacaoDolarDia`).
  - O JSON fica em `C:/motor_execucoes/deslistagem_docs_20261213/BR_CVM_022845/ptax/`; o link e o sha256 estão em `cambio_documento`.
- **Mosaico (BR_CVM_025470):** o bônus de subscrição do PAN é o `BPAN12` (COTAHIST: "BANCO PAN", "BNS PRE N1", ISIN BRBPANN01PR5). O primeiro pregão é 21/03/2022, o dia seguinte ao último pregão de MOSI3, como diz o FR de 11/03/2022.

## Medição

`versionado/audits/fase_e_20261213/e1_regra/medir_saida.py` roda a regra contra o último fechamento, com a COTAHIST. Com as séries da rodada, roda também nas janelas da formação.

Resultado no PC em 13/12/2026 (`e1_regra/pc`):

- **Parte 1:** as 58 linhas foram precificadas e nenhuma foi recusada.
- **Parte 2 (janelas da formação):** rodou em 23/12/2026 com as séries canônicas, e as 60 linhas passam ([series_canonicas_20261223](../../audits/series_canonicas_20261223/LEIA_ME.md)). Em 13/12 não tinha rodado. A série congelada só cobre ações da formação, e faltam as séries B3 das ações recebidas que não estão nela, como BPAN12, EVTC31 e JBSS32.
  - A rodada que aplicar a regra precisa montar a série de retorno total de cada símbolo de `simbolo_incorporadora` e `simbolo_incorporadora_2`, com eventos e linhagem de código.
  - Depois disso, a parte 2 deve rodar sem recusa antes de o registro entrar.
