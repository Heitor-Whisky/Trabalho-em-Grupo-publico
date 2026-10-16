"""E12: extrai o texto dos PDFs contidos nos ZIPs do RAD (fontes/*.zip, exceto fre_cia_aberta_*) para textos/<zip>.txt,
com marcador de página. Uso (da raiz): C:/Users/hcarr/anaconda3/python.exe data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/extrair_textos.py
"""
from pathlib import Path
import io, zipfile

import fitz  # PyMuPDF: disponível no Anaconda base (o P314 não tem biblioteca de PDF)

PASTA = Path('data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom')


def main():
    out = PASTA / 'textos'
    out.mkdir(exist_ok=True)
    for z in sorted((PASTA / 'fontes').glob('*.zip')):
        if z.name.startswith('fre_cia_aberta_'):
            continue
        destino = out / (z.stem + '.txt')
        if destino.exists():
            continue
        with zipfile.ZipFile(z) as zz:
            pdfs = [n for n in zz.namelist() if n.lower().endswith('.pdf')]
            if not pdfs:
                print(z.name, 'sem PDF:', zz.namelist())
                continue
            partes = []
            for n in pdfs:
                r = fitz.open(stream=zz.read(n), filetype='pdf')
                for i, pg in enumerate(r, 1):
                    partes.append(f'\n\n===== {n} | página {i} =====\n')
                    try:
                        partes.append(pg.get_text() or '')
                    except Exception as exc:  # noqa: BLE001
                        partes.append(f'[erro de extração: {exc}]')
            destino.write_text(''.join(partes), encoding='utf8')
            print(z.name, len(pdfs), 'pdf', sum(1 for p in partes if p.startswith('\n\n=====')), 'páginas')


if __name__ == '__main__':
    main()

