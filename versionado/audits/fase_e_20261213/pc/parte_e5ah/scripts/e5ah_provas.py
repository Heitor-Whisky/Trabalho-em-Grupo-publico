"""E5ah: lê os trechos dos FRE/ITR baixados do RAD (versões que os dados abertos não guardam) e as linhas dos zips dos dados abertos já extraídas
por e5ah_brutos.py; lista os pares do ledger por espécie (UNT conta como PN, como no e01) e o índice do IPE dos itens 3 a 5. Só lê.
Uso: python -I e5ah_provas.py <rad_dir> <fontes_ff3> <pacote_dados> <saidas>"""
import sys, csv, json, hashlib, re, os
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
RAD, FT, PAC, OUT = (Path(x) for x in sys.argv[1:5])
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
tre = {r['id_rad']: r for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8'))}
ALVOS = {'021636': ['4787', '5763', '6620', '100847', '102792'], '020028': ['1812', '3836', '4519'], '016101': ['146498', '147220', '148981', '149426'],
         '007870': ['1424'], '008672': ['109146', '110516'], '013765': ['2243'], '022365': ['4734']}
TAG = re.compile(r'<(\w+)>([^<]*)</\1>')
linhas = []
for cd, ids in ALVOS.items():
    for i in ids:
        t = tre.get(i)
        pasta = RAD / 'trechos' / i
        if not t or not pasta.exists():
            linhas.append({'cd': cd, 'doc_id': i, 'quadro': 'NAO_LOCALIZADO'}); continue
        for f in sorted(pasta.iterdir()):
            n = f.name
            q = '17.1' if ('CapitalSocial.xml' in n or 'InformacoesCapitalSocial' in n) else '17.3' if 'DesdobramentoGrupamento' in n else '17.2' if 'AumentoCapital' in n else None
            if not q:
                continue
            txt = f.read_text(encoding='utf-8', errors='replace')
            blocos = re.split(r'</CapitalSocial>|</XmlFormularioReferenciaDadosFREFormularioCapitalSocialValoresMobiliariosInformacoesCapitalSocial>|</DesdobramentoGrupamentoBonificacao>|</AumentoCapitalEmissor>', txt)
            for b in blocos:
                kv = {k: v for k, v in TAG.findall(b) if v.strip()}
                if not any('Quantidade' in k or 'Qtd' in k for k in kv):
                    continue
                trecho = '; '.join(f'{k}={v}' for k, v in kv.items() if k not in ('NumeroSequencialDocumento',))
                linhas.append({'cd': cd, 'doc_id': i, 'versao': t['versao_lista'], 'entrega': t['data_entrega_lista'], 'quadro': q, 'arquivo': n,
                               'zip_sha256': t['zip_sha256'], 'trecho_sha256': sha(f), 'trecho_literal': trecho})
with open(OUT / 'rad_trechos_alvos.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, ['cd', 'doc_id', 'versao', 'entrega', 'quadro', 'arquivo', 'zip_sha256', 'trecho_sha256', 'trecho_literal']); w.writeheader(); w.writerows(linhas)
for r in linhas:
    if r['quadro'] in ('17.1', '17.3', 'NAO_LOCALIZADO') or r['cd'] in ('013765', '022365'):
        print(r['cd'], r['doc_id'], r.get('entrega'), r['quadro'], (r.get('trecho_literal') or '')[:230])
# composição do ITR 10724 (020028, 30/06/2011) e de ITRs 2011-2012 da 022365 se houver
print('\n### composições arquivadas')
for rel in ('recuperacoes_v220/composicao/xml/10724',):
    for f in sorted((FT / rel).iterdir()):
        if 'Composicao' in f.name:
            kv = TAG.findall(f.read_text(encoding='utf-8', errors='replace'))
            print(rel, f.name, sha(f), [x for x in kv if 'Quantidade' in x[0] or 'Qtd' in x[0]][:8])
# pares do ledger por espécie (UNT -> PN, como e01_eventos.py:143)
import polars as pl
c = pl.col
led = pl.read_parquet(PAC / 'eventos_ledger.parquet')
print('\n### ledger colunas', led.columns)
led = led.with_columns(pl.when(c('classe') == 'ON').then(pl.lit('ON')).otherwise(pl.lit('PN')).alias('esp'))
a = led.select('company_id', 'esp', 'evento_id', 'classe', 'data_ex', 'label', 'razao', 'fontes')
p = a.join(a, on=['company_id', 'esp'], suffix='_b').filter((c('evento_id') < c('evento_id_b')) & ((c('data_ex') - c('data_ex_b')).dt.total_days().abs() <= 10)
                                                          & (((c('razao') / c('razao_b')) - 1).abs() <= 0.01))
p = p.sort('company_id', 'data_ex')
p.write_csv(OUT / 'pares_ledger_especie.csv')
pl.Config.set_tbl_rows(100); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(30); pl.Config.set_tbl_cols(20)
print('### pares por espécie:', p.height, '| companhias:', p['company_id'].n_unique(), '| com mesma data:', p.filter(c('data_ex') == c('data_ex_b')).height)
print(p.select('company_id', 'esp', 'classe', 'classe_b', 'data_ex', 'data_ex_b', 'razao', 'razao_b', 'fontes', 'fontes_b', 'label', 'label_b'))
print(p.group_by('classe', 'classe_b').len().sort('len', descending=True))
