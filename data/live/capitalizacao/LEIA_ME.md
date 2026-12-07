# Regras da capitalização

As regras que `python -m marketdata atualizar capitalizacao` aplica (código em `marketdata/live/capitalizacao.py`; passo a passo em [ATUALIZACAO.md](../../../docs/operacao/ATUALIZACAO.md)). Elas reproduzem a capitalização única de 03/12/2026 (`data/research/ff3_capitalizacao_unica_20261203/corrigir.py`, que fica como registro histórico, sem mudança). A explicação das regras em português simples, com as decisões do pesquisador, está em [data/audits/capitalizacao_unica_20261203/LEIA_ME.md](../../audits/capitalizacao_unica_20261203/LEIA_ME.md).

## Os arquivos

- `regras.json`: as constantes que valem igual para todas as companhias. O leitor recusa o arquivo se ele citar uma companhia (identificador `BR_CVM_` ou código de seis dígitos).
  - Parte B: `ESCOPO_B` (os meses que a formação lê), `TIPOS_B` (ordem de desempate; autorizado nunca), `K_AUMENTO` 0,5 e `AUMENTO_OUTRA_POSICAO` (filtro de aumento), `TESOURARIA` T2 (zero, marca `sem_tes`), `EVENTOS` e `JANELA_EX_DIAS` 30 (eventos da B3), `TOL_PROVA` 0,5% (prova da janela ambígua) e `FATOR_SALTO` 2 (trava de continuidade de preço; escolha de implementação, não validada).
  - Parte C: `LIMITE_C` 1000 e `LIMITE_BUSCA_C` 100 (a busca de `casos_extremos.csv`). O mesmo `LIMITE_C` vale no mês novo, com as fontes da etapa 5 (ver abaixo).
  - Marca: `REGRA_MARCA` b (toda linha mensal cujo valor mudou entra no log da marca) e `TOLERANCIA_MARCA` 1e-12.
- `conferidos.json`: os casos por companhia, cada um com documento e motivo, no modelo de `data/live/quebras_excecoes.json`, que separa a exceção da regra.
  - `salto_conferido`: linha da parte B com salto de preço acima de `FATOR_SALTO` conferido um a um. Hoje só a 007544 em 2011-06 (FREs 9378 e 11631).
  - `fator_provado`: linha da parte C com documento que prova o fator de cotação. Nenhuma até hoje.
- `regras.json`, mês novo: `EMENDA` congelar (D1), `MES_COMPLETO` ultimo_pregao_b3 (D2) e `DETECTOR_RAZAO_SERIE` 2 (a razão contra a série de mercado a partir da qual o detector aponta a linha; nunca muda valor).
- `estruturais.json` (D3): as correções de estrutura que valem nos meses novos, cada uma com companhia, regra, documento, sha256 e motivo.
  - `regras`: hoje só a Schulz (014664), com a PN de classe U (código 21) fora da soma do FF3: o mês novo soma `classe_pn_fora_do_conjunto` vezes `p_PN`, como a v17 (48 meses) e o Bloco 8 (2026-09) fizeram. Vale enquanto o documento que a linha lê mostrar a mesma estrutura (a classe fora do conjunto com quantidade e as colunas PN do FF3 zeradas); se contradisser, a execução para. Documentos: FRE 25917 v4 e ITR 2T26 (160644).
  - `pendentes`: a Tenda (021148), cujo ITR 2T26 traz a composição do capital em milhares; o mês novo fica NA com a causa `pendente_triagem` até a triagem.
  - Ficam fora as 127 linhas da escala de classe da v15.3 (11 companhias): cada uma termina no documento que já traz a escala certa, então não alcança mês novo, e o CSV da v15.3 cita os documentos só pelo número, sem sha256.
