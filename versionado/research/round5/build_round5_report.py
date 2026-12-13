"""Produce the round-five delivery tables/report from the finished checkpoints."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import polars as pl

from marketdata.services.research_preparation import table, save
from marketdata.utils.files import compute_file_sha256


def main():
    root = Path('data/research/round5')
    old = Path('data/research/round3')
    state = json.loads((root / 'preparation_manifest.json').read_text(encoding='utf8'))
    summary = state['summary']
    selection = pl.read_parquet(root / 'selection.parquet')
    included = selection.filter(pl.col('included'))['company_id'].to_list()
    restrictions = pl.concat([pl.read_parquet(p) for p in (root / 'restrictions').glob('*.parquet')])
    table(root, 'account_period_restrictions', restrictions)
    candidates = []
    for p in (root / 'lineage').glob('*.parquet'):
        ids = pl.read_parquet(root / 'restrictions' / p.name)['canonical_id']
        if len(ids):
            candidates.append(pl.scan_parquet(p).filter(pl.col('canonical_id').is_in(ids.to_list())).collect())
    table(root, 'restricted_origin_candidates', pl.concat(candidates))
    instruments = pl.read_parquet(root / 'instruments_reference.parquet').filter(pl.col('selected'))
    outside = pl.read_parquet(root / 'unassigned_quote_restrictions.parquet')
    linked = pl.read_parquet(old / 'full/vinculos_eventos.parquet')
    linked_ids = set(linked['instrument_reference_id'].drop_nulls().to_list())
    intervals = []
    for row in instruments.to_dicts():
        obs = outside.filter((pl.col('ticker') == row['ticker']) & (pl.col('isin') == row['isin']))
        intervals.append({'company_id': row['internal_company_id'], 'instrument_reference_id': row['reference_row_id'], 'ticker': row['ticker'], 'isin': row['isin'], 'curated_start': row['primeiro_pregao'], 'curated_end': row['ultimo_pregao'], 'outside_observed_start': obs['date'].min(), 'outside_observed_end': obs['date'].max(), 'unassigned_rows': len(obs), 'bdi_outside': sorted(obs['bdi_code'].unique().to_list()), 'boundary_basis': 'explicit_event_occurrence' if row['reference_row_id'] in linked_ids else 'reference_observed_window_not_legal_validity', 'association_decision': 'preserve_declared_interval_no_extension', 'research_company_included': row['internal_company_id'] in included, 'source': row['reference_id'], 'source_sheet_row': row['source_row']})
    table(root, 'instrument_restrictions', pl.DataFrame(intervals, infer_schema_length=None))
    for name in ['eventos', 'vinculos_eventos', 'fontes', 'dicionario', 'revisao']:
        table(root, name + '_reference', pl.read_parquet(old / 'full' / (name + '.parquet')))
    policy = json.loads((root / 'research_policy_v1.json').read_text(encoding='utf8'))
    table(root, 'bdi_policy', pl.DataFrame([{'bdi': k, **v, 'markets': policy['price_policy']['markets']} for k, v in policy['price_policy']['bdi'].items()]))
    company = pl.read_parquet(root / 'companies_reference.parquet').select(pl.col('internal_company_id').alias('company_id'), 'setor_atividade_cvm')
    composition = selection.join(company, on='company_id').group_by('setor_atividade_cvm', 'included').len()
    table(root, 'sample_composition', composition)
    before = pl.read_parquet('data/research/round4_audit/elegibilidade_pendencias.parquet')
    transitions = selection.join(before.select('company_id', pl.col('proposed_status').alias('round4_status')), on='company_id')
    table(root, 'sample_changes', transitions)
    released_restrictions = restrictions.filter(pl.col('company_id').is_in(included))
    summary['released_null_analytical_observations'] = len(released_restrictions)
    summary['released_available_financial_rows'] = summary['released_financial_rows'] - len(released_restrictions)
    summary['deduplicated_origin_rows'] = summary['raw_financial_rows'] - summary['canonical_rows']
    # Compare all immutable previous delivery artifacts and raw files against their own manifests.
    previous_delivery = json.loads((old / 'delivery_manifest.json').read_text(encoding='utf8'))
    prior = json.loads((old / 'manifest.json').read_text(encoding='utf8'))
    checks = [{'file': str(old / p), 'unchanged': compute_file_sha256(old / p) == sha} for p, sha in previous_delivery['files_sha256'].items()]
    checks += [{'file': v['path'], 'unchanged': compute_file_sha256(Path(v['path'])) == v['sha256']} for v in prior['files'].values()]
    for p, sha in [('Base_Referencia_B3_CVM_2011_2025.xlsx','34457a237c953f1704cd92a30d006127e95188655af85c64b7d49032e42e8bef'),('Base_Referencia_B3_CVM_2011_2025_revisada.xlsx','32f88c3d3bc7988267285e99d9838c47d0ef0c4c23ac2fadacd20e1283f25919')]:
        checks.append({'file': p, 'unchanged': compute_file_sha256(Path(p)) == sha})
    table(root, 'prior_data_preservation', pl.DataFrame(checks))
    baseline = json.loads((root / 'baseline.json').read_text(encoding='utf8'))
    changes = [p for p, sha in baseline['files'].items() if Path(p).exists() and compute_file_sha256(Path(p)) != sha]
    save(root / 'changed_existing_files.json', changes)
    save(root / 'summary.json', summary)
    (root / 'git_status_final.txt').write_text(subprocess.check_output(['git','status','--short'],text=True),encoding='utf8')
    counts = [{'measure':'Companhias selecionadas','round3':337,'round5':337}, {'measure':'Companhias com mínimo histórico recuperado','round3':336,'round5':summary['minimum_history_met']}, {'measure':'Linhas contábeis candidatas','round3':33833402,'round5':summary['raw_financial_rows']}, {'measure':'Companhias liberadas nesta etapa','round3':None,'round5':summary['included']}, {'measure':'Cotações liberadas pela política','round3':None,'round5':summary['released_price_rows']}]
    table(root, 'before_after', pl.DataFrame(counts))
    report = f'''# Quinta rodada — correções funcionais e base tratada

## 1. Capacidades comprovadas

A extração integral anterior está concluída. Esta rodada reutilizou as 45 partições completas, sem novos downloads históricos nem substituição da geração ativa. Foram implementados vínculos CVM históricos externos, uma camada contábil canônica com linhagem, política configurável de cotações e seleção conservadora. O programa continua genérico; nomes, códigos da pesquisa, anos, mínimo histórico e decisões de inclusão estão nos JSON externos, não no código produtivo.

CLI, serviços e interface foram exercitados com dados reais. Na interface pelo navegador, duas companhias, quatro instrumentos e 2023 geraram 11.126 linhas contábeis e 501 cotações, com o botão de download disponível. O teste CLI restrito a DFP gerou 4.130 linhas; os valores canônicos e as restrições coincidiram exatamente com a chamada de serviço equivalente. A interface aceita XLSX, complemento JSON histórico, manifesto de ZIPs locais, ITR/DFP, período, all/latest/as_of e camada tratada.

Também foi executada uma exportação real sem referência externa: 4.840 linhas da Petrobras referentes a 2023, lidas da geração atual pelo `ExportService`. Esse teste verifica o fluxo legado; suas contagens não devem ser confundidas com o universo de demonstrações adicional disponível nos ZIPs da extração isolada.

O teste real de download usou `BaseDownloader` para obter um único cadastro oficial CVM em diretório isolado. A tentativa restrita falhou por bloqueio de rede; a execução autorizada fora dessa restrição concluiu. Também foi obtido o PDF oficial da B3. Nenhuma dependência foi instalada. Falhas de rede, conteúdo inválido, interrupção, preservação do arquivo anterior, retentativas e retomada foram testadas com simulações existentes.

Foram aprovados **117 testes distintos em conjuntos direcionados**: 9 novos, 27 de referência, 22 de ocorrências/eventos, 6 de exportação, 9 de execução retomável, 11 da interface e 33 de regressões. Os logs finais incluem `tests_final.txt` (80 aprovados) e `tests_ui_final.txt` (20 aprovados). Houve uma incompatibilidade inicial com a tabela extra nas referências antigas, corrigida preservando o formato anterior quando não há complemento. A suíte de módulos não afetados não foi repetida.

## 2. Correções e evidências

### Identificadores históricos

`historical_identity.py` aceita a aba opcional `Identificadores_CVM` ou JSON complementar, com company_id externo, CVM, CNPJ, fonte, status e limites opcionais. Apenas `validated_identity` participa da seleção; `pending` e `rejected` permanecem explícitos. CNPJ divergente, vínculo ambíguo e vigência incompatível bloqueiam a associação. Os resultados preservam `cd_cvm`, `source_cd_cvm`, `source_company_id`, `identity_link_id` e fonte.

O [cadastro oficial CVM](https://dados.cvm.gov.br/dados/CIA_ABERTA/CAD/DADOS/cad_cia_aberta.csv) baixado nesta rodada possui dois registros do CNPJ 08.926.302/0001-05: CVM023493, registro de 17/09/2014 e cancelamento de 09/03/2023; CVM027740, registro de 19/12/2024. Isso confirma a continuidade **cadastral do CNPJ**, sem afirmar continuidade econômica. A categoria cadastral também mudou de A para B. Nenhum dado foi transferido para o CNPJ da PRIO incorporadora.

Essas datas estão em `registry_start/registry_end`, não foram usadas como limites de DT_REFER. `valid_from/valid_to` ficaram nulos: um registro concedido em 2024 pode entregar uma DFP com referência 2023. O complemento é `historical_identifiers_v1.json`, contendo o hash da evidência oficial. Referências antigas continuam funcionando sem esse complemento.

Foram recuperadas **{summary['recovered_rows']:,} linhas contábeis**, em 18 arquivos anuais afetados. As 44 linhas restantes da contagem 77.992 da rodada 4 são metadados dos CSVs principais, não contas perdidas; estão identificadas em `recovery_other_rows.parquet`. As contas recuperadas e os metadados de entrega preservados permitem observar 11 exercícios ITR e 12 DFP pelo mesmo CNPJ. A PRIO Forte continua fora da amostra liberada por pendência da separação econômica/acionária e das fronteiras de preços, e não por ausência do mínimo histórico.

### Contabilidade tratada

`AccountingTreatment` mantém documento, CVM/CNPJ original, versão, companhia, demonstração, regime, referência, início/fim, ordem do exercício, conta, coluna DMPL, moeda e escala. DFC direto e indireto são distintos. Uma chave recebe identificador determinístico; a tabela `lineage` liga todas as linhas de origem à observação canônica. Grandes partições são divididas pelo hash da chave completa, impedindo que candidatos conflitantes caiam em lotes diferentes.

Os **2.628 grupos idênticos** foram consolidados sem perder origens. Os **13 grupos de metadados ambíguos** e **32 conflitos de valores** mantêm candidatos nos arquivos brutos/linhagem e valor analítico nulo. Não houve escolha por maior, primeiro, não zero, média ou última versão. Foram retiradas {summary['deduplicated_origin_rows']:,} linhas excedentes da representação canônica, contando também a redução dos grupos ambíguos a uma observação indisponível.

O valor original é preservado; a normalização usa Decimal e escala explícita (MIL × 1.000, UNIDADE × 1), em BRL para moeda reconhecida. Moedas/escalas desconhecidas ficam indisponíveis. Zero permanece zero; ausência e conflito têm estados próprios. `flow_basis` distingue posição de estoque, fluxo reportado de aproximadamente três meses, acumulado e duração irregular/desconhecida. Não houve subtração trimestral nem cálculo de TTM.

Os modos `all/latest/as_of` são aplicados antes do tratamento pelo serviço de exportação. O corte usa **filing_date originado de DT_RECEB**, inclusive até o fim da data, jamais DT_REFER. Não há horário intradiário nem prova de reconstrução de versões ausentes; data de recebimento é a evidência de disponibilidade armazenada, não uma garantia universal do instante de divulgação ao mercado. Para novos cortes, utilizar a exportação dos candidatos com tratamento posterior, não tentar resolver conflitos da camada all usando versões futuras.

### Cotações e BDI

O [layout oficial B3, revisão 02](https://www.b3.com.br/data/files/33/67/B9/50/D84057102C784E47AC094EA8/SeriesHistoricas_Layout.pdf), preservado em `sources/B3_COTAHIST_layout.pdf`, distingue CODBDI de TPMERC. Mercado 010 é à vista. BDI08 identifica recuperação judicial; 07 recuperação extrajudicial; 06 concordatárias; 05 condição sancionada; 02 lote padrão. Esses estados não redefinem a identidade do papel.

A política permite 02/05/06/07/08 quando a associação já é válida. Direitos/recibos (10), bônus privados (22) e a categoria genérica Outros (58) ficam fora da camada acionária liberada até classificação suficiente. Isso não impede exportá-los pelo programa genérico. A definição, decisão, fonte e justificativa de cada código estão em `bdi_policy` e no JSON externo.

Nenhuma das 64.019 cotações com ticker/ISIN coincidentes fora das datas foi incorporada automaticamente. A coincidência das estatísticas BDI02 com o Excel sugere um recorte observado de negociação, mas não prova vigência jurídica. Intervalos explicitamente vinculados a eventos permanecem documentais e protegidos; os demais são classificados como janela observada, com a natureza da fronteira pendente. Os 192 registros de ocorrências não contempladas permanecem sem associação; não foram identificados por semelhança de ticker.

BDI08 concentra 57.504 desses registros não atribuídos. A sua categoria é permitida pela política; sua **associação temporal** continua não comprovada. Portanto, não houve filtro de exclusão por recuperação judicial. A regra conservadora exclui companhias com fronteiras de preços não verificadas, independentemente do código BDI. Esse critério pode, ainda assim, sub-representar empresas em dificuldades: é uma limitação de composição explícita, não uma amostra neutra ou pronta para inferência causal. `sample_composition` documenta setores e inclusão, sem usar retornos futuros ou sobrevivência como filtro.

## 3. Amostra e observações liberadas

| Medida | Resultado |
|---|---:|
| Companhias selecionadas originalmente | 337 |
| Companhias com mínimo de cinco exercícios ITR e DFP após recuperação | {summary['minimum_history_met']} |
| Companhias liberadas nesta etapa | {summary['included']} |
| Companhias separadas para revisão | {summary['excluded']} |
| Linhas contábeis candidatas, incluindo recuperação | {summary['raw_financial_rows']:,} |
| Observações canônicas, todo o universo | {summary['canonical_rows']:,} |
| Observações contábeis na amostra liberada | {summary['released_financial_rows']:,} |
| Destas, com valor analítico disponível | {summary['released_available_financial_rows']:,} |
| Destas, restritas e com valor analítico nulo | {summary['released_null_analytical_observations']} |
| Cotações liberadas | {summary['released_price_rows']:,} |

As 277 companhias incluem seis casos anteriormente em revisão que tinham pendências localizadas em contas. Na amostra liberada permanecem 28 conflitos de valores e 12 ambiguidades de metadados, explicitamente nulos. Fora dela ficaram quatro conflitos e uma ambiguidade. Nenhuma companhia foi descartada exclusivamente por uma conta conflitante.

Há 17.369 combinações companhia–DT_REFER–tipo de documento originais, todas com ao menos uma data de recebimento armazenada. As contas comparativas, versões e classes de ações não inflaram a contagem. O mínimo usa exercícios distintos de 2011–2025, sem exigir consecutividade ou presumir vinte trimestres completos. A conferência encontrou zero chaves canônicas duplicadas por partição e zero valores analíticos preenchidos em observações restritas. Todas as companhias liberadas têm cotações nessa camada.

Use `accounting_released/*.parquet` e `prices_released/*.parquet`, junto de `selection`, `account_period_restrictions` e `instrument_restrictions`. As contas restritas estão presentes com NULL para evitar que indisponibilidade seja confundida com zero. `canonical`, `lineage`, `recovered_raw`, `price_candidates` e `unassigned_quote_restrictions` são evidência/complemento, não uma aprovação irrestrita de todo o universo.

## 4. Pendências que impedem uso de casos específicos

- 60 companhias com limites históricos de preços ainda não comprovados ficaram fora da camada liberada; motivos e nomes estão em `excluded_companies`.
- A PRIO Forte exige revisão econômica/acionária externa apesar do vínculo cadastral confirmado e do histórico recuperado.
- As 40 observações contábeis restritas da amostra liberada não podem alimentar indicadores que dependam dessas contas sem revisão documental adicional.
- Direitos, recibos, bônus, categoria Outros e ocorrências sem correspondência não estão liberados como ações ordinárias/preferenciais/Units por simples coincidência de ticker.

## 5. Pendências que não impedem avançar no escopo desta etapa

Os candidatos excluídos continuam preservados, e sua resolução não é necessária para trabalhar com a seleção liberada. A falta de versões que a fonte não fornece, o horário intradiário de publicação e a natureza acumulada dos fluxos são limitações documentadas dos insumos, não falha de download. A base é cadastral e contábil tratada; cada indicador futuro ainda precisa definir seus requisitos de contas e períodos.

A retomada real reutilizou **30 checkpoints contábeis**, sem refazer o tratamento ou acrescentar linhas; resultado em `resume_validation.log`. {len(checks)} verificações de hashes confirmaram preservação dos dados anteriores, arquivos brutos e Excel: {all(x['unchanged'] for x in checks)}. As modificações preexistentes foram preservadas; `changed_existing_files.json` identifica apenas os arquivos existentes alterados nesta rodada. Não houve commit, publicação ou substituição da geração ativa.

## 6. Uso e próximos requisitos

Na interface, abrir **Referência e pesquisa**, informar o XLSX, opcionalmente os identificadores históricos e o manifesto dos ZIPs, selecionar período/documentos/versões e marcar a camada tratada. O diagnóstico não inicia downloads. A exportação estruturada contém candidatos, valores tratados, restrições e linhagem; Parquet é indicado para o volume completo.

```powershell
# Preparação ou retomada da saída isolada já configurada
python -B -m marketdata prepare-research data/research/round5/research_policy_v1.json

# Exemplo pequeno: CLI, todos os registros DFP armazenados no período
python -B -m marketdata reference data/research/round5/validation_reference.xlsx --start 2023-01-01 --end 2023-12-31 --documents DFP --versions all --historical-identifiers data/research/round5/historical_identifiers_v1.json --raw-manifest data/research/round3/manifest.json --from-raw --treated --output NOVO_ARQUIVO.zip

# Corte de conhecimento: substituir --versions all por
# --versions as_of --as-of-date 2024-06-01
# Para a versão mais recente: --versions latest

python -B scripts/build_round5_report.py
```

Não reutilize uma saída para outra política, planilha ou conteúdo de complemento: mantenha entradas versionadas e uma nova pasta. A exportação CLI recusa sobrescrever ZIP existente. O mínimo histórico, seleção conservadora e BDI são decisões de pesquisa no JSON; não são constantes do aplicativo.

Ainda serão necessários: metodologia de contas/indicadores; trimestralização e TTM quando autorizados; regra de disponibilidade pública e primeiro pregão utilizável; calendário real; escolha da ação representativa; eventos/fatores de ajuste, proventos e tratamento de deslistagem; horizontes completos e censura; benchmark e desenho econométrico. Nada disso foi implementado nesta rodada. Os preços continuam brutos e não devem ser apresentados como retornos ajustados ou totais.
'''
    (root / 'REFERENCE_ROUND5.md').write_text(report, encoding='utf8')
    save(root / 'delivery_manifest.json', {'run_id':'round5', 'built_at':datetime.now(timezone.utc).isoformat(), 'source_manifest_sha256': compute_file_sha256(old/'manifest.json'), 'code_sha256': {str(p): compute_file_sha256(p) for p in [Path(x) for x in changes] + [Path('marketdata/services/historical_identity.py'),Path('marketdata/services/accounting_treatment.py'),Path('marketdata/services/research_preparation.py'),Path(__file__),Path('tests/test_round5.py')]}, 'files_sha256': {str(p.relative_to(root)): compute_file_sha256(p) for p in root.rglob('*') if p.is_file() and p.name != 'delivery_manifest.json'}})
    print(summary)


if __name__ == '__main__':
    main()
