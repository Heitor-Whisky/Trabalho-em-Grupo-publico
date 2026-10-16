import sys
sys.path.insert(0, r"data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias")
import comum_e15 as c

base = "https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1"
links = {
    "TAEE11_RAD_IPE_440454_aviso_acionistas_20140926.pdf": base + "&numProtocolo=440454&numSequencia=0&numVersao=0",
    "MEAL3_RAD_IPE_661695_comunicado_homologacao_reducao_capital_20190122.pdf": base + "&numProtocolo=661695&numSequencia=192109&numVersao=1",
    "MEAL3_RAD_IPE_662123_comunicado_alteracao_preco_reducao_capital_20190128.pdf": base + "&numProtocolo=662123&numSequencia=192429&numVersao=1",
    "CPFE3_RAD_IPE_1367234_aviso_acionistas_20250429.pdf": base + "&numProtocolo=1367234&numSequencia=891960&numVersao=1",
}
for a, u in links.items():
    it = c.baixar(u, a, "provisorio", None)
    raw = (c.PASTA / it["arquivo"]).read_bytes()
    print(a, it["bytes"], raw[:8])
    if raw[:4] == b"%PDF":
        for i, t in enumerate(c.texto_paginas(c.PASTA / it["arquivo"]), 1):
            print("---- pagina", i)
            print(t)
