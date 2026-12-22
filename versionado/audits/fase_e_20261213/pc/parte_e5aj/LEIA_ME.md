# E5aj: leituras leves (011398, curados sem par, 012653, 016101)

Só leitura do que já estava no PC. Não baixei nem apaguei nada.
- **Fontes:**
  - o pacote e a camada da E5ai (`C:/motor_execucoes/ff3_pacote_v2_25_e5ai`, camada idêntica à da _r39);
  - os trechos XML do RAD (`fre_versoes_rad_20261207`, sha256 conferido contra `trechos.csv`);
  - os zips do FRE de dados abertos (`fre_capital_20261207`);
  - os zips de ITR e DFP da safra 20261207;
  - o índice do IPE (`trava_provas_20261210/baixados/ipe`);
  - as coletas de eventos da B3 da configuração (`EVENTOS_B`).
- **Como rodou:** cada script por `python -m marketdata conferir` (`scripts/rodar.sh`).
- **Logs:**
  - Ficaram fora os de duas execuções falhas: `e5aj_cd` 2 (parei o meu processo, que lia o RAD no formato antigo) e `e5aj_a2_fontes` 1 (erro num parquet vazio).
  - Os logs `e5aj_cd_1` e `e5aj_cd2_1/2` registram as tentativas anteriores. A leitura válida é `e5aj_cd2_3`.

## A. 011398: o grupamento de 100 para 1 de 01/2015 não está na camada

**Conclusão:** o FRE não registra o evento, e a B3 também não. Uma linha em `eventos_data_ex_2_25.csv` não resolve.

**O FRE (17.3):**
- Os zips de dados abertos de 2014, 2015 e 2016 têm 0 linhas da companhia (CNPJ 15.115.504/0001-24). Isso vale para `capital_social_desdobramento` e para `_classe_acao`. O zip guarda só a última versão de cada ano; as versões anteriores de 2015 e 2016 estão nos XML do RAD (abaixo), e a tabela da camada cobre as demais.
- Os XML do RAD (`fre__DesdobramentoGrupamentoBonificacao.xml`) existem para 7261 a 99311, entre eles 46394, 49422 e 54989, os FRE de 2015. Todos têm 0 registros.
- Na camada, `fre_desdobramento`, `fre_desdobramento_classe` e `eventos_fre_descartados` têm 0 linhas da 011398.
- Então o v2_05 não teve registro para casar, descartar ou marcar `ex_nao_localizado`: o evento nunca entrou.

**A B3:**
- `eventos_acoes` das coletas de 02/10 e de 07/12/2026 (código CRPG, antes TIBR) só tem a bonificação de 25% de 29/04/2019.
- `supplement_TIBR.json` é vazio (o sha256 é o do arquivo vazio).
- A camada só tem esses três eventos de 2019 (`A_camada_eventos.csv`).

**O curado (e01):** `fontes/recuperacoes_v25/aplicar/eventos_curados_v25.csv` (`saidas/` e log A):
- PNA, 2015-01-19, GRUPAMENTO, 0,01, `caso_evidencia` TIBR5_2015-01-19;
- PNB, 2015-01-20, GRUPAMENTO, 0,01, `caso_evidencia` TIBR6_2015-01-20;
- a `fonte_documental` das duas é `fontes/recuperacoes_v25/eventos/eventos_coletados_v25.csv (IPE - Fato Relevante)`. Lá (`saidas/A_eventos_coletados_011398.csv`):
  - documento: Fato Relevante "Grupamento de Ações", entregue em 19/12/2014, numProtocolo 450428, sha256 `46648b7bf016710b0a8dc9999ef69a668219ceba1b67ffc59c0f1690d8108cae` (caminho local `docs/TIBR5_2014-12-19_Fato_450428.pdf` da coleta);
  - trecho: grupamento de 100 para 1 de todas as ações (ON, PNA e PNB), aprovado na AGE de 19/12/2014, com base na posição de 16/01/2015 e "efetivado em 19 de janeiro de 2015";
  - a data ex do documento é **19/01/2015 para as três classes**. A data de 20/01 da PNB é a da marca G na COTAHIST, porque a PNB não negociou em 19/01 (observação da própria coleta);
- no ledger: ON 2015-01-19, CLASSE_ADICIONAL_V211, CURADO_CLASSE_ADICIONAL.

