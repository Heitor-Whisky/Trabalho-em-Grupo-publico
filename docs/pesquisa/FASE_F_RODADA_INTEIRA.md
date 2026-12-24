# Fase F: preparação da rodada inteira (19/12/2026)

Roteiro da fase F do [plano de implementação](PLANO_IMPLEMENTACAO_20261212.md): FF3 2.25 pelo pacote, capitalização da base inteira, safra nova e rodada inteira do motor com as regras novas, base pela cadeia do pacote, estresse refeito, auditoria independente e publicação como Base 4.0. Preparado na nuvem enquanto o PC roda as provas da fase E. Nada aqui rodou, e nenhuma regra ou dado mudou.

- Parâmetros: [config/fase_f/rodada6.json](../../config/fase_f/rodada6.json).
- Conferência do que dá para ver por arquivo: [scripts/conferir_fase_f.py](../../scripts/conferir_fase_f.py) (leve, roda no contêiner e no PC fora de rodada).

## Resumo

A rodada pode começar quando quatro coisas fecharem: os PRs 103 e 114 (FF3 2.25), o bloqueio B1 (o preparo da rodada inteira não aplica hoje as regras curadas a documento antigo), o B2 (os documentos das correções da capitalização anteriores à v15.3) e o B3 (a cadeia da base não tem as opções novas). Os quatro são trabalho de nuvem ou leitura leve no PC. Nenhum pede decisão nova: todas as regras que a rodada liga já foram decididas pelo pesquisador.

Na conferência de 19/12/2026 no contêiner, os 32 insumos registrados que dá para ver daqui existem e estão no git; os outros 9 só existem no PC (`data/` e `C:/motor_execucoes`) e são conferidos com `--pc`.

## Três achados da preparação

**1. O preparo da rodada inteira para nas regras curadas (B1).** As regras curadas (`versionado/live/regras_curadas.json`) são 7.168, em 63 documentos: zero do comparativo (2.215), comparativo copiado (4.937) e DVA que contradiz a DRE (16). O preparo grava as regras nos controles, documento por documento. Hoje há dois caminhos, e os dois param:

- O preparo completo (o único que aceita `--dicionario` e `--juiz-ebitda`) parte dos controles da v17, que não têm essas regras, e o `curated_rules_guard` para no fim, de propósito, para não perder regra em silêncio.
- O preparo por safra refaz os controles dos documentos que uma regra alcança, mas só com as linhas que a safra traz. Uma safra baixada em 2026 traz de 2020 em diante. Ficam de fora 39 documentos com referência até 2019, com 4.355 regras (17 só de 2011, com 1.879). O preparo para com "a safra não traz o documento". O preparo completo novo refaz todos os documentos que uma regra alcança e a rodada tem: 61, com 7.121 regras (6 deles, com 2.142 regras, só na lista reapresentada).

A saída é de código, não de regra (feita em 19/12/2026 num PR próprio, `vintage.full_controls`; falta a prova no PC): o preparo refaz os controles desses documentos a partir das linhas liberadas da v17 (`accounting_released`, as 205 tabelas que já guardam todas as versões e que o `--dicionario` e o `--versao1` já leem), com a mesma prova que a safra faz hoje. A prova é esta: os controles refeitos com as regras de antes têm de devolver, coluna por coluna, as linhas que estão no arquivo. Só então a regra nova entra. É um PR fora de regra, com teste e prova no PC.

**2. O juiz do EBITDA divulgado e a obra de concessão estavam desligados na rodada5.** As duas regras só entram no preparo completo. A rodada5 foi preparada por safra a partir da rodada4 e herdou as configurações dela. A medição M2 da fase E mostrou o juiz e o último recurso desligados. O recibo do preparo (`preparo_rodada5.json`) não traz cópia do dicionário com a obra de concessão. Por isso a rodada6 tem três preparos em cadeia antes de uma rodada só, inteira (ver F3).

**3. A cadeia da base não sabe pôr as decisões novas da base (B3).** A dívida sobre ativo sem arrendamento (decisão B2 de 08/12/2026) era opção do `configurar.py`, que saiu do master na C1. A situação do emissor no FCA na data da formação (`quality_flags.fca_situation`) está desligada por padrão. A etapa `configurar-base` da cadeia tem de escrever as duas, ou a base nova sai sem elas.

## Portão: o que fecha antes de cada etapa

