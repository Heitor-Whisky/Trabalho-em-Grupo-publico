"""Report measured outputs, without treating estimates as validated recoveries."""
from pathlib import Path
import json
import polars as pl
O=Path(__file__).parent;P=O.parent/'recuperacao_cobertura_B_20260926'

def table(frame):
    cols=frame.columns
    lines=['| '+' | '.join(cols)+' |','| '+' | '.join(['---']*len(cols))+' |']
    for r in frame.iter_rows():lines.append('| '+' | '.join('—' if x is None else str(x) for x in r)+' |')
    return '\n'.join(lines)

def main():
    old=pl.read_parquet(P/'painel_fundamentos.parquet');new=pl.read_parquet(O/'painel_fundamentos.parquet')
    a=old.filter(pl.col('liquidity_95')==True);b=new.filter(pl.col('liquidity_95')==True)
    variables=['revenue_ttm','ebit_ttm','net_income_total_ttm','dda_income_ttm','ebitda_ttm','ebitda_margin',
               'net_debt_ebitda_identified','capex_ttm','fcf_ttm','roic','roic_proxy','roic_research']
    cov=pl.DataFrame([dict(variavel=v,v4=a[v].count(),nova=b[v].count(),diferenca=b[v].count()-a[v].count()) for v in variables])
    estvars=['dda_estimated_ttm','ebitda_estimated_ttm','ebitda_margin_estimated','net_debt_ebitda_estimated_identified']
    est=pl.DataFrame([dict(variante=v,observacoes=b[v].count(),companhias=b.filter(pl.col(v).is_not_null())['company_id'].n_unique()) for v in estvars])
    joint=pl.read_parquet(O/'cobertura_conjunta.parquet').filter((pl.col('scenario')=='95%')&pl.col('specification').is_in(['Seis + lucro total','Seis estimados + lucro total'])).select('version','specification','horizon','observations','companies')
    gaps=pl.read_csv(O/'sandwich_summary.csv');ttm=pl.read_csv(O/'ttm_four_operands_summary.csv')
    tests=(O/'tests_acceptance.log').read_text('utf8').strip().splitlines()[-1]
    audit=json.loads((O/'independent_summary.json').read_text('utf8'))
    complete=json.loads((O/'completeness_checks.json').read_text('utf8'))
    controls=json.loads((O/'statement_controls_scale4/manifest.json').read_text('utf8'))['counts']
    cfg=json.loads((O/'exportacao_documentada.json').read_text('utf8'))
    changes=pl.read_parquet(O/'comparacao_resumo.parquet').group_by('change').agg(pl.col('observations').sum()).sort('change')
    text=f'''# Cenário flexível de fundamentos — comparação com v4

## Resultado e alcance

Nova candidata: `{Path(cfg['workbook']).name}`. Preserva {new['company_id'].n_unique()} companhias e {new.height} observações. No cenário de presença de 95%, são {b.height} observações e {b['company_id'].n_unique()} companhias. Retornos, liquidez, chaves, fontes brutas e painéis anteriores são preservados. Não houve downloads, imputação, regressões, winsorização ou nova seleção.

A variante estimada é separada: não preenche os campos de EBITDA validado, divulgado ou ajustado divulgado. Os indicadores calculados preservam suas fórmulas; o cenário altera limites de comparação e normalização de nomenclatura conforme autorização do pesquisador.

## O que mudou no programa

1. Tolerância optativa e versionada de até quatro unidades da escala monetária de origem por comparação: UNIDADE, MIL ou MILHAO. Não é um percentual e não se multiplica pelo número de operandos. Aplica-se o maior entre esse limite e uma precisão documental anteriormente comprovada, sem somá-los. A convenção não prova que a publicação arredondou assim.
2. Caixa, espaços e acentos podem ser normalizados na projeção, mapeamento e comparação de bases. Códigos, hierarquia, composição, sinal e período continuam controlados. A reprojeção encontrou 4.274 linhas candidatas adicionais em 70 companhias; esse número não é recuperação de indicadores.
3. EBITDA estimado = EBIT + uma fonte de D&A. Prioriza D&A validada; na ausência dela, DVA e depois DFC conforme configuração externa. Não soma as duas fontes, não aplica valor absoluto indiscriminadamente e não duplica direito de uso. Incerteza de abrangência fica identificada. Conflitos conhecidos nos candidatos ou entre DVA/DFC continuam impedindo a estimativa quando não explicados.
4. A evidência da rota escolhida acompanha margens e múltiplos. D&A já validada não se torna hipotética por existir uma alternativa rejeitada. A hipótese adicional só é registrada quando utilizada.
5. As rotas TTM continuam avaliando anual exato, quatro trimestres no mesmo corte e anual anterior + acumulado atual − comparativo. Datas distintas de publicação não impedem a soma. Quatro valores em linhas com cortes diferentes não provam compatibilidade no corte atual; margens e posições não são somadas como fluxos.
6. O piloto detectou excesso de diagnósticos de igualdade na linhagem e estouro de página Parquet. Comparações que não usam a tolerância deixaram de replicar esse diagnóstico; comparações relevantes permanecem rastreáveis. Os gravadores produtivos passaram a limitar páginas e grupos de linhas, sem truncamento.
7. Equivalências semânticas já aprovadas agora usam a mesma normalização tanto para reconhecer o alias quanto para formar sua assinatura canônica. Uma composição incorreta dessas etapas gerava conflito artificial de nomes; o teste sintético cobre as opções antiga/nova, corte anterior à evidência e conceito diferente. A regressão real preservou os dois TTM de R$ 172,06 milhões, sem nova aprovação de abrangência nem alteração do valor de origem.

## Cobertura de campos existentes — presença 95%

{table(cov)}

## Variantes estimadas — presença 95%

{table(est)}

Essas contagens incluem observações em que a D&A validada já estava disponível. Não devem ser somadas às contagens validadas. Disponibilidade da estimativa não comprova sua abrangência econômica.

## Conjunto pretendido e retornos

Conjunto validado: ROIC research, EBITDA TTM, margem EBITDA, dívida identificada líquida/EBITDA, Capex TTM, FCF TTM e lucro total TTM. A especificação estimada substitui apenas EBITDA, sua margem e seu múltiplo pelas variantes estimadas. ROIC estrito e proxy não preenchem research. São especificações diferentes, apresentadas lado a lado; não há seleção pelo retorno observado.

{table(joint)}

Cobertura por ano, companhia, variável e horizonte está nos arquivos `cobertura_*`. A quantidade de linhas não comprova adequação estatística; atrasos de recebimento, versões originais ausentes e limitações dos ajustes Yahoo permanecem sinalizados.

## Quatro trimestres e lacunas intermediárias

Janelas que antes tinham quatro valores trimestrais nas linhas históricas, mas não TTM:

{table(ttm)}

Essas linhas podem ter usado cortes distintos. A tabela não rotula todos os casos antigos como erro de processamento. O censo da rota no mesmo corte encontrou {complete['unexplained_four_quarter_processing_failures']} bloqueios sem causa específica identificada segundo o verificador. Os bloqueios remanescentes e seus documentos ficam em `remaining_four_quarter_blocks.parquet`.

{table(gaps)}

As contagens são por campo e incluem dependentes; não representam problemas econômicos independentes. `continuity_before_after` distingue recuperações, novas restrições e ausências antigas que se tornaram internas porque suas extremidades passaram a estar disponíveis.

## Comparação integral

{table(changes)}

As oito novas colunas estimadas são classificadas separadamente, inclusive quando nulas. Nenhuma célula antiga é preenchida por simples cópia da v4. As diferenças numéricas e motivos estão em `comparacao_celulas.parquet`; componentes, documentos e rotas permanecem no formato longo.

O cache de conciliações foi reavaliado antes dos derivados. De {controls['groups']} grupos, {controls['baseline_reproduced']} reproduziram o tratamento anterior. Os {controls['stale_scope_groups_corrected']} restantes tinham somente a antiga restrição de lucro bruto propagada para receita; a regra produtiva já preservava a receita sem localizar nela o erro. Foram atualizadas {controls['stale_scope_rows_corrected']} linhas dessa família, separadamente de {controls['changed_rows']-controls['stale_scope_rows_corrected']} linhas que mudaram sob a tolerância autorizada. São linhas de controles contábeis, não observações do painel nem recuperações independentes. Não restaram diferenças de cache sem explicação liberadas automaticamente. Evidência: `statement_controls_scale4/changes.parquet` e `groups.parquet`.

## Validação executada

- Suíte: {tests}
- Piloto produtivo final: oito companhias, 480 observações; identidades de EBITDA e controle negativo GPA aprovados. A primeira tentativa falhou na gravação Parquet e foi preservada; `pilot_v2` passou após a correção genérica, e `pilot_v4` repetiu os controles com o cache final.
- Conferência independente do piloto: 33 valores reproduzidos em CSVs originais, dois controles restritos preservados, 239 linhas de origem examinadas.
- A normalização final de aliases recebeu teste real adicional em `alias_regression_verified.parquet`, após o piloto. As tentativas completas interrompidas foram mantidas, sem promover seus dados; a saída canônica é somente `regenerated_v4`.
- As 26 rotas dos 13 novos conflitos de TTM básico foram reproduzidas em 72 linhas dos CSVs originais (`route_conflict_independent.json`). A diferença mínima é R$ 5 mil, acima dos R$ 4 mil aplicáveis a essas fontes; a máxima é R$ 11,347 milhões. Isso evidencia a contradição, sem provar qual base é economicamente preferível. Uma restrição adicional de lucro dos controladores permanece por revisão pertinente de comparativos sem ponte reconciliada. A aba “Novas restrições TTM” mostra os valores das alternativas.
- Conferência estratificada final: {audit['sample']} células, {audit['companies']} companhias, {audit['csv_rows']} linhas CSV e {audit['pdf_rows']} linhas documentais. Resultados: {json.dumps(audit['results'],ensure_ascii=False)}. Aritmética e origem não provam comparabilidade econômica.
- Os 45 resultados preenchidos da amostra foram reproduzidos. Oito casos nulos permitiram conferir a aritmética sem autorizar sua liberação; outros oito casos nulos têm árvore interrompida por restrição e o auditor aritmético não produz um número. Esses oito não são testes de valor aprovados nem valores preenchidos sem verificação.
- A normalização também tornou visíveis divergências DVA/DFC antes não reconhecidas pelo comparador literal de acumulados. Permaneceram restritas 17 células de D&A (10 trimestrais e sete TTM), em três companhias. `new_DDA_restrictions_source_windows.parquet` preserva 76 candidatos originais, janelas, documentos e sinais, todos conhecidos no corte. Seus dependentes estão nas 149 células restringidas da comparação integral; não são 149 conflitos independentes. A diferença entre as fontes não localiza, sozinha, um erro econômico: falta reconciliação de abrangência para liberar esses casos.
- Um teste AppTest excedeu três segundos durante concorrência com o piloto; a suíte foi repetida sem essa concorrência. Não se ampliou o timeout nem se mudou a expectativa para aprovar o teste.
- Os 40 testes de controles finais também passaram. Uma tentativa anterior encontrou bloqueio de acesso à pasta temporária padrão antes de um teste; a execução com pasta temporária isolada no projeto passou. Os logs das tentativas foram preservados.
- Os 66 testes direcionados de TTM/rotas passaram. O piloto foi retomado com reutilização das 24 partições e igualdade dos valores, tipos e nulos. A assinatura distingue caminho relativo e absoluto da configuração: repetir a mesma grafia do comando é necessário; uma variação é rejeitada explicitamente.
- A execução integral também foi retomada: 831 partições reutilizadas, nenhuma recalculada, mesma assinatura, valores/tipos/nulos idênticos e chaves longas únicas (`full_resume_validation.json`).
- `whole_universe_checks.json` registra identidades, integridade das chaves, GPA e disponibilidade dos componentes no corte. A interface foi exercitada por AppTest, não por inspeção visual em navegador.
- O Excel é reaberto e confrontado com todas as linhas, valores, nulos e formatos das tabelas canônicas. A conferência visual usa recortes do arquivo salvo; não substitui a validação dos dados.
- Conferência final do Excel: 23 abas verificadas integralmente; inspeção visual dos recortes de apresentação, painel, dicionário, seleção, cobertura, retornos e comparação de EBITDA. Não houve inspeção visual de todas as 14.106 linhas, que foram verificadas automaticamente.

## Limitações remanescentes

Persistem conflitos de fontes ou versões, falta de componentes no corte, falta de detalhamento de Capex e restrições tributárias do ROIC. D&A estimada pode ter abrangência diferente do EBIT, inclusive capitalização ou operações descontinuadas não inteiramente segregadas. A evolução histórica fica em diagnóstico contínuo, sem autorização automática por aparente estabilidade e sem exclusão de extremos.

O limite de quatro unidades é absoluto: em contas pequenas, uma diferença aceita pode ter peso relativo grande. Não foi criado um limite percentual oculto. As magnitudes, fontes e motivos permanecem disponíveis; aceitação pela convenção não é uma certificação de arredondamento nem preenche componentes ausentes.

Casos com quatro trimestres históricos e TTM ausente devem ser lidos com os componentes efetivamente disponíveis no corte atual e as divergências entre rotas. Não foram preenchidos por soma cega. As pendências específicas estão no catálogo de ausências e na linhagem. Ausência de componente localizado não é apresentada como prova de que a fonte jamais o divulgou.

As fórmulas de ROIC estrito, proxy e research permanecem iguais. Não se criou uma alíquota normativa para preencher resultados negativos. A cobertura estimada é um cenário autorizado para avaliação, não uma confirmação documental de EBITDA nem uma aprovação definitiva de modelo econométrico.

## Arquivos e reprodução

Planilha: `{Path(cfg['workbook']).name}`. Canônico: `painel_fundamentos.parquet`. Linhagem: `regenerated_v4/analytical_long.parquet`. Configuração: `run.json`, `policy_B_scale4.json` e dicionários por etapa. Comandos de execução, retomada, interface e exportação: `LEIA_ME.md`. Preservação das entradas e hashes: manifesto da entrega.
'''
    (O/'RELATORIO_FLEXIBILIZACAO.md').write_text(text,'utf8')
    print(cov);print(est);print(joint)
if __name__=='__main__':main()
