"""Package corrected local results; never change frozen inputs or formulas."""
from pathlib import Path
import json, shutil, subprocess, datetime
import polars as pl
import openpyxl
from marketdata.utils.files import compute_file_sha256 as sha

OUT=Path('data/exports/mestrado_20260916_200025/painel_corrigido_v2')
BASE=OUT.parent/'painel_integrado_v1'

def dump(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,default=str),encoding='utf8')

def table(df):
    return '| '+' | '.join(df.columns)+' |\n|'+'|'.join(['---']*df.width)+'|\n'+''.join('| '+' | '.join(str(v) for v in row)+' |\n' for row in df.iter_rows())

def flat(df):
    return df.with_columns([pl.col(c).map_elements(lambda x:'; '.join(str(v) for v in x),return_dtype=pl.String).alias(c) for c,t in df.schema.items() if isinstance(t,pl.List)])

def prepare():
    panel=pl.read_parquet(OUT/'painel_integrado.parquet')
    joint=pl.read_parquet(OUT/'cobertura_conjunta.parquet')
    summary=json.loads((OUT/'resumo_correcao.json').read_text(encoding='utf8'))
    changes=pl.read_parquet(OUT/'alteracoes_indicadores.parquet').with_columns(
        pl.when(pl.col('change')=='recuperado').then(pl.lit('erro_transformacao_alternativa_reportada_recuperada'))
        .when(pl.col('reasons').list.contains('incompatible_comparative_accounting_basis')).then(pl.lit('periodos_sobrepostos_incompativeis'))
        .when(pl.col('reasons').list.contains('accounting_basis_unproven_after_restatement')).then(pl.lit('compatibilidade_nao_comprovada_apos_revisao'))
        .otherwise(pl.lit('outra_dependencia')).alias('diagnostic_classification'))
    changes.write_parquet(OUT/'classificacao_alteracoes.parquet')
    flat(changes).write_csv(OUT/'comparacao_antes_depois.csv')
    classes=changes.group_by('diagnostic_classification').agg(pl.len().alias('cells'),pl.col('company_id').n_unique().alias('companies')).sort('diagnostic_classification')
    classes.write_parquet(OUT/'classificacao_resumo.parquet')
    pilot=pl.read_parquet(OUT/'piloto/analytical_long.parquet')
    full=pl.read_parquet(OUT/'analytical_long.parquet').filter(pl.col('company_id').is_in(pilot['company_id'].unique().to_list()))
    keys=['company_id','reference_date','variable'];fields=keys+['value','status','reasons','canonical_components']
    assert pilot.select(fields).sort(keys).equals(full.select(fields).sort(keys))
    pm=json.loads((OUT/'piloto/reprocessamento_manifesto.json').read_text(encoding='utf8'))
    assert all(x['checkpoint_reused']==3 for x in pm['stages'])
    dump(OUT/'validacao_retomada.json',{'same_current_code_pilot_and_full_values':True,'companies':3,'observations':180,'checkpoint_reused':{x['stage']:x['checkpoint_reused'] for x in pm['stages']}})
    for name in ['dicionario_indicadores.parquet','motivos_indisponibilidade.parquet','cobertura_retornos.parquet','cobertura_liquidez.parquet']:
        shutil.copy2(BASE/name,OUT/name)
    # Read the original delivery only for its field labels and display formats.
    wb=openpyxl.load_workbook(BASE/'PAINEL_MESTRADO.xlsx',read_only=True,data_only=False)
    dictionary=list(wb['Dicionario'].values);fields=[r[0] for r in dictionary[1:]]
    oldrow=next(wb['Painel'].iter_rows(min_row=2,max_row=2))
    fmts=[c.number_format for c in oldrow]
    labels=[r[1] for r in dictionary[1:]];wb.close()
    units={x['variable']:x['units'] for x in pl.read_parquet(BASE/'dicionario_indicadores.parquet').to_dicts()}
    percentages={'roic','roic_proxy','roic_research','ebitda_margin','tax_rate_proxy','research_tax_rate','ebit_margin_ttm','net_margin_ttm','revenue_ttm_yoy','roa_ttm','roe_total_ttm','cfo_assets_ttm','presence','coverage_fraction'}
    # An empty first data cell may have no style in a streaming Excel reader.
    # Infer semantic formats from the unchanged dictionary, never from a blank.
    for i,c in enumerate(fields):
        if c in percentages or c.startswith('return_yahoo_adj_'):fmts[i]='0.00%'
        elif 'net_debt_ebitda' in c or c=='asset_turnover_ttm':fmts[i]='0.00"x"'
        elif units.get(c)==['BRL'] or c in ['mean_daily_volume','total_volume']:fmts[i]='"R$ "#,##0.00'
        elif c in ['reference_date','knowledge_date','occurrence_start','occurrence_end'] or (c.startswith(('entry_','target_','exit_')) and c.endswith(('3m','6m','12m')) and 'adjusted' not in c):fmts[i]='yyyy-mm-dd'
        elif c in ['company_id','isin','instrument_id','observation_document','filing_version']:fmts[i]='@'
        else:fmts[i]=fmts[i] or 'General'
    assert len(fields)==len(set(fields)) and set(fields)<=set(panel.columns)
    sheets=[]
    def add(name,df,formats=None):
        df=flat(df)
        sheets.append({'name':name,'columns':df.columns,'rows':df.rows(),'formats':formats or ['General']*df.width})
    add('Leia primeiro',pl.DataFrame({'Tema':['Universo','Correção','GPA','Recuperação','Retornos','Qualidade','Detalhamento','Limite'], 'Descrição':[
        '277 companhias e 14.106 observações preservadas. Nenhum novo filtro.',
        '66.099 células restritas por incompatibilidade ou falta de ponte entre bases; não são 66.099 erros comprovados.',
        'Crescimento TTM de 30/09/2023 e receita derivada do 4T2022 indisponíveis. Componentes originais preservados.',
        '1.461 células recuperadas ao preservar trimestre diretamente reportado válido. 647.265 valores válidos inalterados.',
        '8.066 / 7.859 / 7.434 retornos de 3 / 6 / 12 meses mantidos exatamente.',
        'Preço Yahoo não comprova negócio B3 executável. Alertas de MAPT4 e outros instrumentos preservados.',
        'Todas as alterações e linhagem detalhada estão nos Parquet/CSV. Ausências no Excel são células vazias.',
        'Ausência de revisão detectada não certifica continuidade econômica. Nenhuma winsorização ou exclusão de companhia.']}))
    add('Painel',panel.select(fields).rename(dict(zip(fields,labels))),fmts)
    add('Dicionario',pl.DataFrame(dictionary[1:],schema=dictionary[0],orient='row'))
    add('Alteracoes por indicador',pl.read_parquet(OUT/'alteracoes_por_indicador.parquet'))
    add('Cobertura indicadores',pl.read_parquet(OUT/'cobertura_variavel.parquet'))
    sets=[s for s in joint['set'].unique() if s not in pl.read_parquet(OUT/'analytical_wide.parquet').columns]
    add('Conjuntos e liquidez',joint.filter(pl.col('set').is_in(sets)).drop('variables').sort(['set','horizon','liquidity','stage']))
    neg=pl.read_parquet(OUT/'receitas_negativas.parquet').select('company_id','reference_date','value_before','value','change','reasons')
    add('Receitas negativas',neg,['@','yyyy-mm-dd','"R$ "#,##0.00','"R$ "#,##0.00','General','General'])
    alerts=pl.read_parquet(OUT/'alertas_retornos_sem_negocio.parquet').select('company_id','reference_date','ticker','horizon_months','return_yahoo_adj','entry_b3_business_observed','exit_b3_business_observed','quality_alerts')
    add('Alertas retornos',alerts,['@','yyyy-mm-dd','@','0','0.00%','General','General','General'])
    add('Empresas',pl.read_parquet(OUT/'empresas_277.parquet'))
    add('Excluidas',pl.read_parquet(OUT/'excluidas_60.parquet'))
    dump(OUT/'excel_data.json',sheets)
    dump(OUT/'politica_compatibilidade.json',{'version':'accounting_basis_v1','hardcoded_issuer_rules':False,'tolerance':'existing configured tolerance, unchanged','scope':'quarters, TTM and current/prior comparisons','reported_quarter_preferred_when_only_derivation_incompatible':True,'future_data_allowed':False,'negative_values_filter':False,'sample_filter':False,'returns_modified':False,'unknown_economic_perimeter':'no detected structured revision does not certify economic continuity'})
    dump(OUT/'configuracao.json',{'source_panel':str(BASE),'output':str(OUT),'research_configs':['basic_config.json','legacy_config.json','current_config.json'],'basis_policy':'politica_compatibilidade.json','returns_policy':'configuracao_retornos_preservada.json','inherited_window_diagnostics':'primary/reasons in preserved horizon files retain preparation snapshot; current fundamental restrictions and joint coverage are in new long table and coverage matrices','universe_unchanged':True})
    official={'access_date':'2026-09-17','issuer':'GPA','document':'Release 4T22, 27/02/2023','url':'https://api.mziq.com/mzfilemanager/v2/d/74bc990e-f42f-4c13-913f-0bd392230072/67823a05-cdcd-275d-01cb-2ffd6cd7ffb9?origin=1','pages':[2,4],'evidence':'Página 2 explica operações descontinuadas Extra/Éxito e reapresentação retrospectiva IFRS 5/CPC 31. Página 4 mostra receita continuada 2022 de R$17.321 milhões e 2021 reapresentado de R$16.298 milhões, distinta das colunas gerenciais anteriores.','use':'corroborar quebra de base; nenhum valor do PDF substituiu conta estruturada'}
    dump(OUT/'evidencia_oficial_gpa.json',official)
    comparison=joint.filter(pl.col('set').is_in(sets)&pl.col('liquidity').is_in(['sem_filtro','80'])).select('set','horizon','liquidity','stage','observations','companies').sort(['set','horizon','liquidity','stage'])
    report=f'''# Correção do painel orientada pela auditoria

As 277 companhias, 14.106 observações companhia–período e 109 variáveis foram mantidas. A saída original permanece em `painel_integrado_v1`; esta entrega está em `painel_corrigido_v2`. Não houve download de dados, extração integral, novo filtro de empresas, winsorização, revisão de fórmula, regressão ou commit. Houve consulta pontual ao documento oficial do GPA.

## Causa reproduzida: GPA

Identidade estável: **BR_CVM_014826**, conta consolidada DRE 3.01. As 55 linhas de evidência da auditoria foram conferidas contra os CSVs originais locais; valores e chaves coincidiram. A reprodução específica do GPA contém 36 registros, documentos e hashes em `gpa_linhagem_contas` e `reproducao_gpa.json`.

| Documento | Versão/protocolo | Recebimento | Período da conta | Valor |
|---|---|---|---|---|
| DFP 2021 | 1 / 111994 | 23/02/2022 | FY 2021 original | R$51,291 bilhões |
| ITR 3T2022 | 1 / 121319 | 03/11/2022 | 9M 2022 / comparativo 9M 2021 | R$30,636 / R$28,689 bilhões |
| DFP 2022 | 1 / 123740 | 27/02/2023 | FY 2022 / comparativo FY 2021 | R$17,321 / R$16,298 bilhões |
| ITR 3T2023 | 1 / 131681 | 30/10/2023 | 9M 2023 / comparativo 9M 2022 | R$13,993 / R$12,420 bilhões |

O denominador antigo foi reproduzido exatamente: 16,298 + 12,420 − 28,689 = **R$0,029 bilhão**. O numerador TTM antigo era 17,321 + 13,993 − 12,420 = R$18,894 bilhões. A divisão gerava 650,517241 em fração, ou **65.051,7241%**. O 4T2022 negativo era 17,321 − 30,636 = **−R$13,315 bilhões**. A aritmética estava correta; as bases combinadas eram incompatíveis. Selecionar versão 1 ou a última versão de cada documento não elimina esse problema.

Evidência econômica independente: o [release oficial 4T22]({official['url']}), de 27/02/2023, página 2, explica a classificação de operações Extra/Éxito como descontinuadas e a reapresentação retrospectiva sob IFRS 5/CPC 31. A página 4 confirma os R$17,321 bilhões e R$16,298 bilhões na base continuada. As colunas gerenciais têm outra abrangência. O PDF corrobora a quebra, mas não foi usado para preencher lacunas estruturadas.

**Depois:** crescimento de 30/09/2023, denominador incompatível e trimestre derivado 4T2022 ficam nulos, com motivo e componentes preservados. O trimestre 3T2023 diretamente reportado de **R$4,742 bilhões** continua válido. Não se inseriu uma nova estimativa de Q4 nem informação publicada depois do corte.

## Correção genérica

`accounting_basis.py` compara períodos exatamente iguais conhecidos no corte, detecta revisões e exige pontes compatíveis entre os documentos utilizados. Todos os períodos comuns precisam concordar; uma igualdade isolada não cancela uma contradição. Sem ponte após revisão conhecida, o derivado fica indisponível. A alternativa rejeitada permanece na linhagem. Um trimestre diretamente reportado válido não é perdido só porque a alternativa calculada usa uma base antiga.

O controle foi integrado a trimestres, TTM e crescimento, e ao caminho SQL de trimestre da API/ExportService. O histórico de versões é preservado para a avaliação mesmo quando a saída usa `latest`. `all`, `latest` e `as_of` continuam disponíveis; dados reportados não foram apagados. Documentação genérica: `docs/ACCOUNTING_BASIS.md`.

Motivos novos: `incompatible_comparative_accounting_basis` e `accounting_basis_unproven_after_restatement`. A tolerância anterior permanece. Não há regra específica por companhia, ticker ou valor. Os registros canônicos usados foram confrontados com as datas de recebimento: **zero origens posteriores ao corte e zero origens sem data** nesse controle.

## Comparação quantitativa

{table(pl.DataFrame(summary['values']))}

Nenhum valor preenchido foi substituído por outro número diferente. Foram recuperadas 1.461 células e restringidas 66.099. As alterações alcançam 6.333 observações de 238 companhias; contagens de companhias das categorias se sobrepõem e não devem ser somadas. Permanecem 11.981 observações de 251 companhias com algum valor analítico antes e depois, embora conjuntos específicos tenham perdido cobertura. Isso não certifica completude nem adequação estatística.

{table(classes)}

São 3.139 células com sobreposição incompatível e 62.960 com ponte não comprovada após revisão conhecida. A classificação é exclusiva para contagem; todos os motivos sobrepostos continuam preservados. Células incluem variantes e variáveis legadas explicitamente identificadas, não representam igual número de fatos econômicos independentes. `classificacao_alteracoes.parquet` e `comparacao_antes_depois.csv` permitem examinar cada chave estável.

Há 34 receitas trimestrais negativas no comparador: **13 foram restringidas e 21 preservadas**. As 13 têm evidência estruturada de revisão incompatível ou ausência de ponte; só o caso econômico GPA foi corroborado documentalmente nesta investigação limitada. Não se concluiu que toda receita negativa fosse erro. O diagnóstico individual está em `receitas_negativas.parquet`.

Os extremos selecionados de Recrusul, Biomm, Monteiro Aranha e Monark foram reproduzidos a partir das contas e **preservados exatamente**. São resultados aritmeticamente sustentados pelos componentes consultados, não prova de comparabilidade econômica completa. Os casos não esclarecidos permanecem sinalizados em `revisoes_auditoria.parquet`, sem exclusão.

## Cobertura conjunta e liquidez

{table(comparison)}

As matrizes completas incluem também presença de 50% e 95%, cada variável, companhia e ano. `Margem_EBITDA_divida_identificada` usa `net_debt_ebitda_identified`; os ROIC estrito e research continuam separados. Nenhum cenário é um filtro definitivo.

## Retornos e alertas preservados

Os arquivos de retornos foram copiados com hash idêntico. Permanecem **8.066 / 7.859 / 7.434** retornos calculados para 3 / 6 / 12 meses, respectivamente, e 42.318 linhas de horizontes. Todas as datas, preços, instrumentos, liquidez, flags e alertas do painel largo são idênticos às entradas.

Os campos herdados `primary` e `reasons` das janelas, inclusive em `motivos_indisponibilidade.parquet`, representam o diagnóstico congelado da preparação. Para restrições contábeis atuais, consulte `indicadores_restricoes_longos.parquet`; para disponibilidade conjunta atual, use as matrizes recalculadas nesta pasta. O diagnóstico antigo não foi apresentado como nova validação contábil.

Há **3.882 janelas calculadas** com alerta de falta de negócio B3 observado em pelo menos um extremo. MAPT4, observação 31/12/2018, mantém retornos de −27,09%, +4.883,28% e +1.120,40%; nos três horizontes, ambos os extremos têm alerta. Eles não foram recalculados nem invalidados. Ver `MAPT4_alertas_preservados.parquet` e `alertas_retornos_sem_negocio.parquet`. Preço Yahoo não é garantia de execução nem auditoria independente dos ajustes.

## Testes e caminhos funcionais

- **156 testes aprovados**, incluindo nove testes específicos de bases contábeis, negativos legítimos, corte temporal, alternativa reportada, SQL/Parquet e regressão de API, exportação, indicadores e UI.
- 55 linhas do Excel confrontadas com CSVs originais, mais reprodução do GPA e quatro extremos preservados.
- CLI real exportou GPA/30-09-2023 como valor vazio com motivo. A interface via **Streamlit AppTest**, com os dados corrigidos, gerou os mesmos bytes e invalidou o download ao mudar filtros. Não foi uma inspeção visual em navegador.
- Piloto de três companhias repetido: checkpoints reutilizados nos três estágios, sem duplicação, e mesmos valores/estados/linhagem do processamento completo com o código final.
- Chaves únicas preservadas no painel e no formato longo. Hashes das entradas congeladas conferidos antes/depois; nenhuma alteração nas rodadas anteriores.

## Arquivos e reprodução

`painel_integrado.parquet` e CSV contêm o painel completo. `indicadores_restricoes_longos.parquet` contém definições, valores, origens e restrições. `alteracoes_indicadores` contém todas as mudanças por companhia, período e indicador, incluindo valor anterior e atual. Coberturas são exportadas por variável, ano, companhia e conjuntos. O Excel `PAINEL_MESTRADO_CORRIGIDO.xlsx` oferece painel, dicionário, cobertura, negativos e alertas; a linhagem detalhada permanece nos Parquet.

Na raiz do projeto, use o ambiente já existente:

```powershell
& '.test_runs/round11_env/Scripts/python.exe' -X utf8 scripts/audit_panel_basis.py
& '.test_runs/round11_env/Scripts/python.exe' -X utf8 scripts/rebuild_panel_basis.py
& '.test_runs/round11_env/Scripts/python.exe' -X utf8 scripts/finish_panel_basis.py
& '.test_runs/round11_env/Scripts/python.exe' -X utf8 scripts/verify_panel_basis.py
& '.test_runs/round11_env/Scripts/python.exe' -X utf8 scripts/smoke_panel_basis_ui.py
& '.test_runs/round11_env/Scripts/python.exe' -X utf8 scripts/document_panel_basis.py
# Excel: node com @oai/artifact-tool disponível no ambiente de artefatos
node --max-old-space-size=8192 scripts/panel_basis_excel.mjs
& '.test_runs/round11_env/Scripts/python.exe' -X utf8 scripts/verify_panel_basis_excel.py
& '.test_runs/round11_env/Scripts/python.exe' -X utf8 scripts/document_panel_basis.py --manifest
```

Os comandos recalculam somente a pasta derivada, com cache/checkpoints por companhia, sem downloads. Para preservar também esta versão, use `--output` em `rebuild_panel_basis.py` e adapte a pasta dos empacotadores operacionais. Estes scripts pertencem à execução; o motor produtivo é genérico. Configurações congeladas e hashes estão no manifesto.

Para exportar sem reprocessar, use `python -m marketdata.services.analytical_export CAMINHO/indicadores_restricoes_longos.parquet destino.csv --format csv`. Na interface: **Exportação → Pesquisa: indicadores e componentes**, selecione o Parquet novo, configure período/companhia/variáveis e prepare o download. A geração antiga não foi substituída silenciosamente.

## Pendências delimitadas

1. Recuperar números restritos exige ponte contábil documentada compatível, ou novos mapeamentos externos sustentados por evidência. Não basta escolher o último documento.
2. A ausência de revisão detectável não comprova continuidade de perímetro econômico. O controle estruturado não substitui leitura universal de notas explicativas.
3. As 21 receitas negativas preservadas e demais extremos não foram todos esclarecidos economicamente; seguem como casos a investigar, não erros presumidos.
4. Disponibilidade pública incompleta, versões ausentes, restrições herdadas e limitações Yahoo/B3 permanecem. Nenhum benchmark ou retorno excedente foi criado.

Não houve seleção definitiva de amostra nem revisão das definições dos indicadores. O ganho desta entrega é impedir derivações sem compatibilidade sustentada e deixar explícito o custo de cobertura.
'''
    (OUT/'LEIA_ME_CORRECAO.md').write_text(report,encoding='utf8')
    print('Prepared workbook matrices, report, policy and resume validation.',flush=True)

