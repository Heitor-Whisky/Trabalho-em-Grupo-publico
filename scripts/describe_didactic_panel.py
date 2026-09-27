"""Local context, bounded scope triage and report for the configured delivery."""
from pathlib import Path
import argparse,json,re,hashlib
import pandas as pd
import polars as pl
import openpyxl
from marketdata.services.research_preparation import table
from marketdata.utils.files import compute_file_sha256 as sha


def main(config_path,context_path):
    config_path=Path(config_path).resolve();cfg=json.loads(config_path.read_text('utf8'))
    context_path=Path(context_path).resolve();context=json.loads(context_path.read_text('utf8'))
    paths={k:(context_path.parent/v).resolve() for k,v in context.items()}
    hashes={str(p):sha(p) for p in paths.values()}
    out=(config_path.parent/cfg['output']).resolve();s=json.loads((out/'summary.json').read_text('utf8'))
    def save(name,d):table(out,name,pl.from_pandas(d) if isinstance(d,pd.DataFrame) else d)
    selection=pd.read_parquet(paths['selection']);exc=selection.loc[~selection.included].copy()
    restrictions=pd.read_parquet(paths['instrument_restrictions']);prices=pd.read_parquet(paths['price_coverage'])
    yahoo=pd.read_parquet(paths['yahoo_associations']);fin=pd.read_parquet(paths['financial_coverage'])
    intervals=restrictions.merge(prices[['instrument_reference_id','rows','observed_start','observed_end']],on='instrument_reference_id',validate='one_to_one')
    intervals=intervals.loc[intervals.company_id.isin(exc.company_id)].copy()
    intervals['candidate_local_partial']=intervals.unassigned_rows.eq(0)&intervals.rows.gt(0)
    save('triagem_intervalos_60',intervals)
    parts=[]
    for row in exc.to_dict('records'):
        company=row['company_id'];ii=intervals.loc[intervals.company_id.eq(company)];ff=fin.loc[fin.company_id.eq(company)&fin.current_exercise_records.gt(0)]
        yy=yahoo.loc[yahoo.company_id.eq(company)];partial=int(ii.candidate_local_partial.sum())
        identity_pending=any('economic_break' in x for x in row['reasons'])
        category='requires_identity_review' if identity_pending else ('local_partial_candidate_without_prepared_yahoo' if partial else 'requires_interval_review_and_market_preparation')
        parts.append(dict(company_id=company,name=row['name'],category=category,original_reasons=list(row['reasons']),
         reference_intervals=len(ii),intervals_without_outside_rows=partial,b3_rows_inside_declared_intervals=int(ii.rows.sum()),
         financial_original_periods=len(ff),first_financial_reference=ff.reference_date.min(),last_financial_reference=ff.reference_date.max(),
         verified_yahoo_associations=len(yy),reincorporated=False,
         explanation='Dados locais dentro de intervalos declarados não certificam as fronteiras nem geram automaticamente retorno ajustado. Nenhuma associação Yahoo já validada para esta companhia na entrega operacional; não foi usada semelhança de ticker.',
         next_action='Preparar identidades, retornos ajustados e liquidez apenas para intervalos comprovados; não necessário à conclusão do exercício atual.'))
    triage=pd.DataFrame(parts);save('triagem_60',triage)
    # Original accounting coverage includes original current-exercise documents only.
    fin=fin.loc[fin.current_exercise_records.gt(0)].copy();fin['year']=pd.to_datetime(fin.reference_date).dt.year
    save('escopo_original_por_ano',fin.groupby(['year','document_type']).agg(companies=('company_id','nunique'),company_reference_documents=('company_id','size')).reset_index())
    # Compare current workbook IDs to frozen selection, never import it into the sample.
    wb=openpyxl.load_workbook(paths['reference'],read_only=True,data_only=True);ws=wb['Empresas'];it=ws.iter_rows(values_only=True);head=next(it);records=[]
    for values in it:
        r=dict(zip(head,values))
        flag=r.get('incluir_amostra_principal')
        if flag is True or str(flag).strip().lower() in {'1','true','sim','s','yes'}:
            code=r.get('codigo_cvm');code=str(int(code)) if isinstance(code,(int,float)) else str(code).strip()
            records.append(dict(cvm=code.zfill(6),external_id=str(r.get('company_id')),cnpj=str(r.get('cnpj_digits'))))
    wb.close();frozen=pd.read_parquet(paths['frozen_companies']);frozen=frozen.loc[frozen.internal_company_id.isin(selection.company_id)]
    old_ids=set(frozen.codigo_cvm.astype(str).str.zfill(6));new_ids={x['cvm'] for x in records}
    comparison=dict(current_reference_sha256=hashes[str(paths['reference'])],frozen_reference_ids=sorted(frozen.reference_id.unique()),
        current_selected_company_rows=len(records),frozen_selected_companies=len(selection),selected_codes_equal=old_ids==new_ids,
        added_codes=sorted(new_ids-old_ids),removed_codes=sorted(old_ids-new_ids),decision='Frozen selection and mappings used regardless of workbook; no changes applied from current workbook')
    (out/'comparacao_referencia.json').write_text(json.dumps(comparison,ensure_ascii=False,indent=2),'utf8')
    sample=pd.read_parquet(out/'base_principal.parquet');audit=pd.read_parquet(out/'observacoes_auditadas.parquet')
    prior=pd.read_csv(paths['previous_price_audit']);prior=prior.loc[prior.horizon.eq(3)]
    reviewed=pd.read_parquet(out/'extremos_inspecao.parquet').merge(prior[['company_id','reference_date','matches','source_path','source_sha256']],on=['company_id','reference_date'],how='left',validate='one_to_one')
    reviewed['decision']=reviewed.included_main.map({True:'Mantido; preço do provedor e regra técnica preservados. Tratamento de cauda apenas em coluna winsorizada.',False:'Fora da amostra pelas regras de seleção registradas, não pelo tamanho do retorno.'})
    reviewed['evidence_scope']='Auditoria v9 reutilizada: coincidência com snapshot não certifica todos os eventos corporativos.'
    reviewed.loc[reviewed.matches.isna(),'evidence_scope']='Fora da amostra de snapshots da auditoria v9: preservados os extremos canônicos e alertas; sem nova validação independente dos eventos ou snapshots.'
    save('extremos_conferencia_delimitada',reviewed)
    feature_extremes=[]
    for f in cfg['features']:
        name=f['name']
        for _,r in pd.concat([sample.nsmallest(2,name),sample.nlargest(2,name)]).drop_duplicates(['company_id','reference_date']).iterrows():
            feature_extremes.append(dict(company_id=r.company_id,reference_date=r.reference_date,variable=name,value=r[name],
               revenue_ttm=r.revenue_ttm,previous_revenue=r.revenue_ttm_prior_year_at_current_cutoff,assets=r.assets,
               observation_document=r.observation_document,knowledge_date=str(r.signal_date.date()),
               action='Valores originais preservados. Razões em percentis 1/99 para estimação; não foi declarado erro econômico nem reapurada a demonstração.',source='v9 canônica; identidades verificadas na auditoria anterior'))
    save('extremos_fundamentos',pd.DataFrame(feature_extremes))
    original_names=['return_future_pct']+[x['name'] for x in cfg['features']]
    transformed=[]
    for name in original_names:
        if name+'_winsor' in sample:
            a=sample[name];b=sample[name+'_winsor'];transformed.append(dict(variable=name,mean_original=a.mean(),mean_treated=b.mean(),std_original=a.std(),std_treated=b.std(),min_original=a.min(),min_treated=b.min(),max_original=a.max(),max_treated=b.max(),rows_changed=int(a.ne(b).sum()),rows_removed=0))
    save('comparacao_transformacoes',pd.DataFrame(transformed))
    source_colmap={x['name']:x['source'] for x in cfg['features']}
    public_vars=['return_future_pct','ln_assets','ebit_margin_pct','revenue_growth_pct','cfo_assets_pct']
    # Independent targeted acceptance checks, no repeat of the general v9 audit.
    assert not sample.duplicated(['company_id','signal_period_id']).any()
    source=pd.read_parquet((config_path.parent/cfg['inputs']['panel']).resolve()).set_index(['company_id','reference_date'])
    for _,row in sample.iterrows():
        src=source.loc[(row.company_id,row.reference_date)]
        for f in cfg['features']:assert row[f['source']]==src[f['source']]
        assert row.return_raw==src.return_yahoo_adj_3m
    import numpy as np
    assert np.isfinite(sample[cfg['estimation_columns']]).all().all()
    assert np.allclose(sample.ln_assets,np.log(sample.assets),rtol=1e-12)
    assert np.allclose(sample.return_future_pct,100*(sample.exit_adjusted_close/sample.entry_adjusted_close-1),rtol=1e-10,atol=1e-10)
    assert (pd.to_datetime(sample.model_available_from)<=pd.to_datetime(sample.signal_date)).all()
    assert (pd.to_datetime(sample.window_end)<pd.to_datetime(sample.signal_date)).all()
    for f in cfg['features']:
        assert (pd.to_datetime(sample[f['name']+'_available_from'])<=pd.to_datetime(sample.signal_date)).all()
        assert not sample[f['name']+'_mixed_scope'].any()
    for _,b in pd.read_parquet(out/'limites_winsorizacao.parquet').iterrows():assert np.allclose(sample[b.variable+'_winsor'],sample[b.variable].clip(b.lower,b.upper),rtol=1e-12)
    csv=pd.read_csv(out/'base_principal.csv',dtype={'company_id':'string','cnpj_digits':'string','cvm_code':'string'})
    assert len(csv)==len(sample)
    assert np.allclose(csv[cfg['estimation_columns']],sample[cfg['estimation_columns']],rtol=1e-12)
    checks=dict(rows=len(sample),companies=sample.company_id.nunique(),unique_estimation_keys=True,original_values_preserved=True,
       no_future_information_in_used_features=True,liquidity_precedes_signal=True,finite_estimation_values=True,transformations_reproduced=True,
       csv_parquet_numeric_match=True,raw_yahoo_returns_unchanged=True,duplicate_return_windows=int(sample.duplicated(['company_id','entry_date','exit_date']).sum()))
    assert checks['duplicate_return_windows']==0
    (out/'acceptance.json').write_text(json.dumps(checks,indent=2),'utf8')
    losses=pd.read_parquet(out/'filtros_perdas.parquet');years=pd.read_parquet(out/'por_ano.parquet');sens=pd.read_parquet(out/'sensibilidade.parquet')
    counts=triage.category.value_counts().to_dict()
    def md(df):
        return '| '+' | '.join(df.columns)+' |\n|'+'|'.join(['---']*len(df.columns))+'|\n'+'\n'.join('| '+' | '.join(str(x) for x in row)+' |' for row in df.itertuples(index=False,name=None))
    vif=pd.read_parquet(out/'colinearidade.parquet');stats=pd.read_parquet(out/'descritivas.parquet')
    horizon=pd.read_parquet(out/'cobertura_horizontes.parquet')
    report=f'''# Base didática para regressão em painel

Use **base_principal.csv** (ou o Parquet equivalente) desta pasta. Uma única base, com **{s['observations']:,} observações e {s['companies']} companhias**, sem estimar regressões nesta preparação. É uma base suficiente para iniciar os exercícios didáticos de painel, sujeita às convenções abaixo; não é uma base financeira certificada nem uma demonstração de causalidade.

## Modelo e período

- Desfecho: retorno percentual futuro absoluto de três meses com Adjusted Close Yahoo, sem acrescentar dividendos ou benchmark.
- Regressoras: log natural do ativo total positivo; margem EBIT TTM; crescimento anual da receita TTM; FCO TTM/ativo médio dos extremos separados por doze meses.
- Colunas indicadas para estimação: `{', '.join(cfg['estimation_columns'])}`. São pontos percentuais, exceto log do ativo. O sufixo `_winsor` identifica o tratamento explícito nos percentis 1%/99%, calculados na amostra final retrospectiva. Para comparação, use as mesmas colunas sem esse sufixo na mesma base. Nenhuma linha foi retirada por extremo. Não há preenchimento de nulos nem mistura entre EBITDA/ROIC.
- Referências contábeis obtidas: **{s['reference_start']} a {s['reference_end']}**; sinais: **{s['signal_start']} a {s['signal_end']}**. Há observações em todos os anos de 2011 a 2025. A estimação inclui principalmente 2012–2025 pelo recebimento; não se antecipou o sinal para a data contábil.

## Escopo original e seleção

As 337 companhias são as selecionadas na referência da pesquisa, não todas as empresas brasileiras. O requisito original era cinco exercícios distintos com ITR e cinco com DFP, sem exigir consecutividade ou vinte trimestres. As 277 liberadas continuam sendo a base operacional de 14.106 linhas. A amostra usa **{s['companies']/337:.1%}** do universo original e **{s['companies']/277:.1%}** das operacionais. Nenhuma das outras 60 foi reincorporada nesta preparação.

A triagem encontrou **{counts.get('local_partial_candidate_without_prepared_yahoo',0)}** companhias com pelo menos um intervalo local sem registros externos às bordas no diagnóstico; são candidatos a aproveitamento parcial, não validação completa. **{counts.get('requires_interval_review_and_market_preparation',0)}** ainda exigem revisão de intervalos e preparação de mercado; **{counts.get('requires_identity_review',0)}** também exige revisão de identidade econômica. Todas têm alguma informação CVM/B3, mas nenhuma possui associação Yahoo validada na entrega operacional consultada. Reincorporá-las requer preparar instrumento, liquidez e retorno; não é simples retirar a exclusão da tabela. A entrega principal não depende disso. Os motivos anteriores e os intervalos estão em `triagem_60` e `triagem_intervalos_60`.

O Excel atual teve {len(records)} registros selecionados; a igualdade do conjunto de códigos CVM com a seleção congelada é **{comparison['selected_codes_equal']}**. Essa comparação não certifica todos os campos do Excel. Não foi aplicado nenhum vínculo novo: a seleção congelada permanece a fonte. Hashes e diferenças estão em `comparacao_referencia.json`.

## Regras da observação

Chave: `company_id` + `signal_period_id`, trimestre civil do recebimento CVM. Primeiro, para janelas empresa–entrada–saída repetidas, mantém-se a referência contábil mais recente. Depois, dentro de cada trimestre de sinal, mantém-se a divulgação mais recente; desempates por referência, versão e documento. A escolha acontece **antes** da filtragem de dados faltantes, sem escolher pelo retorno ou recuperar uma referência mais antiga porque tem mais campos. As referências fiscais originais permanecem intactas; há {s['non_civil_references']} observações não civis válidas na amostra.

O corte é a data de recebimento armazenada. Regressoras e componentes precisam estar disponíveis até esse corte. Alertas de variáveis não usadas não excluem a observação. Primeira versão ausente, isoladamente, não exclui: {s['first_version_missing']} observações selecionadas têm esse aviso. A interpretação é informação disponível na versão registrada, não necessariamente reação à primeira publicação. Defasagem máxima adotada: 365 dias; sensibilidade sem limite está abaixo.

Presença anterior mínima de 95%, cobertura de calendário integral e histórico completo segundo as medidas já produzidas. A janela anterior termina antes do sinal; suas datas, pregões e percentual contínuo estão no arquivo. Mantém-se o instrumento previamente selecionado, sem escolher retrospectivamente outro com retorno melhor. Exigem-se extremos positivos/finitos, mesma ocorrência e negócios B3 observados nos dois extremos. Negócio não observado não é prova de erro do Yahoo; é uma restrição prática da candidata.

Herança individual permanece como hipótese didática explícita: {s['inherited_individual']} observações. Mistura de escopos nas regressoras usadas foi filtrada. Rotas anuais válidas da v9 não foram substituídas nem reconstruídas. Política B preservada.

## Redução sequencial (causas principais, sem soma duplicada)

{md(losses[['explanation','removed','remaining','companies']])}

As exclusões sobrepostas também estão em `observacoes_auditadas`. A tabela de janelas removidas considera todas as 14.106 linhas, inclusive aquelas sem retorno disponível, portanto não deve ser igualada diretamente às 126 repetições adicionais entre retornos válidos da auditoria v9.

Entre as perdas na etapa de data da liquidez, {int(audit.primary_exclusion.eq('invalid_liquidity_timing').sum())} observações não têm data final conhecida da janela histórica. Isso representa indisponibilidade da medida, não evidência de uso de negociação futura.

## Cobertura e alternativas verificadas

{md(years)}

{md(sens)}

O recorte 2012–2024 elimina anos aproveitáveis sem resolver um impedimento do modelo principal. Por isso não foi adotado. Retirar crescimento ampliaria a amostra, mas o conjunto proposto já tem duração e variação suficientes para o objetivo didático, sem usar significância como critério. EBITDA, ROIC, Capex e FCF ficam para exercícios complementares; não são requisito desta base.

{md(horizon)}

As 964 referências de 2025 permanecem no diagnóstico integral; {int((sample.accounting_year==2025).sum())} entram no modelo de três meses. A cobertura de mercado termina em 30/12/2025. `estado_horizonte_*` separa janela observada, data-alvo ainda futura, alvo já decorrido fora da cobertura e preço/datas indisponíveis. Quando não há entrada/saída definida não se inventa calendário futuro. Alvo decorrido é uma classificação pela data-alvo, não comprovação de pregão nessa data. Atualizar snapshots poderia acrescentar observações de 2025/2026, mas não é indispensável: não houve novos downloads nem redução artificial dos horizontes.

## Extremos e estatísticas

{md(stats[['variable','mean','std','min','50%','max']])}

As razões originais incluem casos como margem sobre receita TTM de R$9 mil e crescimento sobre comparativo de R$35 mil. Isso produz extremos aritméticos importantes e não prova erro de fonte. `extremos_fundamentos` preserva chaves, componentes e documentos. O tratamento 1%/99% estabiliza as caudas para o exercício sem inverter sinais, excluir linhas ou alterar a v9. `comparacao_transformacoes` e `limites_winsorizacao` mostram os efeitos. O retorno extremo de MAPT4 não foi mantido porque falha nos critérios de liquidez/extremos de negociação, não pelo tamanho do retorno. Dos {len(reviewed)} retornos extremos listados, {int(reviewed.matches.eq(True).sum())} coincidem com casos conferidos contra snapshots na auditoria anterior; os demais foram classificados pelas regras e alertas existentes, sem nova validação independente de snapshots. Nenhum desses procedimentos certifica ajustes econômicos completos.

VIF máximo das regressoras tratadas: {vif.loc[vif.transformation.eq('levels'),'vif'].max():.3f} em níveis e {vif.loc[vif.transformation.eq('demeaned_company'),'vif'].max():.3f} após retirar médias de empresa. São diagnósticos auxiliares, não estimativas da relação econômica com retornos. Correlações e variação interna estão nas tabelas correspondentes. O painel é desbalanceado: mediana {s['median_observations_per_company']} observações por empresa, mínimo {s['min_observations_per_company']}, máximo {s['max_observations_per_company']}. Há {s['single_observation_companies']} empresas com uma observação; elas podem não informar coeficientes com efeitos fixos, mas não foram removidas da base comum.

## Limitações a mencionar e início dos exercícios

Não há impedimento operacional identificado para iniciar os exercícios com a base e as colunas indicadas. A seleção de histórico mínimo, cobertura Yahoo e liquidez condiciona a composição; não representa todas as companhias da B3. O número de empresas cresce no tempo, e 2011 contém somente referências anuais com retorno posterior. Valores monetários são nominais; o log de tamanho não foi deflacionado.

Há {s['overlapping_windows']} janelas sobrepostas a algum retorno anterior da mesma empresa, apesar da eliminação de janelas idênticas. Considerar efeitos temporais pelo trimestre do sinal e dependência dentro das empresas na estimação. Os preços ajustados são aproximação do provedor, não garantia de execução nem auditoria de todos os eventos. Winsorização usa a amostra retrospectiva inteira; não chamar isso de avaliação preditiva fora da amostra. Não foram estimados modelos, testada causalidade ou selecionadas variáveis por p-valor.

## Arquivos e reprodução

`base_principal.csv` e `.parquet` são a mesma amostra; `dicionario.csv` explica as variáveis. `config_used.json`, `manifest.json` e `context_manifest.json` identificam regras, insumos e hashes. `filtros_perdas`, `por_ano`, `por_empresa`, `composicao_setorial`, `sensibilidade`, `sobreposicoes` e `observacoes_auditadas` completam a documentação. O CSV usa UTF-8, vírgula e ponto decimal; não depende da formatação do Excel.

Na raiz do projeto:
```powershell
$env:POLARS_MAX_THREADS='2'
$env:PYTHONPATH='.'
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata prepare-estimation examples/prepare_didactic_panel.json
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 scripts/describe_didactic_panel.py examples/prepare_didactic_panel.json examples/didactic_context.json
```
Configuração/código/entradas alterados exigem saída nova. Execução repetida com os mesmos hashes verifica e reutiliza a entrega, sem duplicação. Não instalar bibliotecas novas: foi usado o ambiente existente. Não foi criada interface adicional.

Importação em R, sem instalar pacotes ou executar regressão nesta etapa:
```r
base <- read.csv("data/exports/mestrado_didatico_20260926_final/base_principal.csv", fileEncoding="UTF-8-BOM", colClasses=c(company_id="character", cvm_code="character", cnpj_digits="character"))
# Índices do painel: company_id e signal_period_id.
# Dependente: return_future_pct_winsor.
# Regressoras: ln_assets, ebit_margin_pct_winsor,
#             revenue_growth_pct_winsor, cfo_assets_pct_winsor.
```

Os testes direcionados estão em `tests/test_estimation_preparation.py`; os controles sobre a base completa em `acceptance.json`. Não se repetiu a auditoria integral da v9. Fontes, indicadores, preços, v9 e painéis anteriores foram preservados.
'''
    (out/'LEIA_ME_BASE_DIDATICA.md').write_text(report,'utf8')
    for p,h in hashes.items():assert sha(Path(p))==h
    (out/'context_manifest.json').write_text(json.dumps(dict(inputs=hashes,script_sha256=sha(Path(__file__)),context_config_sha256=sha(context_path),triage=counts,reference_comparison=comparison),ensure_ascii=False,indent=2),'utf8')
    print(json.dumps(dict(triage=counts,reference=comparison,acceptance=checks),ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('config');p.add_argument('context');a=p.parse_args();main(a.config,a.context)
