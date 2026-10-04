"""E12: extrai o texto dos PDFs embutidos nos FRE baixados do RAD/ENET (fontes/fre_<ano>_v<n>_doc<doc>.zip e
fontes/fre_atom_educacao_*.zip) para textos/<zip>.txt, com marcador por item/quadro.

- Formato antigo (até 2022): o .fre interno é um zip; AnexoDocumento.xml traz um PDF (base64) por quadro.
- Formato novo (2023 em diante): um XML único; cada item textual traz NomeArquivoPdf (ex.: 1.2.pdf) e o PDF em base64.

Uso (da raiz): C:/Users/hcarr/anaconda3/python.exe data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/extrair_fre_textos.py
(PyMuPDF só existe no Anaconda base; o P314 não tem biblioteca de PDF.)
"""
from pathlib import Path
import base64, io, re, zipfile

import fitz  # PyMuPDF

PASTA = Path('data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom')


def pdf_texto(b64):
    try:
        dados = base64.b64decode(re.sub(r'\s+', '', b64))
        r = fitz.open(stream=dados, filetype='pdf')
        return '\n'.join(pg.get_text() or '' for pg in r)
    except Exception as exc:  # noqa: BLE001
        return f'[erro de extração: {exc}]'


def antigo(zz):
    partes = []
    s = zz.read('AnexoDocumento.xml').decode('utf-8', 'replace')
    for bloco in re.findall(r'<AnexoDocumento>(.*?)</AnexoDocumento>', s, flags=re.S):
        quadro = re.search(r'<NumeroQuadroRelacionado>(\d+)', bloco)
        grupo = re.search(r'<NumeroGrupoRelacionado>(\d+)', bloco)
        img = re.search(r'<ImagemObjetoArquivoPdf>(.*?)</ImagemObjetoArquivoPdf>', bloco, flags=re.S)
        if not img:
            continue
        partes.append(f'\n\n===== quadro {quadro.group(1) if quadro else "?"} | grupo {grupo.group(1) if grupo else "?"} =====\n')
        partes.append(pdf_texto(img.group(1)))
    return partes


def novo(xml_bytes):
    s = xml_bytes.decode('latin1')
    partes = []
    # cada PDF: <Tag><NomeArquivoPdf>x.pdf</NomeArquivoPdf><ImagemObjetoArquivoPdf>...</ImagemObjetoArquivoPdf></Tag>
    for m in re.finditer(r'<(\w+)>\s*<NomeArquivoPdf>([^<]*)</NomeArquivoPdf>\s*<ImagemObjetoArquivoPdf>(.*?)</ImagemObjetoArquivoPdf>',
                         s, flags=re.S):
        partes.append(f'\n\n===== item {m.group(2)} | tag {m.group(1)} =====\n')
        partes.append(pdf_texto(m.group(3)))
    return partes


def main():
    out = PASTA / 'textos'
    out.mkdir(exist_ok=True)
    for z in sorted((PASTA / 'fontes').glob('fre_*.zip')):
        if z.name.startswith('fre_cia_aberta_'):
            continue
        destino = out / (z.stem + '.txt')
        if destino.exists():
            continue
        with zipfile.ZipFile(z) as zz:
            nomes = zz.namelist()
            fre = [n for n in nomes if n.lower().endswith('.fre')]
            xmls = [n for n in nomes if re.match(r'\d{6}FRE.*\.xml$', n)]
            if fre:
                with zipfile.ZipFile(io.BytesIO(zz.read(fre[0]))) as interno:
                    partes = antigo(interno)
            elif xmls:
                partes = novo(zz.read(xmls[0]))
            else:
                print(z.name, 'formato desconhecido', nomes)
                continue
        destino.write_text(''.join(partes), encoding='utf8')
        print(z.name, sum(1 for p in partes if p.startswith('\n\n=====')), 'PDFs')


if __name__ == '__main__':
    main()
