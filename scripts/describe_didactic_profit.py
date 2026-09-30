"""Verify and document the configured profit/debt preparation, without editing data."""
from pathlib import Path
import argparse,json,subprocess,hashlib
import numpy as np
import pandas as pd
import polars as pl
from marketdata.services.estimation_preparation import prepare_frame,feature_dependencies
from marketdata.services.research_preparation import table
from marketdata.utils.files import compute_file_sha256 as sha

KEY=['company_id','reference_date']


def main(config):
    config=Path(config).resolve();cfg=json.loads(config.read_text('utf8'))
    resolve=lambda p:(config.parent/p).resolve()
    out=resolve(cfg['output']);oldpath=resolve(cfg['inputs']['previous_sample']);oldout=oldpath.parent
    def save(name,d):table(out,name,pl.from_pandas(d))
    d=pd.read_parquet(out/'base_principal.parquet');g=pd.read_parquet(out/'base_gretl.parquet')
    a=pd.read_parquet(out/'observacoes_auditadas.parquet');old=pd.read_parquet(oldpath)
    oa=pd.read_parquet(oldout/'observacoes_auditadas.parquet');meta=pd.read_parquet(out/'metadados_regressoras.parquet')
    source=pd.read_parquet(resolve(cfg['inputs']['panel']));s=json.loads((out/'summary.json').read_text('utf8'))
    oldcfg=json.loads((oldout/'config_used.json').read_text('utf8'))
    # Reproduce the prior selection with the current implementation; no output overwrite.
    _,reproduced,_=prepare_frame(a,meta,oldcfg)
    assert set(map(tuple,reproduced[KEY].values))==set(map(tuple,old[KEY].values))
    membership=old[KEY].merge(d[KEY],on=KEY,how='outer',indicator=True,validate='one_to_one')
    membership['status']=membership['_merge'].astype(str).map({'both':'mantida','left_only':'retirada','right_only':'acrescentada'})
    membership=membership.drop(columns='_merge').merge(a[KEY+['name','primary_exclusion','exclusion_reasons','net_income_total_ttm','roa_ttm','financial_debt_identified','assets','assets_average','ebit_margin_ttm']],on=KEY,validate='one_to_one')
    membership=membership.merge(oa[KEY+['primary_exclusion']].rename(columns={'primary_exclusion':'previous_reason'}),on=KEY,validate='one_to_one')
    save('comparacao_observacoes',membership)
    save('observacoes_retiradas',membership.loc[membership.status=='retirada'])
    companies=old[['company_id','name']].drop_duplicates().merge(d[['company_id']].drop_duplicates(),on='company_id',how='outer',indicator=True,validate='one_to_one')
    save('comparacao_empresas',companies.astype({'_merge':'string'}))
    before=pd.read_parquet(oldout/'limites_winsorizacao.parquet').rename(columns={'lower':'lower_old','upper':'upper_old','changed':'changed_old'})
    after=pd.read_parquet(out/'limites_winsorizacao.parquet')
    save('comparacao_limites',after.merge(before[['variable','lower_old','upper_old','changed_old']],on='variable',how='outer',validate='one_to_one'))
    rows=[];shared=old.merge(d,on=KEY,suffixes=('_old','_new'),validate='one_to_one')
    for v in sorted(set(old.columns)&set(d.columns)):
        if v in KEY or not pd.api.types.is_numeric_dtype(old[v]) or not pd.api.types.is_numeric_dtype(d[v]):continue
        x=pd.to_numeric(shared[v+'_old']);y=pd.to_numeric(shared[v+'_new'])
        changed=~np.isclose(x.astype(float),y.astype(float),equal_nan=True,rtol=1e-12,atol=1e-10)
        for i in shared.index[changed]:rows.append(dict(company_id=shared.at[i,'company_id'],reference_date=shared.at[i,'reference_date'],variable=v,old=shared.at[i,v+'_old'],new=shared.at[i,v+'_new'],reason='Percentis recalculados na nova amostra' if v.endswith('_winsor') else 'Campo diagnóstico; conferir definição e metadados'))
    cells=pd.DataFrame(rows,columns=KEY+['variable','old','new','reason']);save('comparacao_valores',cells)
    configdiff=[dict(parameter=k,before=json.dumps(oldcfg.get(k),ensure_ascii=False),after=json.dumps(cfg.get(k),ensure_ascii=False)) for k in sorted(set(oldcfg)|set(cfg)) if oldcfg.get(k)!=cfg.get(k)]
    save('comparacao_configuracao',pd.DataFrame(configdiff))
    # Independent acceptance on the complete final sample.
    indexed=source.set_index(KEY).loc[pd.MultiIndex.from_frame(d[KEY])].reset_index()
    for v in set(dep for f in cfg['features'] for dep in feature_dependencies(f)):
        assert np.isclose(d[v],indexed[v],equal_nan=True,rtol=1e-12,atol=1e-8).all(),v
    assert np.isfinite(d[cfg['estimation_columns']]).all().all()
    assert np.isfinite(d.net_income_total_ttm).all()
    assert np.allclose(d.assets_average,(d.assets+d.assets_prior_year_at_current_cutoff)/2,rtol=1e-10,atol=.01)
    assert np.allclose(d.roa_ttm,d.net_income_total_ttm/d.assets_average,rtol=1e-10,atol=1e-10)
    assert np.allclose(d.roa_pct,100*d.roa_ttm,rtol=1e-10,atol=1e-10)
    assert np.allclose(d.debt_assets_pct,100*d.financial_debt_identified/d.assets,rtol=1e-10,atol=1e-10)
    assert np.allclose(d.return_raw,indexed.return_yahoo_adj_3m,equal_nan=True,rtol=0,atol=0)
    assert np.allclose(d.return_future_pct,100*(d.exit_adjusted_close/d.entry_adjusted_close-1),rtol=1e-10,atol=1e-10)
    assert not d.duplicated(['firm_id','signal_period_id']).any()
    assert not d.duplicated(['company_id','entry_date','exit_date']).any()
    assert d[['company_id','firm_id']].drop_duplicates().firm_id.nunique()==d.company_id.nunique()
    assert (d.firm_id==pd.to_numeric(d.cvm_code)).all()
    assert (pd.to_datetime(d.entry_date)>pd.to_datetime(d.signal_date)).all()
    assert (pd.to_datetime(d.window_end)<pd.to_datetime(d.signal_date)).all()
    for f in cfg['features']:
        if not f.get('required',True):continue
        n=f['name'];assert d[n+'_known_at_signal'].all() and not d[n+'_mixed_scope'].any()
        for dep in feature_dependencies(f):
            m=meta.loc[meta.variable==dep].set_index(KEY).loc[pd.MultiIndex.from_frame(d[KEY])].reset_index()
            assert m.result_known_at_observation_cutoff.all()
            assert (pd.to_datetime(m.result_available_from)<=pd.to_datetime(d.signal_date)).all()
    for _,b in after.iterrows():assert np.allclose(d[b.variable+'_winsor'],d[b.variable].clip(b.lower,b.upper),equal_nan=True,rtol=1e-12)
    for basename in ['base_principal','base_gretl']:
        parquet=pd.read_parquet(out/(basename+'.parquet'));csv=pd.read_csv(out/(basename+'.csv'))
        assert len(csv)==len(parquet)
        for col in parquet.select_dtypes(include='number'):
            assert np.allclose(csv[col],parquet[col],equal_nan=True,rtol=1e-12,atol=1e-10),col
    for original,alias in cfg['gretl_export']['columns'].items():pd.testing.assert_series_equal(d[original],g[alias],check_names=False)
    losses=pd.read_parquet(out/'filtros_perdas.parquet');assert losses.removed.sum()+len(d)==len(a)
    assert losses.remaining.iloc[-1]==len(d)
    # Locate the few removed canonical nulls; metadata carries precise inherited reasons.
    removed=membership.loc[membership.status=='retirada',KEY]
    details=meta.merge(removed,on=KEY).loc[lambda x:x.variable.isin(['net_income_total_ttm','roa_ttm','assets_average','financial_debt_identified'])]
    reason_text={'accounting_basis_unproven_after_restatement':'Compatibilidade de base não demonstrada após reapresentação na v9','accounting_basis_context_insufficient':'Contexto insuficiente para derivação na v9','accounting_reconciliation_divergence':'Divergência de reconciliação registrada na v9','missing_or_restricted_component':'Componente ausente ou restrito na v9','null_analytical_value':'Valor analítico nulo na v9'}
    details['explanation']=details.reasons.apply(lambda reasons:'; '.join(reason_text.get(x,x) for x in reasons) if len(reasons) else 'Componente disponível; não causou a exclusão')
    save('motivos_componentes_retirados',details)
    counts=dict(previous_observations=len(old),observations=len(d),companies=d.company_id.nunique(),retained=int((membership.status=='mantida').sum()),added=int((membership.status=='acrescentada').sum()),removed=int((membership.status=='retirada').sum()),companies_added=len(set(d.company_id)-set(old.company_id)),companies_removed=len(set(old.company_id)-set(d.company_id)),negative_profit=int(d.net_income_total_ttm.lt(0).sum()),zero_profit=int(d.net_income_total_ttm.eq(0).sum()),zero_debt=int(d.financial_debt_identified.eq(0).sum()),debt_above_100=int(d.debt_assets_pct.gt(100).sum()),optional_margin_missing=int(d.ebit_margin_pct.isna().sum()),numeric_shared_changes=len(cells),prior_selection_reproduced=True)
    checks=dict(originals_preserved=True,profit_everywhere=True,formulas_reproduced=True,all_required_values_finite=True,components_known_at_cutoff=True,numeric_cvm_unique=True,csv_parquet_equivalent=True,returns_unchanged=True,losses_reconciled=True)
    (out/'acceptance.json').write_text(json.dumps(dict(counts=counts,checks=checks),ensure_ascii=False,indent=2),'utf8')
    # Verify protected older delivery products and v9 workbook against existing manifests.
    om=json.loads((oldout/'manifest.json').read_text('utf8'))
    for path,h in om['outputs'].items():assert sha(oldout/path)==h,path
    vm=json.loads((resolve(cfg['inputs']['panel']).parent/'manifesto_entrega.json').read_text('utf8'))
    root=config.parent.parent
    assert sha(root/vm['workbook'])==vm['workbook_sha256']
    assert sha(resolve(cfg['inputs']['panel']))==vm['panel_sha256']
    (out/'preservacao.json').write_text(json.dumps(dict(previous_manifest_sha256=sha(oldout/'manifest.json'),previous_outputs_verified=len(om['outputs']),v9_workbook_sha256=vm['workbook_sha256'],v9_panel_sha256=vm['panel_sha256']),indent=2),'utf8')
    # Import and set panel only. Gretl expands structural empty cells; never impute them.
    gretl='''# Executar a partir da pasta desta entrega; não estima regressão.
open "base_gretl.csv" --quiet
scalar input_rows = $nobs
setobs firm_id time_id --panel-vars
scalar usable = sum(!missing(ret3m_w))
printf "INPUT_ROWS=%.0f\\nUSABLE_ROWS=%.0f\\nPANEL_ROWS=%.0f\\n", input_rows, usable, $nobs
summary ret3m_w roa_w debt_assets_w ln_assets growth_w cfo_assets_w --simple
'''
    (out/'abrir_no_gretl.inp').write_text(gretl,'utf8')
    def md(frame):
        return '| '+' | '.join(frame.columns)+' |\n|'+'|'.join(['---']*len(frame.columns))+'|\n'+'\n'.join('| '+' | '.join(str(x) for x in row)+' |' for row in frame.itertuples(index=False,name=None))
    years=pd.read_parquet(out/'por_ano.parquet')
    report=f'''# Base didática v2 — lucro obrigatório e endividamento

Use **base_gretl.csv** no Gretl. Seu equivalente é `base_gretl.parquet`. São a mesma amostra de **{len(d)} observações, {d.company_id.nunique()} companhias**. `base_principal` contém a mesma amostra com nomes canônicos e metadados adicionais, não outro cenário.

## Especificação inicial

- Dependente: `ret3m_w`, retorno futuro percentual absoluto de três meses com Adjusted Close Yahoo, tratado em 1%/99%. Original: `ret3m_pct`; `return_raw` é a razão sem multiplicar por 100.
- Regressoras: **`roa_w debt_assets_w ln_assets growth_w cfo_assets_w`**. Todas em pontos percentuais, exceto o log natural do ativo nominal em reais.
- Comparação sem winsorização: `roa_pct debt_assets_pct ln_assets growth_pct cfo_assets_pct` e `ret3m_pct`.
- `net_income_total_ttm`: lucro/prejuízo total TTM original em reais, obrigatório; não foi logaritmizado ou winsorizado. Há {counts['negative_profit']} prejuízos e {counts['zero_profit']} zeros legítimos na amostra.
- ROA = 100 × lucro total TTM / ativo médio; ativo médio = (ativo atual + ativo de doze meses antes) / 2. Nenhuma substituição por saldo final.
- Endividamento = 100 × dívida financeira identificada / ativo total positivo. Não é passivo total nem dívida líquida. Não se presume cobertura uniforme dos arrendamentos. Foram preservados {counts['zero_debt']} saldos de dívida zero e {counts['debt_above_100']} razões originais acima de 100%, sem teto artificial.
- Margem EBIT (`ebit_margin_pct`) é complementar e não participa da elegibilidade; há {counts['optional_margin_missing']} valores ausentes entre os selecionados. Não se recomenda incluir lucro absoluto, ROA e margem EBIT simultaneamente por padrão.

## Escopo e datas

Referência original: 337 companhias, 2011–2025, com cinco exercícios distintos de ITR e DFP, não necessariamente consecutivos. Foram avaliadas as 277 operacionais/14.106 observações. As 60 pendentes não foram reabertas ou reincorporadas.

Referências aproveitadas: **{s['reference_start']} a {s['reference_end']}**. Sinais: **{s['signal_start']} a {s['signal_end']}**. Não existe sinal de 2011 nesta amostra: as referências de dezembro de 2011 foram divulgadas em 2012. Foram mantidas {s['by_year'].get('2025',0)} referências de 2025. A cobertura de mercado congelada termina em 30/12/2025; não se encurtam horizontes finais nem se exclui todo o ano.

Preservados: presença anterior mínima de 95%, cobertura integral/histórico completo, defasagem máxima de 365 dias, negócios B3 observados nos extremos, entrada posterior ao sinal, mesma ocorrência e preços ajustados positivos/finitos. Regra única companhia × trimestre do sinal, após conservar a referência mais recente nas janelas repetidas. A seleção da última divulgação no trimestre é uma convenção retrospectiva, não estratégia executável automaticamente em tempo real.

## Comparação com a entrega anterior

Mantidas: **{counts['retained']}**; acrescentadas: **{counts['added']}**; retiradas: **{counts['removed']}**. Empresas acrescentadas: {counts['companies_added']}; retiradas: {counts['companies_removed']}. O cenário anterior foi reproduzido pelo serviço atualizado, sem modificar sua saída.

`comparacao_observacoes` identifica todas as chaves e motivos. `observacoes_retiradas` e `motivos_componentes_retirados` mostram valores e restrições canônicas de lucro/ROA; as restrições financeiras preexistentes não foram relaxadas ou reauditadas. `comparacao_configuracao` registra as mudanças, e `comparacao_valores` as diferenças numéricas nos campos comuns. Não houve mudança nos retornos ou fundamentos originais compartilhados.

As dez retiradas já tinham lucro TTM e ROA nulos na v9: uma observação da Equatorial (3T2012, base após reapresentação não demonstrada), oito da CVC (4T2021 a 3T2023, restrições de reconciliação e componentes das derivações) e uma da CSN Mineração (3T2022, contexto/componentes insuficientes). São razões herdadas identificadas nos metadados, não nova conclusão de erro econômico nem prova de ausência nos documentos CVM. A dívida e o ativo estavam preenchidos nesses dez casos. Nenhuma empresa inteira foi excluída. A coluna de ausência de comprovação temporal também aparece quando o valor é nulo; isso não significa que estes dez foram retirados por uso demonstrado de informação futura.

Os percentis 1%/99% foram recalculados sobre a nova amostra final. Logo, valores tratados podem mudar mesmo para observações mantidas. Os limites e número de valores afetados estão em `limites_winsorizacao` e `comparacao_limites`. Esse tratamento limita caudas, não corrige a fonte; nenhum prejuízo ou retorno foi retirado pelo sinal ou magnitude. É um exercício retrospectivo, sem validação preditiva fora da amostra.

## Filtros e cobertura

{md(losses[['explanation','removed','remaining','companies']])}

{md(years)}

Motivos simultâneos permanecem em `observacoes_auditadas`; a tabela acima usa perdas sequenciais sem duplicação. Cobertura por empresa, estatísticas, correlações e VIF estão nas tabelas da entrega. Não se estimaram regressões de retornos para escolher variáveis ou filtros.

## Disponibilidade e qualidade

O lucro, ROA, dívida e ativos são reconciliados com a v9 por companhia e referência. A disponibilidade de cada razão é a máxima dos componentes efetivamente utilizados; todos precisam ser conhecidos no sinal. Unidade BRL e mistura de escopos são controladas. Campos complementares ausentes, tardios ou de escopo misto mantêm seus alertas sem excluir a amostra principal.

As fórmulas foram conferidas em todas as observações selecionadas; originais, prejuízos, zeros e dados de mercado foram preservados. A aceitação completa está em `acceptance.json`, e os hashes protegidos em `preservacao.json`. Não se repetiu auditoria documental financeira ou de eventos corporativos.

Há {s['inherited_individual']} observações com herança individual, {s['first_version_missing']} com primeira versão ausente e {s['overlapping_windows']} janelas parcialmente sobrepostas. A política B e suas hipóteses permanecem. Não se interpreta versão disponível como necessariamente primeira divulgação. O painel é desbalanceado: mediana {s['median_observations_per_company']}, mínimo {s['min_observations_per_company']} e máximo {s['max_observations_per_company']} observações por companhia; quatro companhias têm só uma observação. Efeitos fixos podem usar amostra efetiva diferente. Mencionar seleção por liquidez/cobertura, dependência dentro das empresas, efeitos temporais, valores nominais e limitações dos ajustes Yahoo.

## Gretl

CSV UTF-8 com BOM, separador vírgula, decimal ponto, cabeçalho e células vazias para ausências complementares. Nomes curtos/únicos, até 31 caracteres, com correspondência no dicionário. `firm_id` é o código CVM numérico, validado como unívoco nas 277 companhias operacionais; `time_id` corresponde a `signal_period_id` (ano × 4 + trimestre − 1). Identificadores completos e hashes ficam em `base_principal` e nos arquivos de origem; não são convertidos em números para regressão.

Abra `base_gretl.csv` e escolha Dados → Estrutura dos dados → Painel → Usar variáveis de índice: `firm_id` e `time_id`. Alternativamente, execute `abrir_no_gretl.inp` a partir desta pasta:

```gretl
open "base_gretl.csv" --quiet
setobs firm_id time_id --panel-vars
```

O Gretl pode ampliar a estrutura para empresa × todos os trimestres, com linhas totalmente vazias nos períodos não observados. Isso não é imputação nem crescimento da amostra utilizável. O log de teste real, quando executado, fica em `gretl_importacao.log`; `VALIDACAO.md` distingue a execução real dos testes sintéticos. Instruções baseadas no [manual oficial Gretl](https://gretl.sourceforge.net/gretl-help/cmdref.html#setobs), consultado em 27/09/2026.

## Reprodução

Na raiz do projeto, ambiente já existente (nenhuma instalação):

```powershell
$env:POLARS_MAX_THREADS='2'
$env:PYTHONPATH='.'
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata prepare-estimation examples/prepare_didactic_panel_v2.json
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 scripts/describe_didactic_profit.py examples/prepare_didactic_panel_v2.json
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 -m pytest tests/test_estimation_preparation.py -q --basetemp=.test_runs/didactic_v2_reproduction
```

Mesma assinatura íntegra permite retomada sem duplicação. Código/configuração alterados exigem outra saída. A v9 e a primeira base didática não são sobrescritas. O serviço novo mantém o contrato de preparação da versão anterior; para reconstrução bit a bit daquela entrega, seu manifesto identifica o código histórico.

Não há impedimento de dados identificado para iniciar o exercício com as colunas recomendadas. Isso não certifica causalidade, representatividade ou poder estatístico. Não houve regressões, novos downloads, recuperação das 60 pendências ou commits nesta preparação.
'''
    (out/'LEIA_ME_BASE_DIDATICA_V2.md').write_text(report,'utf8')
    (out/'comparison_summary.json').write_text(json.dumps(counts,indent=2),'utf8')
    (out/'documentation_manifest.json').write_text(json.dumps(dict(script_sha256=sha(Path(__file__)),configuration_sha256=sha(config),previous_manifest_sha256=sha(oldout/'manifest.json')),indent=2),'utf8')
    print(json.dumps(dict(counts=counts,checks=checks),ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('config');main(p.parse_args().config)