| Item | O que falta | Onde | Antes de |
| --- | --- | --- | --- |
| PR 103 | FF3 2.25: segunda conferência com a rodada `_r2` do PC (contagem dos 156, 014460, C1) e merge | tópico da FF3 | F1 |
| PR 114 | Tesouraria pela posição mais recente do FRE do RAD: E5i, master com o PR 103, revisão independente, merge | tópico da fase E | F1 |
| B8 | M1 e M2 da revisão do PR 103: a camada `v2_*` não lê o RAD (011975 mil vezes, 011991 quatro vezes) e a causa das 33 linhas que viram NA | tópico da FF3 | F1 |
| B2 | Documento, entrega e sha256 das 8 regras e das 41 linhas anteriores à v15.3 ([levantamento](../../versionado/audits/capitalizacao_base_inteira_20261208/LEIA_ME.md)); em 23/12/2026, as 8 regras em `estruturais.json` com documento e 40 linhas prontas; falta o `antes` pela saída definitiva da 2.25 | nuvem | F2 |
| B1 | Preparo completo que aplica as regras curadas a documento antigo pelas linhas liberadas da v17. Código no PR 115; a prova dos 61 documentos roda no PC como conferência leve antes da F3 (`versionado/audits/fase_f_20261219/provar_b1.py`); documento que não devolver o arquivo da v17 vira decisão de método do pesquisador. **Provado na nuvem em 24/12/2026 com as 205 tabelas** ([leitura](../../versionado/audits/prova_b1_nuvem_20261223/LEIA_ME.md)): 38 dos 61 devolvem as linhas da v17, 22 não têm linha lá e o 110237 v1 só difere num aviso informativo; no PC, o preparo repete a prova sozinho | feito (código e prova na nuvem) | F3 |
| B5 | Geradores do zero do comparativo e do comparativo copiado sobre a safra nova (M4 dos PRs 104 e 109). Feito em 23/12/2026: `scripts/gerar_regras_comparativo.py` lê a v17 e a safra juntas e só propõe. Falta rodar no PC com a safra nova e, lidas as propostas, levar as regras a `regras_curadas.json` | PC e nuvem | F3 |
| B6 | Ids das contas documentais com `local_file` (313 chaves). Não pede migração: o id depende só do texto gravado no catálogo, e a rodada6 lê o mesmo catálogo da v17. Fecha com `conferir_fase_f.py --pc`, que confere as chaves contra o catálogo | PC | F3 |
| B3 | Decidido em 19/12/2026 ("Dois passos, cada um com controle"): a base sai pela cadeia como a 3.0, e depois `configurar-decisoes`, `prepare-estimation` e `conferir-decisoes` ligam a dívida sem arrendamento e a situação do FCA, com controle que só aceita mudança nas colunas delas. Código feito (`marketdata/cadeia_base/decisoes.py`); roda na F4 | nuvem (feito), PC (F4) | F4 |
| B4 | Medir a memória da etapa `camadas` (pico de 9,06 GB na prova do C1). A trava já está feita (23/12/2026): `formation`, `prepare-estimation` e as etapas da cadeia-base pegam o `pesado.lock`, com `--esperar` | PC | F4 |
| B7 | Mercado estendido no pacote (fase D). Feito em 23/12/2026: a montagem e a fila de curadoria (`scripts/montar_mercado_estendido.py`). O passo da cadeia que leva o mercado novo à formação, idem (`mercado_estendido`). Prova parcial na nuvem em 23/12/2026: as sete saídas que não são o preço do Yahoo (cinco séries, volumes e série da formação) têm as linhas e os valores do Bloco 8, com diferença só no último dígito de máquina (até 7e-15, Linux contra Windows). No PC: a prova inteira, com o preço do Yahoo e os sha256 (o comando está em `scripts/montar_mercado_estendido.py`, com `config/mercado/bloco8_prova.json`), e a montagem da rodada6 até 04/01/2027, com o CDI e os fatores também até lá e a fila lida | PC | F4 |
| B9 | Entrada na base do que muda fora do painel. A capitalização da F2: feita em 23/12/2026, com controle próprio (`capitalizacao_nova`). Os retornos (E1, B3 e B4 do estresse): idem (`retornos_novos`); as séries canônicas da B3, com as ações recebidas, foram montadas em 23/12/2026 (`versionado/audits/series_canonicas_20261223`). O mercado estendido: idem (`mercado_estendido`) | nuvem (código), PC (F4) | F4 |
| B10 | Duas fórmulas do dia-ex (revisão do PR 155): as 116 janelas já corrigidas pela série da B3 e as 2.402 com preço direto dela seguem na antiga. Contar as que diferem mais de 0,1 ponto percentual, ler, e refazer se forem poucas ou levar a regra ao pesquisador. O teto já foi lido na v17: das 2.402, só 628 têm evento na janela; a fórmula não muda as outras 1.774 (`versionado/audits/fase_f_20261223/LEIA_ME.md`) **Contado em 23/12/2026 com as séries canônicas (`versionado/audits/series_canonicas_20261223`):** 106 janelas mudam mais de 0,1 ponto percentual, 10 delas mais de 1. São poucas, e o passo `retornos_novos` as refaz pela fórmula decidida: 97 mudam só pela fórmula e 9 por parcela de provento com documento que a série antiga contava menos vezes (`versionado/audits/b10_formula_dia_ex_20261223`) | nuvem (feito), PC (F4) | F4 |
| B11 | Eventos das séries da B3, antes de construí-las (23/12/2026). (1) **Resolvido no código:** o registro idêntico de provento soma só com confirmação (pesquisador, cartão de 23/12/2026, 16:30 UTC); a tabela é `versionado/live/parcelas_b3/parcelas_iguais.csv`, lida por `cash_events(registros, parcelas)`, por `market.b3_events(..., installments=)` e pela chave `parcelas` da configuração do mercado estendido. (2) A coleta de eventos de 26/11/2026 perdeu grupamentos que a de 02/10/2026 tem (RCSL 4:1 de 29/05/2024, TCSA3 de 04/06/2020): unir com `b3_total_return.union_records(antiga, nova)` (ações: `act=STOCK_ACT`), nunca concatenar; no mercado estendido, `eventos` aceita a lista das pastas, da mais antiga à mais nova. A etapa `retornos_novos` exige a chave `parcelas` e para se uma série não trouxer as parcelas somadas; na conferência, cada linha que sai ou entra nos cenários de deslistagem precisa de prova (`saidas_da_bolsa`). Ato com menos registros na coleta nova sai na fila como `evento_com_menos_registros`. (3) Os eventos documentados das séries novas vêm de `versionado/live/eventos_documentados/eventos_documentados.csv` (o da v15 mais o desdobramento da ETER3 de 25/04/2007 e a bonificação e a base do dividendo da Cemig de 26/04/2007), por `market.documented_records`; o arquivo da v15 fica só para a prova do Bloco 8. Falta construir as séries. Repetição nova sem prova sai na fila como `provento_repetido_sem_prova` **Feito em 23/12/2026:** `scripts/montar_series_canonicas.py config/fase_f/series_canonicas.json <pasta nova>` refaz as séries com quatro coletas unidas. (4) `eventos_documentados.csv` ganhou 273 linhas de desdobramentos, grupamentos e bonificações que a B3 não devolve mais (`versionado/audits/eventos_acoes_b3_20261223`): refazer as séries com elas. Falta refazer com a safra da rodada e rodar a trava no PC | PC | F4 |
| Arquivos de release | Feitos em 19/12/2026: `capex_obra_concessao_20261209b.json` (obra de concessão) e `juiz_ebitda_divulgado_20261208.json` (juiz e último recurso do EBITDA divulgado), com as marcas que cada regra grava na linhagem. A versão 1 do RAD não precisa de arquivo: entra como documento novo (chave que a rodada5 não tem), que a publicação aceita pela companhia. Falta a montagem de ensaio (`--so-montar`) confirmar que nenhuma célula fica sem causa. | PC | F3 (publicar) |

