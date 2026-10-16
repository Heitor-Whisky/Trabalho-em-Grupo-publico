"""E08 - passo 4 (retomada): baixa do RAD/CVM os documentos que faltavam para fechar a classificação:
resultado do leilão da Tereos (TERI3), resgate compulsório da Santos Brasil (STBP3), aquisições supervenientes da
Magnesita (MAGG3) e da Zamp (ZAMP3), fechamento/resgate da Linx (LINX3), falência da Tecnosolo (TCNO3) e opção/
pagamento da incorporação da Dommo pela PRIO (DMMO3, código CVM 23493, que não está no recorte do IPE por cvm_code).
Os links vêm dos conjuntos IPE já baixados (fontes/ipe_cia_aberta_<ano>.zip). Rodar da raiz do projeto."""
import io
import re
import sys
import time
import zipfile
import subprocess
from pathlib import Path
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from fontes_util import baixar, OUT, FONTES, total_mb

# (ano do IPE, protocolo, ticker, rótulo)
DOCS = [(2016, '529099', 'TERI3', 'comunicado'), (2025, '1450586', 'STBP3', 'fr'), (2025, '1454120', 'STBP3', 'aviso'),
        (2018, '656519', 'MAGG3', 'comunicado'), (2021, '877123', 'LINX3', 'aviso'), (2021, '878389', 'LINX3', 'aviso'),
        (2021, '880900', 'LINX3', 'aviso'), (2021, '884307', 'LINX3', 'aviso'), (2021, '888942', 'LINX3', 'fr'),
        (2022, '1024826', 'TCNO3', 'comunicado'), (2022, '1042343', 'DMMO3', 'fr'), (2023, '1047612', 'DMMO3', 'fr'),
        (2022, '1039264', 'DMMO3', 'fr'), (2020, '746095', 'LIQO3', 'comunicado'), (2023, '1159536', 'SQIA3', 'aviso'),
        (2025, '1378173', 'CRFB3', 'comunicado'), (2021, '927267', 'OMGE3', 'aviso')]

idx = {}
for ano in sorted({d[0] for d in DOCS}):
    z = zipfile.ZipFile(FONTES / f'ipe_cia_aberta_{ano}.zip')
    n = [x for x in z.namelist() if x.endswith('.csv')][0]
    df = pl.read_csv(io.StringIO(z.read(n).decode('latin-1')), separator=';', infer_schema_length=0, quote_char=None,
                     truncate_ragged_lines=True)
    for r in df.iter_rows(named=True):
        m = re.search(r'numProtocolo=(\d+)', r['Link_Download'] or '')
        if m:
            idx[m.group(1)] = r

lista = []
for ano, prot, tk, rot in DOCS:
    r = idx[prot]
    arq = f"{tk}_{r['Data_Entrega']}_{rot}_{prot}.pdf"
    desc = f"RAD/CVM {r['Categoria']} - {r['Nome_Companhia']} - {r['Assunto'] or ''} (complemento E08)"
    p = baixar(r['Link_Download'], arq, desc, r['Data_Entrega'])
    ok = p.read_bytes()[:4] == b'%PDF'
    for tent in range(4):  # o ENET às vezes devolve página HTML (falha transitória): repete com força
        if ok:
            break
        time.sleep(3 + 4 * tent)
        p = baixar(r['Link_Download'], arq, desc, r['Data_Entrega'], force=True)
        ok = p.read_bytes()[:4] == b'%PDF'
    txt = FONTES / 'txt' / (p.stem + '.txt')
    if ok and not txt.exists():
        subprocess.run(['pdftotext', '-layout', str(p), str(txt)], check=False)
    lista.append(dict(cvm=str(int(r['Codigo_CVM'])), ticker=tk, papel='complemento', entrega=r['Data_Entrega'],
                      categoria=r['Categoria'], assunto=r['Assunto'], arquivo=arq if ok else None,
                      url=r['Link_Download']))
    print(arq, 'ok' if ok else 'NAO PDF')
pl.DataFrame(lista).write_csv(OUT / 'documentos_complementares.csv')
print(round(total_mb(), 1), 'MB registrados')
