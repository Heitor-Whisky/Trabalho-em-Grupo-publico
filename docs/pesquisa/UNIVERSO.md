# Universo de companhias

A seleção da atualização viva, desde 03/11/2026, é `versionado/research/round20/selecao_20261103.parquet`, com 430 companhias: as 429 da v16 e da v17 mais a sucessora da Brisanet (BR_CVM_027693), pela regra D1 (`versionado/research/round20/montar_universo_20261103.py`). A v17 continua lendo a anterior. A seleção da v16 e da v17 é `versionado/research/round19/selecao_v16.parquet`, com 429 companhias, lida pela rodada contábil da v16: são as 428
da `versionado/research/round17/selecao_v12.parquet`, lida pelas rodadas da v14.1 à v15.1, mais a Rumo Logística (BR_CVM_023450), com o
script `versionado/research/round19/montar_universo_v16.py`. O universo de onde ela sai, com a decisão de cada companhia, é `versionado/research/round17/universo_v12.parquet` (429 companhias:
as 428 e a única que fica excluída). Ausência de um indicador, de um escopo ou de um retorno numa data **não** tira a companhia do
universo.

## Referência externa

- **Fonte:** `Base_Referencia_B3_CVM_2011_2025_revisada.xlsx`, aba Empresas, na raiz do projeto. A cópia congelada está em
  `data/research/round5/companies_reference.parquet`, com 486 emissores. A referência vigente,
  `versionado/research/round17/companies_reference_v12.parquet`, é a mesma com os registros das antecessoras de identidade própria (D1,
  abaixo), montados no molde da linha da sucessora, sem editar a planilha.
- **Escopo da referência:** emissores com ações ON, PN ou Units no mercado à vista da B3 observados entre 2011 e 2025. Não equivale
  a todas as companhias da B3.
- **Classificação setorial:** o setor de atividade declarado à CVM no formulário cadastral (`setor_atividade_cvm`). Não se usa a
  classificação setorial da B3.

## Regra de inclusão

Entram os emissores brasileiros não financeiros da referência, com identidade CVM/CNPJ confirmada e negociação no lote padrão de
bolsa. **Não há requisito de anos mínimos de ITR e DFP**: exigir 5 anos de documentos no período inteiro olhava para o futuro. O
histórico mínimo fica na base didática, contado só com informação passada e usado nos cenários de maturação (ver
[o desenho da estimação](ADEQUACAO_BASE_MESTRADO.md)).

**Exclusões da referência** (coluna `motivo_exclusao`):

| Motivo | Regra vigente |
|---|---|
| Setor financeiro ou atividade financeira regulada | excluído |
| Infraestrutura de mercado financeiro (B3 S.A.) | excluído |
| Adquirência e processamento de pagamentos (Redecard) | excluído |
| Emissor estrangeiro | excluído |
| Sem ITR ou DFP identificado entre 2011 e 2024 | excluído |
| Pendente: arquivos de ITR/DFP de 2025 indisponíveis na consulta | excluído |
| Menos de 5 anos com ITR e DFP | **não se aplica mais**: essas companhias entram |

As exclusões do setor financeiro cobrem bancos, seguradoras e corretoras, intermediação financeira e as holdings desses ramos. A
coluna `health_regulated_flag` marca operadoras de saúde, como a Hapvida, que ficam no universo; ela serve só para testes de
robustez.

**Outras exclusões na montagem do universo:**
- negociação só em balcão (cadastro "BALCÃO ORGANIZADO" ou todos os tickers com sufixo B);
- nenhum pregão no lote padrão (BDI 02) desde 2011;
- estreia em 2026, sem formações anteriores;
- identidade do emissor (D1): quando dois emissores disputam os mesmos papéis, cada período fica com um só emissor, separado pelo
  ISIN no cache COTAHIST.

## Antecessoras de identidade própria (D1)

As antecessoras com documentos e ações próprios entram como companhias e cedem os tickers à sucessora na data da troca:

| Emissor | Ticker | Período |
|---|---|---|
| Ambev antiga | AMBV3, AMBV4 | até 08/11/2013 |
| Ambev S.A. | ABEV3 | desde 11/11/2013 |
| AES Tietê SA | GETI3, GETI4 | até 30/12/2015 |
| AES Tietê Energia | TIET3, TIET4, TIET11 | desde 2016 |
| IMC Holdings | IMCH3 | até 30/03/2015 |
| IMC Alimentação | MEAL3 | desde 31/03/2015 |
| Brisanet Participações | BRIT3 | até 04/12/2024 |
| Brisanet Serviços de Telecomunicações | BRST3 | desde 05/12/2024 (03/11/2026, round20) |

Na contagem de formações anteriores da base didática (cenários de maturação e `prior_eligible_formations`), a sucessora conta as
formações da antecessora (`maturity_predecessors`).

## Cotações fora das janelas da referência

Os "intervalos" da aba Tickers da planilha de referência não são a vigência da listagem. São janelas contínuas de negociação BDI 02
(lote padrão), em que um hiato de mais de 365 dias abre uma nova linha. Os pregões do mesmo ticker e ISIN em situação especial ficam
fora dessas janelas, embora sejam o mesmo papel:
- BDI 05 (sancionadas), 06 (concordatárias), 07 (recuperação extrajudicial) e 08 (recuperação judicial);
- BDI 58 ("Outros").

Por isso a regra vigente aceita esses pregões como o mesmo papel, desde que ticker e ISIN sejam de um papel da própria companhia; o
BDI 58 entra com alerta. Pregões isolados são descartados das janelas (`isolated_prints`): até 2 pregões a mais de 180 dias de
qualquer outro, com preço que difere mais de 3 vezes do vizinho. Quando a continuidade
econômica e acionária não se sustenta no período inteiro, a companhia entra só no período confiável (`reliable_start` e
`reliable_end` no universo):

| Companhia | Decisão |
|---|---|
| PRIO Forte (ex-Dommo/OGX Petróleo) | só de 31/03/2015 a 06/01/2023 |
| Fictor Alimentos | só de 30/06/2020 a 10/12/2024 |
| Advanced Digital Health | excluída |

A decisão de cada companhia está nas colunas `review_class`, `review_decision` e `review_reason` de
`versionado/research/round17/universo_v12.parquet`. O código da reavaliação fica
em `marketdata/services/universe_review.py`, e o da preparação da pesquisa em `marketdata/services/research_preparation.py`, com a
política em `data/research/round5/research_policy_v1.json`.

## O que o universo garante e o que não garante

- **Garante:** identidade CVM/CNPJ confirmada, nenhuma financeira e cotações dentro das janelas revisadas, ou só no período
  confiável.
- **Não garante:**
  - presença em todos os trimestres;
  - que a companhia esteja listada durante todo o período;
  - linha na base didática: companhias que saíram de bolsa antes de haver preço utilizável entram no painel contábil e não têm
    linha na base.
- **Companhias recuperadas pela regra das cotações** (coluna `recovered` do universo): os controles contábeis são os automáticos,
  sem os mapeamentos curados das demais. Muitas estão em recuperação judicial, várias com patrimônio negativo; a base as marca
  (`recovered_company`) para estimar com e sem elas.
- **Limite de divulgação, igual para todas:** a data de conhecimento é o recebimento registrado pela CVM, sem horário. Ver
  [variantes](VARIANTES_PIT_RESTATED.md).
