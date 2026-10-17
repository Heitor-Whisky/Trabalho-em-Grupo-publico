"""Baixa do RAD/CVM os documentos IPE usados na curadoria dos saltos (só leitura; ao menos 1 s entre pedidos).

Executar da raiz: python data/audits/didatico_v12_20261017/comparabilidade/curadoria_saltos/baixar_fontes.py
O link vem do índice IPE (ipe_saltos.csv, ou o índice anual para a IMC Holdings, CVM 22438). Quando o frmDownloadDocumento
devolve a página de erro de ~4 KB, usa a página pública de exibição (baixar_visualizador_ipe), como o E13b.
Cada arquivo fica em fontes/ e em fontes.json (url, sha256, bytes, consulta, disponibilidade, descrição).
"""
import io
import sys
import time
import zipfile
from pathlib import Path

import pandas as pd

O = Path(__file__).resolve().parent
sys.path.insert(0, str(O))
from baixar import FONTES, baixar, baixar_visualizador_ipe, eh_pagina_de_erro  # noqa: E402

ROOT = Path.cwd()
# (salto, numProtocolo, nome curto)
DOCS = [
    ("S14", "434818", "OGPAR_2014_CM_leilao_PGN"), ("S14", "446310", "OGPAR_2014_FR_resultados_3T14"),
    ("S14", "442782", "OGPAR_2014_FR_capitalizacao_creditos"),
    ("S26", "917703", "AZEV_2021_FR_heftos_proposta"), ("S26", "918436", "AZEV_2021_CM_heftos_homologacao"),
    ("S26", "925957", "AZEV_2021_FR_reorganizacao"),
    ("S27", "1143986", "EMBPAR_2023_FR_20230918"),
    ("S40", "1426095", "AZEV_2025_FR_mudanca_controle"), ("S40", "1426101", "AZEV_2025_FR_mou_jive"),
    ("S53", "1336965", "NEXPE_2025_CM_homologacao_upis"),
    ("S43", "872787", "AMBP_2021_FR_centro_oeste"), ("S43", "879249", "AMBP_2021_FR_disal"), ("S43", "879817", "AMBP_2021_FR_ems"),
    ("S45", "1358524", "INEPAR_2025_FR_upi_iom_iog"), ("S45", "1363617", "INEPAR_2025_FR_inhauma_fii"),
    ("S45", "1388457", "INEPAR_2025_FR_prazo_upi"),
    ("S53", "1287739", "NEXPE_2024_CM_cisao_parcial"),
    ("S07", "939161", "NEXPE_2022_CM_incorporacoes"), ("S07", "936054", "NEXPE_2022_FR_aumento_capital"),
    ("S54", "319272", "BPHA_2012_FR_big_ben"), ("S54", "320519", "BPHA_2012_FR_reorganizacao_fev"),
    ("S54", "324366", "BPHA_2012_FR_reorganizacao_mar14"), ("S54", "327251", "BPHA_2012_FR_reorganizacao_mar29"),
    ("S56", "446293", "IMCH_2014_FR_incorporacao"), ("S56", "447749", "IMCH_2014_AGE_incorporacao"),
    ("S16", "486212", "LPS_2015_FR_aquisicao_participacao_controlada"),
    ("S05", "464999", "MMX_2015_FR_contrato"), ("S01", "492101", "MMX_2015_FR_diluicao_porto_sudeste"),
    ("S02", "506717", "OGPAR_2016_FR_pgn_eneva"),
    ("S49", "887711", "MELIUZ_2021_FR_alter"),
]

# Pacotes ENET do ITR/DFP (notas explicativas), pelo NumeroSequencialDocumento do índice dos dados abertos (documentos_locais.parquet):
# (salto, documento, CVM, data de referência, versão, recebimento, nome curto)
PACOTES = [
    ("S05", "47486", "017914", "2015-03-31", "1", "2015-05-15", "MMX_ITR_2015-03-31_v1_47486"),
    ("S08", "50199", "017914", "2015-06-30", "1", "2015-08-14", "MMX_ITR_2015-06-30_v1_50199"),
    ("S44", "52126", "006815", "2014-12-31", "2", "2015-11-21", "IGBR_DFP_2014-12-31_v2_52126"),
    ("S33", "83231", "021342", "2019-03-31", "1", "2019-05-10", "OSXB_ITR_2019-03-31_v1_83231"),
    ("S34", "92133", "021342", "2019-12-31", "1", "2020-03-31", "OSXB_DFP_2019-12-31_v1_92133"),
    ("S11", "83726", "023493", "2019-03-31", "1", "2019-05-15", "DMMO_ITR_2019-03-31_v1_83726"),
    ("S40", "153356", "011975", "2025-09-30", "1", "2025-11-14", "AZEV_ITR_2025-09-30_v1_153356"),
    ("S27", "132696", "015458", "2023-09-30", "1", "2023-11-16", "EMBPAR_ITR_2023-09-30_v1_132696"),
    ("S50", "10951", "018724", "2011-06-30", "1", "2011-08-12", "BRAP_ITR_2011-06-30_v1_10951"),
    ("S47", "45609", "021008", "2014-12-31", "1", "2015-03-30", "GSHP_DFP_2014-12-31_v1_45609"),
]


def indice():
    x = pd.read_csv(O / "ipe_saltos.csv", dtype=str)
    z = zipfile.ZipFile(ROOT / "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/fontes/ipe_cia_aberta_2014.zip")
    d = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), sep=";", encoding="latin1", dtype=str, on_bad_lines="skip")
    d = d[d.Codigo_CVM.astype(int) == 22438]
    d["numProtocolo"] = d.Link_Download.str.extract(r"numProtocolo=(\d+)")[0]
    d["Nome_Companhia"] = d.Nome_Companhia
    return pd.concat([x, d], ignore_index=True).drop_duplicates("numProtocolo")


def main():
    ix = indice().set_index("numProtocolo")
    for sid, prot, nome in DOCS:
        r = ix.loc[prot]
        desc = (f"RAD/CVM {r.Nome_Companhia} (CVM {int(r.Codigo_CVM) if 'Codigo_CVM' in r and pd.notna(r.Codigo_CVM) else ''}): {r.Categoria} | "
                f"assunto: {r.Assunto} | entregue em {r.Data_Entrega} | protocolo {r.Protocolo_Entrega} | salto {sid}")
        url = r.Link_Download.replace("http://", "https://")
        destino = FONTES / f"{nome}.bin"
        if destino.exists() and not eh_pagina_de_erro(destino):
            continue
        baixar(url, f"{nome}.bin", desc, r.Data_Entrega, reaproveitar=False)
        time.sleep(1.5)
        if eh_pagina_de_erro(destino):
            destino.unlink()
            baixar_visualizador_ipe(prot, f"{nome}.pdf", desc, r.Data_Entrega)
            time.sleep(1.5)
    for sid, doc, cvm, ref, ver, receb, nome in PACOTES:
        destino = FONTES / f"{nome}.bin"
        if destino.exists() and not eh_pagina_de_erro(destino):
            continue
        url = f"https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={doc}"
        desc = (f"RAD/CVM ITR/DFP {ref} versão {ver} da companhia CVM {cvm} (documento {doc}), recebido em {receb}; pacote ENET com XML "
                f"e PDF das informações trimestrais (notas explicativas) | salto {sid}")
        baixar(url, f"{nome}.bin", desc, receb, reaproveitar=False)
        time.sleep(1.5)


if __name__ == "__main__":
    main()
