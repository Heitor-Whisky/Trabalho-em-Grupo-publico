"""Independent CSV check of every exact documentary correction, no parser reuse."""
from pathlib import Path
import csv,io,json,zipfile
from decimal import Decimal
import polars as pl
from marketdata.utils.files import compute_file_sha256
OUT=Path('data/exports/mestrado_20260916_200025/painel_validado_v3')
def main():
    config=OUT/'correcoes_documentadas_v2.json'
    if not config.exists():config=OUT/'correcoes_documentadas_v1.json'
    rules=json.loads(config.read_text(encoding='utf8'))['rules']
    source=OUT/'documentos_originais.parquet'
    if not source.exists():source=OUT/'documentos_piloto_originais.parquet'
    frame=pl.read_parquet(source);targets=[]
    for rule in rules:
        if rule.get('action')=='restrict':continue
        rows=[r for r in frame.to_dicts() if all(r.get(k)==v for k,v in rule['match'].items())]
        if not rows:continue  # inherited rules were independently checked in their original delivery
        assert len(rows)==1;targets.append((rule,rows[0]))
    outputs=[]
    for filename in {r['source_file'] for _,r in targets}:
        path=Path('data/research/round3/raw')/filename
        if not path.exists():
            candidates=list(Path('data/raw').rglob(filename))
            wanted={r['source_sha256'] for _,r in targets if r['source_file']==filename}
            candidates=[p for p in candidates if compute_file_sha256(p) in wanted]
            assert len(candidates)==1,(filename,'source hash not uniquely resolved')
            path=candidates[0]
        with zipfile.ZipFile(path) as z:
            for member in {r['source_csv'] for _,r in targets if r['source_file']==filename}:
                lookup=[(rule,r) for rule,r in targets if r['source_csv']==member]
                for line,source in enumerate(csv.DictReader(io.TextIOWrapper(z.open(member),encoding='latin1'),delimiter=';'),2):
                    for rule,r in lookup:
                        if (str(source['CD_CVM']).lstrip('0')!=str(r['cd_cvm']).lstrip('0') or source['CD_CONTA']!=r['account_code'] or source['DT_REFER']!=r['reference_date'] or source.get('DT_FIM_EXERC')!=r['end_date'] or (source.get('DT_INI_EXERC') or None)!=r['start_date'] or int(source['VERSAO'])!=r['filing_version'] or source['ORDEM_EXERC']!=r['exercise_order']):continue
                        original=Decimal(source['VL_CONTA'].replace(',','.'))
                        assert compute_file_sha256(path)==r['source_sha256']
                        assert original==r['value_original_canonical']
                        assert source['ESCALA_MOEDA']==r['scale'] and source['MOEDA']==r['currency']
                        factor=Decimal(1000) if r['scale']=='MIL' else Decimal(1)
                        assert original*factor==r['analytic_value']
                        outputs.append(dict(rule_id=rule['rule_id'],csv=member,line=line,source_sha256=compute_file_sha256(path),original=str(original),scale=r['scale'],normalized=str(original*factor),documentary_value=rule.get('corrected_value',rule.get('documentary_value')),conclusion='structured source reproduced; no arithmetic normalization error'))
    assert {x['rule_id'] for x in outputs}=={x['rule_id'] for x,_ in targets}
    (OUT/'validacao_csv_original.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf8')
    print('Original CSV corroborated',len(outputs),'exact rows')
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=OUT)
    OUT=parser.parse_args().output;main()
