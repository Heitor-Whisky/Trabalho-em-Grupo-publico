"""Seal the bounded round10 delivery after validation; never changes prior rounds."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.utils.files import compute_file_sha256
root=Path('data/research/round10')
read=lambda p:json.loads(Path(p).read_text(encoding='utf8'))
dump=lambda p,v:Path(p).write_text(json.dumps(v,indent=2,ensure_ascii=False,default=str),encoding='utf8')
summary=read(root/'coverage_summary.json')
coverage={r['variable']:r for r in summary['indicator_coverage']}
pilot=read(root/'pilot_validation.json');export=read(root/'export_validation.json');resume=read(root/'resume_validation.json')
assert not pilot['failures'] and export['identical_payload'] and resume['reused_partitions']==277 and resume['unchanged_output']
assert len(read(root/'execution_summary.json'))==4 and all(x['exit_code']==0 for x in read(root/'execution_summary.json'))
gain_rows=pl.read_csv(root/'isolated_correction_gains.csv')
for scenario in gain_rows['scenario'].unique():
    path=root/('ablation_'+scenario)/'full_fundamentals.parquet'
    observed=pl.read_parquet(path,columns=['variable','value']).group_by('variable').agg(pl.col('value').count())
    for r in gain_rows.filter(pl.col('scenario')==scenario).to_dicts():
        assert observed.filter(pl.col('variable')==r['variable'])['value'][0]==r['available'],(scenario,r)

preservation={}
checks=[('round9','data/research/round9/manifest.json','files_sha256',Path('data/research/round9')),
        ('round7_inputs','data/research/round7/delivery_manifest.json','input_sha256',Path('.')),
        ('raw_sources','data/research/round7/delivery_manifest.json','raw_source_sha256',Path('.')),
        ('round7_outputs','data/research/round7/delivery_manifest.json','files_sha256',Path('data/research/round7'))]
for label,manifest,key,base in checks:
    files=read(manifest)[key];mismatches=[]
    for name,sha in files.items():
        p=base/name
        if not p.exists() or compute_file_sha256(p)!=sha:mismatches.append(str(p))
    preservation[label]=dict(checked=len(files),mismatches=mismatches)
assert not any(v['mismatches'] for v in preservation.values()),preservation
dump(root/'preservation_validation.json',preservation)

initial=read(root/'code_initial_sha256.json');current={}
for folder in ['marketdata','ui','scripts','tests']:
    for p in Path(folder).rglob('*.py'):
        if '__pycache__' not in p.parts:current[str(p)]=compute_file_sha256(p)
changed={p:dict(before=initial.get(p),after=h) for p,h in current.items() if initial.get(p)!=h}
dump(root/'code_changes_since_start.json',changed)
git=subprocess.run(['git','status','--short'],capture_output=True,text=True,encoding='utf8',check=True).stdout
(root/'git_final.txt').write_text(git,encoding='utf8')

def table(rows,fields):
    return '| '+' | '.join(fields)+' |\n|'+ '|'.join(['---']*len(fields))+'|\n'+''.join('| '+' | '.join(str(r.get(f,'')) for f in fields)+' |\n' for r in rows)
labels={'ebitda':'EBITDA TTM','ebitda_margin':'Margem EBITDA','net_debt_ebitda_identified':'Dívida identificada líquida/EBITDA',
        'net_debt_ebitda_with_leases':'Dívida líquida/EBITDA com arrendamentos','net_debt_ebitda_without_leases':'Dívida líquida/EBITDA sem arrendamentos',
        'capex':'Capex TTM','fcf':'FCF após Capex TTM','roic':'ROIC estrito preservado','roic_proxy':'ROIC proxy R9 preservado','roic_research':'ROIC research'}
baseline={'ebitda':1648,'ebitda_margin':1542,'net_debt_ebitda_with_leases':239,'capex':644,'fcf':644,'roic':0,'roic_proxy':470}
main=[dict(Indicador=label,R9=baseline.get(v,'variante separada'),R10=coverage[v]['observations_available'],Companhias=coverage[v]['companies_available']) for v,label in labels.items()]
gains=pl.read_csv(root/'isolated_correction_gains.csv').filter(pl.col('variable').is_in(['ebitda','ebitda_margin','capex','fcf','net_debt_ebitda'])).to_dicts()
gains=[r for r in gains if r['newly_available'] or r['removed'] or r['changed']]
concentration=[dict(r) for r in summary['concentration'] if r['variable'] in ['ebitda','capex','fcf','roic_research','net_debt_ebitda']]
for r in concentration:r['top10_share']=round(r['top10_share']*100,2) if r['top10_share'] else None
joint=[r for r in summary['joint'] if r['set'] in ['six_research_diagnostic','ROIC_research_and_margin','margin_and_identified_leverage','Capex_and_FCF']]
changes=pl.read_csv(root/'comparison_variable.csv').filter(pl.col('variable').is_in(list(labels)+['net_debt_ebitda'])&pl.col('status').is_in(['newly_available','removed','changed'])).to_dicts()
retired=pl.read_parquet(root/'comparison_round9.parquet').filter((pl.col('variable')=='capex')&(pl.col('status')=='removed'))
overlap_retired=retired.filter(pl.col('new_reasons').list.contains('overlapping_semantic_sources')).height
years=pl.read_csv(root/'coverage_year.csv').filter(pl.col('variable').is_in(['ebitda','ebitda_margin','capex','fcf','net_debt_ebitda','roic_research'])).pivot(on='variable',index='year',values='observations').sort('year')
causes=pl.read_csv(root/'baseline_causes.csv').filter(
    ((pl.col('variable')=='ebitda')&(pl.col('causes')=='additional_confirmation_required_or_real_scope_divergence'))|
    ((pl.col('variable')=='capex')&pl.col('causes').is_in(['account_present_unmapped','code_description_or_economic_scope_change']))|
    ((pl.col('variable')=='net_debt_ebitda')&(pl.col('causes')=='lease_variant_undetermined'))).to_dicts()
report=f'''# Rodada 10 — cobertura recuperada com definições explícitas

Data: {datetime.now(timezone.utc).date()}. **277 companhias; 14.106 observações companhia–período.**
Não se reabriu COTAHIST, liquidez, eventos, Excel atual ou empresas excluídas.
Sem extração integral, novos downloads históricos, instalação, commits, retornos ou regressões.
As cotações e seleções da rodada 9 foram somente lidas para cruzamento.

## 1. Resultado e respostas diretas

{table(main,['Indicador','R9','R10','Companhias'])}

1. **Quais perdas eram artificiais?** Identidade analítica presa ao código/descrição,
exigência universal de segunda confirmação DFC e bloqueio de uma definição de dívida
conhecida pela indisponibilidade de outra variante. Foram corrigidas sem presumir
componentes ausentes como zero. A investigação também identificou abrangência de
construção própria na DVA: os casos sem evidência ficam restritos, mesmo perdendo cobertura.
2. **Quanto cada correção recuperou?** A tabela de experimentos isolados abaixo
mantém as demais opções no comportamento da rodada 9. Ganhos não são somáveis:
existem dependências e sobreposições. Mudança de definição da dívida é identificada
separadamente de recuperação sob a mesma definição.
3. **Cobertura final?** Tabela acima; detalhes trimestrais, componentes, variantes,
ano, companhia e restrições nos arquivos desta pasta. Não se contam células como
observações. São {summary['integrated_variables']} variáveis na exportação integrada.
4. **ROIC operacional?** `roic_research` é estimativa uniforme: EBIT TTM × (1 − taxa
efetiva total) / capital médio atual e de doze meses antes. Taxa = −IR/CS TTM / LAIR
TTM; exige LAIR positivo e taxa interpretável [0,1]. Capital = PL total + pais
financeiros CP/LP − caixa/equivalentes, ambas as pontas positivas. Sem truncar taxa,
sem 34% e sem alternar métodos. `roic` e `roic_proxy` anteriores estão intactos.
5. **Limitações da fonte ou metodológicas?** Ausência comprovada de demonstração
consolidada no documento original consultado está em `baseline_source_absence.csv`.
Conta não localizada/mapeamento não revisado não é chamada de ausência pública.
Abrangência D&A, arrendamentos, caixa restrito, tributos operacionais, definições
Capex e comparabilidade entre períodos permanecem limitações metodológicas/documentais.
6. **É possível estudar os seis indicadores?** Há observações calculadas para
todos quando ROIC é a variante de pesquisa explicitamente escolhida. Isso permite
preparar modelos com amostras distintas, mas não comprova identificação causal,
potência, equilíbrio do painel, representatividade ou adequação estatística. O ROIC
estrito continua sem observações. Distribuição e concentração constam abaixo.
7. **O que exige esforço documental adicional?** Notas que separem D&A capitalizada,
resultado continuado e direito de uso; composição de empréstimos/arrendamentos;
intangível sem abertura ou total inequívoco; caixa restrito; atribuição de tributos;
documentos/versões ausentes no corte. Não se flexibilizaram regras até uma meta numérica.

## 2. Causas, contrafactuais e alterações

`baseline_causes.csv` contém marginais sobrepostas e exclusivas;
`baseline_exclusive_combinations.csv` particiona as observações indisponíveis;
`baseline_overlap_pairs.csv` e o Parquet de membros permitem auditoria por chave.
`baseline_unavailability.csv` separa uma causa de causas múltiplas. Não some marginais.
O teste de presença liga companhia, documento/versão no corte e período à conta
exata. O controle de demonstrações usa todas as linhas consolidadas dos originais
armazenados, não apenas a projeção analítica.

{table(causes,['variable','causes','overlapping_observations','exclusive_observations'])}

Esses grupos são oportunidades de investigação, não promessas de recuperação:
incluem divergências reais ou ausência de evidência. Os ganhos comprovados estão
nos experimentos abaixo.

Há 2.163 observações sem as demonstrações consolidadas necessárias no documento
original armazenado e uma adicional sem DVA. Isso não é prova de que não exista
documentação individual ou complementar; consolidado não foi substituído silenciosamente.

Na dívida R9, 5.697 posições sem arrendamentos e 1.357 com arrendamentos não são
conjuntos aninhados: 1.261 têm ambas; 4.436 só a primeira e 96 só a segunda.
As 4.436 perdas da primeira para a segunda carregam `lease_outside` ausente.
Isso não comprova que o saldo externo seja zero: libera-se somente a variante
identificada, mantendo a dúvida sobre o total com arrendamentos.

As três frentes priorizadas são A: equivalência semântica/Capex; B: hierarquia D&A
com salvaguardas de abrangência; C: definição financeira identificada independente
da variante de arrendamento. ROIC research é uma convenção nova, não ganho causal
atribuído a A/B/C.

{table(gains,['scenario','variable','baseline_available','available','newly_available','removed','changed'])}

Comparação final por observação com R9:

{table(changes,['variable','status','len'])}

Dos {retired.height} Capex antes disponíveis retirados, {overlap_retired} têm sobreposição de candidatos
e {retired.height-overlap_retired} têm restrição de componente temporal no escopo validado; candidatos não são somados
nem escolhidos por ordem.
Consulte `retired_observations.csv` para companhia, período e razão específica.
EBITDA antes liberado pode ser retirado por construção própria/abrangência não
sustentada. O campo `net_debt_ebitda` muda explicitamente de principal com arrendamentos
para a convenção uniforme de dívida identificada; sua variante com arrendamentos
permanece separada. Alterações numéricas nessa transição não são correções de um
mesmo conceito. A verificação exige `roic`/`roic_proxy` R9 iguais em valores e razões.

## 3. Mapeamentos e evidência real

658 vínculos externos em 168 companhias, com código/descrição original, DFC,
vigência de aplicação contábil, conceito, fonte, justificativa, status, sinal e
versão. Não são descobertas de sucessão ou identidade jurídica. `semantic_mappings.csv`,
dicionário JSON e `mapping_evidence.parquet` preservam linhas e hashes da fonte.
O produtor genérico não contém nomes de companhias nem tickers da pesquisa.

Piloto: WEG, Petrobras, Vale, Alpargatas, Suzano, Gerdau e Embraer; ITR/DFP2023
locais. **{pilot['passed']} controles independentes passaram**, com Decimal sobre
CSV original e páginas oficiais preservadas. Exemplos:

- WEG: Capex anual R$ 1.658.625.000, FCF R$ 5.363.198.000; Q2/Q3/Q4 reconstruídos
  com os códigos efetivos de cada período. A mudança de código não quebra o conceito.
- Gerdau: Capex R$ 5.336.323.000, FCF R$ 5.802.387.000; alienação não reduz Capex bruto.
- Embraer: Capex R$ 2.142.602.000, FCF R$ 684.530.000; aquisição de empresas e
  aplicações excluídas da composição. Tributação inválida mantém ROIC research nulo.
- WEG: ponte anual divulgada não ajustada reconcilia EBITDA R$ 7.090.167.000.
  Validação limitada ao documento DFP v1/134151. Não libera outros trimestres.
- WEG: ROIC research de 2023 é aproximadamente 40,43%, reproduzido dos CSVs.
  O relatório da companhia informa 39,2% sob sua metodologia. Não se forçou
  igualdade entre medidas distintas nem se calibrou a taxa para atingir esse valor.
- Vale e Embraer: construção própria positiva na DVA original (R$ 7.981.000.000 e
  R$ 403.106.000, respectivamente); sem atribuição documental suficiente, EBITDA
  permanece restrito. Isso não afirma que toda construção seja D&A capitalizada.
- Demais conflitos DVA/DFC não foram apagados. Alpargatas preserva restrição tributária
  em prejuízo; valores negativos de fluxo e caixa líquido não são transformados em zero.

`pilot_raw_lineage.csv`, `pilot_independent_checks.csv` e `pilot_validation.json`
guardam resultados e origens. Os campos de EBITDA divulgado/ajustado na série longa
não foram preenchidos por transcrição retrospectiva sem disponibilidade comprovada.
O valor documental WEG fica em `reported_ebitda_evidence.csv`, separado do calculado.

## 4. Distribuição e cobertura conjunta

{table(years.to_dicts(),years.columns)}

{table(concentration,['variable','companies','observations','median_observations','median_distinct_years','companies_under_4_observations','top10_share'])}

`top10_share` é percentual das observações concentradas nas dez maiores contribuintes.
`coverage_year.csv` discrimina cada ano; `history_by_company.csv` contém primeiro/
último período, anos distintos, lacunas e maior sequência. Anos distintos não
significam consecutivos. Capex tem concentração maior que EBITDA/ROIC research.
Não se aplicou novo requisito de cinco anos de indicadores completos.

{table(joint,['set','minimum_presence','observations','companies'])}

`None` significa antes do filtro; 0 exige janela anterior calculável/completa e
seleção válida; 0,5/0,8/0,95 acrescentam presença de 50%/80%/95%. Os 80% continuam
cenário provisório. A interseção dos seis é diagnóstico, não filtro de inclusão.
Os dois conjuntos de indicadores anteriores também estão em
`joint_coverage_liquidity.csv`. Nenhuma seleção instrumental foi recalculada.

## 5. Programa, exportação, testes e preservação

Motor genérico: `semantic_accounts.py`, `research_indicators.py` e serviço
`research_conventions.py`. Ajustes pequenos em `knowledge_quarters.py` e
`advanced_research.py` reutilizam a validação temporal e preservam o regime configurado.
`analytical_export.py` verifica chaves e metadados, integra cenários sem sobrescrever
definições e oferece filtros também na página `ui/app_pages/5_exportacao.py`.

**78 testes automatizados passaram**, cobrindo equivalência, conflito, corte,
moeda/regime, não duplicação, D&A, tributos inválidos, exportação e UI.
O piloto real é distinto dos testes sintéticos. CLI e página completa Streamlit
(AppTest, banco isolado) exportaram quatro observações reais com payload idêntico;
trocar filtros invalidou o download anterior. Isso é teste funcional, não inspeção
visual em navegador. Retomada reutilizou 277 partições e conservou o hash da saída.
Os modos contábeis genéricos `all/latest/as_of` não foram alterados; não há promessa
de versões ausentes ou uso de DT_REFER como divulgação.

A data de conhecimento continua sendo a data de recebimento preservada pelo
fluxo anterior, não a data de referência contábil. A entrega não certifica horário
de divulgação pública nem completude de versões antigas; `first_version_missing`,
documento e corte permanecem disponíveis para restrições posteriores da pesquisa.

Exportação longa: `analytical_long.parquet` ({summary['integrated_variables']} variáveis),
com decimal textual, restrições e proveniência. Larga: `analytical_wide.parquet`,
valores por companhia/período. `analytical_with_liquidity.parquet` acrescenta a
seleção R9. Colisões com definições da rodada7 recebem prefixo `round7__`, sem
preenchimento cruzado. A integração valida companhia/período/corte/documento/regime.

Preservação por hash: {', '.join(k+': '+str(v['checked'])+' arquivos' for k,v in preservation.items())};
nenhuma divergência. As alterações preexistentes do Git foram preservadas;
`git_initial.txt`, `git_final.txt` e `code_changes_since_start.json` distinguem esta
rodada. Excel não foi importado ou escrito. Sem commits/instalações.

## 6. Como reproduzir ou retomar

Consulte também [o guia do serviço](../../../docs/RESEARCH_CONVENTIONS.md) e `METHODOLOGY.md`.
No diretório do projeto:

```powershell
$py = 'C:/Users/hcarr/anaconda3/python.exe'
# Reutiliza configuração congelada e checkpoints da execução principal:
& $py -B -m marketdata.services.research_conventions data/research/round10/research_config_v1.json
# Todos os quatro cenários, também retomáveis:
& $py -B scripts/run_round10.py
& $py -B scripts/round10_source_presence.py
& $py -B scripts/round10_diagnose.py
& $py -B scripts/round10_coverage.py
$piloto = Get-Content data/research/round10/pilot_companies.json -Raw | ConvertFrom-Json
& $py -B -m marketdata.services.research_conventions data/research/round10/research_config_v1.json --companies $piloto
& $py -B scripts/validate_round10_pilot.py
& $py -B scripts/validate_round10_export.py
& $py -B scripts/verify_round10_resume.py
& $py -B -m pytest tests/test_research_conventions.py tests/test_advanced_indicators.py tests/test_knowledge_quarters.py tests/test_analytical_export.py tests/test_ui.py tests/test_export_service.py tests/test_point_in_time.py -q -p no:cacheprovider
& $py -B -m marketdata.services.analytical_export data/research/round10/analytical_long.parquet data/research/round10/exports/roic_research.parquet --variable roic_research --tax-method effective_total
& $py -B scripts/finalize_round10.py
```

Na interface: **Exportação → Pesquisa: indicadores e componentes**; informe o longo,
escolha variáveis/companhias/período e natureza/método. Não use preenchimento automático
entre `roic`, `roic_proxy`, `roic_research` ou as variantes de dívida.

## 7. Encerramento

Entregues melhorias comprovadas, convenções uniformes e cobertura mensurada.
O próximo trabalho documental, se autorizado, deve concentrar-se nas restrições
específicas acima; não ampliar regras para perseguir quantidade. Ainda são necessárias
disponibilidade pública compatível e cobertura de eventos/ajustes para retornos,
fora desta rodada. Nenhuma regressão ou retorno definitivo foi executado.
'''
(root/'REFERENCE_ROUND10.md').write_text(report,encoding='utf8')
files={str(p.relative_to(root)):compute_file_sha256(p) for p in root.rglob('*') if p.is_file() and p.name!='manifest_round10.json'}
manifest=dict(run_id='round10',completed_at=datetime.now(timezone.utc).isoformat(),companies=277,observations=14106,
    config=read(root/'research_config_v1.json'),dictionary_version='round10-v1',coverage=summary,pilot=pilot,export=export,resume=resume,
    tests_passed=78,preservation=preservation,code_changes=changed,files_sha256=files,
    methodology_sources=read(root/'methodology_sources.json'),code_sha256=current,
    git_head=subprocess.run(['git','rev-parse','HEAD'],capture_output=True,text=True,check=True).stdout.strip(),git_dirty=bool(git),
    source_selection=dict(reference='frozen_round5',liquidity='round9',liquidity_sha256=compute_file_sha256('data/research/round9/representative_instruments.parquet')),
    limitations=['Strict ROIC still unavailable','Identified financial debt is not certified complete debt with leases',
                  'Reported EBITDA evidence not used to fill historical values without verified availability','No statistical adequacy claim','No returns or regressions'])
dump(root/'manifest_round10.json',manifest)
print(json.dumps(dict(sealed_files=len(files),preservation=preservation,report=str(root/'REFERENCE_ROUND10.md'))))
