"""Consistência das contas CVM: contas originais, conciliações e tratamento documental, pelo mesmo serviço da linha de comando."""
import io,json,hashlib,zipfile
import streamlit as st
import polars as pl
from pathlib import Path
from marketdata.services import accounting_controls
from marketdata.services.accounting_controls import AccountingControls,affected_indicators
from ui.utils import tables

TABLES={'accounts':'Original e tratado','controls':'Conciliações e motivos','corrections':'Correções e fontes','scale_alerts':'Alertas de escala',
        'raw_accounts':'Dados originais','affected_indicators':'Indicadores dependentes'}


def package(result,mode,cutoff,raw,rules_raw,service_sha256):
    """ZIP with every table and the manifest, built once per validation (bytes)."""
    payload=io.BytesIO()
    with zipfile.ZipFile(payload,'w',zipfile.ZIP_DEFLATED) as z:
        for name,frame in result.items():
            b=io.BytesIO();frame.write_parquet(b);z.writestr(name+'.parquet',b.getvalue())
        z.writestr('manifest.json',json.dumps({'mode':mode,'as_of_date':str(cutoff) if mode=='as_of' else None,'input_sha256':hashlib.sha256(raw).hexdigest(),'service_sha256':service_sha256,'rules':json.loads(rules_raw)},ensure_ascii=False))
    return payload.getvalue()


def render():
    st.title('Consistência das contas CVM')
    st.caption('Consulte contas originais, conciliações e tratamento documental. Alertas de escala não corrigem valores automaticamente.')
    with st.container(border=True):
        st.subheader('Arquivos', icon=':material/upload_file:')
        source=st.file_uploader('Contas CVM em Parquet',type=['parquet'],key='controls_source',
                                help='Por exemplo, a tabela statements de uma extração da CVM (Extrair e exportar).')
        left,right=st.columns(2)
        rules=left.file_uploader('Regras documentadas (JSON, opcional)',type=['json'],key='controls_rules')
        analytics=right.file_uploader('Indicadores com linhagem (Parquet, opcional)',type=['parquet'],key='controls_analytics')
        left,right=st.columns(2,vertical_alignment='bottom')
        with left:
            mode=st.segmented_control('Versões',['all','latest','as_of'],default='all',required=True,
                                      format_func={'all':'Todas as versões','latest':'Última versão','as_of':'Disponível até uma data'}.get,key='controls_mode')
        cutoff=right.date_input('Disponível até',disabled=mode!='as_of',key='controls_date',format='DD/MM/YYYY')
    if source is None:
        st.info('Escolha uma exportação de contas CVM. Não é necessária uma planilha da pesquisa.', icon=':material/info:')
        return
    raw=source.getvalue();rules_raw=rules.getvalue() if rules else b'{"rules":[]}'
    analytical_raw=analytics.getvalue() if analytics else b''
    service_sha256=hashlib.sha256(Path(accounting_controls.__file__).read_bytes()).hexdigest()
    signature=hashlib.sha256(raw+rules_raw+analytical_raw+str((mode,cutoff,service_sha256)).encode()).hexdigest()
    if st.session_state.get('controls_signature')!=signature:
        st.session_state.pop('controls_result',None);st.session_state.pop('controls_zip',None)
    if st.button('Validar e preparar exportação',key='controls_run',type='primary',icon=':material/fact_check:'):
        try:
            with st.spinner('Validando as contas…'):
                df=pl.read_parquet(io.BytesIO(raw));svc=AccountingControls(json.loads(rules_raw))
                result=svc.transform(df,mode,str(cutoff) if mode=='as_of' else None)
                result['scale_alerts']=svc.scale_alerts(result['accounts'])
                result['raw_accounts']=df
                if analytics:result['affected_indicators']=affected_indicators(pl.read_parquet(io.BytesIO(analytical_raw)),result['accounts'])
            st.session_state['controls_result']=result;st.session_state['controls_signature']=signature
            st.session_state['controls_zip']=package(result,mode,cutoff,raw,rules_raw,service_sha256)
        except Exception as exc:st.error(f'Não foi possível validar as contas: {exc}')
    result=st.session_state.get('controls_result')
    if result is not None:
        controls=result['controls']
        if controls.height:
            counts=controls.group_by('status').len().sort('len',descending=True)
            st.table(counts.rename({'status':'Situação','len':'Conciliações'}).to_pandas(),border='horizontal',hide_index=True,width='content')
        st.warning('Conciliações aprovadas não certificam todos os valores. Ausência de componentes é não verificável. Os dados brutos permanecem disponíveis.')
        product=st.selectbox('Tabela',list(result),key='controls_table',format_func=lambda x:TABLES.get(x,x))
        tables.show(result[product].head(100),alt=f'Prévia: {TABLES.get(product,product)}')
        st.caption('Prévia de até 100 linhas; o ZIP contém todas as tabelas completas e o manifesto.')
        st.download_button('Baixar contas, controles e evidências',st.session_state['controls_zip'],'controles_cvm.zip','application/zip',
                           type='primary',icon=':material/download:')

if __name__=='__main__':render()
