"""Baixa do RAD da CVM os documentos lidos nesta prova. Só grava bytes; nada é executado. python -I baixar.py <pasta dos pacotes> <registro fontes.json>
Um pedido por vez, com pausa de 3 s. Só guarda um ZIP inteiro com membro da companhia esperada; a primeira outra resposta ou erro de rede para a execução.
Cópia da lógica de data/audits/receita_apresentacao_20261129/conferencia_50pct_20261130/baixar.py, com a pasta dos pacotes fora do repositório."""
import datetime, hashlib, io, json, sys, time, zipfile
from pathlib import Path
import httpx
D, REG = Path(sys.argv[1]), Path(sys.argv[2])
WANTED = {'011207': ['26129', '36116', '36134', '36117', '36118', '36120'],
          '022012': ['76804', '78751', '81207', '83063', '86471', '86506', '30241', '32380', '24656', '72387']}
reg = json.loads(REG.read_text('utf8')) if REG.exists() else []
done = {r['sequencia']: r for r in reg}
with httpx.Client(headers={'User-Agent': 'Mozilla/5.0 (compatible; marketdata-pesquisa-academica)'}, timeout=180, follow_redirects=False) as client:
    for company, numbers in WANTED.items():
        for n in numbers:
            path = D / company / f'{n}.zip'
            if n in done and path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == done[n]['sha256']:
                continue
            time.sleep(3)
            url = f'https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={n}'
            try:
                r = client.get(url)
            except httpx.HTTPError as exc:
                raise SystemExit(f'erro de rede em {n}: {exc!r}')
            b = r.content
            if r.status_code != 200 or not b.startswith(b'PK\x03\x04') or zipfile.ZipFile(io.BytesIO(b)).testzip():
                raise SystemExit(f'parei em {n}: {r.status_code} {r.headers.get("content-type")} {len(b)} {b[:200]!r}')
            names = zipfile.ZipFile(io.BytesIO(b)).namelist()
            if not any(company in x for x in names):
                raise SystemExit(f'{n}: nenhum membro da companhia {company}: {names[:6]}')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b)
            reg = [x for x in reg if x['sequencia'] != n] + [{'company_id': f'BR_CVM_{company}', 'sequencia': n, 'arquivo': path.relative_to(D).as_posix(), 'bytes': len(b),
                                                              'sha256': hashlib.sha256(b).hexdigest(), 'url': url, 'membros': names[:6],
                                                              'consultado_em': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}]
            REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), 'utf8')
            print(company, n, len(b), names[:2], flush=True)
print('registrados', len(reg))
