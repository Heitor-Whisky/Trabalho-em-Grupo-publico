"""Texto de PDFs baixados (dados não confiáveis; pypdf em memória). Uso: python -I q1_pdf_texto.py <pasta_pdf> <pasta_saida>"""
import io, sys
from pathlib import Path
import pypdf
S = Path(sys.argv[2]); S.mkdir(parents=True, exist_ok=True)
for p in sorted(Path(sys.argv[1]).glob('*.pdf')):
    try: t = '\n'.join((pg.extract_text() or '') for pg in pypdf.PdfReader(io.BytesIO(p.read_bytes())).pages)
    except Exception as e: t = f'[erro: {type(e).__name__}]'
    (S / (p.stem + '.txt')).write_text(t, encoding='utf-8'); print(p.stem, len(t))