**Os pregões da camada** marcam o grupamento:
- TIBR5 tem `marca_ex = G` em 19/01/2015, com `dist_number` de 54 para 55 e o preço de 0,06 para 7,00;
- TIBR6 tem `marca_ex = G` em 20/01/2015, com `dist_number` de 49 para 50 e o preço de 0,06 para 6,50.

**Por que a linha de data ex não basta:**
- `v2_05_eventos.data_ex_documentada` casa cada linha do arquivo com um evento do FRE 17.3 (mesma companhia, data de aprovação e razão a 1%).
- Uma linha sem evento do FRE para a rodada: `raise SystemExit("eventos_data_ex: linha sem evento do FRE ...")`.
- Para a camada ver o grupamento, a fonte precisa ser outra: o evento curado, ou a marca G e o `dist_number` da COTAHIST. Isso é mudança de regra, que não proponho aqui.

**E (pedido do coordenador):** como não há registro no 17.3, não há linha a propor para `eventos_data_ex_2_25.csv`.

## B. Eventos curados do e01 sem par na camada

- **Pares:** dos 102 eventos curados (101 de `eventos_curados_v25.csv` e 1 de `brpr3_2023`), nenhum tem par em `camada_dados/dados/eventos.parquet` pela regra pedida (mesma companhia, mesma classe ou PN com PN*, razão a 1%, até 60 dias). Todos os 102 estão listados em `saidas/B_curados_e_par_na_camada.csv`.
- **Sem par pela regra não quer dizer série errada.**
  - Três eventos curados de UNT têm, na camada, o mesmo ato em ON ou PN, com a mesma razão e a até 10 dias. A regra não os casa porque a classe é outra: 021636 de 22/11/2018 (ON no mesmo dia), 021490 de 22/04/2016 (PN em 29/04) e 021490 de 18/04/2023 (ON em 19/04).
  - Em 27 eventos a série da camada fica a menos de 1% do e04 no mês do evento.
  - O erro do tamanho do fator do evento aparece em 40 eventos.
- **A série:** `saidas/B_curados_sem_par_mktcap.csv` traz `mktcap_serie_v2` (só referência) sobre o `me_documental` do e04, no mês do evento e nos 3 seguintes.
  - O evento mais próximo da camada (qualquer classe e razão, até 400 dias) está em `saidas/B_resumo_por_evento.csv`.
- **No mês do evento:**

| Situação | Eventos |
|---|---|
| A razão fica a menos de 1% de 1 | 27 |
| Fora disso, a razão é 1/razão do evento a 2% (a camada não aplica o evento, o e04 aplica) | 40 |
| Não há mês na capitalização documental | 9 |
| Outros valores | 26 |

As quatro classes não se sobrepõem e saem de `scripts/e5aj_b2_resumo.py` (`logs/log_e5aj_b2_resumo_2.txt`), nessa ordem de prioridade.

- **Quando a série erra pelo fator inteiro:**
  - Exemplos: 011398 ×100 (01/2015 até pelo menos 04/2015), 003174 ×5, 006815 ×10, 011207 ×15, 016632 ×61, 017914 ×25, 020184 ×10, 020630 ×20, 020702 ×98, 012319 2014 ×100, 012572 2015 ×75, 010960 2011 ×0,1 e 006505 ×0,25.
  - Em muitos casos o erro dura os 4 meses medidos. Em outros, uma âncora do FRE corrige depois: 019925, 004081, 010472, 020060, 020966, 007811 de 2023 e 008451.
- **Os 26 outros** são de três tipos:
  - evento perto de outro da camada (por exemplo, 011592 2019 com o 21/12/2018 duplicado);
  - grupamento compensado em parte por âncora (019100, 020478, 021180, 017450);
  - diferenças pequenas que não são o fator do evento (000094, 012653).

## C. 012653 (Klabin): a bonificação de 10% (ex 07/05/2024) e a tesouraria

**ITR, composição do capital (`saidas/C_itr_composicao_012653.csv`):**

| ITR | Data | PN emitidas | PN em tesouraria | ON em tesouraria |
|---|---|---|---|---|
| 135923 | 31/03/2024 | 3.536.164.161 | 81.128.104 | 20.282.026 |
| 140000 | 30/06/2024 | 3.889.780.576 | 80.097.982 | 20.024.495 |
| 142772 | 30/09/2024 | 3.889.780.576 | 80.268.130 | 20.067.009 |

