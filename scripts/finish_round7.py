"""Seal the bounded round7 delivery after validating preserved input manifests."""
from pathlib import Path
import json
import hashlib
import subprocess
from datetime import datetime,timezone
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.utils.files import compute_file_sha256
from marketdata.services.quarterly_research import dump
from marketdata.services.market_tools import calculate_liquidity
from marketdata.services.structured_events import import_events

root=Path('data/research/round7');cfg=json.loads((root/'policy_v1.json').read_text(encoding='utf8'))
checks=[]
for number in [5,6]:
    source=Path(f'data/research/round{number}')
    baseline=json.loads((root/f'round{number}_baseline.json').read_text(encoding='utf8'))
    for name,expected in baseline['files_sha256'].items():
        path=source/name;actual=compute_file_sha256(path)
        checks.append(dict(path=str(path),expected=expected,actual=actual,unchanged=expected==actual))
        if actual!=expected:raise RuntimeError(f'Entrada alterada: {path}')
    print('Preserved',number,len(baseline['files_sha256']),flush=True)
raw_manifest=json.loads(Path(cfg['raw_manifest']).read_text(encoding='utf8'))
raw={}
for f in raw_manifest['files'].values():
    if f.get('sha256') and f.get('path'):
        actual=compute_file_sha256(Path(f['path']));assert actual==f['sha256'],f['path'];raw[f['path']]=actual
pl.DataFrame(checks).write_csv(root/'input_preservation.csv')
dump(root/'input_preservation.json',dict(files_verified=len(checks),raw_archives_verified=len(raw),all_unchanged=True,current_excel_used=False))
oldc=pl.read_parquet(root/'liquidity_candidates.parquet');olds=pl.read_parquet(root/'representative_instruments.parquet')
c,s=calculate_liquidity(root,cfg['liquidity']);key=['company_id','reference_date','instrument_id']
assert c.sort(key).equals(oldc.sort(key));assert s.sort(key[:2]).equals(olds.sort(key[:2]))
assert c.unique(key).height==c.height and s.unique(key[:2]).height==s.height
events=json.loads((root/'pilot_events.json').read_text(encoding='utf8'));inst=pl.read_parquet(root/'instruments.parquet').to_dicts()
once=import_events(events,inst);assert once==import_events(events,inst,once)
dump(root/'idempotence_check.json',dict(candidates=c.height,choices=s.height,candidates_equal=True,choices_equal=True,event_versions=len(once),events_reimport_equal=True))
summary=json.loads((root/'liquidity_summary.json').read_text(encoding='utf8'))
joint=pl.read_parquet(root/'joint_coverage.parquet')
comparison=pl.read_parquet(root/'accounting_comparison.parquet')
summary.update(precision_disagreements=3022,precision_accepted=0,precision_small_not_proven=1505,
    sensitivity_cells_recovered=comparison.filter(pl.col('before').is_null() & pl.col('sensitivity').is_not_null()).height,
    calendar_sessions=pl.read_parquet(root/'calendar.parquet').height,real_pilot_windows=2,independent_pilot_checks=20,
    complete_event_windows=0,tests_passed=96,tests_new=28,input_files_preserved=len(checks),raw_archives_preserved=len(raw))
dump(root/'delivery_summary.json',summary)
def md_table(df):
    cols=df.columns;lines=['| '+' | '.join(cols)+' |','| '+' | '.join(['---']*len(cols))+' |']
    for row in df.iter_rows():lines.append('| '+' | '.join('—' if x is None else str(x) for x in row)+' |')
    return '\n'.join(lines)
