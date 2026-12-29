# Dívida que só a nota explicativa mostra (24/12/2026)

Duas contas de "Outras obrigações" podem ser dívida sem dizer isso no nome. A nota explicativa resolve. A v17 não muda; a chave `debt_by_note` está ligada no dicionário da rodada6.

- **Recebível vendido.** A companhia vende a um banco ou a um fundo o que os clientes lhe devem. Se ela ainda paga quando o cliente não paga, tomou um empréstimo garantido pelos clientes. **Decisão do pesquisador (23/12/2026 23:30 UTC): "Somar só com a nota lida"**, ou seja, quando a nota mostra que a companhia ainda responde pelo pagamento.
- **Banco do próprio grupo.** Numa conta de cartões convivem a captação a juros e o repasse às lojas. **Decisão do pesquisador (23/12/2026 23:31 UTC): "Somar só o que paga juros".**

```
python versionado/audits/divida_pela_nota_20261224/medir.py <pasta dos zips de DFP e ITR dos dados abertos da CVM>
python versionado/audits/divida_pela_nota_20261224/montar_chave.py --gravar
```

## Medição na base da v17

`linhas.csv`: **490 linhas de 29 companhias.** Em 125 a soma passa de 5% do ativo. Em nove a base dizia dívida zero (Emae, CR2 e Enjoei). As que mais mudam, pela mediana do ativo: Quero-Quero (23%), Padtec (19%), TOTVS (18%), Cedro (16%), AgroGalaxy (12%) e MRV (10%). A Dotz chega a 40% em 03/2026.

A medição lê a última versão de cada documento, e a base usa a conhecida na data. O ensaio do motor achou a diferença em quatro linhas da MRV: em 12/2021 e 03/2022 só a versão 2 abre a conta "Passivo de cessão", e em 06 e 09/2022 as versões 1 trazem valor menor. Nas DFPs de 2024 e 2025 da Padtec, o arquivo da CVM diz "unidade" para números em milhares. A coluna `soma` repete o erro; `soma_pct` e o motor estão certos.

## Quando a nota mostra que a companhia ainda responde

`leituras.csv` traz 341 leituras, com o número do RAD, a versão e o sha256 do arquivo da companhia. A resposta é `sim` com qualquer uma destas provas, iguais para todas:

1. A nota fala em coobrigação, direito de regresso contra a companhia ou obrigação de recompra (PDG, Viver, Gafisa, RNI até 2015, CR2 até 2020, AVLL, Veste, Padtec, Cedro, Enjoei).
2. A companhia não baixou o recebível do ativo porque reteve os riscos (MRV, Direcional, Tenda, Even, AgroGalaxy, Embraer, Moura Dubeux), ou garante ao fundo a rentabilidade mínima (Gerdau e Metalúrgica Gerdau).
3. O fundo está no balanço da companhia, e o que aparece no passivo são as cotas de terceiros, com prioridade sobre as dela (Quero-Quero, Dotz, Natura, Casas Bahia, Sequoia, CESP, Emae, TOTVS).

4. O cliente já pagou à companhia um título que ela tinha vendido ao banco (Priner, 12/2022 a 06/2023). O dinheiro está com ela e é devido ao banco, com juros, qualquer que seja o cliente.

**O que o fundo comprou separa este cartão do risco sacado.** Fundo consolidado que comprou o que os clientes devem à companhia: é dívida, pela prova 3. Fundo que comprou o que a companhia deve ao fornecedor (RD Saúde, Ecorodovias): é risco sacado, fora da dívida.

A resposta `nao` pede uma frase contrária: caráter definitivo, sem coobrigação ou sem regresso. Sem nenhuma das duas, a resposta é `indefinido`.

**O período** vai da primeira à última leitura `sim` seguida. A nota de uma DFP vale para os trimestres do mesmo exercício; a de um ITR, só para a data dele. O valor somado é sempre o do balanço da própria data; só a classificação dos trimestres pode vir da DFP do mesmo ano. Todo ano com linha tem leitura, e um teste confere isso.

Leituras em que a prova é menos direta:

- **Embraer, 2010 a 2021 (39 linhas, 3% a 5% do ativo até 2018 e cerca de 0,2% depois).** Um banco financia o avião para uma empresa que a Embraer consolida, e ela dá garantias ao banco. A conta se chama "Dívidas com e sem direito de regresso", e entra inteira. O motivo é a definição da nota de 2011: "sem direito de regresso" quer dizer que *parte* do risco fica com o banco, e não que a Embraer está livre. Nas duas partes ela mantém a conta a receber no ativo. A parte chamada "sem regresso" vai de 3% a 14% da conta até 2018 (no máximo 0,7% do ativo) e a cerca de 40% em 2019, quando a conta inteira é 0,2%. Desde 2020 a nota não traz o quadro. A prova é a conta a receber vinculada, com o mesmo valor no ativo, e a nota de 2019, que diz que a exposição vai até 2025.
- **PDG, 06 e 09/2026.** A nota mantém "Coobrigação a pagar" no quadro da dívida bruta, mas a frase do regresso só está na DFP de 2025.
- **Tenda, 2024 a 2026.** A frase de que os títulos não foram baixados está nas notas de 2023. As seguintes repetem o quadro das mesmas operações, com "volume de créditos retidos" e taxa de CDI + 2% a 5,5%.
- **RNI, 2016 a 09/2018.** A prova é a própria conta "Clientes coobrigação", com o mesmo valor no ativo e no passivo. As carteiras vendidas em 2017 são sem coobrigação e não estão nessa conta. Em 2018 a conta fica em R$ 377 mil até setembro, nos dois lados, e some em dezembro.
- **Even, 2016 e 03/2017.** O ITR de 03/2017 diz que o saldo que resta foi para "Demais contas a pagar", com os riscos ainda retidos.
- **CR2, 2022 e 2023.** O quadro mantém "Cessão de créditos imobiliários", mas a nota não fala mais dela: `indefinido`.
- **Gafisa, 2012 e 2013.** A nota diz que só fica no balanço a carteira cedida com regresso; a sem regresso é baixada.
- **Gerdau, 12/2020.** O curto prazo está escrito "Obrigações com FIIDC" (945 milhões), e a expressão da conta aceita as duas grafias.
- **Dotz, 2025.** O ITR de 06/2025 diz que a companhia tem todas as cotas subordinadas, as primeiras a absorver perdas; a ordem de pagamento das cotas está na nota de 03/2026.

## Letras financeiras do Banco CSF (Carrefour)

`letras_carrefour.csv`: 30 datas, de 06/2018 a 09/2025. O banco emite letras financeiras a juros e as lança em "Operação com cartão de crédito", junto do que repassa às lojas.

- **O valor é o principal em circulação, pelo que se sabia na data.** De 03/2023 em diante, é o total do quadro da nota. Antes, a nota lista cada emissão com valor e vencimento, e o total sai da soma. As duas contas se encontram: 1.913 em 12/2022 mais 330 emitidos no trimestre são os 2.243 do quadro de 03/2023.
- **Sai a parte que já está em empréstimos:** as letras que financiaram a compra da exclusividade do cartão Atacadão (de 396 milhões em 12/2018 a zero em 12/2023).
- **O prazo** vem do vencimento de cada emissão. Quando a nota só dá o ano, vale a data em que a letra some dos quadros seguintes: por isso a divisão entre curto e longo prazo usa documento posterior. Em 03 e 06/2025, sem quadro posterior, o prazo segue os 24 meses que as anteriores duraram. O total não usa documento posterior.
- **Em 06 e 09/2021 o total é um piso mais baixo.** Os ITRs dessas datas não contam os 400 e os 600 milhões emitidos de maio a setembro, que só aparecem na DFP de 2021. Eles entram em 12/2021, e por isso a série sobe de 584 para 1.145 milhões.
- **Fica de fora:** o juro acumulado, que a nota não separa; 114 milhões emitidos em 12/2021 com vencimento em 2022, nas três datas de 2022 em que não se sabe se já venceram; e o que a nota não abre, como depósitos de outros bancos. O valor é um piso.
- Em 06/2019 o balanço não abre a conta de cartões no longo prazo, e os 32 milhões desse prazo não entram.

## O que fica fora

`fora.csv` lista as 172 linhas da base com conta de recebível vendido que não somam:

- **A nota diz que a companhia não responde (100 linhas, 7 companhias):** Eneva, Movida, Vamos, Simpar, JSL, Localiza e Taurus até 2013.
- **A nota não diz (52 linhas, 7 companhias):** Taurus desde 2014, RNI desde 2022 (o relatório de 2022 fala em "True Sale", "eliminando risco de inadimplência", e a nota não diz por que o valor fica no passivo), Oi, Plano & Plano, 3R, Technos e Vibra (2019: cessão ao fundo da Petrobras, até 0,1% do ativo; o relatório a põe na dívida bruta, mas não diz quem responde).
- **É risco sacado (20 linhas, 3 companhias):** Hypera, SLC e o fundo da BIG no Carrefour. Ver [risco_sacado](../risco_sacado_20261223/LEIA_ME.md).

**RNI de 09/2025 a 09/2026 (lida em 25/12/2026).** Os cinco documentos que faltavam dizem o mesmo que os anteriores: a venda é pró-soluto, a companhia segue administrando os recebíveis e por isso constituiu um passivo financeiro, com juros provisionados. A nota não fala em coobrigação, regresso nem recompra dessa venda. "Pró-soluto" indica que o risco saiu; o passivo com juros indica o contrário; a nota não resolve. O "sem coobrigação" que aparece em três delas é de outra operação, a cessão de R$ 75.400 mil de março de 2024. Segue como `indefinido` e não soma.

