# E5as: proposta de linhas curadas e leitura dos 6 documentos do IPE

Só leitura sobre o pacote `_e5aq`. Nada foi aplicado em `versionado/insumos`. As linhas propostas estão em `saidas/proposta_<arquivo>.csv`, com o cabeçalho, a ordem e a codificação (UTF-8, fim de linha LF) dos arquivos do master (96989569).

Os valores "depois" foram **calculados** pelo mecanismo descrito em cada bloco (`scripts/e5as_propor.py`). Não saíram de uma rodada do motor. A rodada que aplicar as linhas é a prova.

**Downloads:** os 6 documentos que o Heitor autorizou no cartão "Baixar os 6 documentos" (22/12/2026 12:37 UTC) estão em `C:/motor_execucoes/ipe_e5as_20261222`. Sha256 em `saidas/ipe_e5as_indice.csv`. O texto foi extraído com `pdftotext` numa pasta fora do download, e nada foi executado. Os textos trazem nomes de pessoas físicas, e por isso não são publicados.

## a) 021636: conversão de ON em PN (`proposta_conversoes_curadas.csv`)

- **A linha:** ON para PN, `data_vigencia` 2020-03-24, k 1,0, `q_convertida` 1.627.706, `comprovado_em` 2020-03-25.
- **Fonte:** o comunicado IPE 748234, com o sha256 do PDF.
- **Trecho:** o registro pelo escriturador em 24/03/2020 e a distribuição depois da conversão (31.352.518 ON e 10.367.206 PN, total 41.719.724).
- **Sem nomes:** o 1.627.706 é a soma das duas linhas do item (d), que trazem nomes de pessoas físicas e por isso ficam fora do trecho.
- **Trecho literal:** conferido no texto extraído com `pdftotext -raw` do mesmo PDF cujo sha256 está na fonte. O nome do escriturador está truncado no próprio PDF.

**Antes e depois:**

| linha | antes | depois (calculado) | série |
|---|---|---|---|
| 03/2020 | 151.277.956,36 | 149.227.046,80 (−1,36%) | 149.227.046,80 |
| 04/2020 | 105.166.840,32 | 103.929.783,76 (−1,18%) | igual |
| 05/2020 | 97.212.031,04 | 96.202.853,32 (−1,04%) | igual |
| formação 12/2019 | 199.095.916,48 | 201.504.921,36 (+1,21%) | 201.505.767,19 |

- **03 a 05/2020:** as linhas usam o FRE de 2018, com 32.980.224 ON e 8.739.500 PN. Passar 1.627.706 de uma espécie para a outra dá exatamente a contagem do comunicado.
- **Formação de 12/2019:** usa o ITR de 03/2020, que já traz a divisão de depois. O "depois" desfaz a conversão.
  - O resultado é igual ao da mensal de 12/2019.
  - Falta conferir na rodada se o motor desfaz a conversão a partir de uma âncora posterior. Não li esse trecho do código.
- **Mensal de 12/2019:** fica como está, com o FRE de 2018.

## b) Tesouraria corrigida por reapresentação do mesmo documento (`proposta_descartes_curados_2_25.csv`)

São 5 linhas, todas com `campos` = `tesouraria`:

| caso | ITR descartado | reapresentação que corrige | evidência desde |
|---|---|---|---|
| `E5as_004537_94518_ON` e `_PN` | 1T20, versão 1 | 94671 | 2020-07-09 |
| `E5as_016705_130588_PN` | 2T23, versão 1 | 139530 | 2024-07-09 |
| `E5as_016705_133130_PN` | 2T23, versão 2 | 139530 | 2024-07-09 |
| `E5as_016705_133131_PN` | 3T23, versão 1 | 139577 | 2024-07-11 |

- **Evidência:** cada linha segue a forma de `F2_011975_114075_ON`. Cita a composição do capital nos dados abertos do ITR, no zip fixado da 2.25 (`insumos_corte_20261130/cvm/itr`), com o sha256 do zip e o trecho da linha da versão final.
- **Mecanismo:**
  - `cadeia_tesouraria` (e02) tira a tesouraria desses documentos (anti-join por `campos` com "tesouraria").
  - Fica valendo a tesouraria do documento anterior entregue até `a`.
  - O descarte curado vale desde a entrega do próprio documento (`descartes_no_corte`), e a linha leva a data da prova.
