# Base didática v11.1: ajustes finais da v11 pela auditoria independente (04/10/2026)

> **Errata da v11.2 (06/10/2026).** Quatro esclarecimentos de documentação, sem mudança nos dados desta versão (a [v11.2](../mestrado_didatico_v11_2_20261005/LEIA_ME_BASE_DIDATICA_V11_2.md) os incorpora):
> 1. os filtros `smpl ... --restrict` do Gretl não refazem a maturação; os cenários de `sensibilidade.csv` a refazem e por isso têm menos linhas (8.939 × 8.864, 8.625 × 8.593 e 8.775 × 8.716 abaixo);
> 2. o mínimo de 20 abaixo é contado na amostra principal (`n_firm_main`); contado dentro da amostra comum (`n_firm_common`) dá 7.651 linhas e 183 companhias, e a contagem na principal com o recorte da comum dá 7.674 e 185;
> 3. na estimação fora da amostra, o mínimo histórico define as companhias avaliadas (linhas de teste) e não restringe o treino nem os coeficientes da mesma forma;
> 4. a hipótese de continuidade contábil entre documentos sem ponte não deixaria a amostra vazia: o cenário sem ela tem 1.412 linhas e 224 companhias (v11.2).

A v11.1 é a [base v11](../mestrado_didatico_v11_20261004/LEIA_ME_BASE_DIDATICA_V11.md) com os ajustes apontados pela [auditoria independente de 04/10/2026](../../audits/auditoria_independente_v11_20261004/RELATORIO_AUDITORIA_V11.txt). O painel contábil é o mesmo da v11 ([painel v11](../v11_20261004/LEIA_ME_V11.md)); mudam a formação (instrumento, liquidez e retornos) e a base. As evidências, os vereditos e as pendências estão no [LEIA_ME da revisão v11.1](../../audits/revisao_v11_1_20261004/LEIA_ME.md).

**Continuam as regras da v11:**
- lucro obrigatório, financeiras excluídas, históricos muito curtos excluídos, companhias em recuperação judicial incluídas;
- datas de formação comuns;
- papel ON > PN > Unit, com liquidez de 95% medida nos negócios da B3;
- modelos básico e ampliado;
- winsorização 1/99 por data, só com valores admissíveis;
- construção até 2019 e teste de 2020 em diante.

O mínimo de 20 observações por companhia continua cenário, não critério.

Abra [base_gretl.csv](base_gretl.csv) no Gretl ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta. A saída do gretlcli está em [saida_gretl.txt](saida_gretl.txt).

| | v11 | v11.1 |
|---|---:|---:|
| Datas de formação | 54 (03/2013 a 06/2026) | 54 (03/2013 a 06/2026) |
| Observações | 9.203 | **9.199** |
| Companhias | 306 | **306** |
| Amostra comum (modelo ampliado) | 9.015 | **9.011** |
| Construção / teste | 4.049 / 5.154 | **4.046 / 5.153** |
| Linhas com retorno da série B3 | 1.483 | 1.475 |
| Linhas com retorno corrigido (B3, documental, sucessão ou OPA) | 180 | 193 |
| Janelas suspensas na formação | 92 | 96 |

**Das 9.203 linhas da v11, 9.184 continuam.** A [trava v11 → v11.1](trava_v11.json) atribui uma causa a cada linha e a cada célula original que muda ([linhas](trava_v11_linhas.csv)):
- **entram 15 linhas pelas sucessões de código (E19):**
  - Celesc: 30/06, 30/09 e 31/12/2013;
  - Suzano: 30/09/2017 (janela que atravessa a troca) a 30/09/2018;
  - Santos Brasil: 30/06/2016 (janela que atravessa a troca) a 30/06/2017;
  - Cambuci: 30/06 e 30/09/2021, pela maturação;
- **saem 4 linhas por suspensão (E17c):** VIVR3 30/06/2013, VVEO3 30/06/2026 e IFCM3 31/03 e 30/06/2025;
- **saem 15 linhas da AES Tietê Energia (achado E19-GETI):** 11 que usavam ações de outro emissor e 4 de 2017 pela maturação.