**A Taurus mudou de lado.** O cartão a citava como quem já põe a venda de recebíveis na nota de empréstimos. Ela põe, com taxa, mas a nota de 2012 diz que é "mesmo sem haver direito de regresso", a pedido dos debenturistas. Pela regra escolhida, fica fora (até 9,9% do ativo, em 2013).

**Randon** ("Captação de recursos de terceiros", até 6% do ativo) soma a conta à sua dívida líquida, mas nenhuma nota de 2018 a 2025 diz a taxa. Fica fora. **Saraiva** ("Créditos conversíveis em ações") são credores da recuperação judicial que vão receber em ações: não é empréstimo.

## Contas parecidas que ninguém leu

`sem_leitura.csv` sai da mesma medição. Ele procura, no passivo de todas as companhias da base, nomes de recebível vendido, cota de fundo e antecipação que nenhuma chave lê e que `fora.csv` não lista. Na base, restam só três linhas da Pomifrutas ("Financiamentos Securitizados"), já decidida em [divida_outras_obrigacoes](../divida_outras_obrigacoes_20261223/LEIA_ME.md).

A medição olha também os balanços que a base da v17 não tem e a rodada lê (linhas sem `formation_date`), sejam de antes, do meio ou de depois dela. A primeira versão só olhava os de depois, e a revisão achou 102 balanços de 17 companhias com conta sem leitura. As notas lidas no Drive resolveram a maior parte: Cedro 2015 a 2019, CESP 2010 a 06/2011, PDG 2010 e 2011, Enjoei e AVLL 2019 e 2020, Quero-Quero 2019, CR2 2018 e 2019, RNI 2010 e 2017, e Embraer, Emae, Even e Viver em 2010. Todas somam. As que restam estão abaixo.

A medição mostra ainda na tela as contas não lidas de nome quase igual ao de uma conta lida da mesma companhia. Assim apareceram os erros de digitação já aceitos: "Obrigações com FIIDC" (Gerdau), "Diretitos Creditórios" (CESP, 06/2011), "Anteciapação de Créditos Imobiliários" (Taurus, 03/2012), "Floor Pan" (JSL, 09/2012) e "Encargos e dívidas" (Energisa, 2011). Os nomes que ela ainda mostra são de fornecedores comuns ou da recuperação judicial.

As que estavam aqui e a nota mostrou serem outra coisa foram para a regra certa:

- **"Antecipação de créditos imobiliários" (Taurus, ALL/Rumo e Cosan Logística)** é um CRI, título de dívida. Soma pelo nome, em [divida_outras_obrigacoes](../divida_outras_obrigacoes_20261223/LEIA_ME.md).
- **"Fornecedores - FIDC" e "Passivos com cotistas seniores" (RD Saúde e Ecorodovias)** são risco sacado: o fundo paga o fornecedor, e a companhia paga o fundo. Ficam fora da dívida, em [risco_sacado](../risco_sacado_20261223/LEIA_ME.md).

## Lidas em 24/12/2026, depois da primeira versão

O PC baixou os 12 documentos que faltavam e mais dois da Enjoei. Os 14 confirmam:

- **Cedro, 2024 a 03/2026** (2% a 8% do ativo). A mesma frase das outras notas: o fundo pode pedir a recompra, e os riscos não foram transferidos. Já somava pela regra do período.
- **AgroGalaxy, 2020** (12% do ativo em 03/2020 e 6% em 12/2020). A companhia mantém no ativo as duplicatas cedidas e fica com as cotas subordinadas do CRA, que absorvem as primeiras perdas. A nota diz que não conta essa obrigação na dívida líquida, porque os clientes a pagam. A regra escolhida olha quem responde se o cliente não pagar, e aí é a companhia.
- **Natura, 12/2024, e Natura &Co, 03 e 06/2025** (1% a 2%). Cotas sêniores de terceiros num fundo consolidado, a CDI + 1,35%. A própria nota diz que elas compõem a dívida bruta.
- **Gerdau e Metalúrgica Gerdau, 06/2021 a 03/2022** (até 0,1%). A rentabilidade mínima ao fundo continua. São as oito linhas novas da base.
- **CR2, 2020** (até 0,05%). A cessão segue com coobrigação.
- **Enjoei, 03 e 06/2021.** O direito de regresso continua; já somava pela regra do período.

A AVLL de 12/2020 não precisa de leitura: a nota do ITR de 03/2021 traz a coluna de 31/12/2020 (R$ 91.412 mil no curto prazo e R$ 153.523 mil no longo), com a totalidade dos créditos cedidos coobrigada.

## Falta ler

`ler_antes_da_rodada.csv`: a CR2 de 03 e 06/2021, R$ 16 mil e R$ 9 mil (0,01% do ativo). Sem a nota, não somam. Não vale segurar a rodada por elas. As notas da CR2 de 06 e 09/2026 não falam mais da cessão, e a conta (até 0,2% do ativo) fica fora.
