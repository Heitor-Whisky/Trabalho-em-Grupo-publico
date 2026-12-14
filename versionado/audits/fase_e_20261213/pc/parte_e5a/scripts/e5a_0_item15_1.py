"""E5a passo 0: a linha AcoesTesouraria do item 15.1 (posição acionária) do FRE, lida dos zips do RAD que ficaram no PC.

O item 15.1 não está nos trechos (nenhum dos 25.012 trechos de fre_versoes_rad_20261207 traz ControleAcionario.xml); está dentro do .fre de cada
pacote do RAD, em ControleAcionario.xml. Só 720 pacotes FRE não foram apagados depois da extração dos trechos, então a cobertura é parcial.
Lê só os pacotes das companhias da T1 (docs_pendentes.csv). Biblioteca padrão apenas; rodar com python -I (os zips são dados baixados).
A posição não tem data no XML (DataComposicaoCapitalSocial vem 0001-01-01): a data é a de referência do FRE (o ano no nome do .fre, 1º de janeiro).
A fração é quantidade / capital da classe: o lido no mesmo pacote (leitura_trecho), como na movimentação da tesouraria, ou, sem leitura (os pacotes
que ficaram estão como sem_leitura), a linha Total do topo do próprio item 15.1.
Uso: python -I e5a_0_item15_1.py <docs_pendentes.csv> <pasta do RAD> <saida.csv>"""
import csv, hashlib, io, json, re, sys, zipfile
csv.field_size_limit(10**9)
docs, rad, saida = sys.argv[1], sys.argv[2], sys.argv[3]
cvms = {int(r['company_id'][-6:]) for r in csv.DictReader(open(docs, encoding='utf8', newline=''))}
BLOCO = re.compile(rb'<ControleAcionarioAcionista>(.*?)</ControleAcionarioAcionista>', re.S)
TAG = re.compile(rb'<(TipoRegistro|QuantidadeAcoesOrdinarias|PercentualAcoesOrdinarias|QuantidadeAcoesPreferenciais|PercentualAcoesPreferenciais|'
                 rb'IdentificacaoAcionistaRelacionado)>([^<]*)<')
out, vistos, sem = [], 0, []
for r in csv.DictReader(open(f'{rad}/trechos.csv', encoding='utf-8', newline='')):
    if r['tipo_doc'] != 'FRE' or r['zip_apagado'] != 'nao':
        continue
    nomes = json.loads(r['trechos_sha256'] or '{}')
    cds = {int(k[:6]) for k in nomes if re.match(r'^\d{18}\.', k)}
    if len(cds) != 1 or not (cds & cvms):
        continue
    (cv,) = cds
    zp = f"{rad}/{r['id_rad']}.zip"
    try:
        z = zipfile.ZipFile(zp)
    except FileNotFoundError:
        sem.append((r['id_rad'], 'zip_ausente'))
        continue
    vistos += 1
    h = hashlib.sha256(open(zp, 'rb').read()).hexdigest()
    fres = [n for n in z.namelist() if n.lower().endswith('.fre')]
    if len(fres) != 1:
        sem.append((r['id_rad'], 'sem_fre_interno'))
        continue
    ref = re.match(r'^\d{6}(\d{4})(\d{2})(\d{2})', fres[0])
    ref = f'{ref.group(1)}-{ref.group(2)}-{ref.group(3)}' if ref else None
    f = zipfile.ZipFile(io.BytesIO(z.read(fres[0])))
    membros = [n for n in f.namelist() if n.endswith('ControleAcionario.xml')]
    if len(membros) != 1:
        sem.append((r['id_rad'], 'sem_ControleAcionario'))
        continue
    b = f.read(membros[0])
    hm = hashlib.sha256(b).hexdigest()
    cap = json.loads(r['leitura_trecho'] or 'null') or {}
    achou = False
    blocos = [{k.decode(): x.decode('latin1').strip() for k, x in TAG.findall(bl)} for bl in BLOCO.findall(b)]
    topo = [v for v in blocos if v.get('IdentificacaoAcionistaRelacionado', '0') in ('0', '')]
    total = [v for v in topo if v.get('TipoRegistro') == 'Total']
    # o capital da classe: o da leitura do trecho, se houver; senão, a linha Total do topo do próprio item 15.1 (soma da posição acionária)
    if not cap and len(total) == 1:
        cap = {'ON': float(total[0].get('QuantidadeAcoesOrdinarias') or 0), 'PN': float(total[0].get('QuantidadeAcoesPreferenciais') or 0)}
        origem_cap = 'total_15_1'
    else:
        origem_cap = 'leitura_trecho' if cap else None
    for v in topo:
        if v.get('TipoRegistro') != 'AcoesTesouraria':
            continue
        achou = True
        for k, q, p in (('ON', 'QuantidadeAcoesOrdinarias', 'PercentualAcoesOrdinarias'), ('PN', 'QuantidadeAcoesPreferenciais', 'PercentualAcoesPreferenciais')):
            qt = float(v[q]) if v.get(q) else None
            out.append({'fonte': 'posicao_acionaria_15_1_rad', 'id': r['id_rad'], 'cd_cvm': cv, 'versao': r['versao_lista'], 'classe': k,
                        'data_posicao': ref, 'entregue': r['data_entrega_lista'], 'quantidade': qt, 'percentual_xml': v.get(p),
                        'capital_classe': cap.get(k), 'origem_capital': origem_cap, 'fracao': (qt / cap[k]) if (qt is not None and cap.get(k)) else None,
                        'arquivo': f"RAD {r['id_rad']} {fres[0]}/{membros[0]}", 'sha256': f'{h} | {hm}'})
    if not achou:
        sem.append((r['id_rad'], 'sem_linha_AcoesTesouraria'))
with open(saida, 'w', newline='', encoding='utf8') as fo:
    w = csv.DictWriter(fo, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
with open(saida.replace('.csv', '_sem_linha.csv'), 'w', newline='', encoding='utf8') as fo:
    w = csv.writer(fo)
    w.writerow(['id_rad', 'causa'])
    w.writerows(sem)
print('pacotes lidos', vistos, 'observações', len(out), 'pacotes sem a linha', len(sem))
