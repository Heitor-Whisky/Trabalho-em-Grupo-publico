"""Semantic validation of annual structured CVM packages, without a census claim."""
import io
import re
import zipfile
from pathlib import Path
import polars as pl

PACKAGE = re.compile(r'^(itr|dfp)_cia_aberta_(\d{4})\.zip$', re.I)
MEMBER = re.compile(r'^(itr|dfp)_cia_aberta(?:_(BPA|BPP|DRE|DRA|DVA|DMPL|DFC_MI|DFC_MD)_(con|ind))?_(\d{4})\.csv$', re.I)
REQUIRED = {'CNPJ_CIA','CD_CVM','DT_REFER','VERSAO','CD_CONTA','DS_CONTA','VL_CONTA'}
ROOT_REQUIRED = {'CNPJ_CIA','DT_REFER','VERSAO'}
# Without these the parser assumes UNIDADE, REAL and ÚLTIMO: a missing scale is a 1000x error. Every package from 2010 to 2026 has
# them in every statement; older layouts stay tolerated, so the absence is a layout change only from this year on.
LAYOUT_COLUMNS = {'ESCALA_MOEDA','MOEDA','ORDEM_EXERC'}
LAYOUT_ENFORCED_FROM = 2024


def package_validator(name):
    match=PACKAGE.match(Path(name).name)
    if not match:return None
    return lambda path: validate_cvm_package(path,match[1].lower(),int(match[2]))


class CVMContentError(ValueError):
    def __init__(self, report):
        self.report = report
        super().__init__('Invalid CVM package: ' + '; '.join(report['issues']))


def read_cvm_csv(content, name):
    if not content.strip():
        raise ValueError('zero_bytes_or_blank_csv')
    try:
        frame=pl.read_csv(io.BytesIO(content),separator=';',encoding='latin1',infer_schema=False,ignore_errors=False)
    except pl.exceptions.ComputeError as exc:
        # Historical literal quotes in descriptions: accept only exact physical widths.
        lines=content.decode('latin1').splitlines();width=len(lines[0].split(';'))
        if any(len(line.split(';'))!=width for line in lines if line):
            raise ValueError('malformed_csv_rows: '+name) from exc
        frame=pl.read_csv(io.BytesIO(content),separator=';',encoding='latin1',quote_char=None,infer_schema=False)
        frame=frame.with_columns(pl.all().str.strip_prefix('"').str.strip_suffix('"'))
    return frame


def validate_cvm_package(path, kind=None, year=None):
    """Missing root metadata is partial, not rejection of legitimate older accounts.

    Optional statements are never required. One valid, header-only statement is
    a valid empty member. A bad member cannot masquerade as an empty selection.
    Full source completeness cannot be certified by this structural contract.
    """
    inferred=PACKAGE.match(Path(path).name)
    if inferred:
        kind=kind or inferred[1].lower();year=year or int(inferred[2])
    report={'status':'invalid','usable':False,'kind':kind,'year':year,'issues':[],
            'members':[],'usable_members':[],'root_member':None,'coverage_certified':False}
    try:
        with zipfile.ZipFile(path) as z:
            bad=z.testzip()
            if bad:raise ValueError('crc_failed: '+bad)
            names=z.namelist()
            if len(names)!=len(set(names)):raise ValueError('duplicate_zip_member')
            for name in names:
                m=MEMBER.match(name)
                if not m:
                    continue
                if kind is None:kind=m[1].lower();report['kind']=kind
                if year is None:year=int(m[4]);report['year']=year
                member={'name':name,'status':'invalid','rows':0,'issues':[]}
                try:
                    if m[1].lower()!=kind or int(m[4])!=int(year):
                        raise ValueError('document_type_or_year_mismatch')
                    f=read_cvm_csv(z.read(name),name)
                    required=REQUIRED if m[2] else ROOT_REQUIRED
                    missing=required-set(f.columns)
                    if missing:raise ValueError('missing_columns: '+','.join(sorted(missing)))
                    if f.height:
                        invalid=f.select((pl.col('DT_REFER').str.to_date('%Y-%m-%d',strict=False).is_null()|
                            (pl.col('DT_REFER').str.slice(0,4)!=str(year))|
                            pl.col('VERSAO').cast(pl.Int64,strict=False).is_null()).any()).item()
                        if invalid:raise ValueError('invalid_reference_date_version_or_year')
                        if m[2]:
                            value=pl.col('VL_CONTA').str.replace_all(',','.').cast(pl.Float64,strict=False)
                            invalid=f.select((pl.col('VL_CONTA').is_not_null()&(~value.is_finite()|value.is_null())).any()).item()
                            if invalid:raise ValueError('invalid_account_value')
                    member.update(status='valid_empty' if not f.height else 'valid',rows=f.height)
                    absent=LAYOUT_COLUMNS-set(f.columns) if m[2] and int(year)>=LAYOUT_ENFORCED_FROM else None
                    if absent:
                        issue='layout_columns_missing: '+','.join(sorted(absent))
                        member['issues'].append(issue);report['issues'].append(name+': '+issue)
                    if m[2]:report['usable_members'].append(name)
                    else:report['root_member']=name
                except (ValueError,pl.exceptions.PolarsError) as exc:
                    member['issues'].append(str(exc));report['issues'].append(name+': '+str(exc))
                report['members'].append(member)
            if not report['usable_members']:
                report['issues'].append('no_valid_statement_members')
            else:
                report['usable']=True
                if report['root_member'] is None:report['issues'].append('filing_metadata_missing_or_invalid')
                report['status']='partial' if report['issues'] else 'valid'
    except (OSError,ValueError,zipfile.BadZipFile,RuntimeError,EOFError) as exc:
        report['issues'].append(type(exc).__name__+': '+str(exc))
    return report