- As emitidas crescem × 1,1 exatos (3.536.164.161 × 1,1 = 3.889.780.577, com a fração descartada).
- A tesouraria não cresce: em PN cai 1.030.122 e em ON cai 257.531.
- **O saldo antes e depois não decide.** Há duas leituras, e as duas cabem nos números:
  - a tesouraria não foi bonificada, e saíram cerca de 1,03 milhão de PN e 0,26 milhão de ON (entregas de planos, por exemplo);
  - a tesouraria foi bonificada (89.240.914 PN e 22.310.229 ON), e saíram cerca de 9,1 milhões de PN e 2,3 milhões de ON entre 07/05 e 30/06/2024.
- **O que decide:** o formulário individual do art. 11 de maio de 2024 (o mês da data ex), que mostra a movimentação da tesouraria no mês, e o Fato Relevante 1222602, que diz se as ações em tesouraria recebem a bonificação. Nenhum dos dois está no PC.

**FRE:**
- O FRE de dados abertos tem tesouraria da 012653 só até o FRE 2022 (`C_camada_fre_tesouraria.csv`, última `Data_Referencia` 2022).
- No formato novo, `valor_mobiliario_tesouraria_movimentacao_2023.csv` tem 0 linhas da companhia.
- Os trechos do RAD do formato novo só trazem os blocos de capital: não há o quadro de tesouraria.

**Documentos fora do PC (índice do IPE; `saidas/C_ipe_012653_atos.csv` e `saidas/C_ipe_012653_art11_2024.csv`, de `scripts/e5aj_fecho.py`):**

| Entrega | Documento | numProtocolo |
|---|---|---|
| 07/03/2024 | Ata do Conselho de Administração, proposta de aumento de capital | 1204639 |
| 20/03/2024 | Proposta da Administração, AGOE 2024 (versão 3) | 1209926 |
| 16/04/2024 | Ata da AGOE 2024 | 1222595 |
| 16/04/2024 | Fato Relevante, Bonificação de Ações | 1222602 |
| 17/07/2024 | Aviso aos Acionistas, Bonificação/Desdobramento | 1260569 |

Formulários do art. 11, pelo **mês de referência** da posição:

| Referência | Consolidada | Individual (Cia., controladas e coligadas) |
|---|---|---|
| 03/2024 | 1220282 | 1220281 |
| 04/2024 | 1236733 | 1236732 |
| **05/2024** | 1248366 | **1290633** (versão 2, entregue em 10/10/2024) |
| 06/2024 | 1258481 | 1258463 |
| 07/2024 | 1269566 | 1269565 |

- As notas do ITR 140000 não estão no PC em texto. O ITR não está em `trechos.csv` do RAD, e os zips de dados abertos só trazem a composição do capital.

## D, D2 e D3. 016101 (Gafisa): o aumento de 115.936.297 para 134.576 mil ON

**Quando aconteceu (composição do capital, `saidas/D_itr_composicao_016101.csv` e log D3):**

| Documento | Data | ON (mil) | Tesouraria (mil) |
|---|---|---|---|
| ITR 143194 | 30/09/2024 | 115.936 | 32.913 |
| DFP 145879 | 31/12/2024 (entregue 27/03/2025) | 115.936 | 32.913 |
| ITR 147900 | 31/03/2025 (entregue 15/05/2025) | 134.576 | 33 |

A tesouraria cai de 32.913 para 33, nos números como publicados; não verifiquei a unidade.

- O aumento cai entre 01/01 e 31/03/2025.
- **Candidato:** a **conversão das debêntures da 17ª emissão**, de 24/03/2025, pelos títulos do índice do IPE (`saidas/D_ipe_016101_atos_2025.csv`):
  - Fato Relevante, numProtocolo 1350796 (em inglês, 1351588 de 25/03);
  - Ata do Conselho de Administração, 1350804;
  - Aviso aos Acionistas, 1350801.
- **É um candidato escolhido pelos títulos, não lido.** No mesmo intervalo há atos ainda não lidos que podem ter emitido ações:
  - atas do Conselho "Emissão de Valores Mobiliários": 1327393 (24/01), 1341762 (01/03) e 1341844 (04/03), com os sumários 1341773 e 1341843;
  - o edital da AGO/E de 28/03/2025 (1354156), que lista "aumento de capital dentro do limite do capital autorizado".
- A diferença, cerca de 18,64 milhões de ON, ainda não tem documento no PC.
  - Busquei os PDFs de duas formas: pelo número do protocolo, até 5 níveis de pasta em `C:/motor_execucoes`; e pelo código CVM (012653 ou 016101) no nome, nas pastas de PDFs do IPE (`ipe_baixados_20261222`, `pendencias_quantidade_20261211`, `atos_cancelamento_e5ae_20261222` e `trava_provas_20261210/rad`).
  - As duas buscas acharam só notas de conhecimento em `.md`, nenhum ato.