- **016705, emitidas:** os documentos 130588 e 133131 também são o documento das emitidas PN.
  - O `DESC_P` do e04 não olha `campos`.
  - Mas `descartadas_com_prova` só devolve leituras com `evid_excl` começando por `documental_`, o que um descarte só de tesouraria talvez não marque.
  - Se a linha ganha a marca da data da prova não está conferido. A rodada decide.

**Varredura** (`saidas/e5as_reapresentacoes_tesouraria.csv` e `log_e5as_propor_3.txt`):

- **Linhas com tesouraria "indeterminada":** são 31 na ON e 15 na PN, todas NA. Só 3 têm reapresentação do mesmo documento que corrige a tesouraria: 004537 06/2020 e 016705 10 e 11/2023. As outras não têm reapresentação e ficam fora desta regra.
- **Reapresentações que corrigem a tesouraria:** são 17 (`acoes_docs_errata_reapresentacao`). As linhas do e04 que usam um desses documentos estão na tabela abaixo.

| linha | antes | depois (calculado) | série |
|---|---|---|---|
| 004537 06/2020 | NA | 513.596.062,79 | 514.160.582,15 |
| 016705 10/2023 e 11/2023 | NA | não calculável aqui; a rodada decide | 9.477.466.200 e 9.503.112.480 |
| 016705 12/2023, mensal e formação | 8.077.814.762 | 9.503.112.480 (+17,64%) | igual |
| 005380 05/2025 | 332.850.000 | igual (a tesouraria anterior também é 0) | 329.886.000 |
| 021180 08 a 10/2023 | | cerca de −0,45% | depois ≈ série |
| 022055 07 e 08/2024 | | +0,24% e +0,03% | |
| 025100 formação 12/2022, 03 e 04/2023 | | cerca de −0,68% | depois ≈ série |
| 025232 11/2021 | | +0,01% (afasta-se da série) | |

- **016705 10 e 11/2023:** a PN emitida está em divergência nessas linhas (`recon_categoria_PN`). O FRE 124153 traz 200.000 PN, contra 116.574.000 nos ITR. A linha mostra `anchor_afetada_por_exclusao_PN`, e o descarte pode devolver a âncora do ITR. Não dá para calcular aqui; a rodada decide.
- **Regra igual para todas:** só 004537 e 016705 estão propostas. Se a regra valer para todas, entram também os ITR e DFP corrigidos de 005380, 021180, 022055, 025100 e 025232. O efeito nelas é de até 0,7%.
  - O descarte só devolve o saldo anterior. Onde a versão 2 traz um saldo novo, ele não entra.
  - O "depois" fica próximo da série em 021180, 022055 07/2024 e 025100. Fica igual ao de hoje em 005380 e se afasta da série em 025232. As outras seis reapresentações (003980, 020788, 022519, 022691, 023221 e 023825) não atingem linha do e04.

## c) 022799: emitidas pelo integralizado (`proposta_leituras_curadas_2_25.csv`)

- **Três linhas:** `L_022799_39241_ON`, `L_022799_45818_ON` e `L_022799_46479_ON`, de 11.655.683 para 11.787.203.
- **Trecho:** os blocos emitido, subscrito e integralizado do quadro 17.1 de cada FRE.
  - 39241 e 45818: o sha256 é do XML `fre__CapitalSocial.xml` do RAD (`fre_versoes_rad_20261207/trechos`).
  - 46479: o sha256 é do zip fixado da 2.25 (`insumos_corte_20261130/fre/fre_cia_aberta_2014.zip`).
- **`evidencia_disponivel_desde`:** a entrega de cada FRE.
- **O que o 17.1 mostra:**
  - emitido e subscrito: 11.787.203, aprovados em 30/08/2013, com prazo de integralização até 30/06/2014;
  - integralizado: 11.655.683.
- **RCA de homologação de 30/08/2013:** está citada na nota, mas não foi lida.
- **FRE com 11.655.683 depois de 30/08/2013:** são 38413, 39241, 45818 e 46479.
  - O 46479 não é usado em nenhuma linha. Mesmo assim entra, para que um documento posterior não contradiga a correção de 45818.
  - O 38413 (29/05/2014, só a linha mensal de 05/2014) não tem trecho no disco. Os dados abertos do FRE 2014 guardam só a versão 4 (46479). Não proponho linha para ele, e a 05/2014 fica.
