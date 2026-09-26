"""Summarize an already computed A/B comparison without changing analytical data."""
import argparse,json,sys
from pathlib import Path
from decimal import Decimal
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.utils.files import compute_file_sha256 as sha

def dump(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2,default=str),encoding='utf8')
def table(rows,columns):
    return '\n'.join(['| '+' | '.join(label for _,label in columns)+' |','| '+' | '.join('---' for _ in columns)+' |']+[
        '| '+' | '.join(str(r.get(key,'')) for key,_ in columns)+' |' for r in rows])

def report(config):
    config=Path(config);cfg=json.loads(config.read_text(encoding='utf8'));out=Path(cfg['output']);root=out.parent
    validation=json.loads((out/'comparison_validation.json').read_text(encoding='utf8'))
    sampling=json.loads((out/'sampling_validation.json').read_text(encoding='utf8'))
    coverage=pl.read_parquet(out/'consulta_cobertura.parquet')
    keys=['ebitda_ttm','ebitda_margin','net_debt_ebitda','net_debt_ebitda_identified','capex_ttm','fcf_ttm','roic','roic_proxy','roic_research','ebitda_disclosed_ttm','ebitda_adjusted_disclosed_ttm','revenue_ttm','revenue_ttm_yoy']
    cov=coverage.filter(pl.col('variable').is_in(keys)).select('variable','available','available_B','gain','companies','companies_B','hypothesis_available_B').to_dicts()
    evidence=pl.read_parquet(out/'cobertura_classe_evidencia.parquet')
    quarterly=pl.read_parquet(out/'cobertura_trimestre.parquet').filter(pl.col('variable').is_in(['revenue_ttm','ebitda_ttm','roic_research']))
    risks=pl.read_parquet(out/'riscos_amostra.parquet').join(pl.read_parquet(out/'empresas.parquet').select('company_id','name'),on='company_id',validate='m:1')
    joint=pl.read_parquet(out/'consulta_conjuntos.parquet').filter((pl.col('year')=='Todos')&pl.col('horizon_months').is_in([0,3,6,12]))
    # Independent documentary arithmetic was transcribed from identified pages.
    reviews=json.loads((root/'documentary_checks/reviews.json').read_text(encoding='utf8'));checked=[]
    for review in reviews:
        row=pl.scan_parquet(Path(cfg['scenarios']['B'])/'analytical_long.parquet').filter(
            (pl.col('company_id')==review['company_id'])&(pl.col('reference_date')==review['reference_date'])&(pl.col('variable')==review['variable'])).select('value_decimal','reasons','evidence_class','hypothesis_dependent','formula').collect()
        assert row.height==1
        actual=row.row(0,named=True);expected=review.get('expected_value')
        if expected is not None:assert Decimal(actual['value_decimal'])==Decimal(expected),(review,actual)
        else:assert actual['value_decimal'] is None,(review,actual)
        checked.append(review|{'actual':actual,'verification':'compared_to_productive_result'})
    dump(out/'conferencia_documental_resultados.json',checked)
    negative={}
    for p in ['A','B']:
        negative[p]=pl.scan_parquet(Path(cfg['scenarios'][p])/'analytical_long.parquet').filter(pl.col('value')<0).select(pl.len()).collect().item()
    # Preserve previous deliveries by content, not timestamps.
    before=json.loads((root/'protected_before.json').read_text(encoding='utf8'))
    differences=[p for p,h in before.items() if not Path(p).exists() or sha(Path(p))!=h]
    dump(root/'preservation_validation.json',{'files_checked':len(before),'changed_or_missing':differences})
    assert not differences,differences
    problems=[x for x in validation['changes'] if x['change'] not in {'recuperado_por_hipotese','valor_preservado','restricao_mantida'}]
    dump(out/'report_checks.json',{'documentary_cases':len(checked),'negative_cells_preserved_by_policy':negative,'unexpected_categories':problems})
    lines=['# Avaliação experimental das políticas A e B','',
      'Entrega candidata de comparação, sem promoção de painel. A exige evidência positiva; B admite hipótese de continuidade somente para a falta delimitada de ligação entre documentos. A hipótese não foi convertida em comprovação documental nem em metodologia principal.',
      '',f"Foram recalculadas **{validation['companies']} companhias, {validation['observations']} observações companhia–período e {validation['variables']} variáveis por política**, com o mesmo código, definições, fontes, catálogo documental e cortes. A não é uma versão antiga usada como comparador. As 60 companhias separadas anteriormente permanecem fora da seleção, com sua tabela preservada.",
      '', '## Resultado efetivo', '',table(validation['changes'],[('change','Categoria A → B'),('len','Células')]),'',
      'Células não são observações estatísticas. O estado de indisponibilidade de uma variável não exclui a companhia. A composição por chave está em `comparison/composicao_conjuntos.parquet`; disponibilidade individual por chave em `comparison/disponibilidade.parquet`.',
      '',table(evidence.to_dicts(),[('policy','Política'),('evidence_class','Classe de evidência'),('total','Células'),('available','Valores disponíveis')]),'',
      '',table(cov,[('variable','Variável'),('available','Observações A'),('available_B','Observações B'),('gain','Diferença'),('companies','Empresas A'),('companies_B','Empresas B'),('hypothesis_available_B','B dependente de hipótese')]),'',
      'A coluna B dependente de hipótese inclui os dependentes e identifica a rota efetivamente utilizada. Não significa necessariamente ganho exclusivo: em alguns resultados iguais nas duas políticas, B usa soma de trimestres hipotética enquanto A usa uma rota acumulada documentalmente sustentada. As alternativas ficam na linhagem; `transicao_evidencia` explicita essas mudanças de classificação. Só `recuperado_por_hipotese` mede disponibilidade adicional exclusiva de B. Não misturar ROIC estrito, proxy e research, nem EBITDA calculado, divulgado e ajustado divulgado. A hipótese temporal não altera a abrangência exigida de D&A. Valores negativos continuam disponíveis quando os controles os permitem.',
      '', '## Distribuição temporal e composição', '',table(quarterly.to_dicts(),[('policy','Política'),('variable','Variável'),('quarter','Trimestre'),('available','Observações'),('companies','Empresas')]),'',
      'As tabelas completas por empresa, setor, ano e trimestre estão em `comparison/cobertura_*`. O setor vem da referência congelada e não é uma classificação reconstruída em cada data histórica. `historico_A/B` registra extensão observada, sem exigir anos consecutivos ou criar novo mínimo histórico.',
      '', '## Cobertura conjunta e retornos congelados', '',table(joint.to_dicts(),[('policy','Política'),('set','Conjunto e variantes'),('horizon_months','Horizonte'),('observations','Observações'),('companies','Empresas')]),'',
      'Horizonte zero significa somente fundamentos; 3/6/12 meses exigem o respectivo retorno Yahoo já congelado. Nenhum retorno foi recalculado. Nenhum filtro novo de liquidez, outlier ou elegibilidade foi aplicado. Os alertas de ausência de negócio B3 nos extremos, inclusive MAPT4, e as limitações dos ajustes Yahoo permanecem no painel integrado. Preço Yahoo não comprova execução de negócio.',
      '', '## Controles e correções confirmadas', '',
      'O contrato objetivo está em `CONTRATO_ANTES_EXECUCAO.md` e a documentação reutilizável em `docs/COMPARABILITY_POLICIES.md`. B exige componentes válidos, identidade/conceito/escopo/período/moeda/unidade compatíveis, documento/versão/data conhecidos no corte e nenhuma outra restrição relevante. Reapresentações não reconciliadas, conflitos e restrições documentais não são dispensados.',
      '', 'Durante os ensaios foram corrigidas genericamente três interações: (1) revisão inconclusiva da mesma janela não pode ser contornada por rota alternativa; (2) trimestre reportado e acumulados contraditórios impedem presumir a ligação envolvida; (3) alternativa apenas hipotética divergente não invalida um total anual reportado válido. As tentativas rejeitadas e alertas permanecem na linhagem. Nenhuma exceção por companhia ou tolerância global foi acrescentada. As execuções interrompidas estão identificadas em `EXECUCAO_PRELIMINAR_INTERROMPIDA.md` e não integram esta comparação.',
      '', 'A busca cobre histórico estruturado local e catálogo documental delimitado. Não foi feita leitura exaustiva das notas das 277 companhias; essa verificação permanece explicitamente pendente nos resultados sob hipótese. Aquisição não é quebra automática, e ausência de revisão observada não é prova positiva de continuidade.',
      '', '## Conferências amostrais', '',f"Semente {sampling['seed']}; {sampling['cells']} células em {sampling['companies']} companhias, combinando seleção aleatória, riscos/limites históricos, Q4 e casos documentais conhecidos. Resultados: {json.dumps(sampling['results'],ensure_ascii=False)}.",
      '', 'Os cálculos foram reproduzidos em Decimal por avaliador independente das funções produtivas. A amostra de folhas foi conferida diretamente nos CSVs originais com `csv`/`zipfile`, sem o parser produtivo. Arquivos, chaves, valores originais e hashes estão em `amostra_csv_original.json`; fórmulas, componentes, controles vigentes no corte e restrições estão em `amostra_calculos.json`.',
      '',f"Foram conferidos {sampling['csv_checks']} componentes nos CSVs. Os casos de maior magnitude e os Q4 negativos estão abaixo; o valor é mantido na unidade canônica, sem winsorização. Numerador e denominador das razões estão em reais. Aritmética corroborada não significa classificação econômica como erro ou como valor definitivamente legítimo.",
      '',table(risks.to_dicts(),[('name','Companhia'),('reference_date','Referência'),('variable','Variável'),('value','Valor'),('numerator','Numerador'),('denominator','Denominador')]),'',
      'Recrusul: R$ 35 mil é o valor original comparativo de receita de 2017 na DFP2018 (CSV DRE consolidado, CVM012572, versão1, conta3.01, ordem PENÚLTIMO), confirmado no bruto. A janela anterior combina esse anual com acumulados homólogos explicitamente reportados como zero. O denominador pequeno não foi produzido por uma regra de exclusão ou por zero imputado. A continuidade e o contexto econômico não receberam nova aprovação documental; o crescimento permanece sob hipótese B e exige cautela. Monark/Itautec também têm denominadores pequenos; os múltiplos não foram limitados. Q4 negativos da Petrobras não foram proibidos pelo sinal.',
      '', f"Foram confrontados {len(checked)} casos documentais delimitados em `conferencia_documental_resultados.json`: WEG, Petrobras, Suzano e GPA. Páginas extraídas/renderizadas e hashes estão em `../documentary_checks`. Coincidência aritmética não comprova continuidade econômica. As verificações retrospectivas não anteciparam valores nas observações. GPA e a janela inconclusiva de EBIT da Suzano continuam sujeitas aos bloqueios conhecidos.",
      '', '## EBITDA divulgado', '',
      'O importador genérico exige documento/versão, companhia, regime, período exato, moeda/escala, valor original/fator, fonte local com hash, página, disponibilidade histórica e revisão. Suzano/2023: EBITDA divulgado R$ 19.537.398.000 e ajustado divulgado R$ 18.272.970.000, somente anual, conforme anexo ao documento CVM 134318, página 50. São dois produtos separados, disponíveis em A e B. Não preenchem o calculado nem aprovam D&A de outros períodos.',
      '', '## Verificações executadas e preservação', '',
      'Regressão pertinente: 217 testes aprovados, zero falhas finais, um aviso preexistente de depreciação do Polars. XML e log em `tests_release_final.*`. A suíte completa de rede, novas extrações e regressões econométricas não foram executadas. Falhas exploratórias de configuração/AppTest foram corrigidas antes da regressão final; não são testes finais aprovados retroativamente.',
      '', f"Temporalidade: {json.dumps(validation['temporal'],ensure_ascii=False)}. Entradas congeladas comparadas por hash: {len(before)} arquivos sem mudança. Chaves e cardinalidade, cortes, documentos, versões e metadados de retornos/liquidez conferidos. Não houve preenchimento por indicadores de execuções antigas.",
      '', 'A interface foi inspecionada visualmente em navegador: seleção de A/B, versão, aviso experimental e saída. O botão não iniciou um segundo lote durante o processamento; o vínculo ao mesmo serviço foi testado por AppTest e a execução real ocorreu pela CLI. A exportação usa o mesmo leitor de política e impede mistura de versões. `validacao_excel.json` registra a reabertura e comparação dos valores/nulos/formatos do Excel; previews em `final_visual_v2`.',
      '', 'Retomada real: cada política reutilizou 831 partições (277 por etapa), zero empresas recalculadas, hashes das três camadas idênticos. A ordem da lista de catálogo no manifesto pode variar; seus registros e as contagens são iguais. Uma comparação inicial de JSON por posição identificou essa diferença de ordem, sem alteração de dados. `resume_A/B_validation.json` registra o alcance exato.',
      '', 'A primeira consolidação dos alertas no script de comparação falhou pela diferença entre lista vazia sem tipo em A e lista textual em B. A união de esquemas foi corrigida no script e a comparação integral passou; não foi necessário mudar indicadores. `comparison.log` preserva a falha e `comparison_final.log` o resultado final. A suíte final de 217 testes não teve falhas.',
      '', 'Limitação visual: o renderizador de previews reinterpreta textos numéricos como CNPJ/CVM, podendo mostrá-los em notação científica ou sem zeros à esquerda. O XLSX final foi aberto com openpyxl e conferido célula a célula: identificadores são strings exatas com formato texto (@), inclusive 025283 e 01917705000130. O artefato visual não é uma alteração dos dados armazenados. `comparison/visual_validation.json` registra isso. O Excel sem sufixo v2 é uma prévia anterior; compartilhar o arquivo v2.',
      '', '## Arquivos e reprodução', '',
      '- `comparison/COMPARACAO_POLITICAS_AB_v2.xlsx`: leitura amigável, dicionário, cobertura, composição, amostra e restrições.\n- `comparison/painel_A.parquet` / `painel_B.parquet` e CSV: 14.106 observações, fundamentos recalculados e produtos de mercado congelados.\n- `A_release/analytical_long.parquet` / `B_release/analytical_long.parquet`: 109 variáveis, componentes, documentos, política/versão/hash, rota, classe, hipóteses, pendências e alertas.\n- `comparison/comparacao_celulas.parquet`: todas as células; `alteracoes.*`: diferenças; `alertas_calculo.*`: alternativas rejeitadas e alertas propagados.\n- `configs/`: políticas, catálogos e orquestrações. Executar os arquivos `run_A/B`, que direcionam `preserve_from` à camada recém-calculada, não as configurações internas isoladamente.',
      '', 'Execute da raiz do repositório, com o ambiente do projeto:', '', '```powershell',
      '.test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata regenerate-derived data/audits/politicas_ab_20260918/configs/run_A.json',
      '.test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata regenerate-derived data/audits/politicas_ab_20260918/configs/run_B.json',
      '.test_runs/round11_env/Scripts/python.exe -B -X utf8 scripts/compare_comparability_policies.py data/audits/politicas_ab_20260918/configs/comparison.json',
      '.test_runs/round11_env/Scripts/python.exe -B -X utf8 scripts/verify_policy_samples.py data/audits/politicas_ab_20260918/configs/comparison.json',
      '.test_runs/round11_env/Scripts/python.exe -B -X utf8 scripts/document_policy_comparison.py data/audits/politicas_ab_20260918/configs/comparison.json data/audits/politicas_ab_20260918/configs/indicator_metadata_pt_ab.json',
      '.test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata.exporting.documented data/audits/politicas_ab_20260918/comparison/compartilhamento_config.json',
      '```','',
      'A exportação documentada recusa substituir um Excel existente: para reproduzi-la novamente, use uma cópia da configuração com outro nome de workbook. A retomada só reutiliza checkpoints cujos hashes/assinaturas correspondam à política, código e entradas. Não alterar configurações de uma execução concluída; escolher saída nova para outra versão. Na interface, usar **Cenários de comparabilidade** para a execução e **Central de Exportação → base analítica** para escolher arquivo, política e variáveis.',
      '', '## Recomendação e limites', '',
      'B é utilizável como **cenário experimental explicitamente condicionado à continuidade**, com A como comparação estrita e possível teste de robustez. Não é certificação documental das recuperações, nem aprovação automática como base principal. A escolha acadêmica requer aceitar e declarar a hipótese e avaliar as diferenças de composição e cobertura por ano/companhia, sem selecionar por retornos. A quantidade de linhas não determina adequação estatística.',
      '', 'Permanecem: leitura documental não exaustiva fora do catálogo, ausência real de contas/versões, conflitos e mudanças não reconciliadas, limitações da abrangência de D&A e cobertura de eventos/ajustes do provedor. Não substituir EBITDA calculado por divulgado para ocultar essas lacunas. O ganho A em relação a v5 é apenas contexto: inclui correções do motor anteriores e novas evidências/importação, não mede o efeito isolado de B. Não foram regenerados/promovidos v4/v5 nem refeitos preços, retornos ou extração bruta.'
    ]
    (root/'RELATORIO_POLITICAS_AB.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print(json.dumps({'report':str(root/'RELATORIO_POLITICAS_AB.md'),'protected':len(before),'documentary_cases':len(checked),'unexpected':problems},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('config');report(p.parse_args().config)
