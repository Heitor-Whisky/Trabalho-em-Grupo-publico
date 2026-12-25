# Documentos que só o RAD tem

Parte das [pendências abertas](../PENDENCIAS_PROXIMA_VERSAO.md). O RAD da CVM recusa pedidos vindos da nuvem, e não se contorna essa recusa: estes documentos são baixados no computador do pesquisador, com a autorização dele. Esta é a lista única. Um item sai daqui quando o documento é lido. Endereço de um protocolo do IPE: `https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=<número>`.

## Já pedidos (autorizados pelo pesquisador em 24/12/2026, 80 documentos)

| O que | Para quê |
| --- | --- |
| Notas de ITR e DFP e formulários mensais da tesouraria contraditória | [ff3_2_25_alertas.md](ff3_2_25_alertas.md) |

**Lidos em 24/12/2026:** os 77 documentos do segundo lote, com as 58 linhas da FF3 que mudam e as que seguem sem valor ([leitura](../../../versionado/audits/ff3_quantidades_lote_rad_2_20261224/LEIA_ME.md)).

## Para o pedido seguinte

Em ordem de efeito. Nenhum impede a Base 4.0: sem o documento, a linha fica como está ou sem valor, com a causa.

| Documento | Companhia e linhas | O que ler |
| --- | --- | --- |
| Aviso de 30/10/2025 sobre a venda de ações em tesouraria | OranjeBTC (027910), 10/2025 | Se escreve o saldo da tesouraria depois da conversão de 02/10/2025 |
| ITR de 30/09/2012, versão 1 (23412) | Rede Energia (003190), só o painel | Os números de antes da reapresentação de 21/11/2014; a DFP de 31/12/2012, versão 2, já foi baixada ([v17_errata_e_antigos.md](v17_errata_e_antigos.md)) |
| FRE 161755, versão 6 (20/10/2026), direito das ações | Schulz (014664), 10 e 11/2026, depois do mês de cobertura | Se a PN continua sem múltiplo sobre a ON (até 2022, "dividendo 10% maior"); é o que falta para as duas linhas saírem da trava da liquidez |
| 34 atos do IPE sobre aumentos de capital ([protocolos e o que ler em cada um](../../../versionado/audits/ff3_homologacao_m1_20261225/esperam_o_rad.csv)) | 14 casos de 13 companhias. Os maiores: 021636 (04/2025, falta contar as ações novas), 003050 (03 e 04/2022, 44%), 019925 (06/2017, 37%), 025640 (09/2021, 23%) e 003190 (12/2025 e 01/2026, 22%) | Desde quando as ações novas existem: homologação, primeiro pregão ou liquidação |
| IPE 339337 e 353027 | 007811, 05/2012 a 05/2013: se a incorporação de 30/05/2012 emitiu 1.800.000 ON, há 4 linhas adiantadas e duas leituras curadas erradas | Quantas ações a incorporação emitiu e o capital total depois das atas de 30/05 e 28/09/2012 |
| DFP dos anos sem leitura da nota de caixa (`python versionado/audits/caixa_divida_20261223/montar_notas.py --sem-leitura`): 379 datas de 43 companhias, de 2010 a 2025 ([como se lista](../../../versionado/audits/caixa_divida_20261223/LEIA_ME.md)) | Quase todas só no painel; as séries recentes são FICA (2018 a 03/2024) e Grazziotin (2022 e 2023); as maiores são as da 020575 (2012 a 2016, de R$ 3,2 a 8,7 bilhões), em ano com outra leitura | Se a nota de caixa chama as aplicações financeiras de equivalentes de caixa. Uma DFP responde pelos trimestres do exercício |

Em 25/12/2026 o RAD entregou dois documentos à nuvem e, uma hora depois, recusou o primeiro pedido desta lista (HTTP 403). O coletor parou, como deve. No mesmo dia os 29 ITR e DFP do caixa e da dívida foram baixados no computador do pesquisador, com a autorização dele, e lidos ([caixa](../../../versionado/audits/caixa_divida_20261223/LEIA_ME.md), [RNI](../../../versionado/audits/divida_pela_nota_20261224/LEIA_ME.md)).