counts=joint.filter((pl.col('accounting_scenario')=='conservative') & ~pl.col('combination').str.starts_with('individual:')).select('combination','minimum_presence','observations','companies','liquidity_calculable')
losses=pl.read_parquet(root/'availability_losses.parquet').filter((pl.col('accounting_scenario')=='conservative') & (pl.col('combination')=='ebit_growth_roa')).select('stage','observations','companies').sort('stage')
report=f'''# Rodada 7 — revisão limitada, liquidez e piloto de ajustes

Concluída no escopo de contabilidade conservadora, liquidez retrospectiva e piloto funcional. Não é uma base de retornos definitivos da amostra. Nenhuma empresa excluída na rodada 5 foi reaberta e o Excel atual não foi importado.

## Respostas principais

1. **Arredondamento:** nenhuma das 3.022 divergências pôde ser liberada com comprovação da precisão de todos os componentes no corte histórico. As 1.505 diferenças até R$ 1.000 permanecem pendentes; esse limite não virou tolerância. O motor aceita limites documentados por componente e foi testado com aceitação/rejeição nos limites. Não há exemplo real de aceitação comprovada nesta revisão limitada.
2. **Disponibilidade conjunta:** EBIT TTM/margem + crescimento de receita TTM + ROA TTM tem 6.194 observações com os três fundamentos, das quais 5.579 têm instrumento selecionável e liquidez calculável. Margem líquida + crescimento de receita + giro tem 6.516 e 5.858, respectivamente. As contagens são companhia–período, não células.
3. **Filtros:** a tabela abaixo mostra 50%, 80% e 95%. Nenhuma exclusão definitiva de pesquisa foi aplicada. Os 277 nomes continuam no diagnóstico.
4. **Eventos suportados:** coleta HTML pública, importação documental com identidade explícita, versões/retificações, desdobramento, grupamento, dividendos e JCP bruto ou líquido documentado. Produtos separados: bruto, ajuste por quantidade, índice de reinvestimento ex. Conversões complexas, bonificações, direitos, frações, incorporações e deslistagens não foram automatizados.
5. **Janelas reais:** WEG 20/04–05/05/2021 e Petrobras PN 16–28/08/2023: documentos e quatro eventos conferidos; 20 reconstruções independentes aprovadas. Completude histórica de eventos **parcial**, nenhuma janela certificada como censo completo. Ambas as séries têm `experimental_incomplete`.
6. **Para escalar retornos:** falta cobertura sistemática de eventos por instrumento/ISIN, retificações e datas ex; tratamento de casos complexos; disponibilidade pública confiável dos fundamentos e convenção final da pesquisa. Isso não impede usar a liquidez anterior e os fundamentos com suas restrições.

## Entradas, preservação e controles

Confirmados nas entradas congeladas: 277 companhias da rodada 5; 14.106 observações; 251 companhias e 11.904 observações com algum fundamento; 3.022 divergências, 1.505 até R$ 1.000; 828.062 cotações. Evidências da rodada 6 eram pontuais, não cobertura histórica completa.

Verificação final: **{len(checks)} arquivos das rodadas 5/6 e {len(raw)} arquivos brutos com hashes preservados**. Os Excel não foram editados nem usados como seleção nova. Não houve instalação, commit, publicação ou extração integral. Somente os campos de calendário dos COTAHIST anuais foram percorridos; as cotações usadas são as liberadas anteriormente. As alterações preexistentes foram mantidas; `git_initial.txt` e `git_final.txt` registram o estado.

## Precisão e contabilidade

O cálculo usa Decimal e não identificou erro de representação binária como causa das divergências. A resolução lexical dos CSVs foi preservada em `precision_review_origins.parquet`; zeros decimais de serialização não comprovam precisão econômica.

A regra genérica é o limite triangular de três componentes arredondados ao mais próximo: `(q_reportado + q_atual + q_anterior)/2`, em BRL. Exige quantum, fonte, hash, disponibilidade até o corte e alinhamento do valor a esse quantum. A origem canônica identifica documento e versão. Não usa percentual, média, valor maior ou valor não zero. Diferenças aceitas preservariam diretamente o trimestre reportado e recalculariam apenas observações dependentes. Neste conjunto nenhuma evidência completa foi cadastrada, portanto a base conservadora ficou numericamente igual à rodada 6; a regra anterior é o comparador congelado.

O [CPC 26, itens 51–53](https://www.cpc.org.br/Arquivos/Documentos/312_CPC_26_R1_rev%2014.pdf) exige informação sobre nível de arredondamento. Não transforma isoladamente o campo MIL em autorização para tolerância de R$ 1.000. Um PDF Aeris de setembro/2021 reproduz 83.932 e 160.614 mil no comparativo de 2020, mas não comprova simultaneamente o componente de junho, o método de arredondamento e sua disponibilidade no sinal de 2020; não foi usado para desbloqueá-lo retroativamente.

Exemplos reais em `precision_review.parquet` e na amostra `precision_real_examples.csv`: CVM004537, setembro/2011, EBIT reportado 7.618.804 contra derivado 7.618.803 (diferença R$ 1); Aeris setembro/2020, EBIT 83.932.000 contra 83.931.000 (R$ 1.000); há exemplos de R$ 2.000 próximos ao limite hipotético de 1.500 para três quanta de 1.000. Esse limite é apenas ilustração matemática, **não tolerância atribuída a esses documentos**. Todos continuam nulos sem comprovação. Testes sintéticos de quanta documentados demonstram os dois lados do limite.

As 3.022 comparações têm assinaturas formais compatíveis de conta/regime/moeda/escala/método, mas isso não prova igualdade econômica das definições. Divergências permanecem não explicadas, sem declarar que todas são erros ou arredondamentos. Restrições preexistentes de períodos, versões, definições e valores continuam impedindo cálculos. `accounting_comparison_variable/year/company` traz antes/depois, e `fundamentals_conservative.parquet` preserva componentes e árvores de cálculo.

## Eventos societários como restrição contábil

As 35 entradas de limite herdadas foram classificadas externamente em `accounting_break_review_v1.json`: limites preventivos com data de efeito B3, não comprovação de quebra contábil. Permanecem na base principal. A sensibilidade remove somente esse tipo; classificações comprovadas ou insuficientes seriam mantidas. Restrições efetivas do motor não são removidas.

Foram recalculadas apenas observações dependentes dos limites; a sensibilidade recupera **{summary['sensitivity_cells_recovered']} células**, não igual quantidade de observações. A cobertura conjunta da sensibilidade está em `joint_coverage.csv`. Não foi promovida à base principal. Uma quebra econômica não muda automaticamente identidade jurídica.

## Calendário e cobertura de preços

São **3.720 sessões observadas de 2011–2025** no mercado 010, obtidas do COTAHIST de todo o mercado, não de uma ação ou apenas das 277 companhias. ZIP/CRC, hash, comprimento, header/trailer e total físico foram verificados. O calendário de 2025 coincidiu integralmente com as 250 datas previstas no [comunicado oficial B3](https://www.b3.com.br/pt_br/noticias/calendario-de-feriados-2025.htm). Demais anos têm evidência do arquivo anual de mercado completo, sem alegação de confronto independente feriado a feriado. Não é calendário de projeção futura.

**Nova restrição de fonte:** COTAHIST_A2025.ZIP tem 3.174.700 linhas físicas e trailer 3.174.698. O [layout B3](https://b3.com.br/data/files/C8/F3/08/B4/297BE410F816C9E492D828A8/SeriesHistoricas_Layout.pdf) determina incluir header e trailer. Não foi presumida uma alteração oficial da regra. O arquivo bruto ficou intacto. As datas observadas e os negócios válidos são aproveitados; ausências de registros não viram zeros em 2025. Isso torna 10.710 instrumento–pregões incertos e reduz 179 seleções frente ao cálculo preliminar que aceitava apenas CRC. Não foi necessário baixar novamente o histórico.

`daily_market_coverage.parquet` separa: 828.062 instrumento–pregões negociados; 243.421 zeros comprovados pela fonte/associação; 10.710 incertos; 989.847 fora do intervalo conhecido. Nenhum registro diário duplicado distinto foi somado na amostra. BDI 02/05/06/07/08 e mercado 010 seguem a política congelada. Identidade, categoria e elegibilidade continuam distintas.

## Liquidez e seleção

**557 ocorrências instrumentais, 30.016 candidatos, 15.229 janelas calculáveis, 11.397 observações com ação escolhida em 272 companhias.** Não se interpretam estes números como cobertura de eventos ou retornos. Não se emendaram ticker, ISIN ou classe.

A janela de 12 meses termina na véspera do recebimento. Só entram instrumentos válidos no corte, associação aprovada, janela completa e dias cobertos. O maior volume financeiro total ganha; desempate por negócios, presença e identificador estável. Médias/medianas incluem zeros somente comprovados. Histórico curto, limite observado conservador, falta de calendário, fonte ou associação ficam visíveis nos candidatos. Períodos divulgados em 2026 não usam negociações além da base. A data de recebimento não foi substituída por DT_REFER e não garante horário de divulgação pública.

Não há limiar monetário ilustrativo aplicado. Parâmetros monetários disponíveis na interface/CLI são reais nominais, sem equivalência automática de poder de compra. `liquidity_candidates.parquet` mantém as medidas contínuas independentemente dos cenários.

### Cobertura conjunta — cenário contábil conservador

Na linha sem presença mínima, `observations` conta apenas fundamentos conjuntos; `liquidity_calculable` mostra a interseção antes do filtro. Nas linhas 0,5/0,8/0,95, `observations` já é a amostra conjunta filtrada.

{md_table(counts)}

`ebit_growth_roa` = margem EBIT TTM, crescimento de receita TTM, ROA TTM. `net_growth_turnover` = margem líquida TTM, crescimento de receita TTM, giro do ativo TTM. São diagnósticos, não especificação final de regressão. Os sete indicadores também têm linhas individuais antes/depois de cada filtro no CSV.

Perdas sequenciais para o primeiro conjunto:

{md_table(losses)}

As companhias podem aparecer em várias etapas porque possuem observações em datas diferentes; não some as contagens de companhias. Não se impôs novo mínimo de cinco anos de indicadores. Exclusões ligadas a liquidez ou documentação podem mudar composição setorial/tamanho; não são filtros de sobrevivência ou de retorno posterior.

## Eventos e ajustes: piloto real e limites

Coleta automática real da tabela pública Petrobras realizada pelo serviço HTTP: duas tabelas preservadas, três registros de dinheiro de agosto/2023 normalizados em `automatically_collected_events.json`, ainda pendentes quanto à data ex e revisão do vínculo. Isso é distinto dos quatro eventos de `pilot_events.json`, **importação documental** com datas conferidas. Nenhuma consulta vazia foi interpretada como ausência de eventos.

- WEG: documento oficial congelado na rodada 6, CNPJ/ISIN e ocorrência reconciliados; uma ação antiga para duas novas, ex em 28/04/2021. Fechamento bruto 27/04: 74,02; preço na base de quantidade posterior: 37,01. Fechamento 28/04: 36,50. A variação residual é mercado, não erro de fator.
- Petrobras PN: [comunicado oficial de 03/08/2023](https://agencia.petrobras.com.br/pt/w/petrobras-aprova-remuneracao-aos-acionistas), ex em 22/08. Dividendos 0,209176 e 0,574652 e JCP bruto 0,365476 por ação, somando 1,149304; pagamentos preservados separadamente. Fechamentos 31,30 e 30,61 em 21/08 e 22/08. Fator independente `(30,61 + 1,149304)/31,30`, aplicado uma vez sobre preço bruto.

As 20 verificações usam reconstrução independente de quantidade de ações e reinvestimento, não apenas aparência visual. O índice começa em 100; a base do ajuste de quantidade é o fim da janela. Dinheiro é reinvestido ao fechamento ex como recebível bruto, não na data de pagamento. Volume e negócios permanecem os originais. JCP líquido só é permitido com valor líquido documentado. Direitos, frações, conversões e demais casos não suportados ficam sinalizados e impedem retorno completo; não foram resolvidos por semelhança de ticker.

**Cobertura completa: zero janelas; cobertura parcial: duas.** Escala técnica é possível, mas a fonte de eventos exaustiva, direitos/retificações e licenças/acessos continuam pendentes conforme ADJUSTMENT_SOURCES da rodada 6. Nenhum retorno definitivo para as 277 companhias foi calculado.

## Implementação e validação

Novos componentes: `trading_calendar.py`, `liquidity.py`, `precision.py`, `structured_events.py`, `event_adjustments.py`, `market_tools.py`; extensão compatível de `KnowledgeQuarters`/`QuarterlyResearch`; página `8_liquidez_eventos.py`; scripts de execução, revisão e validação. A documentação genérica está em `docs/MARKET_PRODUCTS.md`.

**96 testes aprovados**, dos quais 28 novos: datas/corte, zeros versus desconhecidos, histórico parcial, diário ambíguo, fatores, eventos simultâneos, JCP, versões, duplicações, datas sem preço, tipos não suportados, precisão documentada/limites e erros de rede. Testes difíceis de reproduzir são sintéticos. Regressões cobrem trimestres, ajustes anteriores, exportação, pesquisa e UI. Não houve mudança de `all/latest/as_of`; limitações de versões ausentes e horário público permanecem.

CLI e Streamlit foram exercitados com Petrobras e dados locais. A validação de interface foi funcional por Streamlit AppTest, não inspeção visual de navegador. A reexecução integral do serviço de liquidez reproduziu candidatos e escolhas sem duplicação; reimportar eventos também. Calendário usa checkpoints com hashes de código, entrada e saída; arquivos finais são promovidos atomicamente. `tests.txt`, `ui_smoke.json`, `idempotence_check.json` e `pilot_independent_checks.csv` contêm evidências.

## Uso e reprodução

```powershell
C:/Users/hcarr/anaconda3/python.exe -B scripts/run_round7.py data/research/round7/policy_v1.json
C:/Users/hcarr/anaconda3/python.exe -B scripts/review_round7_precision.py
C:/Users/hcarr/anaconda3/python.exe -B scripts/validate_round7_pilot.py data/research/round7 data/research/round7/pilot_config_v1.json
C:/Users/hcarr/anaconda3/python.exe -B -m marketdata.services.market_tools liquidity data/research/round7 data/research/round7/cli_smoke --company BR_CVM_009512 --presence 0.8
C:/Users/hcarr/anaconda3/python.exe -B -m streamlit run ui/app.py
```

Use `--stage calendar|liquidity|accounting|joint` para retomar apenas uma etapa. A importação/exportação de eventos e os produtos estão documentados no guia genérico. Os arquivos de coleta oficial já estão em `sources`; reproduzir a pesquisa não baixa nada automaticamente.

Artefatos principais: fundamentos conservadores e sensibilidade; revisão e linhagem de precisão; calendário com diagnóstico por arquivo; cotações brutas, cobertura diária, candidatos e representativas; cobertura conjunta e perdas; eventos estruturados, séries dos dois pilotos e validações. O manifesto sela fontes, código, parâmetros e saídas.

## Pendências que impedem e que não impedem avanço

- **Impedem as observações afetadas:** conflitos contábeis sem explicação, fonte/associação ou janela incompleta, ausência de recebimento e de candidato elegível. Essas observações ficam nulas/restritas, sem contaminar todas as demais da companhia.
- **Impedem retornos completos:** censo de eventos não comprovado, eventos complexos, horizonte futuro incompleto e disponibilidade pública temporal não certificada. O piloto não supera esses limites.
- **Não impedem esta etapa:** os 60 nomes excluídos anteriormente, eventos societários mantidos apenas como restrição conservadora, ausência de quanta suficientes para liberar diferenças pequenas e trailer B3/2025 quando há registros válidos efetivamente observados. Os cenários independentes continuam entregues.

Próximo passo recomendado: revisão humana da amostra e dos cenários, seguida de escolha da fonte/cobertura de eventos e convenções de divulgação/retorno. Não foram implementadas regressões nem retorno definitivo da amostra.
'''
(root/'REFERENCE_ROUND7.md').write_text(report,encoding='utf8')
status=subprocess.run(['git','status','--short'],capture_output=True,text=True,encoding='utf8').stdout
(root/'git_final.txt').write_text(status,encoding='utf8')
paths=[Path('marketdata/services/liquidity.py'),Path('marketdata/services/trading_calendar.py'),Path('marketdata/analytics/precision.py'),Path('marketdata/analytics/knowledge_quarters.py'),Path('marketdata/services/quarterly_research.py'),Path('marketdata/services/structured_events.py'),Path('marketdata/analytics/event_adjustments.py'),Path('marketdata/services/market_tools.py'),Path('ui/app.py'),Path('ui/app_pages/8_liquidez_eventos.py'),Path('tests/test_round7.py'),Path('scripts/run_round7.py'),Path('scripts/review_round7_precision.py'),Path('scripts/validate_round7_pilot.py'),Path(__file__)]
manifest=dict(run_id='round7',completed_at=datetime.now(timezone.utc).isoformat(),summary=summary,parameters=cfg,
    git_head=subprocess.run(['git','rev-parse','HEAD'],capture_output=True,text=True).stdout.strip(),git_dirty=True,
    code_sha256={str(p):compute_file_sha256(p) for p in paths},input_sha256={r['path']:r['actual'] for r in checks},raw_source_sha256=raw,
    files_sha256={str(p.relative_to(root)):compute_file_sha256(p) for p in sorted(root.rglob('*')) if p.is_file() and p.name!='delivery_manifest.json'})
dump(root/'delivery_manifest.json',manifest)
print(json.dumps(summary,ensure_ascii=False),flush=True)
