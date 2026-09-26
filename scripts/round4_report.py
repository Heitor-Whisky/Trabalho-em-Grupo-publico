"""Consolidate local round-four evidence without changing round-three data."""
import hashlib
import json
from pathlib import Path

import polars as pl

from scripts.round4_audit import publish


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    r = Path('data/research/round4_audit')
    source = Path('data/research/round3')
    summary = json.loads((r / 'summary.json').read_text(encoding='utf8'))
    raw = pl.read_parquet(r / 'prio_forte_linhagem_bruta.parquet')
    statements = raw.filter(pl.col('CD_CVM').is_not_null())
    periods = statements.filter(pl.col('ORDEM_EXERC') == 'ÚLTIMO').select('CD_CVM', 'CNPJ_CIA', 'DENOM_CIA', 'archive', 'DT_REFER').unique().sort('CD_CVM', 'archive', 'DT_REFER')
    publish(r, 'prio_periodos_originais', periods)
    annual = []
    for code in ['023493', '027740']:
        for doc in ['itr', 'dfp']:
            s = statements.filter((pl.col('CD_CVM') == code) & pl.col('archive').str.starts_with(doc))
            cur = s.filter(pl.col('ORDEM_EXERC') == 'ÚLTIMO')
            annual.append({'codigo_cvm': code, 'cnpj': '08926302000105', 'document_type': doc.upper(), 'annual_files': s['archive'].n_unique(), 'files': sorted(s['archive'].unique().to_list()), 'reference_years': sorted(cur['DT_REFER'].str.slice(0, 4).unique().to_list()), 'reference_periods': cur['DT_REFER'].n_unique(), 'current_rows': len(cur), 'comparative_rows': len(s) - len(cur), 'all_rows': len(s), 'source': 'prio_forte_linhagem_bruta'})
    publish(r, 'prio_historico_por_codigo', annual)
    proposals = pl.read_parquet(r / 'elegibilidade_pendencias.parquet').to_dicts()
    for row in proposals:
        row['minimum_extracted_history_met'] = len(row['observed_itr_accounting_years']) >= 5 and len(row['observed_dfp_accounting_years']) >= 5
        row['additional_raw_cnpj_itr_years'] = None
        row['additional_raw_cnpj_dfp_years'] = None
        row['minimum_raw_cnpj_history_met'] = None
        if row['company_id'] == 'BR_CVM_027740':
            for doc in ['itr', 'dfp']:
                years = sorted(periods.filter(pl.col('archive').str.starts_with(doc))['DT_REFER'].str.slice(0, 4).unique().to_list())
                row['additional_raw_cnpj_' + doc + '_years'] = years
            row['minimum_raw_cnpj_history_met'] = all(len(row['additional_raw_cnpj_' + doc + '_years']) >= 5 for doc in ['itr', 'dfp'])
    publish(r, 'elegibilidade_pendencias', proposals)
    detail = pl.read_parquet(r / 'diagnostico_32_grupos.parquet')
    individual = []
    for key, d in detail.group_by('audit_group_id'):
        individual.append({'audit_group_id': key[0], **{c: d[c][0] for c in summary['old_key'] + summary['added_dimensions']}, 'rows': len(d), 'values': sorted(d['value_original_text'].unique().to_list()), 'names': sorted(d['account_name'].unique().to_list()), 'source_csv': d['source_csv'].unique().to_list(), 'source_lines': d['source_row'].to_list(), 'source_hashes': d['source_sha256'].unique().to_list(), 'filing_dates': d['filing_date'].unique().to_list(), 'classification': d['classification'][0], 'decision': 'pendente; preservar alternativas; indisponibilidade localizada da conta; latest nao resolve mesma versao'})
    publish(r, 'conflitos_diagnostico_individual', individual)
    names = pl.read_parquet(source / 'full/companhias.parquet').select(pl.col('internal_company_id').alias('company_id'), 'nome_empresarial').unique()
    impact = pl.read_parquet(r / 'impacto_contabil.parquet').join(names, on='company_id', how='left')
    publish(r, 'impacto_contabil', impact)
    conflicts = impact.filter(pl.col('classification') == 'conflito_real')
    distribution = pl.read_parquet(r / 'distribuicao_bdi_mercado.parquet').group_by('scope', 'bdi_code', 'market_type_code').agg(pl.col('records').sum(), pl.col('volume').sum(), pl.col('trades_count').sum()).sort('scope', 'bdi_code')
    publish(r, 'distribuicao_bdi_mercado_total', distribution)
    quotes = pl.read_parquet(r / 'cotacoes_classificadas.parquet')
    quote_impact = quotes.explode('candidate_companies', empty_as_null=True).filter(pl.col('candidate_companies').is_not_null()).group_by('candidate_companies', 'ticker', 'isin', 'reason').agg(pl.len().alias('records'), pl.col('date').min().alias('first_observed'), pl.col('date').max().alias('last_observed'), pl.col('bdi_code').unique().sort().alias('bdi_codes')).rename({'candidate_companies': 'company_id'}).join(names, on='company_id', how='left')
    publish(r, 'impacto_precos_candidatos', quote_impact)
    # Compare against the delivery fingerprints recorded before this audit.
    delivery = json.loads((source / 'delivery_manifest.json').read_text(encoding='utf8'))
    checks = [{'file': str(source / f), 'matches': sha(source / f) == expected} for f, expected in delivery['files_sha256'].items()]
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf8'))
    for f in manifest['files'].values():
        checks.append({'file': f['path'], 'matches': sha(Path(f['path'])) == f['sha256']})
    for f, expected in [('Base_Referencia_B3_CVM_2011_2025.xlsx', '34457a237c953f1704cd92a30d006127e95188655af85c64b7d49032e42e8bef'), ('Base_Referencia_B3_CVM_2011_2025_revisada.xlsx', '32f88c3d3bc7988267285e99d9838c47d0ef0c4c23ac2fadacd20e1283f25919')]:
        checks.append({'file': f, 'matches': sha(Path(f)) == expected})
    publish(r, 'preservacao_fontes', checks)
    summary.update(conflict_companies=conflicts['company_id'].n_unique(), conflict_company_periods=conflicts.select('company_id', 'reference_date').unique().height, candidate_price_companies=quote_impact['company_id'].n_unique(), raw_conflict_rows=pl.read_parquet(r / 'conflitos_verificacao_csv.parquet').height, raw_conflict_values_match=pl.read_parquet(r / 'conflitos_verificacao_csv.parquet')['raw_value_matches'].all(), preserved_files=len(checks), preservation_checks_passed=all(c['matches'] for c in checks))
    (r / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf8')
    table = '\n'.join(f"| {x['nome_empresarial']} | {x['reference_date']} | {x['statement_type']} | {x['len']} |" for x in conflicts.sort('company_id', 'reference_date', 'statement_type').to_dicts())
    bdi = '\n'.join(f"| {x['scope']} | {x['bdi_code']} | {x['market_type_code']} | {x['records']} |" for x in distribution.to_dicts())
    report = f'''# Quarta rodada — auditoria local consolidada

## Estado atual

A extração da rodada 3 terminou: 45 arquivos e 45 partições completas, 337 companhias, 33.833.402 registros financeiros e 955.492 cotações atribuídas. As falhas antigas de conexão foram superadas. Esta auditoria não fez downloads nem repetiu a extração integral. Foram lidas somente as partições integrais completas do manifesto e seus ZIPs locais de origem.

## PRIO Forte: causa comprovada e decisão

A referência usa CVM027740, CNPJ 08.926.302/0001-05, na linha 254 de Empresas. Os CSVs locais registram **o mesmo CNPJ** sob CVM023493/DOMMO ENERGIA e CVM027740/PRIO FORTE. Não foi identificada transferência de histórico de outro CNPJ para cumprir o mínimo.

| Código | ITR: arquivos/exercícios distintos | DFP: arquivos/exercícios distintos |
|---|---|---|
| 023493 | 9: 2014–2022 | 9: 2013–2021 |
| 027740 | 2: 2024–2025 | 3: 2023–2025 |

São 33 períodos ITR e 12 períodos DFP originais disponíveis por CNPJ, em 11 e 12 exercícios distintos, respectivamente. A contagem se baseia em DT_REFER e linhas ÚLTIMO, sem usar períodos comparativos como prova de documento original. A tabela `prio_historico_por_codigo` separa linhas atuais e comparativas. DFP 2022 e ITR 2023 não foram encontrados para esse CNPJ nos arquivos consultados.

Até 2024, os arquivos locais atuais permitem contar 10 ITR e **11 DFP**, contra 10/10 da referência. O critério de cinco anos tem suporte no histórico bruto do CNPJ, mas a contagem exata da referência DFP não foi reproduzida; sua origem histórica permanece pendente.

O parser filtra CD_CVM antes da normalização (`marketdata/sources/cvm/parser_statements.py`, `FinancialStatementsParser.parse`); o fluxo passa apenas o código atual (`marketdata/services/research_run.py`, `ResearchRun.process`). No teste real de DFP 2017: CVM027740 retornou 0 linhas; CVM023493 retornou 2.090, todas do mesmo CNPJ. Assim, há uma lacuna de seleção por código histórico, não falha de download nem inexistência comprovada do histórico.

**Proposta: revisão pendente, sem exclusão por histórico insuficiente.** Revisar externamente o vínculo temporal dos códigos antes de uma futura recuperação direcionada. Não houve emenda ou alteração dos dados. O evento EVT040 (Eventos, linha 41) continua contextual: ele não autoriza transferir os dados para o CNPJ da PRIO sucessora nem prova continuidade econômica após a reorganização. `prio_forte_diagnostico`, `prio_periodos_originais` e `prio_parser_smoke.json` contêm a evidência.

## Duplicidades contábeis

A chave anterior era companhia, data de referência, tipo de documento, versão, demonstração, consolidado/individual, conta, início/fim do período, ordem do exercício e coluna DMPL. Foram acrescentados documento (`document_id`), moeda, escala e unidade. Descrição da conta e flag de conta fixa foram verificadas como metadados; trocar a descrição não autoriza concluir automaticamente que são contas independentes. DFC direto e indireto permanecem demonstrações distintas.

Dos 2.673 grupos: **2.628 repetições idênticas, 13 divergências de metadados e 32 conflitos de valor**. Nenhum grupo foi resolvido por documento/moeda/escala/coluna adicional. As 13 divergências são códigos repetidos com descrições diferentes, mesmo valor: permanecem pendentes, sem soma ou descarte. Não foram comprovados grupos legitimamente distintos que pudessem ser separados automaticamente apenas com as dimensões adicionais.

Os 32 conflitos foram rastreados a **84 linhas dos CSVs**, todas com valor correspondente ao exportado. São {summary['conflict_companies']} companhias e {summary['conflict_company_periods']} combinações companhia–data. `conflitos_diagnostico_individual` possui uma linha por grupo com chave, valores, nomes, documento, versão, moeda/escala, arquivo, linhas e hashes; `conflitos_verificacao_csv` preserva os campos originais. Não há evidência suficiente para escolher uma alternativa. `latest` não resolve conflitos dentro da mesma versão. A indisponibilidade proposta é localizada na conta/período/regime; não exclui automaticamente a companhia.

| Companhia conforme referência | Referência | Demonstração | Grupos |
|---|---|---|---:|
{table}

A comparação numérica usa Decimal sobre VL_CONTA original: diferenças apenas de representação decimal não criam conflitos. A classificação não remove repetições; uma futura deduplicação deverá reter a linhagem de todas as linhas.

## Cotações não atribuídas

Os 64.211 registros foram classificados sem aproximação: **64.019 fora do intervalo declarado**, com ticker e ISIN coincidentes, e **192 ocorrências históricas não contempladas**. Zero registros tiveram correspondência exata fora da seleção, ISIN divergente dentro de intervalo conhecido, ambiguidade entre correspondências exatas ou correspondência exata selecionada indevidamente omitida.

Os 192 registros são GFSA11/BRGFSAD01OR8 (15), GFSA11/BRGFSAN01OR7 (163) e KLBN11/BRKLBND01M13 (14). O ticker coincidente não comprova que sejam as mesmas ações/Units da referência. Não lhes foi atribuída companhia por aproximação.

Há {summary['candidate_price_companies']} companhias candidatas por ticker+ISIN nos registros fora das datas. Isso sinaliza possível perda de cobertura, não identidade ou continuidade comprovada fora da validade curada. `impacto_precos_candidatos` lista companhia, extremos, ISIN e BDI; `cotacoes_resumo` discrimina motivo, candidatos, ticker, ISIN, ano, BDI e mercado. Destaques por volume de linhas: RPMG3 (3.365), TCNO4 (2.335), OIBR3/OIBR4/TCNO3 (2.313 cada). Todos os dados permanecem separados da amostra atribuída.

## BDI e mercado

A extração aplica mercado **010**, preserva os BDI presentes e não aplica filtro universal BDI02 (`ResearchRun._prices`). O parser distingue BDI de tipo de mercado. As estatísticas preenchidas da referência coincidiram com BDI02 na rodada 3, e 21 intervalos diferiram ao incluir os outros BDI. Isso é evidência empírica do recorte, não documentação suficiente para definir exclusões universais.

O Dicionario, linhas 30 e 35, descreve mercado à vista e pregões com negócio; a linha 59 explica os nulos deliberados de JSLG3. Não foi encontrada documentação local suficiente que determine o tratamento analítico de todas as categorias BDI abaixo. A decisão permanece pendente; nenhum código foi descartado ou interpretado como retorno/liquidez. No conjunto fora dos intervalos, 57.504 registros são BDI08, tornando essa revisão especialmente relevante. Mercado 010 não implica BDI02.

| Recorte | BDI | Mercado | Registros |
|---|---|---|---:|
{bdi}

## Elegibilidade proposta

**271 elegíveis sem pendência identificada nestes testes e 66 em revisão pendente; nenhuma exclusão automática.** As 336 companhias com mínimo observado na extração continuam com esse resultado; a PRIO Forte apresenta suporte no bruto pelo CNPJ, mas requer reconciliação do código histórico. A categoria revisão também inclui divergências contábeis e candidatos a lacunas de preços. Nenhuma companhia foi considerada integralmente inutilizável por uma conta conflitante.

`elegibilidade_pendencias` contém uma linha por companhia, anos observados, resultado anterior do mínimo, períodos afetados, grupos contábeis, possíveis lacunas de preços, proposta e evidências. Cinco anos distintos não significam cinco anos consecutivos nem vinte trimestres completos. Elegibilidade histórica não comprova disponibilidade de todos os insumos para cada indicador futuro.

## Execução, testes e preservação

Processamento dos Parquet por partição, DuckDB limitado a 1 GB e dois threads; CSV bruto lido um membro do ZIP por vez. Foi reutilizado o tratamento do parser para aspas literais somente após validação da largura de todas as linhas. Nenhuma alteração no parser produtivo foi feita.

Testes sintéticos: `tests/test_round4_audit.py`, dois testes aprovados, cobrindo dimensões monetárias/documentais/DMPL, equivalência decimal, conflitos, metadados, datas, ISIN, seleção e ambiguidade. Verificações reais: reclassificação dos 2.673 grupos, 84 linhas de conflito, 64.211 cotações, busca do CNPJ/código em todos os 30 ZIPs financeiros e teste pontual do parser em DFP2017. A suíte extensa não foi repetida.

Conferência de preservação: {len(checks)} hashes comparados com o manifesto de entrega, os hashes dos arquivos brutos e os dois Excel; todos correspondem: **{all(c['matches'] for c in checks)}**. Detalhes em `preservacao_fontes`. Alterações desta rodada restritas aos scripts de auditoria, teste direcionado e `data/research/round4_audit`. Sem commits, instalação, publicação ou modificação da geração atual.

Comandos, na raiz do projeto:

```powershell
& C:/Users/hcarr/anaconda3/python.exe -B scripts/round4_audit.py
& C:/Users/hcarr/anaconda3/python.exe -B -m scripts.round4_report
& C:/Users/hcarr/anaconda3/python.exe -B -m pytest tests/test_round4_audit.py -q -p no:cacheprovider
```

Os comandos regravam apenas as saídas de auditoria. CSV e Parquet são fornecidos para cada tabela. `summary.json` registra partições utilizadas, chave e totais. A próxima decisão humana é revisar o vínculo histórico CVM023493/027740, os conflitos por conta e a política documental de BDI/intervalos. Esta rodada termina aqui, sem indicadores, TTM, retornos, ajuste por proventos, seleção de ação ou regressões.
'''
    (r / 'REFERENCE_ROUND4.md').write_text(report, encoding='utf8')
    print({k: summary[k] for k in ['conflict_companies', 'conflict_company_periods', 'preserved_files', 'preservation_checks_passed']})


if __name__ == '__main__':
    main()
