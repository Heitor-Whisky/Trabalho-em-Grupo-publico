import requests
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"}
links = {
    "taesa_440454": "https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=440454&numSequencia=0&numVersao=0",
    "imc_661695": "https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=661695&numSequencia=192109&numVersao=1",
    "imc_662123": "https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=662123&numSequencia=192429&numVersao=1",
    "cpfl_1367234": "https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1367234&numSequencia=891960&numVersao=1",
}
for k, u in links.items():
    try:
        r = requests.head(u, headers=UA, timeout=60, allow_redirects=True)
        print(k, r.status_code, {h: v for h, v in r.headers.items() if h.lower() in ("content-type", "content-length", "content-disposition")})
    except Exception as e:
        print(k, "ERR", e)
