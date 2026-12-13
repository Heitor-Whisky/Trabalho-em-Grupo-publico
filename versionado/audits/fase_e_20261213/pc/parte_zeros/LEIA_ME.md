# Ativo do ano anterior zero ou em branco? Quatro casos da regra da casca (13/12/2026)

- **Fonte:** os arquivos de dados abertos da CVM já guardados no PC, todas as cópias achadas (safras em `data/raw/safras`, `data/raw/cvm`, `ff3_v2_24_insumos_20261207`, `trava_provas_20261210`, `ff3_espelhos`). As cópias dão os mesmos números, versões e datas entre si. Nada baixado.
- **Leitura:** conta 1 (Ativo Total) do BPA, individual e consolidado. Os arquivos foram só lidos (zipfile e csv).
- **Execução:** `ativo_anterior_zero.py` por `python -m marketdata conferir --teto 4`, pico de 0,02 GB.
- **Arquivo:** `ativo_anterior_zero.csv`, uma linha por cópia, com o sha256 do zip, a versão, o DT_RECEB e o ID_DOC.

Nos dados abertos, `0` é o valor zero gravado no arquivo. `linha_ausente` é coluna em branco: o arquivo não traz a conta 1 para aquela coluna. Os dados abertos guardam só a última versão de cada documento.

| caso | documento (versão, entrega) | ativo do ano anterior na DFP: ind / con | DFP do ano anterior, ÚLTIMO: ind / con | último ITR antes (30/09): ÚLTIMO e comparativo 31/12, ind / con | leitura |
|---|---|---|---|---|---|
| 020540 | DFP 2011 v1, 07/03/2012 (ID 14734), em mil | 896.361 / **0** | DFP 2010 v1, 03/03/2011 (ID 5130): 896.361 / 1.496.106 | ITR 3T11 v1, 11/11/2011: 2.795.654 e 896.361 / 3.941.648 e **0** | **não é casca.** O zero consolidado é a coluna comparativa não preenchida: a DFP 2010 traz R$ 1,50 bi consolidado e o individual comparativo (R$ 0,90 bi) está preenchido |
| 026441 | DFP 2021 v4, 18/03/2024 (ID 134808), em mil | **0** / **0** | **não existe no PC**: nenhuma cópia do arquivo de DFP 2020 traz a companhia | ITR 3T21 v1, 04/11/2021: 100 e 0 / linha ausente | companhia nova. O 1º documento nos ITRs é o 2T21 (entregue em 07/10/2021). Em 30/09/2021 o ativo individual era R$ 100 mil, e não há consolidado. O zero comparativo é coerente com não haver balanço de 31/12/2020 |
| 027570 | DFP 2025 v1, 13/05/2026 (ID 157276), em reais | **0** / linha ausente | DFP 2024 v1, 31/03/2025 (ID 146004): **0** / linha ausente | ITR 3T25 v1, 06/11/2025: 5.023.000 e 0 / 5.073.000 e 0 | **zero confirmado** pela própria DFP 2024, que dá ativo zero em 31/12/2024 |
| 027650 | DFP 2025 v2, 10/04/2026 (ID 156134), em reais | **0** / **0** | DFP 2024 v2, 28/05/2025 (ID 148369): **0** / linha ausente | ITR 3T25 v1, 30/10/2025: 152.580.000 e 0 / 176.622.000 e 0 | **zero confirmado** pela DFP 2024 (ativo zero em 31/12/2024, sem consolidado) |

**Documento ausente:** a DFP 2020 de 026441 não está no PC. Pelo 1º ITR (2T21), a companhia só passou a entregar em 2021. Então provavelmente não há DFP 2020 a buscar, mas isso só o cadastro da CVM ou o RAD provam. Parei nele, sem baixar.

**Para a regra:** em 020540, os dados abertos gravam 0 numa coluna que o documento anterior mostra com valor. "Zero conta" só vale quando o documento do ano anterior também dá zero, ou quando não há documento do ano anterior. Nos dados abertos, o 0 sozinho não separa zero de coluna não preenchida.