Nas linhas comuns, só mudam:
- o retorno de 10 janelas corrigidas na v11.1;
- os rótulos de alerta de 132 janelas;
- por construção, `occurrence_start` das companhias com sucessão e o rótulo de volume.

## O que muda

### 1. Retornos (temas E16b, E17a, E17b, E17c e E19)
Cada correção tem fonte primária ou evidência mecânica conclusiva, mais um verificador adversarial independente; os 5 temas tiveram todos os itens confirmados.

- **As quatro janelas da auditoria** (E17c):
  - CVCB3 31/03/2023: +27,89% → **+17,79%**, retorno passivo de quem não subscreveu. A prioridade era intransferível e o bônus só ia para quem aportava;
  - IFCM3 31/12/2024: +120,26% → **+140,35%**, pelo preço observado do direito IFCM1 (critério E10). Um centavo no direito move 14,25 pp, então a janela tem a marca `subscricao_banda_maior_1pp`;
  - ONCO3 30/09/2025: −16,87% → **−19,70%**, pelo preço do direito ONCO1, sem os bônus condicionados a aporte;
  - VVEO3 30/06/2026: **suspensa**. O direito estava no preço mínimo e um tique vale 4,37 pp.

  O E17c também suspende VIVR3 30/06/2013 e IFCM3 31/03 e 30/06/2025 (direito no piso, banda acima de 1 pp). Mantém, como concordantes, JALL3 30/06/2023, IFCM3 30/09 e 31/12/2025 e ONCO3 31/03/2024: as cinco janelas que a auditoria deixou com documentação incompleta ficam resolvidas.
- **Quebras da série B3 sem decisão** (triagem de 114 janelas: E17a, eventos em ações, 74; E17b, proventos em dinheiro, 30; E17c, subscrições, 10, mais a IFCM3 de 30/09/2025, acima). No E17a e no E17b, 98 ficam com o Yahoo (rótulo `concordante`) e 5 são corrigidas pela via documental:

  | Janela | Antes | Depois | Causa |
  |---|---:|---:|---|
  | CMIG3 31/03/2022 | +4,64% | −0,95% | dividendo contado em dobro e sobre as ações bonificadas pelo Yahoo |
  | RIAA3 31/03/2019 | −11,19% | −12,59% | dividendo aplicado 8 vezes antes do desdobramento 1:8 |
  | EGIE3 30/09/2018 | +28,79% | +25,38% | dividendo intermediário de R$ 1,00 aplicado como R$ 1,98 |
  | CPFE3 31/03/2015 | −8,11% | −4,31% | bonificação de 3,19% omitida pelo Yahoo |
  | BLAU3 31/12/2025 | −25,68% | −3,40% | barra de entrada do Yahoo sem o ajuste da bonificação de 30% |
- **Alertas refeitos por instrumento** (E16b):
  - BRKM3 31/12/2013 (−8,49% → **−12,63%**) e 31/03/2014 (−16,60% → **−12,63%**). Na v11 os alertas eram herdados da BRKM5; o Yahoo da BRKM3 antecipou o ex do dividendo de 2013 para a data da AGO, que foi adiada.
  - Celesc 30/09/2013 (+4,82% → **−3,31%**): o Yahoo aplica em dobro o JCP com ex na própria saída.
- **Sucessões de código na mesma companhia** (E19): Celesc CLSC6 → CLSC4 (2012), Suzano SUZB5 → SUZB3 (2017), Santos Brasil STBP11 → STBP3 (2016, 5 ON por unit), Cambuci CAMB4 → CAMB3 (2019), Metal Leve LEVE4 → LEVE3 (2011) e GPA PCAR5 → PCAR4 (2011).
  - **Liquidez:** antes da troca, a do código novo é medida nos negócios do antigo (`inputs.liquidity_successions` da formação). O papel escolhido, os preços e os retornos depois da troca não mudam.
  - **Janela que atravessa a troca:** recebe o retorno documental `succession_documental`. A entrada é a do código antigo; a saída é a do novo, vezes a proporção, mais os proventos em caixa. Valores: Celesc 31/12/2011 +22,86% (fora do período da base), Suzano 30/09/2017 +1,57% e Santos Brasil 30/06/2016 +12,27%.
  - **AES Tietê:** GETI3 → TIET11 não foi ligada. É incorporação de outro emissor, a regra do SMLE3.
