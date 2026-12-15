"""E5g: casos relidos no documento citado (trecho do RAD: movimentação da tesouraria, capital, desdobramentos/grupamentos; linha da composição no zip
da CVM), sem passar pelas saídas da medição. Uso: python -I e5g_casos_a_mao.py <pasta de saída>"""
import csv, io, json, re, sys, zipfile
from pathlib import Path
RAD = Path('C:/motor_execucoes/fre_versoes_rad_20261207')
SAF = Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw/safras/20261207')
TP = Path('C:/motor_execucoes/trava_provas_20261210/baixados')
FRE = {'A': ['39913', '43483', '45306'], 'D': ['57251', '57685'], 'F': ['29289'], 'G': ['57877'], 'H': ['10174'], 'I': ['8657'], 'J': ['47850']}
COMP = {'E': [('dfp', 2025, '17.314.329/0001-20'), ('itr', 2026, '17.314.329/0001-20')]}
lista = {r['id_rad']: r for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8', newline=''))}
out = {}
for caso, ids in FRE.items():
    for rid in ids:
        r = lista[rid]
        o = {'id_rad': rid, 'versao': r['versao_lista'], 'entrega': r['data_entrega_lista'], 'zip_sha256': r['zip_sha256'], 'trechos': {}}
        for nome, h in json.loads(r['trechos_sha256']).items():
            txt = (RAD / 'trechos' / rid / nome).read_text('utf8', errors='replace')
            if 'MovimentacaoValoresMobiliariosMantidosTesouraria' in nome:
                mov = []
                for b in re.split(r'<MovimentacaoValoresMobiliariosMantidosTesouraria\w*>', txt)[1:]:
                    v = dict(re.findall(r'<(\w+)>([^<]*)</\1>', b))
                    if v.get('CodigoValorMobiliario') == '1':
                        mov.append({x: v[x] for x in v if x.startswith('QuantidadeFisica') or x in ('CodigoEspecieAcao', 'DataFimExercicioSocial')})
                o['trechos']['movimentacao'] = {'arquivo': nome, 'sha256': h, 'linhas': mov}
            elif 'CapitalSocial.xml' in nome and 'Distribuicao' not in nome:
                cap = [dict(re.findall(r'<(DataAutorizacaoCapital|CodigoTipoCapital|QuantidadeAcoesOrdinarias|QuantidadeAcoesPreferenciais)>([^<]*)<', b))
                       for b in re.split(r'<CapitalSocial\w*>', txt)[1:]]
                o['trechos']['capital'] = {'arquivo': nome, 'sha256': h, 'linhas': [x for x in cap if x]}
            elif 'Desdobramento' in nome:
                ev = [dict(re.findall(r'<(\w+)>([^<]{1,40})</\1>', b)) for b in re.split(r'<DesdobramentoGrupamentoBonificacao\w*>', txt)[1:]]
                o['trechos']['eventos'] = {'arquivo': nome, 'sha256': h, 'linhas': [x for x in ev if x]}
        out.setdefault(caso, []).append(o)
for caso, l in COMP.items():
    for tipo, y, cnpj in l:
        zp = (SAF if y >= 2020 else TP) / f'{tipo}/{tipo}_cia_aberta_{y}.zip'
        z = zipfile.ZipFile(zp)
        n = [x for x in z.namelist() if x.lower().endswith(f'composicao_capital_{y}.csv')][0]
        with z.open(n) as fh:
            rows = [x for x in csv.DictReader(io.TextIOWrapper(fh, encoding='latin1', newline=''), delimiter=';') if x['CNPJ_CIA'] == cnpj]
        out.setdefault(caso, []).append({'zip': zp.name, 'arquivo': n, 'linhas': rows})
json.dump(out, open(Path(sys.argv[1]) / 'casos_a_mao_e5g.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
for caso, l in out.items():
    for o in l:
        print('==', caso, o.get('id_rad') or o.get('zip'), o.get('versao', ''), o.get('entrega', ''))
        for k, t in o.get('trechos', {}).items():
            print('  ', k, json.dumps(t['linhas'], ensure_ascii=False)[:900])
        for x in o.get('linhas', []):
            print('  ', {k: x[k] for k in x if k in ('DT_REFER', 'VERSAO', 'QT_ACAO_ORDIN_CAP_INTEGR', 'QT_ACAO_PREF_CAP_INTEGR', 'QT_ACAO_ORDIN_TESOURO', 'QT_ACAO_PREF_TESOURO')})