Pela decisão 4 do plano, as provas de linha (quantidade, liquidez, saltos) não seguram a rodada: entram depois, pelo registro, na base.

## Roteiro no PC

Regras de sempre: uma tarefa pesada por vez, nunca durante outra rodada, nada de testes durante uma rodada. Conferências por `python -m marketdata conferir` com teto de 4 GB. Saídas em `C:/motor_execucoes`. Ambiente com `MKL_THREADING_LAYER=sequential`, `MKL_CBWR=COMPATIBLE`, `PYTHONUTF8=1` e `PYTHONHASHSEED=0`. A rodada sai de um commit marcado do master, com a pasta do projeto nesse commit. PC na tomada.

### F0. Antes (leve, entre pesadas)

1. **Disco.** São 52 GB livres no C: antes da F3 (piso da rodada inteira). A rodada5 escreveu cerca de 27 GB (de 55,5 para 28,0 GB livres). Em 14/12/2026 havia 38 GB. Os caminhos são o arquivo morto no Drive (já feito na C6) e marcar como "só online" o que é do OneDrive (`attrib -P +U`, como na rodada5). Nada se apaga sem cruzar com os arquivos lidos pelas rodadas: na C6, a limpeza apagou a COTAHIST de 2010 e de 2023 e custou cerca de 8 horas.
2. **Conferência.** `python scripts/conferir_fase_f.py --pc --sha256 --saida data/audits/fase_f_<data>/conferencia_inicial.json`. Todo item de insumo `ok`.
3. **Fontes novas**, cada uma em pasta nova (dados não confiáveis):
   - `python -m marketdata fontes cvm` (safra de sete anos, com cadastro e FCA);
   - `python -m marketdata fontes b3` e depois `fontes yahoo` (o fim do Yahoo é o último pregão do COTAHIST novo);
   - `python -I -X utf8 -m marketdata atualizar fre-capital rodada6 --saida C:/motor_execucoes/fre_capital_<data>`;
   - o catálogo do EBITDA divulgado: `atualizar ebitda-divulgado rodada6 --coleta ... --documentos ... --pdfs <pasta dos PDFs> --revisado-em 2026-12-06 --saida C:/motor_execucoes/ebitda_divulgado_<data>` (os caminhos estão em `f0_fontes` da configuração).
4. **Dicionário da rodada.** Feito em 23/12/2026: `versionado/live/dicionario_rodada6.json` é o dicionário que a rodada5 herdou da rodada4 (`versionado/audits/contas_20261130/current_dictionary_20261130.json`) mais as chaves `disclosed_ebitda_judge`, `disclosed_ebitda_last_resort`, `debt_from_children`, `debt_in_other_obligations`, `debt_by_note`, `supplier_finance`, `cash_from_cash_flow` e `latest_document_lines` de `f3_motor.chaves_do_dicionario_novo`, com versão própria. A `debt_from_children` é a dívida pela soma das contas de baixo (pesquisador, cartão de 23/12/2026): antes de a rodada valer, provar no PC, com ela sozinha, que só mudam a dívida e o que se calcula dela, nas companhias da medição ([caixa_divida_20261223](../../versionado/audits/caixa_divida_20261223/LEIA_ME.md)), e que as contas 2.01 e 2.02 novas no cache não mudam outra leitura. A `cash_from_cash_flow` é o caixa pelo saldo final da DFC só onde a nota explicativa lida o confirma (cartão do mesmo dia; 45 companhias, 525 linhas): a mesma prova no PC, com ela sozinha: só mudam o caixa, a dívida líquida, o capital investido e o que se calcula deles, nas companhias e nos períodos de `notas_caixa.csv`, e a soma "caixa mais aplicações" não muda. A `debt_in_other_obligations` soma à dívida o empréstimo que a companhia lançou em "Outras obrigações", sem partes relacionadas (cartão do mesmo dia; 26 companhias, 485 linhas da base da v17; [divida_outras_obrigacoes](../../versionado/audits/divida_outras_obrigacoes_20261223/LEIA_ME.md)): a mesma prova no PC, com ela sozinha: só mudam a dívida e o que se calcula dela, nas companhias da medição, e as parcelas (empréstimos, debêntures, arrendamento) ficam como estão. A `supplier_finance` põe o risco sacado em coluna própria, fora da dívida (cartão do mesmo dia; [risco_sacado](../../versionado/audits/risco_sacado_20261223/LEIA_ME.md)): a mesma prova no PC, com ela sozinha: só aparecem `supplier_finance_short` e `supplier_finance_long`, e nenhum outro valor muda. **As quatro provas foram feitas na nuvem em 24/12/2026**, cada chave sozinha e as três do balanço juntas, nas duas visões ([leitura](../../versionado/audits/chaves_balanco_nuvem_20261224/LEIA_ME.md)); no PC elas não se repetem. A `debt_by_note` entrou depois dessa prova (24/12/2026): soma à dívida o recebível vendido em que a companhia ainda responde e as letras financeiras do Banco CSF, só nos períodos com nota lida (490 linhas, 29 companhias; [divida_pela_nota](../../versionado/audits/divida_pela_nota_20261224/LEIA_ME.md)). A mesma prova com ela sozinha está em curso na nuvem: só mudam a dívida e o que se calcula dela, nas companhias da medição. Ela precisa incluir as companhias e os nomes acrescentados em 24/12/2026 (Embraer, TOTVS, Enjoei e Priner nesta chave; "Antecipação de créditos imobiliários" na `debt_in_other_obligations`; os fundos de fornecedores da RD Saúde e da Ecorodovias na `supplier_finance`). Em 24/12/2026 entraram ainda as notas dos balanços que a base da v17 não tem e a rodada lê (Cedro, CESP, Even, PDG e outras). As notas que faltavam (Cedro de 2024 a 03/2026, AgroGalaxy de 2020, Natura, Gerdau e CR2) foram lidas em 24/12/2026 e confirmam; resta a CR2 de 03 e 06/2021, 0,01% do ativo ([lista](../../versionado/audits/divida_pela_nota_20261224/ler_antes_da_rodada.csv)). A prova achou um defeito que já estava na v17, a mesma linha somada uma vez por código quando muda de código entre documentos ([medição](../../versionado/audits/linha_repetida_20261224/LEIA_ME.md)), e a chave `latest_document_lines` o corrige: na rodada inteira, as células que ela muda têm de levar a marca `linha_do_documento_mais_recente_20261224`. A mesma chave corrige, com prova da DVA, o trimestre e os 12 meses da D&A da DFC quando uma linha só existe em outro acumulado da janela ([medição](../../versionado/audits/linha_so_no_acumulado_20261224/LEIA_ME.md)), com a marca `linha_so_no_acumulado_20261224`. Essa medição rodou sem o juiz do EBITDA divulgado, cujo catálogo só existe no PC: na rodada, listar todo EBITDA medido que tinha valor sem `lines_only_before` e ficou vazio com ela. O `roic` e o `roic_proxy` vêm da etapa antiga, que lê o próprio dicionário, e não seguem estas chaves; a medida que as segue é o `roic_research`. A dívida total da Pomifrutas em `correcoes_novas` já virá certa do motor, e a cadeia dispensa essas linhas. Este roteiro citava antes o de 28/11/2026, que perderia a segunda leitura da DFC (29/11) e o caixa com aplicações financeiras (30/11). `conferir_fase_f.py --pc` compara a origem com o dicionário que a `vivo_rodada5` lê. A obra de concessão o preparo põe sozinho.