- **AES Tietê Energia (BR_CVM_018970), achado E19-GETI** (confirmado pelo coletor do E19, pela conciliação do universo e pelo verificador): o GETI3 e o GETI4 são ações da AES Tietê S.A. (CVM 18350). As demonstrações da 18970 até 2015 são as da holding Brasiliana. Pela regra de não ligar emissores diferentes:
  - o GETI3 sai dos candidatos da 18970;
  - o TIET4 perde o antecessor GETI4 e passa a valer do seu primeiro pregão, em 04/01/2016.

  Saem as 10 linhas de 2013 a 2015 com GETI3 e a de 31/12/2015 com TIET4. Por maturação, saem também as quatro de 2017, porque a companhia só tem um ano completo de negócios próprios no fim de 2016.

### 2. Alertas por janela
O [construtor da v11.1](../../audits/revisao_v11_1_20261004/alertas/montar_alertas_janela_v11_1.py) corrige duas falhas da v11:
- **alerta por instrumento:** o rótulo da v9 só é herdado quando a janela da v11.1 é a mesma, com o mesmo símbolo e as mesmas pontas. As outras 94 janelas foram refeitas pelo papel; 5 mudaram de rótulo (BRKM3 ×2, RPMG3 e RAPT3 ×2);
- **rótulo pela decisão final:** a janela que um tema verificado manteve no Yahoo passa ao rótulo que o tema justificou. São 124 janelas, entre elas a VLID3 de 31/12/2024, que vira `yahoo_confirmado` (E04), e as 102 mantidas pelo E17a, E17b e E17c. Os itens mantidos por falta de prova continuam com alerta, como as do E10 com direito a debêntures não valorado.

`janela_com_alerta`: 734 linhas (854 na v11). Cenário `sem_janelas_com_alerta`: 8.465 linhas.

### 3. Metadados e exportação
- **`volume_basis`** = `b3_cotahist_financial_volume` nos candidatos da formação: o rótulo agora diz o volume que a liquidez usa desde o E14.
- **Originais não admissíveis no Gretl:** os 5 valores originais de FCO/ativo e os 2 de giro que não são admissíveis ficam NA em `base_gretl.csv` (`gretl_export.inadmissible_originals_as_na`). Em `base_principal` eles continuam, com a marca `<regressora>_admissible`. Use as colunas winsorizadas e `complete_expanded` nas regressões.
- **Sobreposições:** a tabela [sobreposicoes](sobreposicoes.csv) separa as pontas compartilhadas (`shares_previous_endpoint`: 3.715, a entrada no dia da saída anterior) das sobreposições estritas (`strict_overlap_previous_return`: 0). O antigo `overlapping_windows` do resumo é a soma das duas.
- **Restrição do Gretl × cenário reprocessado:** `smpl comp_break == 0` deixa 8.939 linhas. O cenário `sem_quebra_comparabilidade` de [sensibilidade.csv](sensibilidade.csv) tem 8.864, porque refaz os filtros e a maturação sem essas linhas. São perguntas diferentes; para reproduzir o cenário, reprocesse a preparação.

### 4. Hipóteses contábeis declaradas (marcas por linha e cenários)
São limitações assumidas, não erros demonstrados. As marcas vêm da linhagem do painel v11 ([montar_marcas_hipoteses.py](../../audits/revisao_v11_1_20261004/hipoteses/montar_marcas_hipoteses.py)) e só alimentam cenários.

| Hipótese | Linhas na base | Coluna / cenário |
|---|---:|---|
| Individual usado porque o inventário não tem consolidado (ausência de controladas presumida) | 574 | `individual_presumido` / `sem_individual_presumido`: 8.593 linhas, 292 companhias |
| Individual equivalente por documento (regra documented_consolidated_absence) | 5 | `individual_documentado` (sem cenário) |
| Lucro TTM do ROA com quatro trimestres aceitos de cortes ou versões diferentes | 424 | `ttm_trimestres_aceitos` / `sem_ttm_trimestres_aceitos`: 8.716 linhas, 306 companhias |
| Continuidade da base contábil entre documentos sem ponte (lucro TTM) | quase todas (6.965 na v11, pela auditoria) | só documentada. **Errata v11.2:** não é verdade que um cenário sem ela não teria amostra; é a hipótese de toda série TTM, e o cenário `sem_continuidade_sem_ponte` da v11.2 tem 1.412 linhas e 224 companhias |

