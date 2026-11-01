# Manual das peculiaridades da CVM e da B3

O que os dados abertos não dizem sozinhos. Cada item traz o mecanismo, um caso real e como detectar. Os números são do acervo deste projeto.

## Versões dos documentos

**Os dados abertos guardam só a versão sobrevivente.** Nenhum dos 14.111 documentos do acervo tem mais de uma `filing_version`, e 2.378 (cerca de 17%) sobrevivem só como versão 2 ou maior. Point-in-time nos dados abertos quer dizer versão sobrevivente, não primeira versão.

- **Caso:** Cemig 2016. Os ITR de 1T a 3T foram reapresentados em 2017-04-29, e a DFP 2016 saiu em 2017-04-11. No corte da DFP, o acumulado de 9 meses "não existia", e o quarto trimestre ficava nulo.
- **Efeito:** explicava 345 dos 548 quartos trimestres nulos entre dois valores.
- **Como detectar:** `filing_date` de um ITR depois da DFP do mesmo ano, ou `filing_version >= 2`.
- **Saída:** o portal RAD guarda as versões originais. A v15 baixou 4.618 pacotes (cerca de 11 horas), e `version_selection.py` descartou 2.824 versões superadas até a primeira formação. As 283 versões RAD com escala trocada ficam fora.
- **Primeira versão errada:** a versão 1 pode ter erro de preenchimento que some em um dia. Na Smart Fit 2T26, a coluna consolidada repetiu a individual no trimestre, e a versão 2 saiu no dia seguinte. Um download só depois disso nunca vê a versão 1, e um download entre as duas guarda o erro, por isso a fila de curadoria precisa de detector.
- **Leitor do RAD:** há dois formatos, ENET até 2023 e XML desde 2024 (`sources/cvm/rad_versions.py`).

**Não existe histórico de cadastro nos arquivos correntes.** Nome, setor e situação são de hoje. Uma companhia aparece como massa falida em 2012, e o setor ignora mudanças de atividade.

**Não há ITR de 2010 nos dados abertos,** só DFP 2010. Ela serve de aquecimento no primeiro divulgado.

## Escopo: individual e consolidado

**Ausência de consolidado é hipótese, não fato.** O projeto trata a falta de consolidado como ausência de controladas apenas com o rótulo de herança de escopo (`scope_inherited`) e nunca rotula individual como consolidado. Ver [heranca_de_escopo.md](../pesquisa/heranca_de_escopo.md).

**Comparativo consolidado zerado na primeira consolidação.** Quando a companhia passa a consolidar, o arquivo traz zeros na coluna do ano anterior. Zero ali significa "não havia consolidado", não zero real.

- **Alcance:** 85 documentos de 29 companhias na varredura da v16, mais 184 linhas de 62 documentos em 22 companhias fora do bloco mecânico, tratadas na v17.
- **Caso:** Sabesp, `cfo_ttm` 7% acima em 1T24 e 23% acima em 2T24. Armac 1T22, receita TTM de 585 milhões contra 533 simulados.
- **Como detectar:** coluna comparativa toda zerada no consolidado, com individual preenchido no mesmo documento.
- **Saída:** o consolidado só usa o individual quando o PDF prova equivalência. Sem prova, NA. TIM DFP 2022 e Sendas DFP 2019 ficaram NA por isso.

**Saldo também pode vir zerado.** Rio Paranapanema, DFP 2023: ativo e PL consolidados zerados foram lidos como reais.

## Escala

**A unidade declarada pode estar errada, sobretudo em documentos antigos.** É a maior intervenção do projeto: 98.519 regras de escala, de um total de 132.411 no registro, mas concentradas em 54 documentos de 20 companhias, porque cada conta de cada documento é uma regra. O caso típico é a escala declarada como UNIDADE quando a própria companhia publica em milhares nos documentos vizinhos. A prova vem do documento: capital social por extenso no relatório, ou a conta 2.03.01 contra a nota. O erro aparece como salto perto de 1.000 vezes.

Springer 1T20 e IGB 2011 têm o mesmo defeito. A DFP 2010 da IGB não foi corrigida, e o TTM de 2011-03 a 2011-09 mistura escalas no painel.

**Quantidade de ações também erra.** Na v15.3 foram 127 meses de 11 companhias com erro de potência de 10. CSN Mineração 03/2026 tem 54,3 bilhões de ações contra 5,43. Há erros que não são potência de 10: classe fora da soma, ou quantidades fora por 11, 5 ou 3 vezes.

**Como detectar:** um teste de potência de 10 não basta. Foi por isso que os erros de valor de mercado da revisão geral passaram pelo portão. Compare com o trimestre vizinho e com a soma das classes.