- **Efeito:** +1,13% nas mensais de 06/2014 a 04/2015 e +1,17% na formação de 12/2014 (95.959.924,65 para 97.084.420,65). Com 11.787.203, a marca `tesouraria_queda_sem_ato` da formação deve sair. A rodada confirma.

## Os 6 documentos baixados

### 016101, ata do conselho de 19/09/2024 (1283905)

- A ata homologa o aumento com a emissão de **26.493.006** ações ON, a R$ 3,20.
- O capital passa de 89.443.291 para **115.936.297** ON.
- A ata não escreve o crédito nem o primeiro pregão: "Tão logo o crédito decorrente da subscrição seja efetivado, a Companhia informará mediante Aviso aos Acionistas". O aviso seria o 1284554, de 23/09/2024, que não foi baixado.
- **Critério da FF3:** o crédito vem antes da homologação, e a ata remete o crédito a um aviso (1283907, de 19/09, e 1284554, de 23/09). Nenhum dos dois foi lido.
- Um aviso entregue em 23/09 não prova crédito até 30/09. Na 011312, o crédito veio 15 dias depois da homologação.
- **Linha proposta, PROVISÓRIA (retirada depois; ver os avisos abaixo)** (`proposta_quantidades_curadas_2_25.csv`): `Q_016101_1283905_ON`, tipo ATA, 115.936.297, com data de referência e de entrega 2024-09-19. Segue a forma de `Q_016101_1350804_ON`.
  - Vale só se os avisos 1283907 e 1284554 derem o crédito até 30/09/2024. Eles estão fora dos 6 documentos aprovados.
- **Efeito na linha de 09/2024, se o crédito for até 30/09:** de 199.458.538,93 para 258.537.942,31 (+29,6%).

### 016101, os 2 avisos aos acionistas (1283907 e 1284554), lidos depois

Baixei os dois avisos depois de o Heitor responder "Baixar os 2 avisos" (22/12/2026 13:17 UTC). Os sha256 estão em `saidas/ipe_e5as_indice.csv`, e a lista está em `scripts/lista_2.csv`.

- **1283907** (19/09/2024) repete a homologação: "mediante a emissão de 26.493.006 (vinte e seis milhões, quatrocentos e noventa e três mil e seis) ações". Não fala de crédito nem de negociação.
- **1284554** (23/09/2024) repete a homologação e acrescenta o cancelamento dos pedidos condicionados ao valor máximo. Os "valores referentes às Ações Canceladas [...] serão restituídos aos respectivos investidores no dia 24 de setembro de 2024".
  - Essa é a única data escrita, e é a da devolução do dinheiro, não a do crédito das ações novas.
- **Conclusão:** nenhum dos três documentos (ata e dois avisos) escreve a data do crédito das 26.493.006 ON nem a do primeiro pregão com elas.
  - Por isso, retiro a linha `Q_016101_1283905_ON` e não proponho linha.
  - O e04 passa a contar as 115.936.297 ON em 10/2024, pelo FRE 142424, entregue em 30/10/2024. A linha de 09/2024 fica com 89.443.291.
- A tabela `e5as_antes_depois.csv` ainda traz a linha `d_quantidade_ata` de 09/2024, mas ela não vale mais.

### 011312, aumento homologado em 28/10/2024 (1295400, 1297911, 1297917 e 1301328)

- **Homologação condicionada:** em 28/10, o conselho homologou o aumento (264.091.364 ON novas, total 328.544.466 ON e 1.577.272 PN) com a efetiva emissão das ações "condicionada à concessão, pela ANATEL, de anuência prévia" (fato relevante e ata).
- **Anuência:** a ANATEL concedeu a anuência em 04/11, sujeita a condicionantes. O cumprimento foi atestado no acórdão de 05/11, e o ato de 07/11 foi publicado em 08/11.
- **Crédito:** "as novas ações serão entregues, em 12 de novembro de 2024, após o fechamento das negociações na B3" (1301328).
- **Conclusão:** as ações novas não existiam em 31/10/2024. O e04 está certo em 10/2024 (64.453.102 ON) e em 11 e 12/2024.
  - A data das ações é o crédito em 12/11. O primeiro pregão não está escrito; seria 13/11.
  - O preço de 31/10 (R$ 4,49) é anterior à emissão. Se o mercado já descontava a diluição, os documentos não dizem; a queda para R$ 1,60 aparece em 11/2024.