A auditoria contou 573 linhas de individual presumido por variável. A marca conta 574 porque considera qualquer variável das regressoras: uma linha tem a hipótese só na receita.

Mais duas convenções:
- **Dívida financeira identificada/ativo** é uma proxy documentada: soma das contas financeiras agregadoras. A cobertura dos arrendamentos não é uniforme.
- **Proventos:** a série B3 (`b3_series`) reinveste o provento no ex. As reconstruções documentais (`documental` e `succession_documental`) somam o provento em caixa, sem reinvestir. A diferença costuma ser de décimos de ponto; o maior caso entre as concordantes do E17 é −0,95 pp (ROMI3 2020), só por essa convenção.

### 5. Histórico por companhia e mínimo de 20 observações
O mínimo de 20 continua só como cenário. Contagem ex post na amostra principal ([impacto_minimo_20](../../audits/didatico_v11_1_20261004/impacto_minimo_20.json)):

| Mínimo | Linhas | Companhias | Construção | Teste | Amostra comum (linhas / companhias) | Companhias novas da v11 |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 9.199 | 306 | 4.046 | 5.153 | 9.011 / 303 | 28 |
| 8 | 9.103 | 284 | 4.025 | 5.078 | 8.918 / 281 | 19 |
| 16 | 8.153 | 206 | 3.902 | 4.251 | 7.985 / 204 | 0 |
| 20 | 7.809 | 186 | 3.826 | 3.983 | 7.674 / 185 | 0 |

- **Companhias com menos de 20 linhas:** 120, com 1.390 linhas; 91 começam em 2020 ou depois.
- **Companhias com uma só linha:** Cedro Cachoeira e Afluente Transmissão. Uma observação não acrescenta variação interna aos efeitos fixos de companhia.
- **Uso econométrico:** não apresente as 306 como séries longas. Nos efeitos fixos, as companhias curtas pesam pouco na variação interna. Na comparação preditiva, considere o cenário `sem_novas_v11`: as companhias novas entram quase só no teste. Na estimação fora da amostra, o mínimo histórico, contado com a informação até t, só define as companhias avaliadas ([estimar.py](../../audits/estimacao_v11_20261004/estimar.py); errata v11.2).

### 6. Alcance do universo (486 emissores)
A [conciliação](../../audits/revisao_v11_1_20261004/universo_486_conciliacao/LEIA_ME.md) compara a planilha de referência com os 608 códigos de ações do lote padrão da COTAHIST de 2011 a 2025, que somam 531 emissores (491 companhias brasileiras, 12 estrangeiras com BDR e 28 fundos ou ETFs).
- **Não financeiras brasileiras:** 437; 430 estão nas 486. Com cinco anos ou mais de negociação, são 369, das quais 366 estão nas 486.
- **Candidatas fora do alcance:** três antecessoras com CNPJ próprio, cujo papel a planilha atribuiu à sucessora:
  - Smiles S.A. (SMLE3);
  - AES Tietê S.A. (GETI3/4);
  - IMC Holdings (IMCH3).

  A história contábil própria delas não está na base.

O universo é amplo para não financeiras negociadas no período, mas não é um censo demonstrado: a afirmação de amostra maximizada vale dentro desse universo.

## Cenários

| Cenário | Observações | Companhias |
|---|---:|---:|
| `sem_novas_v11` | 8.936 | 278 |
| `sem_quebra_comparabilidade` | 8.864 | 302 |
| `sem_janelas_com_alerta` | 8.465 | 302 |
| `sem_gol_20250630` | 9.198 | 306 |
| `sem_subscricoes_incertas` (E10 e E17c) | 9.194 | 306 |
| `sem_individual_presumido` (novo) | 8.593 | 292 |
| `sem_ttm_trimestres_aceitos` (novo) | 8.716 | 306 |
| `minimo_20_obs` / comum | 7.809 / 7.651 | 186 / 183 |
| `minimo_16_obs` / comum | 8.153 / 7.963 | 206 / 201 |
| `demonstracao_anterior_R1` (só sensibilidade) | 9.245 | 306 |
| `demonstracao_anterior_R2` (só sensibilidade) | 9.246 | 306 |