def manifest():
    old=json.loads((OUT/'reprocessamento_manifesto.json').read_text(encoding='utf8'))
    for p,h in old['inputs'].items():assert sha(Path(p))==h,p
    raw=json.loads((OUT/'reproducao_gpa.json').read_text(encoding='utf8'))
    for p,h in raw['source_files'].items():assert sha(Path(p))==h,p
    assert sha(Path(r'C:\Users\hcarr\Downloads\AUDITORIA_PAINEL.xlsx'))==raw['audit_hash']
    status=subprocess.run(['git','status','--short'],capture_output=True,text=True,encoding='utf8').stdout
    (OUT/'git_status_final.txt').write_text(status,encoding='utf8')
    code=list(Path('marketdata/analytics').glob('*.py'))+[Path(x) for x in ['marketdata/api.py','marketdata/services/export_service.py','marketdata/services/quarterly_research.py','tests/test_accounting_basis.py','tests/test_round7.py','docs/ACCOUNTING_BASIS.md']]+list(Path('scripts').glob('*panel_basis*'))
    outputs={str(p.relative_to(OUT)):sha(p) for p in OUT.iterdir() if p.is_file() and p.suffix in {'.parquet','.csv','.xlsx','.json','.md','.txt'} and p.name not in {'manifesto.json','excel_data.json'}}
    dump(OUT/'manifesto.json',{'created_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'correction_of_derived_accounting_basis_only','inputs':old['inputs'],'raw_sources':raw['source_files'],'inputs_unchanged':True,'audit_workbook':{'path':r'C:\Users\hcarr\Downloads\AUDITORIA_PAINEL.xlsx','sha256':raw['audit_hash']},'code_at_delivery':{str(p):sha(p) for p in code},'code_at_research_run':'reprocessamento_manifesto.json','post_run_changes':'SQL integration plus removal of unused copied-profile calculations; final regression and repeated pilot match full research values, statuses and lineage.','outputs':outputs,'tests_passed':156,'ui_validation':'Streamlit AppTest, not browser visual inspection','downloads':0,'commits_created':0,'returns_changed':False,'old_outputs_preserved':True})
    print('Manifest and frozen input hashes verified.',flush=True)

if __name__=='__main__':
    import sys
    manifest() if '--manifest' in sys.argv else prepare()