### F1. FF3 2.25 pelo pacote (pesada, cerca de 30 min)

```powershell
python -m marketdata ff3 config/ff3/v2_25_pacote.json insumos     # sha256 de cada insumo declarado; para no primeiro que falta
python -m marketdata ff3 config/ff3/v2_25_pacote.json cadeia
python -m marketdata ff3 config/ff3/v2_25_pacote.json conferir    # contra a 2.24: cada diferença com causa
python -m marketdata.ff3.eventos_fora_do_razao C:/motor_execucoes/ff3_pacote_v2_25/camada_dados/dados C:/motor_execucoes/ff3_pacote_v2_25/dados versionado/insumos/ff3/eventos_fora_do_razao_lidos_2_25.csv C:/motor_execucoes/ff3_pacote_v2_25/conferencia/eventos_sem_leitura.csv    # evento de ações fora do razão e sem leitura; saída 1 impede a rodada de valer
python -m marketdata ff3 config/ff3/v2_25_pacote.json declarar    # a lista com sha256 do que a rodada leu
```

Pronto quando a série sai com recibo e sha256, todas as regras de `f1_ff3.regras_que_tem_de_estar_ligadas` estão ligadas (o script confere) e as diferenças contra a 2.24 têm causa. O corte dos insumos da 2.25 é 30/11/2026 (`insumos_corte_20261130`). Se a rodada for depois do fim de dezembro, decidir antes se o corte avança. Mudar o corte é refazer a coleta do RAD, que leva cerca de 18 horas.

### F3. Safra nova e rodada inteira do motor (pesada, cerca de 3h20)

Proponho a F3 antes da F2: ela não depende da FF3, e assim a parte C da capitalização lê o patrimônio do painel novo, não o da rodada5.

```powershell
python -m marketdata atualizar preparar rodada6_0 --dicionario versionado/live/dicionario_rodada6.json --juiz-ebitda <catálogo> --quebras-receita --versoes-fora
python -m marketdata atualizar preparar rodada6_1 --safra data/raw/safras/<data> --a-partir rodada6_0 --quebras-receita --versoes-fora
python -m marketdata atualizar preparar rodada6 --versao1 --a-partir rodada6_1 --quebras-receita
python -m marketdata atualizar rodar rodada6 --destacado                      # inteira, sem --a-partir
python -m marketdata atualizar comparar rodada6
python -m marketdata atualizar atribuir rodada6 --a-partir rodada5 --regra <cada arquivo de f3_motor.regras_release_novas>    # saída 1: sobrou célula sem causa
```

- **Por que três preparos.** O `--dicionario` e o `--juiz-ebitda` só valem no preparo completo; o `--safra` herda as configurações e recusa os dois; o `--versao1` recusa `--safra` e `--dicionario`. A ordem é: o método inteiro primeiro, depois os documentos novos, depois as versões 1 do RAD. Os preparos só escrevem insumos e configurações (cerca de 10 a 15 min cada). A rodada é uma só.
- **Recibos a conferir.** `regras_de_contrato.ligadas` com os sete arquivos de contrato de `versionado/live` (veículo, identidade do lucro, conflito de rotas, rota da DRE, versão substituída, acumulado contraditado e desempate pelo documento seguinte); `obra_concessao` presente; `juiz_ebitda` presente; `controles.regras_na_rodada` e `trava_regras_curadas` com 61 documentos e 7.121 regras na rodada6_0 e `documentos_de_regra_fora_da_rodada` só com 162684 v1 e 162721 v1 (47 regras), e 63 documentos e 7.168 regras, lista vazia, na rodada6_1 e na rodada6 (revisão do PR 115, C2), com a política igual; `zero_comparativo` presente; `versoes_fora` com as versões da lista. Os insumos do `--versao1` (`rad_versao1` do registro) estão em `C:/motor_execucoes/itr_dfp_versao1_rad_20261208`.
- **Comparação com a rodada5**, célula a célula e por causa: `atualizar atribuir` (`marketdata/live/atribuicao.py`), no lugar dos scripts da [R5 de 11/12/2026](../../versionado/audits/conferencia_20261209/pc/parte_r5/LEIA_ME.md) e da [R5b](../../versionado/audits/conferencia_20261209/pc/parte_r5b/LEIA_ME.md). Cada célula mudada vai para uma regra pelas marcas que aparecem na linhagem nova (as dos arquivos de `regras_release`, os mesmos da publicação), para o documento que entrou ou saiu (a versão 1 do RAD à parte) ou para a célula que ela lê, na mesma data ou numa anterior. O alvo é que nenhuma célula fique sem causa: `sem_causa_por_rota.csv` lista o que sobrou, por companhia e rota, e cada caso se lê antes de publicar. Duas chaves do dicionário não servem de marca: `contradicted_zero_comparative_rules` não vai à linhagem (vai `contradicted_zero_replaced_by_own_period`, com o prefixo da regra), e `ebitda_last_resort` está em toda célula de EBITDA (vale a fórmula `externally_disclosed_exact_period`).
- **Publicação do painel.** `atualizar publicar rodada6 --anterior rodada5 --regra <arquivo>` com cada arquivo de `f3_motor.regras_release_novas`, que já inclui os dois de 19/12 (obra de concessão e juiz do EBITDA). Primeiro `--so-montar`. O número sai Base 4.0 com `completa: false`.