- O 17.2 do formato novo não existe nos dados abertos: os zips 2024 e 2025 só têm `capital_social`, `_classe_acao` e `_titulo_conversivel`. Os trechos do RAD do formato novo também não trazem o 17.2.
- Os FRE seguintes (149426 e posteriores) já estão depois do grupamento de 02/06/2025, com 6.728.781 ON e autorização de 02/06/2025. Por isso não mostram o 134.576 mil.

**Está nos fluxos do e02?** Não.
- `acoes_docs_fluxos` da 016101 tem 44 linhas, e o último fluxo é de 03/01/2023 (`saidas/D_acoes_docs_fluxos.csv`).
- `fluxos_curados_2_25.csv` tem 4 linhas da 016101, todas de 2017 a 2020.

**D2, linha para `fluxos_curados_2_25.csv`:** não dá para montar ainda.
- Faltam `trecho_literal`, `sha256`, quantidade exata e data das ações, porque o ato não está no PC.
- O que já se sabe para a linha:
  - `company_id` BR_CVM_016101 e `especie` ON;
  - total depois da espécie: 134.576 mil, que é o ITR 147900, em milhares.
- O documento, o protocolo e o título ficam em aberto até ler os atos: o candidato (1350804 e 1350801) e os outros listados acima. Baixar esses PDFs depende do OK de Heitor.

**D3, quadro 17.1 "Capital Emitido" dos FRE 146498 e 147220 (`saidas/D3_17_1_146498_147220.csv`):**
- **FRE 146498**, entregue em 24/04/2025:
  - fonte: RAD `016101FRE31-12-2024v14.xml__InformacoesCapitalSocial_1`;
  - sha256: `4ccb0d3d022de5205d65c6683423c782a72e00f209fd39fd42c0268d613c0673`;
  - trecho: `TipoCapital=Capital Emitido; DataAutorizacao=19/09/2024; ValorCapital=1.701.598.382,04; PrazoIntegralizacao=n/a; QtdAcoesOrdinarias=115936297; QtdAcoesPreferenciais=0; QtdTotalAcoes=115936297`.
- **FRE 147220** (FRE 2024, versão 15):
  - entregue em 09/05/2025 (data de referência e entrega, da E5ai);
  - não está entre os trechos do RAD; a fonte é o zip de dados abertos `C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_2024.zip` (a coleta está em `fre_cia_aberta_2024.zip.download.json`), membro `fre_cia_aberta_capital_social_2024.csv`;
  - sha256 do membro, que é uma fotografia do zip na data da coleta: `f21ce4a5eb787dcb82a73b3c2ce410c328b70bf77c20f21d26061ebe52367dc4`;
  - linha: `CNPJ_Companhia=01.545.826/0001-07; Data_Referencia=2024-12-31; Versao=15; ID_Documento=147220; Tipo_Capital=Capital Emitido; Data_Autorizacao_Aprovacao=2024-09-19; Valor_Capital=1701598382.04; Quantidade_Acoes_Ordinarias=115936297; Quantidade_Acoes_Preferenciais=0; Quantidade_Total_Acoes=115936297`.
- O mesmo bloco de 19/09/2024 aparece no 143947, no 144144 e no 148981 (`saidas/D_rad_17_1_016101.csv`).

## Scripts

- `e5aj_a_011398.py` e `e5aj_a2_fontes.py`: parte A.
- `e5aj_b_curados.py` e `e5aj_b2_resumo.py`: parte B.
- `e5aj_cd2.py`: C e D. Substitui `e5aj_cd.py`, que lia o RAD pelo formato antigo; `e5aj_cd.py` ficou só como registro.
- `e5aj_d3.py`: DFP de 2024 e 2025 e o D3.
- `e5aj_fecho.py`: revisão (art. 11 por mês de referência, atos da 016101 de 2025, coleta da 011398, fluxos curados, `trechos.csv`, busca de PDFs). Substitui os filtros do IPE que eu tinha feito à mão (`C_ipe_012653_relevantes.csv` e `D_ipe_016101_relevantes.csv`, que saíram do commit).
- `e5aj_comum.py`: leitura dos trechos do RAD com sha256.
- `rodar.sh`: roda cada script por `conferir`.
