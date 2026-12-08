# Triagem dos saltos de capitalização entre 20% e 50% (08/12/2026)

Achado A4 do estresse de 08/12/2026 (pendência 0p): 320 pares de formações vizinhas da mesma companhia e do mesmo papel em que o valor de mercado
muda de 20% a 50% além do retorno da janela, sem evento societário, sem erro provado nas pontas e sem marca de capitalização corrigida. Só leitura
sobre a base v17 e a capitalização da v17; nada em `data/live` muda aqui.

## Como cada par foi decomposto

O estresse mediu `xQ = (VM_F / VM_F0) / (1 + retorno_F0)`. Esse número junta três coisas diferentes, e a triagem separa cada uma, com a mesma regra
para todas as companhias (`triar.py`):

- **quantidade**: o valor de F sobre o valor que F teria com as quantidades de F0 (o documento mudou o número de ações);
- **composição**: com duas classes, quanto o preço do conjunto andou diferente do preço da classe que dá o retorno;
- **preço contra retorno**: o preço bruto de fim de mês da classe do retorno contra o retorno da janela. O retorno é total (inclui proventos) e a
  janela começa no pregão seguinte à formação; o valor de mercado usa o fechamento do último pregão do mês. Esse fator foi aberto em proventos
  em dinheiro da B3 com data ex na janela, eventos em ações e diferença de datas (série ajustada do Yahoo).

Nos pares de quantidade, a série mensal da quantidade mostra se o degrau fica (emissão real), se vai e volta (documento suspeito) ou se há
vários degraus seguidos.

## Resultado (`resumo.csv`, `pares_triados.csv`)

| Veredito | Pares | Cias | Leitura |
|---|---:|---:|---|
| classes_com_precos_divergentes_classe_iliquida | 77 | 35 | ON e PN negociadas nos dois meses, mas a classe pouco líquida tem negócios esparsos a preços distantes da outra (Telebras ON 63 → 156,50 → 99,50; Sanepar ON 8,01 → 16,77). Valor observado, não erro; ver decisão 1. |
| emissao_ou_evento_real_documentado | 64 | 51 | Degrau persistente da quantidade, documento novo com data de referência depois de F0 (follow-ons, incorporações, conversões). Correto. |
| retorno_total_inclui_proventos | 31 | 25 | Proventos com data ex na janela explicam a diferença (dezembro de 2025: JSL 25%, São Carlos 26%, Guararapes, Grendene, antes da tributação de dividendos). Não é capitalização. |
| janela_do_retorno_comeca_no_pregao_seguinte | 27 | 21 | O retorno começa no fechamento do pregão seguinte à formação; em papéis voláteis um dia muda 10% a 45% (Gafisa 30/09 → 01/10/2021: 384 → 414). Não é capitalização. |
| aumento_ja_existia_em_F0_documento_entregue_depois | 27 | 26 | O ITR com data de referência igual a F0 já traz a quantidade nova; o valor de mercado de F0 usou a quantidade antiga até a entrega do ITR (Rumo, Lojas Americanas e Santos Brasil 09/2020, Localiza 06/2022, CVC, Iguatemi...). Ver decisão 2. |
| classe_sem_negocio_alterna_preco_proprio_e_da_mais_liquida | 26 | 8 | A classe pouco líquida vale pelo próprio preço no mês em que negocia e pelo preço da mais líquida no mês sem negócio (Metisa ON 35 contra PN 18, nove pares; Pettenati, Eucatex, Emae). Ver decisão 1. |
| varios_eventos_seguidos | 21 | 20 | Cadeias de emissões, grupamentos e reorganizações (Cosan 2021, Azul 2025, Sequoia, Saraiva). Conferidas pela série; Cosan 03/2021 tem quantidade fracionária do fluxo de incorporação (499,9 mi contra 466,7 mi do documento, 7%). |
| retorno_diferente_do_preco_conferir_cotahist | 16 | 14 | Série de retorno da B3 sem Yahoo para abrir o fator (OGX, CCX, Gol 2025, Brisanet 12/2024, Smiles 09/2014...). Pede a COTAHIST diária, no computador. |
| unit_ou_classe_do_retorno_sem_preco_proprio | 13 | 8 | O retorno é da unit e as classes da companhia estão sem negócio (Via Varejo 2014-15, Renova 2015, Contax, Energisa, Alupar). Ver decisão 1. |
| erro_provavel_documento_no_rad | 8 | 5 | Quantidade vai e volta entre documentos: Grendene DFP 2019 (tesouraria 370 mi), BR Properties ITR 2T17 (297 mi entre 407 mi), Brookfield ITR 3T12 (439 mi entre 570 mi), Movida FRE 05/2020 (261,7 mi entre 297 mi), Suzano FRE 05/2026 (983,9 mi entre 1.235 mi). Ler os documentos no RAD. |
| papel_sem_negocio_ou_de_centavos | 5 | 4 | Preço igual nos dois fins de mês (Tec Toy, Minupar, OSX, Recrusul). Tique de papel de centavos. |
| fatores_pequenos_somados | 3 | 3 | Nenhum fator passa de 10% sozinho. |
| erro_tesouraria_escala_conferido | 2 | 1 | Grupo Casas Bahia 09/2021 e 12/2021: ver abaixo. |

