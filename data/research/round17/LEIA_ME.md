# round17 — universo v12

O universo v12 é o da v11.2 sem o requisito ex post de 5 anos com ITR e DFP, por decisão do pesquisador de 16/10/2026. A maturação continua: são 4 formações anteriores utilizáveis, contadas em `estimation_preparation` sobre as formações da própria companhia. Continuam também os outros filtros: financeiras fora, lote padrão de bolsa, identidade do emissor e lucro obrigatório na base.

Script: `montar_universo_v12.py`.
- **`evidencias`:** gera a tabela das candidatas. Usa o cadastro da CVM, os índices das ZIPs anuais locais (anos com DFP e ITR originais), o painel do projeto FF3 v2.23 (ticker e meses válidos, só leitura) e o cache COTAHIST (pregões BDI 02).
- **`universo`:** grava a seleção, o universo e a referência v12.

## Candidatas e decisões (`candidatas_v12.csv`, `decisoes_v12.csv`)

São 80 candidatas: as 56 companhias que a aba de referência excluiu só por "Menos de 5 anos com ITR e DFP" e que não estão na v11.2, e as 75 do FF3 fora do universo v11.2. Os dois grupos têm 51 em comum.

| Decisão | Quantas | Motivo |
|---|---:|---|
| Incluir | 56 | Excluídas da aba só pelos 5 anos (decisão de 16/10) |
| Incluir | 3 | D1, decisão do pesquisador em 17/10: as antecessoras com documentos e ações próprios (Ambev antiga 018112, AES Tietê SA 018350, IMC Holdings 022438) |
| Excluir | 9 | Negociação em balcão: cadastro "BALCÃO ORGANIZADO" ou todos os tickers com sufixo B (MRS Logística, Equatorial Maranhão, GTD, Longdis, Capitalpart, Andrade Gutierrez Concessões, QGN, Construtora Beter, Maori) |
| Excluir | 3 | Sem pregão no lote padrão (BDI 02) desde 2011 (Cerâmica Chiarelli, Fiação São José, Rio Alto) |
| Excluir | 2 | Estreia em 2026, sem formações anteriores para a maturação (Compass, Granja Faria) |
| Excluir | 1 | Emissor estrangeiro, código CVM 80152 (PPLA) |
| Excluir | 3 | O motivo da própria aba (Wiest sem ITR/DFP, Redecard por adquirência, OranjeBTC pendente) |
| Excluir | 3 | D1: identidade do emissor (Brisanet Serviços, cujo BRST3 fica com a Brisanet Participações; Telemar Norte Leste, cujos TMAR ficam com a Telemar Participações) e Inepar Energia, cancelada em 2011 |

Entre as 56 há 5 sem preço no FF3: MCM Cimentos, Pronor, Pró Metalurgia, Telemar Participações e Vivo Participações. Elas saíram de bolsa entre 2011 e 2013, entram no painel contábil e não devem ter linha na base. As 51 restantes têm de 1 a 64 meses de preço no FF3, com mediana de 20.

## Janelas de ticker do D1 (`janelas_ticker_v12.csv`)

Cada período fica com um só emissor, separado pelo ISIN no cache COTAHIST (BDI 02). As janelas são aplicadas aos candidatos da formação na fase 3.

| Emissor | Ticker | Período |
|---|---|---|
| Ambev antiga | AMBV3, AMBV4 | até 08/11/2013 |
| Ambev S.A. | ABEV3 | desde 11/11/2013 |
| AES Tietê SA | GETI3, GETI4 | até 30/12/2015 |
| AES Tietê Energia | TIET3, TIET4, TIET11 | desde 2016 (como na v11.2) |
| IMC Holdings | IMCH3 | até 30/03/2015 |
| IMC Alimentação | MEAL3 | desde 31/03/2015 |

Na v11.2, os candidatos da formação davam à Ambev S.A. o ABEV3 desde 2011, pela cadeia que começa no AMBV3, e o AMBV4 de 2011 a 2013. À IMC Alimentação davam o MEAL3 desde 2011, pela cadeia que começa no IMCH3. Nenhuma linha da base v11.4 usava esses períodos, porque as sucessoras só entram na base em 06/2015 e 03/2016.

## Saídas

- **Seleção e universo:** `selecao_v12.parquet` tem 428 companhias, as 369 da v11.2 intactas mais as 59 novas; `universo_v12.parquet` tem 429, com a coluna `new_v12`.
- **Referência:** `companies_reference_v12.parquet` é a v11.2 mais os 3 registros do D1, montados no molde da linha da sucessora (`source_sheet` = `supplement_v12`), sem editar a planilha.
- **Contas extraídas:** `contabil_{2011_2025,dfp_2010,itr_2026}/accounting_released`, geradas por `data/audits/v12_20261016/preparar_v12.py fontes`. Não vão para o git, porque se refazem a partir das ZIPs.
- **Recibo:** `manifest.json`, com o sha256 das entradas e das saídas.
