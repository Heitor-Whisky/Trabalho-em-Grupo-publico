# Empréstimo lançado em "Outras obrigações" (23/12/2026)

O balanço padronizado da CVM tem contas próprias para a dívida: 2.01.04 no curto prazo e 2.02.01 no longo. É só delas que a base lê empréstimos, financiamentos e debêntures. Algumas companhias criam a linha da dívida em "Outras obrigações" (2.01.05.02 e 2.02.02.02) ou em "Outras provisões" (2.01.06.02 e 2.02.04.02), e a base perde o valor. Achado da revisão do PR 172.

**Decisão do pesquisador (23/12/2026 22:59 UTC): "Somar, sem partes relacionadas".** A leitura está ligada no dicionário da rodada6. A v17 não muda.

```
python versionado/audits/divida_outras_obrigacoes_20261223/medir.py <pasta dos zips de DFP e ITR dos dados abertos da CVM>
python versionado/audits/divida_outras_obrigacoes_20261223/montar_chave.py --gravar
```

## Medição na base da v17

- `linhas.csv`: 485 linhas de 26 companhias. Em 282 falta o equivalente a 5% do ativo ou mais.
- Em 56 linhas a base diz dívida zero: Allos (24), Livetech (18), Aliansce (13) e Nexpe (1).
- As maiores faltas parciais são da PDG (mediana de 45% do ativo, 51 linhas), da Lupatech (32%, 16 linhas, nove delas do bônus perpétuo), da General Shopping (19%, 33 linhas), da Braskem (16%, 35 linhas) e da Fertilizantes Heringer (15%, 26 linhas).
- **"Saques cambiais" da Taurus** (37 linhas, mediana de 5% do ativo, até 21% em 03/2016). É adiantamento de contrato de câmbio: o banco antecipa em reais a exportação, e a companhia paga em dólar com juros (5,5% a 9,8% ao ano). A nota o mostra na tabela de empréstimos. O nome entrou em 24/12/2026, achado na revisão do PR 179.
- **"Antecipação de créditos imobiliários" da Taurus (14 linhas, 2011 a 2015), da ALL/Rumo (14 linhas, até 4% do ativo) e da Cosan Logística (06/2015).** É um CRI: a companhia passa a uma securitizadora os aluguéis de um imóvel, recebe à vista e paga as prestações com juros. Na Taurus, os aluguéis são os que ela mesma paga. Na ALL, os títulos rendem 12,38% ao ano e CDI + 2,6%, e em 2017 o longo prazo da mesma dívida já se chama "Certificado de recebíveis imobiliários", nome que já contava. O nome entrou em 24/12/2026, para todas as companhias. Em três balanços de 2012 a ALL escreveu "créditos mobiliários", e a Taurus, em 03/2012, "Anteciapação"; a Cosan Logística escreve no singular, "Antecipação de crédito imobiliário" (R$ 320 milhões em 06/2015, balanço que a base não tem e a rodada lê). As três formas contam.
- 67 linhas são só juros a pagar (Energisa e Rede), de 0,1% a 1,2% do ativo. Em 2011 a Energisa escreveu "Encargos e dívidas" em três balanços que a base não tem, e a Equatorial, "Encargo das dívidas" em um: também contam.
- A medição usa a última versão de cada documento. A base usa a versão conhecida na data, então a contagem da rodada pode mudar um pouco.

## O que a leitura faz

Chave `debt_in_other_obligations` do dicionário (marketdata/analytics/balance_evidence.py). Ela soma à dívida do mesmo prazo a linha cujo nome é de empréstimo, financiamento ou título de dívida, com os nomes de `politica.json`. A linha com o mesmo valor de uma conta da dívida é repetição e não entra, nem o detalhe dela. Se as linhas não cabem na conta que as contém, nada muda.

As parcelas (`loans_*`, `debentures_*` e o arrendamento dentro da dívida) ficam como estão. **Nessas linhas elas deixam de somar a dívida total.**

## O que fica fora