## Achado novo: tesouraria em unidades lida como milhares (`tesouraria_escala.py`)

Algumas companhias informam, no mesmo formulário, o capital em milhares e a tesouraria em unidades. O motor multiplica as duas por 1.000 e tira da
quantidade em circulação ações que não existem. Grupo Casas Bahia, ITR 2T21: 1.597.354 mil ações e 300.000 em tesouraria, contra 300 nos ITR
vizinhos; o valor de mercado de setembro de 2021 caiu 19%. A busca na capitalização inteira (tesouraria acima de 5% das emitidas e cerca de 1.000
vezes a do documento vizinho) acha 16 documentos (23 linhas de classe) de 8 companhias:

- **Conferidos no CSV da CVM** (safra 20261207, lida no computador em 08/12/2026): Grupo Casas Bahia ITR 2T21; Gafisa ITR 3T24, DFP 2024 (32.913
  contra 33) e DFP 2025 (1.646 contra 2). As 11 linhas mensais estão em `erro_provado_proposto.csv`, no formato do registro, para entrar em
  `data/live/capitalizacao/erro_provado.csv` com a aprovação do pesquisador.
- **Prováveis, documento anterior a 2020** (as safras só têm composição do capital desde 2020): Grendene DFP 2019 (e o ITR 3T19, que a busca não pega porque o vizinho anterior também difere), T4F ITR 2T17, TAM ITR 1T12.
- **Ambíguos**: Wetzel (107 e 217 mil em tesouraria nos ITR e DFP de 2020-21, contra 107 e 217 no FRE), Nexpe ITR 3T22 (todo em unidades) e o FRE
  12/2025 da 027910.

## Alternativa medida e descartada (`medir_classe_estimada.py`)

736 formações da base (50 companhias, 481 em complete_mercado) têm uma classe sem negócio no mês; ela pesa, na mediana, 36% do valor de mercado.
Valer pelo último preço próprio dos 12 meses anteriores não resolve: 570 dessas formações não têm negócio da classe em 12 meses, e nas demais o valor
mudaria mais de 20% em 115.

## O que fica para o computador depois do RAD

1. Ler no RAD: Grendene DFP 2019 (90940) e ITR 3T19 (88803), BR Properties FRE 66050 e ITR 2T17 (67593), Brookfield ITR 3T12 (22495), Movida FRE
   93574, Suzano FRE 157605, T4F ITR 2T17 (67652), TAM ITR 1T12 (17420).
2. Para os 27 pares de aumento anterior a F0: a data da homologação do aumento (ata ou anúncio de encerramento no IPE) contra a data do valor de mercado.
3. COTAHIST diária dos 16 pares de retorno diferente do preço, para separar erro de retorno de negócio isolado.
4. Liquidez mensal de cada classe (COTAHIST), para medir a regra da decisão 1.

## Entradas

- `entrada_pares_estresse.csv`: cópia de `capitalizacao_faixa_20a50pct_sem_explicacao.csv` do estresse (sha256 conferido em `triar.py`).
- Base v17, capitalização da v17 (`data/research/ff3_capitalizacao_v17_20261030`), eventos da B3 (`data/research/eventos_b3_20261126`) e preços do
  Yahoo (`data/research/precos_yahoo_20261126`), todos versionados.

## Decisões do pesquisador

- 08/12/2026 12:48 UTC, classe sem negócio no mês: **sempre pela mais líquida.** Classe abaixo de uma liquidez mínima no mês vale pelo preço da classe mais líquida (ou da unit, quando a unit negocia). O limite de liquidez será medido no PC com a COTAHIST antes de codificar.
- 08/12/2026 12:48 UTC, aumento de capital antes da formação com documento periódico depois: **entra na data do anúncio (IPE).** A quantidade nova vale a partir da entrega à CVM da ata ou do anúncio de encerramento, se a entrega for até a formação. Depende dos IPE baixados do RAD (27 pares).
