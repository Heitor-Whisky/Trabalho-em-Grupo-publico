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
scope_policy=st.text_input('Política de herança de escopo (JSON, opcional)',key='derived_scope_policy')
if config and Path(config).is_file():
    try:
        settings=json.loads(Path(config).read_text(encoding='utf8'))
        path=policy or settings.get('comparability_policy')
        resolved=ComparabilityPolicy.load(path)
        from marketdata.analytics.scope_policy import ScopePolicy
        scope_path=scope_policy or settings.get('scope_policy')
        if scope_path:
            scope_settings=ScopePolicy.load(scope_path).settings
            st.info('Herança de escopo: '+scope_settings['mode']+' / '+scope_settings['version']+'. O individual permanece identificado. Ausência de consolidado é uma hipótese de ausência de controladas, não comprovação documental.')
        st.write({'política':resolved.settings['id'],'versão':resolved.settings['version'],'saída':settings['output']})
        default_thresh = int(float(resolved.settings.get('material_revision_threshold', 0.22)) * 100)
        threshold_pct = default_thresh
        if resolved.settings.get('non_operand_revision_action') == 'warn':
            st.info('Revisões que não atingem os operandos geram alerta. Revisões dos componentes, conflitos e restrições documentais continuam sendo verificados.')
        else:
            threshold_pct = st.slider(
                'Limite preventivo para revisões de outros períodos (%)',
                min_value=0,
                max_value=50,
                value=default_thresh,
                step=1,
                help='Gatilho preventivo para revisões fora dos operandos. Não é tolerância para erros nos valores usados nem prova de comparabilidade.',
                key='derived_threshold_slider'
            )
        contract_path = settings.get('integration', {}).get('dependency_contract')
        if contract_path:
            contract = json.loads(Path(contract_path).read_text(encoding='utf8'))
            if contract.get('accepted_quarters'):
                if contract['accepted_quarters'].get('mode') == 'accepted_series_complete':
                    st.warning('TTM da série aceita: quatro trimestres preenchidos compõem a base principal. Mudanças de escopo e restrições da rota documental anterior ficam sinalizadas. Consulte a disponibilidade efetiva: alguns valores podem não ser conhecidos no corte original. Não soma taxas ou posições.')
                else:
                    st.caption('TTM adicional habilitado: quatro trimestres aceitos em seus cortes originais, conhecidos no corte final. A rota e a hipótese permanecem identificadas; não soma taxas ou posições.')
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
                manifest=regenerate(config, chosen_policy, scope_policy) if scope_policy else regenerate(config, chosen_policy)
                status.update(label='Execução concluída',state='complete')
            st.success(f"{manifest['selection_count']} companhias processadas. Consulte analytical_long.parquet na Central de Exportação para ver hipóteses e restrições.")
    except (ValueError,OSError,KeyError) as exc:
        st.error(str(exc))

st.divider()
st.subheader('Atualizar TTM e dependências da base existente')
st.caption('Reutiliza partições analíticas congeladas; não executa downloads nem extrai contas novamente.')
reint_config=st.text_input('Configuração de reintegração (JSON)',key='reintegrate_config')
if reint_config and Path(reint_config).is_file():
    try:
        cfg_path=Path(reint_config).resolve()
        rcfg=json.loads(cfg_path.read_text(encoding='utf8'))
        rcontract=json.loads((cfg_path.parent/rcfg['contract']).read_text(encoding='utf8'))
        st.write({'convenção TTM':rcontract.get('accepted_quarters',{}).get('mode'),
                  'versão':rcontract['version'],'saída':str((cfg_path.parent/rcfg['output']).resolve())})
        st.info('A data efetiva de disponibilidade e os alertas acompanham os resultados. As datas originais das observações e os retornos não são deslocados.')
        if st.button('Reintegrar ou retomar TTM',key='reintegrate_run'):
            from marketdata.services.reintegrate_panel import reintegrate
            with st.status('Reintegrando partições locais…'):
                result=reintegrate(cfg_path)
            st.success(f"{result['partitions']} partições verificadas; {result['reused']} reutilizadas por assinatura.")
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
