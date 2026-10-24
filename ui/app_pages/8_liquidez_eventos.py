"""Liquidez e eventos: seleção do papel pela janela anterior à divulgação e produtos de preço com eventos, pelos mesmos serviços da CLI."""
from pathlib import Path
from datetime import date
import io
import json
import os
import polars as pl
import streamlit as st
from marketdata.services.market_tools import calculate_liquidity, event_product, raw_window
from marketdata.services.structured_events import import_events, collect_html
from ui.components.pickers import absolute, path_picker
from ui.utils import tables
from ui.utils.delivery import read_parquet_small

st.title('Liquidez e eventos')
st.caption('Seleção pela janela anterior à divulgação. Ajustes opcionais com cobertura explicitada.')
with st.container(border=True):
    bundle=path_picker('Conjunto estruturado',['data/research/*/market_bundle.json','data/audits/*/market_bundle.json'],key='liquidity_bundle_pick',
                       text_key='liquidity_bundle',kind='dir',parent=True,text_value=os.environ.get('MARKETDATA_MARKET_BUNDLE',''),
                       text_label='Diretório do conjunto estruturado')
    root=absolute(bundle) if bundle else Path('')
    if not bundle or not (root/'market_bundle.json').exists():
        st.info('Informe um conjunto com market_bundle.json, instrumentos, observações, calendário e cotações brutas.',icon=':material/info:');st.stop()
    inst=read_parquet_small(root/'instruments.parquet')
    company=st.selectbox('Empresa',sorted(inst['company_id'].unique().to_list()),key='liquidity_company')
liquidity_tab,events_tab=st.tabs(['Liquidez e seleção','Eventos e produtos de preços'])
def download(label,frame,name):
    buffer=io.BytesIO();frame.write_parquet(buffer);st.download_button(label,buffer.getvalue(),file_name=name,mime='application/octet-stream',icon=':material/download:')
with liquidity_tab:
    left,right=st.columns(2)
    presence=left.slider('Presença mínima nos pregões (%)',0,100,0)/100
    coverage=right.slider('Cobertura mínima (%)',0,100,100)/100
    left,middle,right=st.columns(3)
    volume=left.number_input('Volume médio mínimo por pregão (R$ nominais)',min_value=0.,value=0.)
    history=middle.number_input('Histórico mínimo em dias corridos',min_value=1,value=365)
    maximum=right.number_input('Máxima sequência sem negócio (0 = sem limite)',min_value=0,value=0)
    signature=(bundle,company,presence,volume,coverage,history,maximum)
    st.caption('A regra principal exige 12 meses completos. Dados ausentes não recebem volume zero. Limiares monetários são nominais.')
    if st.button('Calcular liquidez',type='primary',icon=':material/calculate:'):
        try:
            result=calculate_liquidity(root,dict(minimum_presence=presence,minimum_daily_volume=volume,minimum_coverage=coverage,minimum_history_days=history,maximum_no_trade_run=maximum or None),[company])
            st.session_state['liquidity_result']=result
            st.session_state['liquidity_signature']=signature
        except (ValueError,OSError,pl.exceptions.PolarsError) as exc:st.error(str(exc))
    if 'liquidity_result' in st.session_state and st.session_state.get('liquidity_signature')==signature:
        candidates,selected=st.session_state['liquidity_result'];tables.show(selected,alt='Papel representativo selecionado')
        with st.container(horizontal=True):
            download('Baixar candidatos e medidas',candidates,'liquidity_candidates.parquet');download('Baixar seleção',selected,'representative.parquet')
with events_tab:
    st.info('A importação documental não é coleta automática. Ausência de eventos retornados não comprova cobertura completa.')
    path=st.text_input('Arquivo de eventos estruturados (JSON)',value=str(root/'pilot_events.json'))
    if Path(path).is_file():
        try:
            records=import_events(json.loads(Path(path).read_text(encoding='utf8')),inst.to_dicts())
            frame=pl.DataFrame(records,infer_schema_length=None);tables.show(frame,alt='Eventos importados');download('Baixar eventos',frame,'events.parquet')
            ids=sorted({e['instrument_id'] for e in records});sid=st.selectbox('Instrumento do piloto',ids,format_func=lambda x:inst.filter(pl.col('instrument_id')==x)['ticker'][0]+' · '+x[:8])
            left,right=st.columns(2)
            start=left.date_input('Início',value=date(2021,4,20),format='DD/MM/YYYY',key='events_start').isoformat()
            end=right.date_input('Fim',value=date(2021,5,5),format='DD/MM/YYYY',key='events_end').isoformat()
            product=st.segmented_control('Produto',['Cotações brutas','Preço ajustado por quantidade','Índice de retorno total experimental'],default='Cotações brutas',required=True,key='events_product')
            convention=st.segmented_control('Convenção dos proventos',['gross','net'],default='gross',required=True,key='events_convention',
                                            format_func={'gross':'Bruto (antes de impostos)','net':'Líquido (após impostos)'}.get)
            if st.button('Consultar produto',icon=':material/query_stats:'):
                if product=='Cotações brutas':
                    result=raw_window(root,sid,start,end);st.info('Cotações brutas, sem ajustes.')
                else:
                    result,status=event_product(root,records,sid,start,end,convention)
                    st.warning('Cobertura: '+status['status']+' · '+', '.join(status['limitations']))
                cols=['date','ticker','close_per_unit','volume','trades_count']
                if product=='Preço ajustado por quantidade':cols+=['quantity_adjustment_factor','close_quantity_adjusted']
                if product=='Índice de retorno total experimental':cols+=['cash_per_old_share','total_return_index']
                tables.show(result.select(cols),alt=f'Produto: {product}');download('Baixar produto com linhagem e restrições',result,'price_product.parquet')
        except (ValueError,OSError,pl.exceptions.PolarsError) as exc:st.error(str(exc))
    else:st.caption('Informe um arquivo JSON para consultar/importar eventos documentados.')