### F2. Capitalização da base inteira (média)

```powershell
python -m marketdata atualizar capitalizacao rodada6 --base-inteira --base-capitalizacao C:/motor_execucoes/ff3_pacote_v2_25/<variante contemporânea>/capitalizacao_documental.parquet `
    --regras versionado/live/capitalizacao --saida C:/motor_execucoes/capitalizacao_rodada6 --mes-cobertura <AAAA-MM> `
    --fre-capital C:/motor_execucoes/fre_capital_<data> --patrimonio rodada6 `
    --cotahist <COTAHIST diário de 2010 em diante> versionado/research/cotahist_b3_2009_20261210/cotacoes.parquet --comparar <a capitalização que a formação da rodada5_base leu>
```

Pronto quando não para na lista do erro provado divergente (`<saida>.erro_provado_divergente.csv`). Se parar, cada linha vai à curadoria, pela decisão "Parar e listar para curadoria" de 08/12/2026. Já se sabe que para em 17 linhas da GOL (o `antes` é da 2.24; ver [a pendência](pendencias/capitalizacao_no_pacote.md)): refazer o `antes` sobre a saída definitiva da 2.25. Antes da rodada (C1 da revisão do PR 146), rodar só `estruturais_base_inteira` sobre essa saída, conferir as sete companhias do B2 e as 40 linhas de `linhas_para_o_registro.csv` (a que a 2.25 já corrige não entra no registro e troca o destino para `ja_na_2_25`) e conferir as 11 linhas de dezembro da GOL, a PN da Schulz ainda em `classe_pn_fora_do_conjunto` (senão a trava para) e as linhas de dezembro nos casos de estrutura. Na 2.25, a regra do ITR contra o FRE deve levar várias das 6 linhas da curadoria do mês novo a `ja_na_base`. `diferencas_vigente.csv` explica o que muda contra a tabela vigente. Só roda para valer depois do B2.

### F4. Base pela cadeia do pacote (pesada)

`config/cadeia_base/rodada6_base.json` sai da `rodada5_base.json` com os campos de `f4_base.campos_que_mudam`. As marcas da capitalização passam a ler o `log_marca.csv` da base inteira no passo da capitalização (abaixo); `fontes_marcas` e os logs ficam os da `rodada5_base`, porque o controle das marcas da cadeia refaz as da base anterior.

```powershell
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json plano
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json preflight
# ... cada etapa na ordem do plano; trava
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json configurar-capitalizacao
python -m marketdata formation C:/motor_execucoes/vivo_rodada6_base/base_capitalizacao/formacao/A/formacao.json    # e a B
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json conferir-formacao-capitalizacao
python -m marketdata prepare-estimation C:/motor_execucoes/vivo_rodada6_base/base_capitalizacao/base/base.json
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json conferir-capitalizacao
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json configurar-mercado
python -m marketdata formation C:/motor_execucoes/vivo_rodada6_base/base_mercado/formacao/A/formacao.json    # e a B
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json conferir-formacao-mercado
python -m marketdata prepare-estimation C:/motor_execucoes/vivo_rodada6_base/base_mercado/base/base.json
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json conferir-mercado
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json configurar-retornos
python -m marketdata formation C:/motor_execucoes/vivo_rodada6_base/base_retornos/formacao/A/formacao.json    # e a B
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json conferir-formacao-retornos
python -m marketdata prepare-estimation C:/motor_execucoes/vivo_rodada6_base/base_retornos/base/base.json
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json conferir-retornos
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json configurar-decisoes
python -m marketdata prepare-estimation C:/motor_execucoes/vivo_rodada6_base/base_decisoes/base.json
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json conferir-decisoes
python -m marketdata cadeia-base config/cadeia_base/rodada6_base.json copiar
python -m marketdata atualizar base rodada6_base --base data/live/bases/<pasta> --cadeia config/cadeia_base/rodada6_base.json --so-montar
```

**A capitalização da F2 em passo próprio (achado de 23/12/2026).** A cadeia só trocava o painel: a base sairia com o valor de mercado da `rodada5_base`, sem a F2. Com `capitalizacao_nova` na configuração da cadeia, depois da trava a formação roda de novo só com a tabela nova, e o controle confere que toda linha lê a célula da tabela, que nada além do valor de mercado e do que deriva dele muda, e que nenhuma linha entra ou sai da amostra (`marketdata/cadeia_base/capitalizacao.py`). A pasta da tabela tem de ser a saída da base inteira (a do mês novo é recusada), com o log da marca igual ao que a própria tabela dá. A explicação de cada valor que muda é a da F2: a `diferencas_vigente.csv` tem de ter sido feita com `--comparar` na mesma tabela que a formação da rodada anterior leu, e cada valor mudado tem de estar nela com o mesmo antes e o mesmo depois; se faltar um, a etapa para. Leve ao relatório da F4 a contagem por correção (`explicacao.por_correcao_e_mudanca`; `linha_base` é a mudança da FF3 2.25, sem correção do pacote) e as listas `capitalizacao/ganharam_e_perderam_valor.csv` e `capitalizacao/marcas_antigas_fora_do_log.csv` (marca de correção antiga em valor que já não vem dela). O recibo `capitalizacao/formacao.json` conta as linhas com marca de correção antiga (unit, direitos econômicos, quantidade documental, v15.3, v17) cujo valor mudou: essas marcas dizem o que se corrigiu naquela versão e seguem como estão.

**O mercado estendido em passo próprio (B7, 23/12/2026).** Com `mercado_estendido` na configuração da cadeia, depois da capitalização e antes dos retornos novos, a formação roda de novo com os preços, os volumes e as séries da B3 até o último pregão da safra nova (`marketdata/cadeia_base/mercado.py`). O passo confere que a montagem partiu dos arquivos que a formação leu, que nenhuma barra antiga mudou e que toda a fila de curadoria tem leitura. O controle exige que só mude a janela que estava aberta no corte, com o retorno dos preços do arquivo novo; seleção, liquidez, momento e betas ficam iguais. O CDI e os fatores até o último pregão novo vêm em `outros`, porque a montagem não os traz. Se a fonte dos fatores tiver revisado o passado, o passo para, e a revisão vira decisão à parte. As datas de formação são as mesmas: uma data nova é outra base. A janela que se fecha é a de 30/09/2026. A saída é no primeiro pregão a partir de 31/12/2026, dia sem pregão, então ela só fecha em 04/01/2027: a montagem, o CDI e os fatores têm de chegar até lá. Se uma data aberta continua sem saída, `conferir-formacao-mercado` para, a menos que `sem_fechar` a declare.

**Os retornos novos em passo próprio (B9, 23/12/2026).** As regras já decididas da saída da bolsa (E1), da fonte da janela (B3 sempre que a série for completa, decisão de 24/12/2026, que amplia a B3 do estresse) e do dia-ex (B4 do estresse) entram por `retornos_novos` na configuração da cadeia, depois da capitalização e antes das decisões (`marketdata/cadeia_base/retornos.py`). O passo junta às correções de retorno que a formação já lia as do registro de saídas e as das janelas que passam à B3, e o controle exige que o retorno só mude nessas janelas, com o valor da correção; que momento e betas só mudem em formação posterior da mesma companhia ou de quem a sucede, e só depois de janela cuja correção chega aos sinais (diferença acima de 0,01 em log); e que uma linha só entre na amostra ou saia dela pela janela corrigida. Uma linha do registro substitui a suspensão antiga da mesma janela; qualquer outra correção já existente para a etapa. A janela que diverge e a B3 não precifica fica no Yahoo, com a marca `retorno_yahoo_sem_serie_b3`. A evidência da janela que estava suspensa guarda o motivo antigo, e o recibo a lista em `suspensoes_substituidas`.

O campo opcional `direitos` de `retornos_novos` aponta a [tabela das janelas com direito de subscrição](../../versionado/live/direitos_subscricao/LEIA_ME.md) (24/12/2026): sete ganham o valor do direito e duas ficam suspensas, pela regra que a v17 já aplicou em 295 janelas (E10). Elas saem da contagem de `quebra_b3` em `janelas_sem_comparacao_B.csv`. A mesma janela no registro das saídas e nesta tabela para a etapa.

`configurar-retornos` conta e lista duas coisas que as regras não alcançam: a janela livre do Yahoo que a B3 não compara, com a causa (`retornos/janelas_sem_comparacao_B.csv`: sem série, sem pregão ou volume na ponta, quebra), e a janela que já está na B3, mas que a série canônica não deixa conferir nem refazer (`retornos/janelas_formula_antiga_B.csv`). A que difere mais de 0,1 ponto percentual e tem conta é refeita pela fórmula decidida, e o recibo as conta em `refeitas_na_formula_decidida` (B10). Se há alguma, a etapa para até a contagem por causa, e os símbolos sem série (`simbolos_sem_serie`), estarem no arquivo `declaracao` da configuração. Leia as listas antes de declarar: símbolo sem série pode ser um arquivo esquecido em `series_b3`, e na v17 são quatro as janelas sem pregão na saída (`sem_conta_sem_extremo_b3`).

Leve ao relatório da F4 `retornos/configuracao.json` (janelas por tipo) e `retornos/conferencia.json` (quem entrou e quem saiu).

Antes de rodar: refazer as séries da B3 com a safra da rodada, por `python -m marketdata conferir --esperar --teto 4 scripts/montar_series_canonicas.py config/fase_f/series_canonicas.json <pasta nova>` (o passo recusa série na fórmula antiga), depois de trocar `cotahist` e `eventos` na configuração e ler `fila_series.csv`. Só construa depois do B11. As saídas da PETZ3 (formação 2025-12-31) e da AESB3 (2024-09-30) entram no registro por PR próprio, e as séries têm de trazer PETZ3, AUAU3, AESB3 e AURE3: uma linha recusada derruba o registro inteiro. Com as séries prontas, e antes de `configurar-retornos`, rode no PC `versionado/audits/fase_e_20261213/e1_regra/medir_saida.py` sobre o registro inteiro (60 linhas em 23/12/2026; já passam com as séries da safra de 26/11/2026) e confira que nenhuma linha é recusada (condição da revisão do PR 159).

A base 4.1 parte da pasta `base_retornos` (a do último passo com formação), que tem o formato do staging de uma cadeia: `staging_anterior` aponta para ela, e os logs das marcas passam a ser só o da base inteira. A cópia grava em `partida.json`, na pasta dos recibos, de qual base, formação e camadas a cadeia seguinte parte, e o método dos passos próprios; `verificar-insumos` da seguinte confere tudo contra esse arquivo. O teste `tests/test_cadeia_duas_bases.py` monta duas bases seguidas em ponto pequeno.

A FF3 grava em `codigo_da_rodada.json` o código e as regras de cada etapa, e o manifest da base inteira os copia. Rode a cadeia definitiva da 2.25 inteira com um checkout que já tenha esse registro, e deixe a tabela na pasta da rodada: sem ele, a Base 4.0 sai com método desconhecido, e a seguinte sobe o X mesmo só com dado novo.

A rodada5_base é de antes desse arquivo: a configuração da rodada6_base diz em `trava_anterior` qual recibo aprovou a base (`trava_aceitar_com_motivos_proprios.json`; o `trava.json` que está na mesma pasta é da regra superada).

Pronto quando a trava, a conferência da capitalização (`capitalizacao/conferencia.json`), a do mercado (`mercado/conferencia.json`), a dos retornos (`retornos/conferencia.json`), a das decisões (`decisoes/conferencia.json`) e o kit saem `tudo_ok`. A configuração da cadeia leva `decisoes_da_base` (`f4_base.campos_que_mudam`). A conferência das decisões exige que cada linha que entra ou sai da amostra tenha virada própria da dívida na direção certa (ou só maturidade numa formação posterior da mesma companhia), recalcula a winsorização pelos limites gravados e a dívida/ativo pelo painel, e compara a exportação do Gretl, os cenários, os filtros de perdas e o manifest. Grave no relatório da F4 as viradas por motivo (`elegibilidade.por_causa`); linha sem prova vai ao pesquisador. A conferência compara a dívida com o painel da rodada; confirme no PC que a base lê dívida e ativo desse mesmo painel na formação (se não, compare com o da formação). Maturidade por virada na formação anterior e `model_any_mixed_scope` sem mudança de disponibilidade reprovam por segurança: se aparecerem, confira caso a caso. A base 4.1 parte da 4.0, que já tem as decisões: a cadeia dela não liga `decisoes_da_base` de novo (a etapa para se a dívida já estiver trocada ou a situação do FCA já ligada). Antes: B4 (lock e memória da `camadas`), B7, e a chave `quantity_excursion` do portão de qualidade ligada na configuração da base, que faz o achado A4 virar controle.

### F5 e F6. Estresse, auditoria e publicação

Ver as duas seções abaixo. A publicação fecha com `atualizar versao rodada6_base --marcar`, `git push origin base-4.0` e a cópia das saídas ao Drive com índice sha256 (C2/C6).

## Insumos

O registro único é [config/insumos.json](../../config/insumos.json). O script confere cada caminho dele: se existe, se está em `versionado/` ou em `data/`, se o git o guarda e, com `--sha256`, o sha256. Além do registro, a rodada lê:

| Etapa | Insumo | Onde | Conferido por |
| --- | --- | --- | --- |
| F1 | 18.941 arquivos declarados da 2.25 (`config/ff3/insumos_v2_25.csv`, PR 103) | pastas do FF3 e do RAD | `ff3 ... insumos` (sha256) |
| F2 | regras da capitalização (`versionado/live/capitalizacao`), FRE do ano, COTAHIST diário, linha-base da F1 | git, `C:/motor_execucoes` | manifest da capitalização |
| F3 | safra nova, catálogo do EBITDA divulgado, dicionário da rodada, versões 1 do RAD, regras de `versionado/live` | `data/raw/safras`, `C:/motor_execucoes`, git | recibos dos preparos |
| F4 | o que cada etapa declara em `marketdata/cadeia_base/insumos.py` | git, `data/live`, staging | vigia da cadeia (`aberturas/<etapa>.csv`) |

## Estresse como controles automáticos

As duas baterias de 08/12/2026 eram scripts soltos sobre a v17. Na F5 elas rodam como controles do `quality-gate` sobre o painel e a base novos. Um caso só sai do alerta com causa registrada em `versionado/live/causas_controles_estresse.json`.

| Achado das baterias | Como fica na rodada6 |
| --- | --- |
| Componentes acima da dívida, PL maior que o ativo, ativo não positivo, caixa e dívida que vão a 100 vezes e voltam, caixa e dívida zero entre trimestres | já são controles (`stress_controls`, painel) |
| Queda abaixo de −50% | já é controle (`queda_extrema`, base) |
| Situação do cadastro na data | já é controle (`cadastro_na_data`); só roda com as colunas do FCA na base (B3) |
| A3, lucro TTM diferente de LAIR + IR + descontinuadas | já é controle (`identidade_lucro_ttm` e `_trimestre`); a regra da rota única da DRE deve zerar os casos materiais |
| A4, quantidade implícita mudando 20% a 50% sem evento | controle `excursao_quantidade`, atrás da chave `quantity_excursion` da base: ligar |
| Escala do valor de mercado entre formações vizinhas | já é controle (`escala_valor_mercado`) |
| Disponibilidade da regressora depois do sinal (look-ahead) | já é controle (`disponibilidade_regressoras`, falha) |
| A1, ativo médio com a companhia-veículo; ativo que salta 50 vezes | regra do veículo no motor; o salto de ativo é visto por `escala_suspeita` (contra a mediana) |
| A2, versão 1 ausente com conhecimento tardio | regra A2 (`--versao1`) no motor e controle `versao_tardia` (base, 19/12/2026): versão posterior à primeira conhecida mais de 15 dias depois do prazo legal (ITR 45 dias, DFP 3 meses). Na v17 são 113 linhas. Com a A2 quase todas ficam, e com razão: em 112 a versão 1 foi entregue antes, mas nenhuma formação cai entre as duas entregas, e a formação já usa a reapresentada que era pública. A causa de cada uma está em [causas_estresse_20261223](../../versionado/audits/causas_estresse_20261223/LEIA_ME.md); só a 006815 (DFP 2012) muda com a A2 |
| B1, janela de saída da bolsa ausente | regra E1 (registro da deslistagem). Controle `saida_sem_retorno` (base, 23/12/2026): a última janela da companhia fora da base por falta de retorno documentado. Na v17 são 55; com o registro devem sobrar só as saídas sem documento, cada uma com a causa |
| B3, Yahoo e B3 divergindo mais de 1 p.p. | regra B3 (`b3_window_corrections`), desde 24/12/2026 para toda janela com a série completa: são esperadas cerca de 9,2 mil correções, e não 115 ([medição](../../versionado/audits/yahoo_b3_completa_20261224/LEIA_ME.md)). Controle `janela_yahoo_sem_b3` (base, 23/12/2026): janela que diverge, ou com provento grande, e ficou no Yahoo porque a B3 não a precifica (marca `retorno_yahoo_sem_serie_b3`) |
| B4, fórmula do dia-ex | método (`cash_formula="canonical"`); não pede controle |
| B2, arrendamento dentro e fora da dívida | regra B2 na base (B3 do portão); não pede controle |
| Conhecimento cedo demais | controle `conhecido_antes_do_periodo` (base, 19/12/2026): dado conhecido na data de referência do próprio documento ou antes. Na v17, nenhum caso |
| Setor do FCA na data | já decidido ([DECISOES](../conhecimento/DECISOES.md)): o setor datável é o do FCA vigente na formação (`setor_fca_na_data`, `macrossetor_fca_na_data`, chave `quality_flags.fca_sector`). O `sector` do cadastro atual difere dele em 971 linhas da v17; não pede controle caso a caso, mas a auditoria confere que o modelo lê a coluna datável |
| Data-ex Yahoo e B3, provento na janela errada | controle `provento_fora_da_janela` (base, 23/12/2026): na janela que ficou no Yahoo, provento de 0,5% do preço ou mais que a B3 registra com data ex em (entrada, saída] e o ajuste do Yahoo não tem nela, ou o contrário. Pede dois insumos que a base não carrega: `--eventos-b3` (pasta com `eventos_dinheiro.parquet` e `emissores.parquet`) e `--precos-yahoo` (o `precos.parquet` que a formação leu); sem eles, `executada` falso. Na v17, com o `precos_yahoo_v12_20261017` que a formação leu, são 35 janelas (com o instantâneo de 26/11/2026 aparecem mais 107 `sem_serie_yahoo`): 7 em que falta no Yahoo, 27 em que falta na B3 (24 da FRAS3, cuja lista na B3 para em 2002) e 1 com os dois. Desde 24/12/2026, com a B3 como fonte de toda janela completa, o controle lê também a janela da B3 contra a série do Yahoo da mesma ação (`.B3` com `.SA`), e ali só `falta_na_b3` é caso: o provento que o Yahoo ajusta e a B3 não registra ficaria fora do retorno, porque série completa quer dizer sem quebra de preço, não com todos os proventos. Na v17 isso acrescenta 3 janelas que já estavam na B3 (AXIA3 09/2013, CMIG3 09/2012, BRKM3 12/2013), 38 ao todo. Provento presente com valor diferente não é caso: é a divergência de retorno da regra B3 |

Os controles só alertam e nunca mudam valor. O passo dos retornos já confere a fórmula de cada dia-ex das séries da B3 que lê.

## Checklist da auditoria independente (F6)

A revisão recebe o código, os recibos e a base, sem a conclusão de quem fez, e responde item por item. As conferências estão prontas e testadas em [auditoria_base40_20261224](../../versionado/audits/auditoria_base40_20261224/LEIA_ME.md):

1. **Identidade.** A rodada saiu de commit marcado e limpo? O `codigo_vivo` dos preparos e a assinatura da rodada batem com esse commit? O manifesto da base cita a cadeia `rodada6_base.json` e os sha256 dos insumos?
2. **Regras ligadas.** Os recibos dos três preparos mostram cada regra decidida ligada: os sete contratos, a obra de concessão, o juiz e o último recurso, as regras curadas com registro (61 documentos e 7.121 regras na rodada6_0; 63 e 7.168 depois da safra), as versões fora e as versões 1? E a FF3, com as regras de `f1_ff3` e a da tesouraria?
3. **Nada perdido em silêncio.** Toda célula mudada contra a rodada5 tem causa? Toda linha do erro provado aplicada, já na base ou listada? Toda regra curada no documento que ela alcança? Nenhuma companhia some sem causa na cobertura?
4. **Look-ahead.** Nenhuma linha lê documento, preço ou prova entregue depois da data de conhecimento? Estrutura só depois da entrega do documento? Erro provado com prova posterior marcado (`erro_provado_prova_posterior`)?
5. **Controles.** O `quality-gate` com `--exigir` sai sem falha? Cada alerta dos controles de estresse tem causa com documento? Os controles novos rodaram (`executada` verdadeiro)?
6. **Contagens.** Linhas e companhias da amostra principal explicadas contra a rodada5_base (11.704 linhas, 353 companhias)? Células que viram NA e que saem de NA contadas por regra?
7. **Casos de borda conhecidos.** 020540 2010-12 (próprio período no lugar do zero), 003174 2011 (comparativo copiado), GOL 2025 (fração do estatuto e regra da entrega), 008605 2016 (grupamento), Schulz (estrutura antes da prova), Celgpar (liquidação), 025704 1T20.
8. **Versão.** A publicação saiu Base 4.0, com o motivo do X, e a tag `base-4.0` aponta para o commit registrado?
9. **Reprodução.** Os sha256 de dados da capitalização e da base conferem numa segunda execução do mesmo trecho (por exemplo `cadeia-base --desde` numa etapa leve)?

Achado alto bloqueia a publicação. Achado médio vai às pendências com prazo.

## Ordem sugerida, com o PC

| Passo | PC | Nuvem |
| --- | --- | --- |
| Agora | provas da fase E e `_r2` da FF3 (outros tópicos) | B1 (código), B3, B6, controles que faltam, arquivos de release que faltam |
| Quando a E e o PR 103 fecharem | B2 (downloads, leve), B5 (geradores), F0 | revisão do B1 e do B3 |
| Depois | F1 → F3 → F2 → F4 | F5 sobre as saídas, F6 |
