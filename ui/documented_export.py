"""Configured documented export, sharing the CLI's public exporter."""
import json
import os
from pathlib import Path
import polars as pl
import streamlit as st
from marketdata.exporting.documented import build_payload, export_documented
from marketdata.utils.files import compute_file_sha256


def render_documented_export():
    config = st.text_input('Configuração da base documentada (JSON)', key='documented_config')
    destination = st.text_input('Novo arquivo Excel de saída (opcional)', key='documented_destination')
    if not config: return
    try:
        cfg, payload, sources = build_payload(config)
        signature = (compute_file_sha256(Path(config)), tuple(sorted(sources.items())), destination)
        st.caption('A configuração identifica políticas, variantes, fontes e limitações. As abas permanecem separadas; nulos não são preenchidos.')
        names = [s['name'] for s in payload['sheets']]
        chosen = st.selectbox('Consultar tabela', names, key='documented_sheet')
        spec = next(s for s in payload['sheets'] if s['name'] == chosen)
        st.write(f"{len(spec['rows']):,} registros. Prévia de até 100 linhas; o Excel preserva todas as linhas.")
        st.dataframe(pl.DataFrame(spec['rows'][:100], schema=spec['columns'], orient='row', infer_schema_length=None), hide_index=True)
        if st.button('Gerar Excel documentado', key='documented_generate'):
            target = Path(destination) if destination else Path(config).parent/cfg['workbook']
            manifest = export_documented(config, node=os.environ.get('MARKETDATA_EXPORT_NODE', 'node'),
                modules=os.environ.get('MARKETDATA_EXPORT_NODE_MODULES'), destination=target)
            st.session_state['documented_result'] = (signature, str(target), manifest['output_hash'])
        result = st.session_state.get('documented_result')
        if result and result[0] == signature and Path(result[1]).is_file():
            if compute_file_sha256(Path(result[1])) != result[2]:
                raise ValueError('Arquivo gerado foi alterado; gere uma nova saída para esta configuração.')
            st.download_button('Baixar Excel documentado', Path(result[1]).read_bytes(), file_name=Path(result[1]).name,
                mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', key='documented_download')
    except (OSError, ValueError, KeyError, pl.exceptions.PolarsError) as exc:
        st.error(str(exc))
