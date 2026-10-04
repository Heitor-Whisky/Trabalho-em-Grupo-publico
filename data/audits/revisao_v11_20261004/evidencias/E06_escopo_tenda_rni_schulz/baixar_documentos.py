"""E06: baixa do RAD/ENET (CVM) os pacotes originais dos documentos com efeito na base principal e extrai os PDFs.

Documentos: Tenda 125703 e 125713 (item b) e TIM 136514, 140072, 142522, 144695, 154688 (item a, herança no nível da
observação). Mesma lógica de E05 (frmDownloadDocumento -> ZIP -> XML com ImagemObjetoArquivoPdf em base64), mas só
grava o ZIP, os PDFs e o texto (pdftotext). Downloads já presentes não são refeitos (sha256 conferido contra fontes.json).
Registra cada arquivo em fontes.json (url, arquivo, sha256, bytes, consultado_em UTC, data_disponibilidade = recebimento
na CVM conforme documents_v10g, descrição). Limite 50 MB por arquivo e 300 MB no tema.
Rodar da raiz do projeto.
"""
import base64
import datetime as dt
import hashlib
import io
import json
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import polars as pl
import requests

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
SRC = OUT / 'fontes'
DOCS = {
    '125703': ('BR_CVM_021148', 'Tenda', 'DFP', '2023-03-31', 1),
    '125713': ('BR_CVM_021148', 'Tenda', 'ITR', '2023-03-31', 1),
    '136514': ('BR_CVM_024929', 'TIM', 'ITR', '2024-03-31', 1),
    '140072': ('BR_CVM_024929', 'TIM', 'ITR', '2024-06-30', 1),
    '142522': ('BR_CVM_024929', 'TIM', 'ITR', '2024-09-30', 1),
    '144695': ('BR_CVM_024929', 'TIM', 'DFP', '2024-12-31', 1),
    '154688': ('BR_CVM_024929', 'TIM', 'DFP', '2025-12-31', 1),
}
URL = 'https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}'
LIMIT = 50 * 1024 * 1024
TOTAL_LIMIT = 300 * 1024 * 1024
UA = {'User-Agent': 'Mozilla/5.0 (pesquisa academica; leitura de documento publico CVM)'}


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')


def pdfs_from_xml(body):
    tree = ET.fromstring(body)
    names = [n.text for n in tree.iter('NomeArquivoPdf')]
    out = []
    for i, node in enumerate(tree.iter('ImagemObjetoArquivoPdf')):
        if (node.text or '').strip():
            out.append((i, names[i] if i < len(names) else '', base64.b64decode(node.text)))
    return out


def main():
    SRC.mkdir(parents=True, exist_ok=True)
    reg_path = OUT / 'fontes.json'
    registry = json.loads(reg_path.read_text(encoding='utf8')) if reg_path.exists() else []
    known = {r['arquivo']: r for r in registry}
    docs = pl.read_parquet(ROOT / 'data/audits/v10g_20261003/documents_v10g.parquet',
                           columns=['document_id', 'company_id', 'document_type', 'reference_date', 'filing_version', 'filing_date'])
    pdftotext = shutil.which('pdftotext')
    for seq, (cid, name, kind, ref, version) in DOCS.items():
        meta = docs.filter((pl.col('document_id') == seq) & (pl.col('company_id') == cid)).row(0, named=True)
        assert (meta['document_type'], meta['reference_date'], meta['filing_version']) == (kind, ref, version), meta
        url = URL.format(seq)
        dest = SRC / f'{seq}.zip'
        rel = dest.relative_to(ROOT).as_posix()
        if dest.exists() and rel in known and known[rel]['sha256'] == sha(dest):
            consulted = known[rel]['consultado_em']
        else:
            used = sum(p.stat().st_size for p in SRC.glob('*.zip'))
            if used > TOTAL_LIMIT:
                raise RuntimeError('limite de 300 MB do tema')
            for attempt in range(2):
                try:
                    r = requests.get(url, timeout=(20, 180), headers=UA)
                    r.raise_for_status()
                    if not zipfile.is_zipfile(io.BytesIO(r.content)):
                        raise ValueError('resposta não é ZIP')
                    if len(r.content) > LIMIT:
                        raise ValueError('acima de 50 MB')
                    tmp = dest.with_suffix('.partial')
                    tmp.write_bytes(r.content)
                    tmp.replace(dest)
                    break
                except Exception as exc:  # noqa: BLE001
                    print(seq, 'falha', attempt + 1, exc, flush=True)
                    time.sleep(3)
            else:
                continue
            consulted = now()
            print(seq, 'baixado', dest.stat().st_size, flush=True)
        desc = f'{name} {kind} {ref} v{version} (documento CVM {seq})'
        entries = [(dest, f'Pacote original ENET: {desc}')]
        with zipfile.ZipFile(dest) as z:
            for member in z.namelist():
                body = z.read(member)
                found = []
                if member.lower().endswith(('.dfp', '.itr')) and body.startswith(b'PK'):
                    with zipfile.ZipFile(io.BytesIO(body)) as inner:
                        for m2 in inner.namelist():
                            if Path(m2).name == 'AnexoDocumento.xml':
                                found += pdfs_from_xml(inner.read(m2))
                elif member.lower().endswith('.xml') and b'ImagemObjetoArquivoPdf' in body:
                    found += pdfs_from_xml(body)
                elif member.lower().endswith('.pdf'):
                    found.append((len(found), Path(member).name, body))
                for i, label, data in found:
                    pdf = SRC / f'{seq}_anexo{i}.pdf'
                    if not pdf.exists():
                        pdf.write_bytes(data)
                    entries.append((pdf, f"PDF anexo {i} ('{label}') de {member}: {desc}"))
                    if pdftotext:
                        txt = pdf.with_suffix('.txt')
                        if not txt.exists():
                            subprocess.run([pdftotext, '-enc', 'UTF-8', '-layout', str(pdf), str(txt)], check=True)
                        entries.append((txt, f'Texto extraído (pdftotext -layout) do PDF anexo {i}: {desc}'))
        for path, d in entries:
            rp = path.relative_to(ROOT).as_posix()
            if rp in known:
                continue
            item = {'url': url, 'arquivo': rp, 'sha256': sha(path), 'bytes': path.stat().st_size, 'consultado_em': consulted,
                    'data_disponibilidade': meta['filing_date'], 'base_data_disponibilidade': 'recebimento na CVM (documents_v10g.filing_date)',
                    'company_id': cid, 'document_id': seq, 'descricao': d}
            registry.append(item)
            known[rp] = item
    reg_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding='utf8')
    total = sum(r['bytes'] for r in registry if r['arquivo'].endswith('.zip'))
    print('registrados', len(registry), 'zips MB', round(total / 2**20, 2))


if __name__ == '__main__':
    main()
