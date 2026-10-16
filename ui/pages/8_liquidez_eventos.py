"""Optional market products, using the same services as the CLI."""
from pathlib import Path
import io
import json
import os
import polars as pl
import streamlit as st
from marketdata.services.market_tools import calculate_liquidity, event_product, raw_window
from marketdata.services.structured_events import import_events, collect_html

st.title('Liquidez e eventos')
st.caption('Seleção pela janela anterior à divulgação. Ajustes opcionais com cobertura explicitada.')
bundle=st.text_input('Diretório do conjunto estruturado',value=os.environ.get('MARKETDATA_MARKET_BUNDLE',''))
root=Path(bundle)
if not (root/'market_bundle.json').exists():
    st.info('Informe um conjunto com market_bundle.json, instrumentos, observações, calendário e cotações brutas.');st.stop()
inst=pl.read_parquet(root/'instruments.parquet')
company=st.selectbox('Companhia',sorted(inst['company_id'].unique().to_list()))
liquidity_tab,events_tab=st.tabs(['Liquidez e seleção','Eventos e produtos de preços'])
def download(label,frame,name):
    buffer=io.BytesIO();frame.write_parquet(buffer);st.download_button(label,buffer.getvalue(),file_name=name,mime='application/octet-stream')
with liquidity_tab:
    presence=st.slider('Presença mínima nos pregões (%)',0,100,0)/100
    volume=st.number_input('Volume médio mínimo por pregão (R$ nominais)',min_value=0.,value=0.)
    coverage=st.slider('Cobertura mínima (%)',0,100,100)/100
    history=st.number_input('Histórico mínimo em dias corridos',min_value=1,value=365)
    maximum=st.number_input('Máxima sequência sem negócio (0 = sem limite)',min_value=0,value=0)
    signature=(bundle,company,presence,volume,coverage,history,maximum)
    st.caption('A regra principal exige 12 meses completos. Dados ausentes não recebem volume zero. Limiares monetários são nominais.')
    if st.button('Calcular liquidez',type='primary'):
        try:
            result=calculate_liquidity(root,dict(minimum_presence=presence,minimum_daily_volume=volume,minimum_coverage=coverage,minimum_history_days=history,maximum_no_trade_run=maximum or None),[company])
            st.session_state['liquidity_result']=result
            st.session_state['liquidity_signature']=signature
        except (ValueError,OSError,pl.exceptions.PolarsError) as exc:st.error(str(exc))
    if 'liquidity_result' in st.session_state and st.session_state.get('liquidity_signature')==signature:
        candidates,selected=st.session_state['liquidity_result'];st.dataframe(selected,use_container_width=True)
        download('Exportar candidatos e medidas',candidates,'liquidity_candidates.parquet');download('Exportar seleção',selected,'representative.parquet')
with events_tab:
    st.info('A importação documental não é coleta automática. Ausência de eventos retornados não comprova cobertura completa.')
    path=st.text_input('Arquivo de eventos estruturados (JSON)',value=str(root/'pilot_events.json'))
    if Path(path).is_file():
        try:
            records=import_events(json.loads(Path(path).read_text(encoding='utf8')),inst.to_dicts())
            frame=pl.DataFrame(records,infer_schema_length=None);st.dataframe(frame,use_container_width=True);download('Exportar eventos',frame,'events.parquet')
            ids=sorted({e['instrument_id'] for e in records});sid=st.selectbox('Instrumento do piloto',ids,format_func=lambda x:inst.filter(pl.col('instrument_id')==x)['ticker'][0]+' — '+x[:8])
            start=st.text_input('Início (AAAA-MM-DD)',value='2021-04-20');end=st.text_input('Fim (AAAA-MM-DD)',value='2021-05-05')
            product=st.selectbox('Produto',['Cotações brutas','Preço ajustado por quantidade','Índice de retorno total experimental'])
            convention=st.selectbox('Convenção dos proventos',['gross','net'],format_func={'gross':'Bruto (antes de impostos)','net':'Líquido (após impostos)'}.get)
            if st.button('Consultar produto'):
                if product=='Cotações brutas':
                    result=raw_window(root,sid,start,end);st.info('Cotações brutas, sem ajustes.')
                else:
                    result,status=event_product(root,records,sid,start,end,convention)
                    st.warning('Cobertura: '+status['status']+' — '+', '.join(status['limitations']))
                cols=['date','ticker','close_per_unit','volume','trades_count']
                if product=='Preço ajustado por quantidade':cols+=['quantity_adjustment_factor','close_quantity_adjusted']
                if product=='Índice de retorno total experimental':cols+=['cash_per_old_share','total_return_index']
                st.dataframe(result.select(cols),use_container_width=True);download('Exportar produto com linhagem e restrições',result,'price_product.parquet')
        except (ValueError,OSError,pl.exceptions.PolarsError) as exc:st.error(str(exc))
    else:st.caption('Informe um arquivo JSON para consultar/importar eventos documentados.')