- **Partes relacionadas:** empréstimo de controlador, sócio, coligada ou outra empresa do grupo, e mútuo.
- **Outras contas:** arrendamento, derivativo e hedge, garantia, fornecedor, compra de ativos, tributo e parcelamento.
- **Recebíveis vendidos e risco sacado**, que têm outra natureza e regra própria (decisões do pesquisador, 23/12/2026 23:30 UTC). Recebível vendido: "Somar só com a nota lida", ou seja, só quando a nota mostra que a companhia ainda deve; as notas foram lidas em 24/12/2026 e a soma está em [divida_pela_nota](../divida_pela_nota_20261224/LEIA_ME.md). Risco sacado: "Fora da dívida, em coluna própria" ([risco_sacado](../risco_sacado_20261223/LEIA_ME.md)). A lista está em `fora_recebiveis_e_risco_sacado.csv`: cotas de FIDC, cessão e antecipação de recebíveis (521 linhas, 38 companhias, 142 com 5% do ativo ou mais; inclui as "Operações Financeiras" da Padtec, que pela nota 17 de 2023 são vendor e forfait com coobrigação) e risco sacado e forfait (275 linhas, 18 companhias, 44 com 5% ou mais).
- **PESA e securitizados da Pomifrutas**, que a companhia mostra em nota própria, líquidos dos títulos do Tesouro.
- **Debêntures participativas da Vale.** Pagam parte da receita das minas e ficam a valor justo.
- **Compulsório da Eletrobras** (cerca de 0,3% do ativo). É a devolução de um empréstimo cobrado por lei na conta de luz, e não uma captação da companhia.
- **"Credores por financiamento" da Oceanpact.** Pela nota 19.3, é a compra de embarcação e de bens a prazo, paga ao vendedor: compra de ativos.
- **"Dívidas com e sem direito de regresso" da Embraer** (cerca de 3% do ativo). São aviões e recebíveis financiados por bancos, com garantia da Embraer. Seguem a decisão dos recebíveis vendidos, e somam pela nota lida desde 24/12/2026 ([divida_pela_nota](../divida_pela_nota_20261224/LEIA_ME.md)).
- **O que o banco ou a financeira do próprio grupo deve** (`fora_banco_do_grupo.csv`). Decisão do pesquisador (23/12/2026 23:31 UTC): "Somar só o que paga juros". Entra só o valor que a nota separa em cada data; onde ela não separa, nada se estima, e a dívida fica sem a parcela. As letras financeiras do Banco CSF entraram em 24/12/2026 ([divida_pela_nota](../divida_pela_nota_20261224/LEIA_ME.md)); a Randon fica fora, porque nenhuma nota de 2018 a 2025 diz a taxa. São três coisas diferentes:
  - Captação a juros. A conta de cartões do Carrefour inclui letras financeiras do Banco CSF. A Randon soma "Captação de recursos de terceiros" à sua dívida líquida, mas a nota de 09/2022 não diz a taxa nem o credor. Os depósitos interfinanceiros do Magazine Luiza (2011 e 2012) são da Luizacred junto ao Itaú, seu sócio: parte relacionada.
  - Compras no cartão que o banco ainda vai repassar às lojas: Riachuelo, Renner e Magazine Luiza. Parecem mais conta a pagar a fornecedor.
  - Saldo de conta digital de clientes: CSU.

  Na Riachuelo, a captação da financeira já está em empréstimos (632 de 908 milhões em 12/2018), e portanto na dívida da base.
- **"Créditos conversíveis em ações" da Saraiva** (3% a 25% do ativo, 4 balanços de 2022 e 2023). Pela nota 32 da DFP de 2022, são credores da recuperação judicial (fornecedores e honorários) que optaram por receber em ações. Não é empréstimo a juros.
- **Provisão para debêntures da Sansuy e ajuste a valor justo de debêntures da Eneva.** Pelo nome, não são o saldo de um empréstimo. As notas dessas duas não foram lidas.
- **Linha de nome errado** (`excecoes.csv`, com documento e data). São duas companhias:
  - Time For Fun: a conta "Empréstimos, financiamentos e debêntures" do consolidado é um derivativo. O balanço individual do mesmo documento traz a mesma conta e o mesmo valor como "Instrumentos Financeiros Derivativos". O programa procura outros casos assim em todas as companhias e não acha nenhum.
  - JHSF, 09/2012: a conta "Cédulas de Crédito Imobiliário" é "Débitos diversos" na nota 17.

A exceção vale só na data lida. A cada safra, rode `medir.py`. Ele avisa se surgir um nome desmentido pelo balanço individual e lista os nomes que contam em linhas abaixo de 0,1% do ativo, que ficam fora de `linhas.csv` e que o motor também soma.

## Notas lidas

`notas_lidas.csv` traz 44 documentos. As 26 companhias da medição têm prova:

- 24 pela nota ou pelo comentário do próprio documento. O CRI da Rumo (2015 e 2016) é o da nota da Cosan Logística, que a controla.
- Azul: o balanço individual do mesmo documento põe o mesmo valor em 2.02.01.02 (Debêntures), nas cinco datas.
- Multiplan: o ITR de 09/2012 passa os mesmos R$ 300 milhões, com o comparativo de 12/2011, para 2.02.01.02 (Debêntures).

Dois casos pedem atenção:

- **Minerva (14 linhas, 3% do ativo):** são debêntures que viram ações obrigatoriamente. A CVM mandou pô-las no passivo, mas a companhia as deixa fora da dívida que divulga. Pela regra do nome, elas entram.
- **OGX (só no balanço individual):** são mútuos com empresas do grupo, fora da regra.

## O que falta

Provar no PC, com a chave sozinha, que só mudam a dívida e o que se calcula dela, nas companhias de `linhas.csv` ([roteiro da fase F](../../../docs/pesquisa/FASE_F_RODADA_INTEIRA.md)).