## Fluxo de caixa

**O quarto trimestre derivado absorve reclassificações do ano inteiro.** Se a DFP reclassifica o DFC, o quarto trimestre calculado por diferença carrega a mudança, e os três TTM seguintes a contam em dobro.

- **Caso:** Magazine Luiza chega a 65,4% do ativo e Casas Bahia a 65,5%. Esses valores fixavam o limite de winsorização de 31/12/2025.
- **Como detectar:** compare a soma de quatro trimestres com o valor anual do mesmo documento.
- **Saída da v17:** três níveis. 32 linhas pela ponte do mesmo documento, 12 NA com marca e 23 como estão. A correção vive na base: o painel guarda o valor anterior.

**Quebras de apresentação do FCO** ficam com alerta de comparabilidade: Magazine Luiza, Casas Bahia, Allied, Vamos, JHSF e Whirlpool.

**O IFRS 16 quebra a comparação no ano da transição.** O alerta `transicao_ifrs16` é por mecanismo: `lease_regime` na referência diferente do de 12 meses antes. Vale para todas as companhias, 666 linhas da base na v12.1.

## Contas

**Ausente não vira zero.** A linha 7.01.03 da DVA aparece não nula em 2.518 células, e tratá-la como zero não recuperava nada. Zero por ausência só vale com rótulo de hipótese, em casos declarados (intangível do capex, arrendamento fora da dívida).

**Lucro atribuível não se inventa do lucro total.** A conta `2.03.09` (não controladores) entrou no painel na v17, depois da linhagem. Ela e `equity_controlling` herdam a data de `equity_total`.

**O TTM pode ter rotas que discordam.** A soma de quatro trimestres aceitos preenche 1.503 células com a marca `ttm_rotas_divergentes` ([consistencia_das_series.md](../pesquisa/consistencia_das_series.md)).

**Datas erradas na própria DFP.** Cinco falsos positivos de período irregular vieram de data de início digitada errada (Azevedo, Gafisa, Cosan Logística, Schulz, Jalles).

## Identidade e símbolos

**O `ticker` do painel não serve para consulta.** É nulo em 7.653 de 19.229 linhas. A leitura data cada símbolo pelo pregão do COTAHIST.

**Símbolo muda de dono.** RUMO3 foi da Rumo Logística até 2017, e AMBV3 existiu em duas companhias. Sem data, a resposta é erro de ambiguidade.

**Símbolo pode voltar.** CTAX3 deu lugar a LIQO3 em 2018 e voltou em 2025. Também há símbolo temporário: as ações ON da JSL negociaram como JSLG11 entre 2020-09 e 2020-11.

**Linha de direito usa o mesmo símbolo.** KLBN11 foi direito de debênture em 2013, antes de a unit existir (BDI 10 e 22 ficam fora da datação).

**Sucessão entre emissores precisa de prova de relação de troca.** Sem cadastro, 27 betas e 14 momentos ficavam nulos. Pares da v17: TIMS3←TIMP3, AESB3←TIET, SRNA3←OMGE3, AURE3←CESP3, SMLS3←SMLE3.

**ON sem negociação pode ser avaliada pelo preço da PN.** Gol (35), Azul (75) e Track & Field (10) têm razão de direitos econômicos. O valor da ON é dividido por ela, por escolha metodológica, com cenário de comparação.

## Preços e retornos

**Adjusted Close não é retorno total auditado.** Não há custos de transação. Omissões do Yahoo foram comparadas com a B3, e há janelas corrigidas ou suspensas com evidência.

**Presença se conta por negócio da B3,** não por barra do Yahoo. A v15 trocou a contagem, depois de 13 linhas falsas de ausência de negócio na v11.

**Preço de classe fina faz o valor de mercado saltar** (HETA4, EMAE4): 35 linhas na base.

**Companhia saindo da bolsa tem momento nulo com mais frequência:** 12,9% das linhas B3 contra 2,1% das Yahoo.

**A API de eventos da B3 tem lacunas:** os dividendos da JBS não estão lá. Na v15, 31 eventos foram documentados pelos avisos do IPE.

**O IPE é a fonte de prova:** comunicados e fatos relevantes sustentam sucessão, relação de troca e evento. A conversão RUMO3→RAIL3 foi provada por ele.

## Datas de conhecimento

**Uma célula pode ser conhecida depois do demonstrativo.** Ela depende dos documentos que a compõem. A tabela `conhecimento_celulas_v17.parquet` tem 1.888 células assim, das quais 26 não estavam em `result_available_from`.

**`selection_knowledge_date` difere de `knowledge_date` em 687 linhas,** embora o dicionário selado diga que são iguais. A janela de mercado pode terminar anos depois do demonstrativo.
