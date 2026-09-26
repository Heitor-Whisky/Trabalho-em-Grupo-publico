"""Explicit local scenario execution using the same service as the CLI."""
import json
from pathlib import Path
import streamlit as st
from marketdata.analytics.comparability_policy import ComparabilityPolicy
from marketdata.services.derived_regeneration import regenerate

st.title('Cenários de comparabilidade')
st.caption('Recalcula derivados locais em uma saída isolada. Não baixa dados nem promove um painel.')
config=st.text_input('Configuração da execução (JSON)',key='derived_config')
policy=st.text_input('Política externa (JSON, opcional se indicada na configuração)',key='derived_policy')
if config and Path(config).is_file():
    try:
        settings=json.loads(Path(config).read_text(encoding='utf8'))
        path=policy or settings.get('comparability_policy')
        resolved=ComparabilityPolicy.load(path)
        st.write({'política':resolved.settings['id'],'versão':resolved.settings['version'],'saída':settings['output']})
        threshold_pct = st.slider(
            'Tolerância a revisões comparativas (%)',
            min_value=0,
            max_value=50,
            value=int(float(resolved.settings.get('material_revision_threshold', 0.22)) * 100),
            step=1,
            help='Define o percentual máximo aceito de reapresentação contábil comparativa entre períodos consecutivos (padrão: 22%).',
            key='derived_threshold_slider'
        )
        if resolved.settings['mode']=='continuity_hypothesis':
            st.warning('Cenário experimental: falta de ligação pode ser suprida por hipótese explícita. Notas não consultadas permanecem identificadas; conflitos e restrições continuam bloqueados.')
        else:
            st.info('Política estrita: derivações entre documentos exigem evidência positiva.')
        if st.button('Executar ou retomar cenário local',key='derived_run'):
            chosen_policy = policy or None
            default_thresh = int(float(resolved.settings.get('material_revision_threshold', 0.22)) * 100)
            if threshold_pct != default_thresh:
                new_settings = dict(resolved.settings)
                new_settings['material_revision_threshold'] = threshold_pct / 100.0
                out_dir = Path(settings['output'])
                out_dir.mkdir(parents=True, exist_ok=True)
                override_policy = out_dir / 'custom_comparability_policy.json'
                override_policy.write_text(json.dumps(new_settings, indent=2), encoding='utf8')
                chosen_policy = str(override_policy)
            with st.status('Processando partições locais…',expanded=True) as status:
                manifest=regenerate(config, chosen_policy)
                status.update(label='Execução concluída',state='complete')
            st.success(f"{manifest['selection_count']} companhias processadas. Consulte analytical_long.parquet na Central de Exportação para ver hipóteses e restrições.")
    except (ValueError,OSError,KeyError) as exc:
        st.error(str(exc))

st.divider()
st.subheader('Continuidade dos fundamentos')
st.caption('Confere uma grade externa de períodos esperados e os valores selecionados. Não cria obrigações de divulgação, não preenche lacunas e não altera o painel.')
continuity_config = st.text_input('Configuração da continuidade (JSON)', key='continuity_config')
continuity_output = st.text_input('Pasta de saída da conferência', key='continuity_output')
import hashlib
import polars as pl
from marketdata.services.fundamental_continuity import run_configured

try:
    contents = Path(continuity_config).read_bytes() if continuity_config and Path(continuity_config).is_file() else b''
    continuity_request = hashlib.sha256(contents + str(continuity_output).encode('utf8')).hexdigest()
    if st.session_state.get('continuity_request') != continuity_request:
        st.session_state.pop('continuity_manifest', None)
    if st.button('Conferir e exportar continuidade', key='continuity_run', disabled=not (contents and continuity_output)):
        with st.status('Conferindo períodos, fontes e lacunas…', expanded=True) as progress:
            continuity_manifest = run_configured(continuity_config, continuity_output)
            progress.update(label='Conferência exportada', state='complete')
        st.session_state['continuity_manifest'] = continuity_manifest
        st.session_state['continuity_request'] = continuity_request
    continuity_manifest = st.session_state.get('continuity_manifest')
    if continuity_manifest:
        st.success('Tabelas completas preservadas na pasta de saída. Uma lacuna diagnosticada não equivale a ausência comprovada na fonte.')
        target = Path(continuity_manifest['output'])
        summary = pl.read_parquet(target / 'summary.parquet')
        st.caption(f"Resumo: {summary.height:,} séries por companhia, conceito, janela e escopo. Prévia de até 500 linhas; a exportação é integral.")
        st.dataframe(summary.head(500), hide_index=True)
        st.code(str(target))
        export_name = st.selectbox('Tabela para baixar', sorted(continuity_manifest['files']), key='continuity_export_table')
        export_path = target / export_name
        st.download_button('Baixar tabela completa', data=export_path.read_bytes,
                           file_name=export_name, key='continuity_download', on_click='ignore')
        st.download_button('Baixar manifesto', data=(target / 'manifest.json').read_bytes,
                           file_name='manifest.json', mime='application/json', key='continuity_download_manifest', on_click='ignore')
except (ValueError, OSError, KeyError, pl.exceptions.PolarsError) as exc:
    st.error(str(exc))
