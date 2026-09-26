"""Summarize and seal an isolated candidate; never recalculates analytical formulas."""
import argparse, json, shutil, sys, zipfile, subprocess
from pathlib import Path
from datetime import datetime, timezone
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.utils.files import compute_file_sha256 as sha

def dump(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')

def finish(out):
    comparison=pl.scan_parquet(out/'comparacao_celulas_v4.parquet')
    explanation=(pl.when(pl.col('change')=='nulo_preservado').then(pl.lit('Indisponibilidade preservada; motivos atuais e anteriores acompanham a célula.'))
        .when(pl.col('change')=='valor_preservado').then(pl.lit('Valor preservado; conferir rota e origens atuais, que podem diferir sem alterar o número.'))
        .when(pl.col('change')=='restringido').then(pl.concat_str(pl.lit('Uso analítico agora restrito pelos controles preservados: '),pl.col('reasons').list.join('; ')))
        .when(pl.col('formula')=='reported_exact_twelve_months').then(pl.lit('Prioridade ao reportado válido da janela exata no corte; decomposição sem comprovação não o invalida.'))
        .otherwise(pl.lit('Resultado dependente de componentes recalculados; fórmula/variante preservada. Consultar calculation_json e canonical_components.')).alias('explanation'))
    explained=comparison.with_columns(explanation)
    explained.sink_parquet(out/'comparacao_explicada.parquet')
    explained.group_by('change','explanation').agg(pl.len().alias('cells')).collect().sort('change','explanation').write_csv(out/'causas_alteracoes.csv')
    companies=pl.read_parquet(out/'empresas_277.parquet')
    comparison.filter(pl.col('change')=='numerico_alterado').collect().join(companies.select('company_id','name'),on='company_id',validate='m:1').select(
        'company_id','name','reference_date','variable','value_v4','value','formula_v4','formula').sort('company_id','reference_date','variable').write_csv(out/'alteracoes_numericas.csv')
    analytics=pl.scan_parquet(out/'analytical_long.parquet')
    ebitda=analytics.filter(pl.col('variable')=='ebitda_ttm').select('company_id','reference_date','value','reasons','calculation_json')
    ebitda.sink_parquet(out/'restricoes_ebitda_ttm.parquet')
    ebitda.select('reasons').explode('reasons').group_by('reasons').len().collect().sort('reasons').write_csv(out/'motivos_ebitda_ttm_sobrepostos.csv')
    # Histories describe availability, not an additional eligibility filter.
    available=analytics.filter(pl.col('value').is_not_null())
    histories=available.group_by('company_id','variable').agg(pl.len().alias('observations'),
        pl.col('reference_date').min().alias('first_reference'),pl.col('reference_date').max().alias('last_reference'),
        pl.col('reference_date').str.slice(0,4).n_unique().alias('distinct_years')).collect()
    histories.write_parquet(out/'extensao_historico_disponivel.parquet')
    byvar=available.group_by('variable').agg(pl.len().alias('observations'),pl.col('company_id').n_unique().alias('companies')).collect()
    byvar.join(histories.group_by('variable').agg(pl.col('observations').median().alias('median_observations_per_company'),
        pl.col('distinct_years').median().alias('median_distinct_years'),pl.col('observations').max().alias('largest_company_observations')),on='variable').with_columns(
        (pl.col('largest_company_observations')/pl.col('observations')).alias('largest_company_fraction')).sort('variable').write_csv(out/'distribuicao_historico_variavel.csv')
    # Independently verify the frozen artifacts and every input signed by the run.
    previous=json.loads((out/'preservation_before.json').read_text(encoding='utf8'))
    run=json.loads((out/'regeneration_manifest.json').read_text(encoding='utf8'))
    checks=[]
    for group,mapping in [('previous_artifact',previous),('regeneration_input',run['inputs']),('regeneration_code',run['code'])]:
        for filename,expected in mapping.items():
            actual=sha(Path(filename));assert actual==expected,(group,filename)
            checks.append({'group':group,'path':filename,'sha256':actual,'unchanged':True})
    dump(out/'preservation_after.json',checks)
    git=subprocess.run(['git','status','--short'],capture_output=True,text=True,check=True).stdout
    (out/'git_after.txt').write_text(git,encoding='utf8')
    summary=json.loads((out/'package_validation.json').read_text(encoding='utf8'))
    counts={r['change']:r['cells'] for r in summary['changes']}
    cov=pl.read_parquet(out/'cobertura_variavel.parquet')
    chosen=['round7__revenue_ttm','round7__ebit_ttm','net_income_total_ttm','net_income_owners_ttm','ebitda_quarter','ebitda_ttm','ebitda_margin',
        'net_debt_ebitda_identified','capex','fcf','roic','roic_proxy','roic_research']
    rows=cov.filter(pl.col('variable').is_in(chosen)).join(byvar,on='variable',how='left').sort('variable')
    coverage='\n'.join(f"| `{r['variable']}` | {r['available']:,} | {r['companies'] or 0} |" for r in rows.to_dicts())
    report=f'''# Painel candidato v5 — guia e validação

**Status: candidato, sem promoção sobre o painel_validado_v4.** A execução integral dos derivados terminou: **277 companhias, 14.106 observações companhia–período, 109 variáveis analíticas**. Referências contábeis de 2011–2025. Nenhuma companhia foi retirada e nenhuma fórmula foi recalibrada.

## Comece por aqui

Abra `PAINEL_CANDIDATO_V5.xlsx` e leia **Comece aqui**. A aba **Painel** possui uma linha por companhia–período, nomes em português, filtros e identificação congelada. **Dicionário** liga cada rótulo ao nome técnico, unidade, fórmula/rota, dependências, variante e limitações. **Seleção**, **Empresas** e **Exclusões e pendências** explicam o universo. As três abas de cobertura distinguem células, empresas e períodos. **Glossário** e **Qualidade e versões** acompanham a consulta.

Para compartilhar, use `ENTREGA_CANDIDATA_V5.zip`: contém o Excel e os arquivos canônicos e auxiliares, sem caches brutos ou checkpoints. Para análise, prefira `painel_integrado.parquet`; `painel_integrado.csv` mantém nomes técnicos. Excel usa percentuais apenas na apresentação; valores monetários são reais, múltiplos são vezes. Ausências são vazias e distintas de zero. Os dados armazenados não foram arredondados deliberadamente; a serialização numérica Excel foi conferida com tolerância relativa 1e-14, própria da representação numérica do formato.

**Limitação determinante:** EBITDA TTM, margem EBITDA e múltiplos dívida/EBITDA estão indisponíveis nesta candidata. Os controles herdados de abrangência da D&A exigem verificar construção própria/capitalização e operações descontinuadas, inclusive nos componentes trimestrais. Não foram removidos para recuperar cobertura. Assim, a entrega serve para consulta, rastreabilidade e subconjuntos disponíveis, **não está apta a um modelo que exija EBITDA TTM ou a interseção dos seis indicadores adicionais**. Isso também é visível na primeira aba; não equivale a exclusão de empresas.

## O que foi executado no programa

`marketdata.services.derived_regeneration` calcula **todas** as companhias da seleção, sem o critério seletivo antigo de `rebuild_panel_basis.py`. Executa básico → avançado/legado → convenções. `preserve_from` aponta para a camada avançada recém-calculada; não para indicadores antigos. Cada etapa executou 277 partições. Na segunda execução, as 831 partições foram reutilizadas por assinatura/hash, com zero recalculadas e os mesmos hashes agregados.

O identificador da execução é `{run['run_id']}`. Entradas, código, configurações, dicionários e controles estão assinados em `execution_identity.json` e `regeneration_manifest.json`. A assinatura inclui os motores e serviços; mudança invalida a execução antiga. Checkpoint danificado da mesma execução é refeito. O teste sintético confirmou esse contrato.

O novo exportador `marketdata.exporting.documented` lê tabelas e metadados externos. Não conhece esta seleção nem companhias ou fórmulas da pesquisa. Valida chaves, rótulos únicos e limites de Excel; recusa sobrescrever o arquivo. Dicionários e apresentação foram separados dos serviços analíticos. Os controles AUD-01 a AUD-04 e a revisão das rotas TTM permanecem no motor; não houve alteração de fórmula nesta execução.

## Comparação célula a célula com v4

| Categoria | Células |
|---|---:|
| Valores numéricos preservados | {counts['valor_preservado']:,} |
| Nulos preservados | {counts['nulo_preservado']:,} |
| Recuperados | {counts['recuperado']:,} |
| Restringidos | {counts['restringido']:,} |
| Numéricos alterados | {counts['numerico_alterado']:,} |

Não houve linha, variável ou observação adicionada/ausente. A comparação cobre **1.537.554 células**. `comparacao_celulas_v4.parquet` preserva ambos os valores, fórmulas, motivos, documentos e componentes; `comparacao_explicada.parquet` acrescenta a classificação explicada. `alteracoes.csv` contém só mudanças; `comparacao_companhia.parquet` e `comparacao_variavel.parquet` resumem cada categoria.

Das 36.016 recuperações, **10.541** usam diretamente a janela reportada exata; **25.475** são resultados dependentes de componentes recalculados. Das 20 alterações numéricas, **12** usam diretamente a janela reportada e **8** são indicadores dependentes. Não se tratou de escolher um número maior, menor ou não zero.

As 20 alterações atingem seis companhias: Baumer, CPFL Energia, Sinqia, Serena Geração, Movida e LWSA. `alteracoes_numericas.csv` identifica cada chave. Incluem diferenças pequenas da decomposição versus anual e diferenças em comparativos disponíveis no corte. A reprodução independente confirmou os valores candidatos e sua rota. **Isso não demonstra, por si só, que todo valor v4 restringido era economicamente errado**: em muitos casos falta evidência positiva para a derivação, que antes era liberada.

As restrições atingem 224.785 células e 245 companhias; as recuperações, 251 companhias. Todas as 277 continuam presentes. Valores negativos legítimos e zeros explícitos continuam disponíveis; as contagens por variável estão nos relatórios de cobertura. Não houve winsorização, imputação ou preenchimento com a saída v4.

## Cobertura e consequência para o painel trimestral

Há **455.755 células disponíveis**, contra 644.524 no v4. Alguma variável está disponível em **11.989 observações e 252 companhias**, contra 11.981 e 251 anteriormente. As outras 25 companhias continuam no painel, com indisponibilidade explicitada. Essa contagem não exige simultaneidade de variáveis.

| Variável / variante | Observações disponíveis | Companhias |
|---|---:|---:|
{coverage}

Todos os 109 campos, inclusive variantes estritas, legadas e de pesquisa, permanecem no esquema. Não há preenchimento cruzado entre ROIC estrito, proxy e research, nem entre dívidas. Lucro total e dos controladores continuam separados.

**A cobertura dos TTM está fortemente concentrada nos encerramentos anuais.** Receita TTM: 41 observações no 1º trimestre do calendário, 30 no 2º, zero no 3º e 2.904 no 4º (97,6% do total). Lucro total TTM: 41/25/0/2.724. Capex TTM: 8/0/0/783. FCF TTM: 8/0/0/782. ROIC research: 20/20/0/1.818. Um encerramento anual pode ocorrer fora de dezembro; trimestre do calendário não identifica automaticamente ITR ou duração de três meses.

Portanto, não se deve descrever a entrega como um painel trimestral denso desses indicadores. Estoques e contas trimestrais diretamente reportadas têm cobertura diferente; o total de células mascara essa concentração. `cobertura_ano_trimestre.parquet` mostra variável × ano × trimestre; `cobertura_documento_trimestre.parquet` separa tipo documental. `extensao_historico_disponivel.parquet` contém primeira/última referência, anos distintos e observações por companhia–variável; `distribuicao_historico_variavel.csv` informa mediana e concentração. Anos distintos não implicam consecutividade. Não foi aplicado novo mínimo de cinco anos nem qualquer filtro de liquidez.

O diagnóstico específico de EBITDA está em `restricoes_ebitda_ttm.parquet`. Há 11.710 ocorrências do motivo de abrangência de D&A capitalizada/construção própria e 2.395 do motivo de abrangência trimestral; **motivos se sobrepõem** e não devem ser somados como observações distintas. A existência de um total DVA não é autorização automática para tratá-lo como D&A compatível com EBIT. Uma eventual revisão desses requisitos exige evidência documental/metodológica explícita, fora desta regeneração com critérios preservados.

## Validação realizada e alcance

- Chaves companhia–período–variável únicas; painel largo com 14.106 linhas; junções 1:1 sem multiplicação por ticker.
- Metadados de observação, documento, versão, regime e data de conhecimento iguais ao v4. Auditoria de todas as dependências registradas: zero origem posterior ao corte e zero origem sem data. Isso valida a linhagem armazenada, não certifica que todas as versões históricas existem na fonte.
- WEG 31/12/2023: receita TTM R$32.503.601.000, EBIT R$6.462.125.000 e lucro total R$5.867.615.000, com rota anual reportada. Q4 de receita permanece restrito; o anual não o libera.
- GPA: receita trimestral 4T2022 e crescimento de receita TTM em 30/09/2023 continuam indisponíveis nos casos incompatíveis. Não se proibiram negativos em geral.
- 42 casos amostrais: **32 valores reproduzidos independentemente por aritmética Decimal dos componentes locais, incluindo todas as 20 alterações numéricas; 10 restrições examinadas com seus componentes/motivos**. Abrangem anos diferentes, empresas fora do piloto, Capex, FCF, ROIC research e lucro. Evidências completas em `amostra_validacao_componentes.json` e resumo Parquet.
- **24 origens conferidas diretamente nos CSVs oficiais locais**, com ZIP, membro, chave, valor original e hash, usando leitor CSV independente do parser produtivo. Todas coincidiram (`amostra_csv_original.json`). Não se trata de validação documental integral de todas as contas.
- 28 pares únicos origem–corte com controles documentais e valor utilizado foram verificados: zero uso inválido. As 42 correções documentais corroboradas anteriores e os controles foram preservados por hash, sem reabertura de toda a documentação.
- **25 testes direcionados executados e aprovados**, zero falhos: cinco testes de entrega/orquestração/tipos, 16 de rotas TTM e quatro de exportação analítica. Log e JUnit acompanham a entrega. A execução anterior de 24 testes foi substituída por esta execução final com o teste adicional de texto OOXML; não somar as duas contagens. A suíte completa e testes de rede não foram reexecutados nesta rodada. Comando: `python -B -m pytest tests/test_documented_delivery.py tests/test_ttm_reported_routes.py tests/test_analytical_export.py -p no:cacheprovider`.
- Excel reaberto e comparado em **2.345.348 células de dados, 51.913 linhas somadas nas 11 abas**. Tipos, valores, datas, nulos, formatos, filtros e painéis congelados foram verificados. Código CVM/CNPJ permanecem texto. Prévia visual de todas as abas e nova renderização de abas representativas do arquivo salvo; não foi uma inspeção no aplicativo Microsoft Excel. Limitação da ferramenta: as prévias renderizadas ainda apresentam alguns identificadores numéricos em notação de número, mesmo após reimportação; o arquivo XLSX salvo foi conferido independentemente e contém esses campos como texto literal, com zeros à esquerda preservados. A prévia não é usada para validar seus tipos.

Os testes automatizados demonstram contratos do programa; os cálculos amostrais e CSVs demonstram casos concretos. Nenhum deles autoriza declarar validação econômica integral da base.

## Preços, liquidez e retornos preservados

Não houve download, nova extração bruta ou reprocessamento de cotações. Retornos Yahoo, datas, instrumentos, flags de liquidez e metadados não analíticos foram reutilizados com igualdade exata ao v4. Permanecem **8.066 retornos de 3 meses, 7.859 de 6 meses e 7.434 de 12 meses**. As 42.318 janelas e seus motivos acompanham o painel. Os alertas B3 nos extremos, inclusive MAPT4, permanecem nos arquivos e nas colunas do painel.

Preço ajustado Yahoo não é preço bruto B3, nem comprovação de negócio executável. Os retornos não constituem auditoria independente de todos os proventos/ajustes. Cenários de liquidez 50%, 80% e 95% permanecem flags, não seleção definitiva. Benchmark e retorno excedente não foram criados.

## Reconstrução da seleção

A referência externa congelada contém **486 companhias**, com hash `32f88c3d3bc7988267285e99d9838c47d0ef0c4c23ac2fadacd20e1283f25919`, importada em 16/09/2026. Destas, 337 tinham seleção declarada e 149 estavam fora dos critérios, com motivos originais. Por identidade validada, as 337 correspondem exatamente às 277 liberadas mais 60 separadas para revisão na rodada 5, sem sobreposição. A data individual da decisão de liberação não foi registrada separadamente nos artefatos; essa lacuna é indicada.

O número 486 descreve essa referência, **não todas as companhias da B3**. A contagem 428 não foi comprovada como etapa de universo nos documentos consultados; não integra uma sequência aritmética. O Excel atual não foi importado. As referências e decisões congeladas foram utilizadas.

Ausência de indicador não altera seleção; observação sem retorno utilizável não altera identidade nem prova exclusão. A tabela de pendências diferencia 149 fora dos critérios, 60 em revisão e 277 mantidas com cobertura parcial. O mesmo significado de contagem não foi presumido entre rodadas.

## Arquivos e reprodução

- `painel_integrado.parquet` / CSV: painel canônico; `painel_consulta.parquet`: identificação amigável auxiliar.
- `indicadores_restricoes_longos.parquet`: 1.537.554 linhas, 109 variáveis, fórmulas/variantes, cortes, motivos, componentes e `calculation_json`.
- `comparacao_celulas_v4.parquet` / `comparacao_explicada.parquet`: valores novos e antigos com evidências; `alteracoes.csv`: somente mudanças.
- `disponibilidade.parquet`, `cobertura_*.parquet/CSV`, `extensao_historico_disponivel.parquet`: disponibilidade sem novos filtros.
- `empresas_277.parquet`, `excluidas_60.parquet`, `instrumentos_historicos.parquet`, `selecao_etapas.json`: seleção e vínculos congelados.
- `dicionario_compartilhamento.parquet`, `metadados_exportacao_v1.json`, `compartilhamento_config.json`, `dicionarios/`: contratos reutilizáveis de apresentação e definições congeladas.
- Manifestos, testes e evidências amostrais acompanham a entrega. `manifesto_entrega.json` assina os produtos; `ENTREGA_CANDIDATA_V5.sha256` assina o ZIP. Checkpoints permanecem na pasta local, fora do ZIP.

Na raiz do repositório, usando o ambiente instalado do projeto (neste computador, `.test_runs/round11_env/Scripts/python.exe`):

```powershell
$out = 'data/exports/mestrado_20260916_200025/painel_candidato_v5'
$base = 'data/exports/mestrado_20260916_200025/painel_validado_v4'
$python = '.test_runs/round11_env/Scripts/python.exe'
# Retoma apenas checkpoints desta assinatura, sem downloads:
& $python -B -X utf8 -m marketdata.services.derived_regeneration "$out/regeneration_config.json"
# Reconstrução dos produtos desta candidata a partir das camadas calculadas:
& $python -B -X utf8 scripts/package_candidate.py --output $out --baseline $base
& $python -B -X utf8 scripts/document_candidate.py --output $out
& $python -B -X utf8 scripts/verify_candidate_samples.py --output $out
# Nova cópia de consulta; nunca substitui o Excel entregue:
& $python -B -X utf8 -m marketdata.exporting.documented "$out/compartilhamento_config.json" --output "$out/PAINEL_NOVA_CONSULTA.xlsx"
```

Para reproduzir a renderização Artifact Tool deste ambiente, acrescente `--node CAMINHO_NODE --modules CAMINHO_NODE_MODULES` conforme `docs/DOCUMENTED_DELIVERY.md`. O manifesto identifica o runtime efetivo (Artifact Tool 2.8.59 nesta entrega). A conferência do Excel original é reproduzível por `python -B scripts/verify_documented_workbook.py CAMINHO/compartilhamento_config.json`; o fechamento dos relatórios é `python -B scripts/finalize_candidate.py --output CAMINHO`, em uma entrega sem ZIP já existente. Sem ele, existe exportação Python pelas dependências declaradas; essa alternativa não foi necessária nesta execução e não é a validação visual aqui reportada.

Para uma execução futura com código/entradas alterados, copie a configuração e escolha **nova pasta de saída**; não reutilize esta assinatura. A regeneração depende dos caches locais congelados; o ZIP permite consultar e reproduzir a exportação, não substitui toda a coleção bruta do projeto. A documentação técnica adicional descreve o esquema genérico. Não há necessidade de executar scripts antigos das rodadas para abrir o Excel ou consultar o Parquet.

## Aptidão e pendências

**Execução e integração concluídas; candidata apta para consulta e compartilhamento com estas restrições explícitas. Não promovida e não aprovada integralmente para o modelo econométrico.** A principal limitação é a baixa cobertura trimestral entre documentos sob os controles de comparabilidade e a indisponibilidade de EBITDA TTM e dependentes. Explicar ou ampliar a evidência de abrangência da D&A e de comparativos exige trabalho documental posterior; não foi substituído por uma regra de cobertura. Permanecem limitações de versões históricas, associações/ajustes Yahoo e execução B3 já documentadas. A seleção de modelo e a adequação estatística não podem ser decididas somente pela quantidade de linhas.

Nenhuma regressão, winsorização, novo filtro, commit, publicação ou promoção do painel foi feita. Os hashes das entradas e produtos anteriores foram novamente conferidos em `preservation_after.json`.
'''
    (out/'LEIA_ME_CANDIDATO.md').write_text(report,encoding='utf8')
    # Technical usage guide travels with the presentation configuration.
    shutil.copyfile(ROOT/'docs/DOCUMENTED_DELIVERY.md',out/'GUIA_EXPORTACAO_GENERICA.md')
    relevant=[]
    for path in out.iterdir():
        if path.is_file() and path.suffix in {'.parquet','.csv','.json','.md','.xlsx','.xml','.log','.txt','.png'}:
            if path.name.endswith('.inspect.ndjson') or path.name in {'manifesto_entrega.json'}:continue
            if path.name in {'analytical_long.parquet','analytical_wide.parquet','excel_export.log','tests_delivery.log','tests_delivery.xml','verify_excel.log','render_reopened.log','git_before.txt','git_after.txt','finalization.log','finalization_final.log'}:continue
            relevant.append(path)
    relevant+=list((out/'dicionarios').rglob('*')) if (out/'dicionarios').exists() else []
    relevant=[p for p in relevant if p.is_file()]
    files={str(p.relative_to(out)):sha(p) for p in sorted(relevant)}
    codefiles=list((ROOT/'marketdata/exporting').glob('*.py'))+list((ROOT/'marketdata/exporting').glob('*.mjs'))
    codefiles += [ROOT/p for p in ['scripts/package_candidate.py','scripts/document_candidate.py','scripts/verify_candidate_samples.py','scripts/verify_documented_workbook.py','scripts/finalize_candidate.py','tests/test_documented_delivery.py','pyproject.toml']]
    manifest={'status':'candidate_not_promoted','created_utc':datetime.now(timezone.utc).isoformat(),'run_id':run['run_id'],
        'counts':summary,'products':files,'delivery_code':{str(p.relative_to(ROOT)):sha(p) for p in codefiles},
        'preservation_verified_files':len(checks),'tests':{'executed':25,'passed':25,'failed':0,'not_executed':'full suite; network; Microsoft Excel native UI; econometric regressions'},
        'price_and_liquidity_reused':True,'new_downloads':0,'methodology_changed':False}
    dump(out/'manifesto_entrega.json',manifest)
    archive=out/'ENTREGA_CANDIDATA_V5.zip'
    if archive.exists():raise FileExistsError('Choose a new archive; do not overwrite the delivered package')
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in relevant+[out/'manifesto_entrega.json']:z.write(p,str(p.relative_to(out)))
    (out/'ENTREGA_CANDIDATA_V5.sha256').write_text(sha(archive)+'  '+archive.name+'\n',encoding='utf8')
    print(json.dumps({'preserved':len(checks),'package_files':len(relevant)+1,'archive_bytes':archive.stat().st_size},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);finish(p.parse_args().output)