- **Linha proposta:** nenhuma. Não há fluxo do FRE de 2024 na camada em que apoiar uma linha de `fluxos_curados` com `data_das_acoes` (`acoes_docs_fluxos` não tem os aumentos de 2024 da 011312 nem da 016101).
- **Risco:** se uma regra futura datar o aumento pelo 17.1 do FRE (28/10), a linha de 10/2024 mudaria sem razão.

### 080152, AGE de 18/03/2020 (746529)

- A AGE ratifica o grupamento de 30 para 1, concluído em 17/03/2020.
- Depois dele: 938.222 ações classe A, 1.876.444 ações classe B e 1 ação classe C. As 28.146.673 units correspondem a 938.222 units.
- Os ITR a partir de 09/2020 (938.223 ON e 1.876.444 PN) batem com isso, contando a classe C na ON.
  - O FRE (tudo na PN) e os ITR de 03 e 06/2020 (tudo na ON) estão errados.
- Não há preço nessas linhas, então não há efeito.
- **Linha proposta:** nenhuma. Uma linha de quantidade sozinha não corrige, porque os ITR de 03 e 06/2020, entregues depois, voltariam a valer. Seriam precisos também os descartes deles, sem efeito no valor.

## Arquivos

- **`scripts/`:**
  - `e5as_varredura.py`: primeira varredura;
  - `e5as_propor.py`: linhas propostas, antes e depois;
  - `e5as_conferir.py`: repete as asserções do teste do pacote (sha256 de 64, trecho, datas, chave nova contra o master e o PR 142, sem nomes nem CPF, fim de linha LF). Os hashes de nomes ficam num arquivo fora do repositório;
  - `baixar.py` e `lista_6.csv`: o download;
  - `rodar.sh`.
- **`saidas/`:** as `proposta_*.csv`, `e5as_antes_depois.csv`, `e5as_reapresentacoes_tesouraria.csv` e `ipe_e5as_indice.csv`.
- **`logs/`:** as saídas dos scripts.

## Complemento: regra igual para todas e FRE 38413

Feito depois da revisão, por `scripts/e5as_completar.py` (log em `logs/log_e5as_completar_2.txt`). As linhas foram acrescentadas às `proposta_*.csv`.

- **Descartes, 6 linhas novas**, no mesmo formato e com a reapresentação como evidência:
  - `E5as_005380_147301_ON` e `_PN` (reapresentação 149048);
  - `E5as_021180_130043_ON` (132695);
  - `E5as_022055_139652_ON` (141649);
  - `E5as_025100_124165_ON` (DFP 130992);
  - `E5as_025232_110184_ON` (110627).
  - Nos ITR de 005380, 021180 e 022055, o trecho dos dados abertos está em milhares, como no próprio arquivo.
  - Na 005380, o saldo anterior também é 0, e a linha de 05/2025 não muda.
- **Só listadas** (`saidas/reapresentacoes_sem_linha_no_e04.csv`): as 6 reapresentações que não atingem linha do e04, que são 003980, 020788, 022519, 022691, 023221 e 023825.
  - A 022519 aparece no e04 só como tesouraria ON, e a reapresentação corrige a PN.
- **022799, FRE 38413:** linha `L_022799_38413_ON`.
  - A evidência é o quadro 17.1 do FRE 39241, com o mesmo sha256 e o mesmo trecho.
  - `evidencia_disponivel_desde` é 2014-06-09, a entrega do 39241, por isso a linha leva a marca de prova posterior.
  - A mensal de 05/2014 vai de 84.503.701,75 para 85.457.221,75, igual à série.
- **Conferência:** `e5as_conferir.py` sobre as linhas do complemento, antes de juntá-las, deu 33/33 nos descartes e 9/9 na leitura. A conferência do arquivo juntado ficou para depois da rodada r47 da FF3, que segura a trava.