As restrições prontas estão em [restricoes_gretl.inp](restricoes_gretl.inp), inclusive as das duas marcas novas. Os demais cenários estão em [sensibilidade.csv](sensibilidade.csv).

**Tempo do retorno.** Numa estimação por janela expansiva, a data t só pode usar linhas com `return_known_date` ≤ formação de t (no Gretl, `ret_known_date`).

## Limitações

- **Comparabilidade:** a curadoria de eventos societários continua parcial, como na v11.
- **Conversões com a ON já listada:** três trocas de PN para ON não foram ligadas. São UGPA4 → UGPA3 (2011), ELPL4 → ELPL3 (2017) e PCAR4 → PCAR3 (2020). Nelas a ON antiga já negociava pouco antes da troca, e ligá-las exige outra regra; ficam para decisão do pesquisador.
- **Direito no preço mínimo com banda até 1 pp:** fica como preço observado (ONCO3 30/09/2025, IFCM3 31/12/2025, ONCO3 31/03/2024 e nove casos análogos do E10), fora de `sem_subscricoes_incertas`, como na v11.
- **Celesc 30/09/2013:** segue a série B3, com o JCP reinvestido no ex, que cai na própria saída. Pela convenção documental seria −2,84%.
- **Volume nas correções:** a unidade difere entre os temas (ações ou R$); só se exige volume positivo.

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
# evidências e verificações: data/audits/revisao_v11_1_20261004/evidencias (E16b, E17a, E17b, E17c, E19)
& $py data/audits/formacao_v11_1_20261004/preparar_formacao_v11_1.py
& $py -m marketdata.services.formation_panel data/audits/formacao_v11_1_20261004/formacao_v11_1_sem_correcoes.json
& $py data/audits/revisao_v11_1_20261004/retornos/montar_correcoes_v11_1.py
& $py -m marketdata.services.formation_panel data/audits/formacao_v11_1_20261004/formacao_v11_1.json
& $py data/audits/revisao_v11_1_20261004/alertas/montar_alertas_janela_v11_1.py
& $py data/audits/revisao_v11_1_20261004/alertas/montar_alertas_comparabilidade_v11_1.py
& $py data/audits/revisao_v11_1_20261004/hipoteses/montar_marcas_hipoteses.py
& $py data/audits/didatico_v11_1_20261004/gerar_config_v11_1.py
& $py -m marketdata.services.estimation_preparation examples/prepare_didactic_panel_v11_1.json
& $py data/audits/didatico_v11_1_20261004/trava_v11_1.py
& $py data/audits/didatico_v11_1_20261004/impacto_minimo_20.py
```

**Travas.** Com o código desta versão e sem as chaves novas, reproduzem todas as tabelas Parquet das saídas oficiais ([resultado](../../audits/revisao_v11_1_20261004/travas/resultado.json)):
- as formações v5 a v9, v11-a e v11, com e sem correções;
- as bases v4 a v9, v11-a e v11.

**Exceção: a formação intermediária v11-a sem correções.** A saída oficial foi gravada antes de a Atom/Fictor entrar nos candidatos e nas séries B3 (o sha256 dos insumos no manifesto é o anterior). A [conferência](../../audits/revisao_v11_1_20261004/travas/conferencia_v11a_sem_correcoes.json) mostra que toda diferença é da Fictor ou da proveniência do arquivo de séries; preços e retornos são iguais. A suíte de testes passa por inteiro (883 testes).

**Estimação descritiva.** Sobre a v11.1, o [script de estimação](../../audits/estimacao_v11_20261004/LEIA_ME.md) dá o mesmo quadro da v11: o ROA é positivo e significativo no MQO e no Fama-MacBeth e some com efeitos fixos de companhia; o R² fora da amostra é negativo em todos os modelos.