- `erro_provado.csv` (D5): o registro único do erro provado, com `company_id`, `ano_mes`, `antes`, `depois`, `documento`, `sha256`, `motivo` e `camada`. São 228 linhas copiadas, sem mudança de valor, das camadas já aplicadas: `correcao_v17` (77), `correcao_bloco8` (3), `correcao_auditoria` (22) e o `erro_provado` da revisão da capitalização única (`unica_A`, 126). O comando aplica só as linhas de mês novo; as dos meses congelados já estão na tabela vigente, e a que não bate com ela (a última linha de cada companhia e mês) vai para `casos_para_curadoria.csv`, sem aplicar. Valor sem documento não entra: o `sha256` é obrigatório quando há `depois`; só a linha que vira NA aceita `sha256` vazio (hoje só a Brisanet de 2024-12, que o Bloco 8 anulou citando o ITR 143189).
- `erro_provado_fontes.json`: as fontes do registro, cada uma com o sha256 conferido e o manifesto que o gravou. `capitalizacao.montar_erro_provado` refaz o registro a partir delas, e o teste confere que o gravado é o refeito, byte a byte. Uma correção nova entra no registro só por revisão com documento; o detector só aponta.
- `esperado/<safra>.json`: as contagens esperadas da execução (por parte e mudança, por causa de B, por evento e pela fonte do teste de C) e o sha256 de cada insumo. Contagem ou insumo diferente para a execução. `capunica_20261203.json` traz as de 03/12/2026: A 119/5/2, B 107/124, C 6.

## Como mudar

Uma regra nova é decisão do pesquisador: muda `regras.json` com a data e a decisão, e o esperado da safra. Um caso conferido novo entra em `conferidos.json` com o documento e o motivo. Os dois mudam a identidade da execução (o sha256 de cada arquivo vai para o `manifest.json` da saída). A próxima rodada deve incluir esta pasta no seu fecho vigiado.

No mês novo: uma correção de estrutura nova entra em `estruturais.json` com companhia, regra, documento, sha256 e motivo, e uma pendente sai de `pendentes` só pela triagem, com documento. Um erro provado novo entra no fim de `erro_provado.csv`, com documento, sha256, motivo e uma camada própria (por exemplo, `curadoria_<data>`); as linhas copiadas das camadas antigas não mudam. Caso por companhia nunca vai em `regras.json`.

## Parte C no mês novo (etapa 5, D7 e D8)

A parte C diz que um valor de mercado mais de mil vezes maior que o capital social e mais de mil vezes maior que o patrimônio líquido é, quase sempre, preço na escala errada; a linha fica NA com a causa `C:NA:escala_contradiz_capital`, salvo fator provado em `conferidos.json`. Para valer num mês novo, C precisa do capital e do patrimônio conhecidos até a data `a` da linha. As fontes, iguais para todas as companhias:

- **Capital:** o FRE dos dados abertos da CVM, todos os anos de 2010 ao corrente, baixado por `python -m marketdata atualizar fre-capital` para uma pasta nova (registro `fre_baixados.json`, com o sha256 de cada pacote). Vale o último documento entregue até `a`; em cada documento, a aprovação mais recente, sem o capital autorizado e sem aprovação posterior à entrega (`capitalizacao.capital_conhecido`, a regra de `medir_limite.py.txt`).
- **Patrimônio:** o `equity_total` do release, pela camada de leitura, com a data de conhecimento até `a`; uma célula que a leitura só conhece depois da linha não vale antes disso (`capitalizacao.patrimonio_conhecido`).
- Sem capital, sem patrimônio ou com patrimônio negativo ou zero, a linha fica fora do alcance: o valor não muda, e a causa vai para `teste_c_mes_novo.csv`.
- Só as linhas posteriores ao mês congelado usam essas fontes. Os meses até o último mês completo da vigente (2026-09 na tabela de 03/12/2026) ficam com o teste já feito em 03/12/2026, com o capital dos FREs de 2010 a 2020 (D8); a desigualdade está registrada como errata em [PENDENCIAS](../../../docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md), seção 0o. O 2026-10 dessa tabela, incompleto, é substituído pela linha nova (D2) e passa por C com as fontes novas.
- Em janeiro, o FRE do ano novo ainda não existe: o ano da última data `a` pode estar ausente na pasta (404 no download), e vale o último documento entregue até `a`. Os anos anteriores têm de estar todos.
- Os pacotes do FRE são dados não confiáveis: ficam numa pasta própria, fora do projeto, e só são lidos com `zipfile` e `csv`, sem extrair nada. O download roda com `python -I -X utf8 -m marketdata atualizar fre-capital` (o `-I` pede o pacote instalado no ambiente) e recusa uma pasta dentro do projeto; o mês novo roda no ambiente padrão do projeto.
