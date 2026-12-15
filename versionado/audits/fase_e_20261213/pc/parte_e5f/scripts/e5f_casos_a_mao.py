"""E5f: cinco casos grandes lidos no documento citado (trecho do RAD ou linha da composição no zip da CVM), sem passar pelas saídas da medição.
Uso: python -I e5f_casos_a_mao.py <pasta de saída>"""
import csv, io, json, re, sys, zipfile
from pathlib import Path
RAD = Path('C:/motor_execucoes/fre_versoes_rad_20261207')
SAF = Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw/safras/20261207')
CASOS = [('A', 'BR_CVM_006173', 'ON', '45306'), ('B', 'BR_CVM_020451', 'ON', '66936'), ('C', 'BR_CVM_016101', 'ON', '66322'), ('D', 'BR_CVM_020710', 'ON', '57251')]
lista = {r['id_rad']: r for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8', newline=''))}
out = []
for caso, cid, k, rid in CASOS:
    r = lista[rid]
    nomes = json.loads(r['trechos_sha256'])
    blocos = []
    for nome, h in nomes.items():
        if 'MovimentacaoValoresMobiliariosMantidosTesouraria' in nome or 'CapitalSocial' in nome or 'Desdobramento' in nome or 'Grupamento' in nome:
            txt = (RAD / 'trechos' / rid / nome).read_text('utf8', errors='replace')
            if 'Movimentacao' in nome:
                mov = []
                for b in re.split(r'<MovimentacaoValoresMobiliariosMantidosTesouraria\w*>', txt)[1:]:
                    v = dict(re.findall(r'<(\w+)>([^<]*)</\1>', b))
                    if v.get('CodigoValorMobiliario') == '1':
                        mov.append({x: v[x] for x in v if x.startswith('QuantidadeFisica') or x in ('CodigoEspecieAcao', 'DataFimExercicioSocial')})
                blocos.append({'trecho': nome, 'sha256': h, 'movimentacao': mov})
            else:
                t = dict(re.findall(r'<(\w+)>([^<]{1,60})</\1>', txt))
                blocos.append({'trecho': nome, 'sha256': h, 'capital': {x: t.get(x) for x in ('DataAutorizacaoCapital', 'QuantidadeAcoesOrdinarias', 'QuantidadeAcoesPreferenciais')}})
    out.append({'caso': caso, 'company_id': cid, 'classe': k, 'id_rad': rid, 'entrega': r['data_entrega_lista'], 'versao': r['versao_lista'], 'zip_sha256': r['zip_sha256'],
                'trechos': blocos})
# E: composição do DFP 155861 (023574, PN) no zip da CVM
z = zipfile.ZipFile(SAF / 'dfp/dfp_cia_aberta_2025.zip')
n = [x for x in z.namelist() if x.lower().endswith('composicao_capital_2025.csv')][0]
with z.open(n) as fh:
    rows = [x for x in csv.DictReader(io.TextIOWrapper(fh, encoding='latin1', newline=''), delimiter=';') if x['DT_REFER'] == '2025-12-31' and x['CNPJ_CIA'] == '17.314.329/0001-20']
out.append({'caso': 'E', 'company_id': 'BR_CVM_023574', 'classe': 'PN', 'zip': 'dfp_cia_aberta_2025.zip', 'arquivo': n, 'linhas': rows})
json.dump(out, open(Path(sys.argv[1]) / 'casos_a_mao.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
for o in out:
    print(o['caso'], o['company_id'], o.get('id_rad'), o.get('entrega'))
    for b in o.get('trechos', []):
        print('  ', b['trecho'][-60:], b.get('movimentacao') or b.get('capital'))
    for x in o.get('linhas', []):
        print('  ', x)
