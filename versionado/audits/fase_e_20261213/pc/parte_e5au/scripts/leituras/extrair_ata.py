"""Extrai o texto dos PDFs da ata e dos avisos (protocolos opcionais após os 2 caminhos) (dados não confiáveis; só leitura com pypdf, sem executar nada). Saída fora da pasta do download."""
import sys
from pathlib import Path
from pypdf import PdfReader
sys.stdout.reconfigure(encoding='utf-8')
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
for p in (sys.argv[3:] or ('1087964', '1091281', '1154367')):
    r = PdfReader(str(SRC / f'{p}.pdf'))
    t = '\n'.join(f'=== página {i+1} ===\n' + (pg.extract_text() or '') for i, pg in enumerate(r.pages))
    (OUT / f'{p}.txt').write_text(t, encoding='utf-8')
    print(p, 'páginas', len(r.pages), 'caracteres', len(t))
