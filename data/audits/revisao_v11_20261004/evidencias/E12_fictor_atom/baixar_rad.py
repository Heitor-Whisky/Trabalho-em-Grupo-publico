"""E12: baixa do RAD/ENET (CVM) as DFPs 2018-2024 e um FRE por ano (última versão do ano) da CVM 015423
e o FRE 2024 da Atom Educação (CVM 027677). Registra em fontes.json via baixar.py.

Uso (da raiz): python data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/baixar_rad.py
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baixar  # noqa: E402

URL = 'https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}'
# (documento, arquivo, descrição, data de entrega na CVM = disponibilidade)
DOCS = [
    ('93376', 'dfp_2018_doc93376.zip', 'DFP 31/12/2018 (CVM 015423), versão 3 (reapresentação)', '2020-05-22'),
    ('93381', 'dfp_2019_doc93381.zip', 'DFP 31/12/2019 (CVM 015423), versão 2 (reapresentação)', '2020-05-22'),
    ('101025', 'dfp_2020_doc101025.zip', 'DFP 31/12/2020 (CVM 015423), versão 1', '2021-03-17'),
    ('112448', 'dfp_2021_doc112448.zip', 'DFP 31/12/2021 (CVM 015423), versão 1', '2022-03-11'),
    ('123524', 'dfp_2022_doc123524.zip', 'DFP 31/12/2022 (CVM 015423), versão 1', '2023-02-14'),
    ('134239', 'dfp_2023_doc134239.zip', 'DFP 31/12/2023 (CVM 015423), versão 1', '2024-02-23'),
    ('147424', 'dfp_2024_doc147424.zip', 'DFP 31/12/2024 (CVM 015423), versão 4', '2025-05-12'),
    ('142822', 'itr_2024T3_doc142822.zip', 'ITR 30/09/2024 (CVM 015423), versão 1', '2024-11-08'),
    ('81590', 'fre_2018_v5_doc81590.zip', 'FRE 2018 (CVM 015423), versão 5', '2019-03-27'),
    ('92982', 'fre_2019_v6_doc92982.zip', 'FRE 2019 (CVM 015423), versão 6', '2020-05-12'),
    ('102800', 'fre_2020_v5_doc102800.zip', 'FRE 2020 (CVM 015423), versão 5', '2021-04-09'),
    ('113894', 'fre_2021_v4_doc113894.zip', 'FRE 2021 (CVM 015423), versão 4', '2022-04-22'),
    ('125676', 'fre_2022_v5_doc125676.zip', 'FRE 2022 (CVM 015423), versão 5', '2023-05-03'),
    ('134771', 'fre_2023_v3_doc134771.zip', 'FRE 2023 (CVM 015423), versão 3', '2024-03-14'),
    ('147979', 'fre_2024_v4_doc147979.zip', 'FRE 2024 (CVM 015423), versão 4', '2025-05-16'),
    ('144182', 'fre_atom_educacao_2024_v5_doc144182.zip', 'FRE 2024 da Atom Educação e Editora (CVM 027677), versão 5', '2025-01-08'),
]

if __name__ == '__main__':
    so = set(sys.argv[1:])
    for doc, arq, desc, disp in DOCS:
        if so and doc not in so:
            continue
        try:
            baixar.baixar(URL.format(doc), arq, f'RAD/ENET: {desc}, documento {doc}', disp)
        except Exception as exc:  # noqa: BLE001
            print('FALHA', doc, exc, flush=True)
