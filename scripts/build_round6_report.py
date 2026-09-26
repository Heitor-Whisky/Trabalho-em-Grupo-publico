"""Summarize completed round6 artifacts and seal a delivery manifest."""
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import polars as pl
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from marketdata.services.quarterly_research import dump, save_table
from marketdata.utils.files import compute_file_sha256

R = Path("data/research/round6")


def main():
    stats = json.loads((R / "validation_summary.json").read_text(encoding="utf8"))
    pilot = json.loads((R / "pilot_validation.json").read_text(encoding="utf8"))
    m = json.loads((R / "manifest.json").read_text(encoding="utf8"))
    f = pl.read_parquet(R / "full_fundamentals.parquet")
    a = pl.read_parquet(R / "candidate_accounts.parquet")
    by_id = {r["canonical_id"]: r for r in a.select("canonical_id", "analytic_value", "scale").to_dicts()}
    def evaluate(tree):
        if tree.get("method") == "reported":
            return by_id[tree["equivalent_candidates"][0]]["analytic_value"]
        return sum((evaluate(t) * w for t, w in zip(tree["inputs"], tree["weights"])), Decimal(0))
    comparisons = []
    for r in f.filter(pl.col("variable").str.ends_with("_quarter") & pl.col("reasons").list.contains("direct_derived_disagreement")).to_dicts():
        tree = json.loads(r["calculation_json"])
        if tree.get("method") != "comparison_failed":
            continue
        direct, derived = (evaluate(t) for t in tree["inputs"])
        comparisons.append({"company_id": r["company_id"], "reference_date": r["reference_date"], "knowledge_date": r["knowledge_date"], "variable": r["variable"],
                            "reported_brl": str(direct), "derived_brl": str(derived), "difference_brl": str(direct-derived),
                            "absolute_difference_up_to_1000_brl": abs(direct-derived) <= 1000, "decision": "NULL; no arbitrary winner", "components": r["canonical_components"]})
    diff = pl.DataFrame(comparisons, infer_schema_length=None)
    save_table(R / "direct_derived_disagreements.parquet", diff)
    diff.drop("components").write_csv(R / "direct_derived_disagreements.csv")

    original = json.loads(Path("data/research/round3/manifest.json").read_text(encoding="utf8"))
    raw_checks = []
    for v in original["files"].values():
        h = compute_file_sha256(Path(v["path"]))
        raw_checks.append({"path": v["path"], "expected_sha256": v["sha256"], "actual_sha256": h, "unchanged": h == v["sha256"]})
    assert all(r["unchanged"] for r in raw_checks)
    revised = Path("Base_Referencia_B3_CVM_2011_2025_revisada.xlsx")
    h = compute_file_sha256(revised)
    raw_checks.append({"path": str(revised), "expected_sha256": original["parameters"]["reference_sha256"], "actual_sha256": h, "unchanged": h == original["parameters"]["reference_sha256"]})
    reference_matches = raw_checks[-1]["unchanged"]
    dump(R / "raw_and_reference_preservation.json", raw_checks)
    old_excel = Path("Base_Referencia_B3_CVM_2011_2025.xlsx")
    dump(R / "original_excel_fingerprint.json", {"path": str(old_excel), "sha256": compute_file_sha256(old_excel), "note": "read-only fingerprint; original workbook not used or modified"})
    d = pl.read_parquet(R / "documents.parquet")
    d.with_columns(pl.col("reference_date").str.slice(0,4).alias("reference_year"),
                   pl.lit("receipt_date_from_CVM_metadata; not_intraday").alias("availability_evidence"),
                   pl.lit("economic_starts/ends preserved; fiscal calendar not assumed from filename").alias("fiscal_period_basis")).write_parquet(R / "document_availability.parquet")
    counts = pl.read_csv(R / "full_coverage_indicator.csv")
    wanted = ["revenue_quarter", "revenue_ttm", "ebit_quarter", "ebit_ttm", "net_income_total_quarter", "net_income_total_ttm", "net_income_owners_quarter", "net_income_owners_ttm", "cfo_quarter", "cfo_ttm", "assets", "equity_total", "ebit_margin_ttm", "net_margin_ttm", "revenue_ttm_yoy", "roa_ttm", "asset_turnover_ttm", "roe_total_ttm", "cfo_assets_ttm"]
    coverage_md = "\n".join(f"| {r['variable']} | {r['companies_available']} | {r['available']:,} |" for name in wanted for r in counts.filter(pl.col("variable") == name).to_dicts())
    reasons = f.filter(pl.col("value").is_null()).explode("reasons").group_by("reasons").len().sort("len", descending=True)
    reasons_md = "\n".join(f"| {r['reasons']} | {r['len']:,} |" for r in reasons.to_dicts())
    core = f.filter(pl.col("variable").is_in(wanted))
    available_periods = core.filter(pl.col("value").is_not_null()).select("company_id", "reference_date").unique().height
    stats.update(available_company_periods=available_periods, directly_reported_derived_disagreements=diff.height,
                 disagreements_up_to_1000_brl=diff["absolute_difference_up_to_1000_brl"].sum(),
                 raw_and_revised_reference_hash_checks=len(raw_checks), tests_passed=72,
                 current_revised_excel_matches_frozen_reference=reference_matches,
                 companies_without_core=277-stats["companies_with_any_core_value"])
    dump(R / "delivery_summary.json", stats)
    negative = core.filter(pl.col("value") < 0).group_by("variable").len().sort("variable")
    negative.write_csv(R / "negative_values_preserved.csv")
    report = f"""# Sexta rodada — fundamentos em corte de conhecimento e viabilidade de ajustes

## Conclusão

A rodada está concluída no escopo de fundamentos e diagnóstico: **{stats['company_period_observations']:,} observações companhia–período**, provenientes de {stats['companies_input']} companhias, com cobertura variável. **{stats['companies_with_any_core_value']} companhias** e **{available_periods:,} períodos** possuem ao menos um valor do núcleo disponível. As outras {stats['companies_without_core']} permanecem identificadas nas saídas com restrições, sem fallback silencioso para individual. Não foram reabertas as 60 excluídas da rodada 5.

As 27.618.837 linhas contábeis de origem não são observações estatísticas. A saída longa possui {stats['variable_rows']:,} células de variáveis (inclui auxiliares históricos/denominadores), ligadas às {stats['company_period_observations']:,} divulgações escolhidas. As 828.062 cotações brutas permanecem na rodada 5, sem ajuste ou retorno calculado.

Após a interrupção relatada, todos os 277 checkpoints foram conferidos por hash, sem arquivos parciais. As validações remanescentes foram concluídas. A retomada final reutilizou **{m['full']['reused_partitions']} partições**, sem append nem duplicação. Não houve instalação, commit, publicação ou substituição da geração ativa.

## Implementação e metodologia

- `marketdata/analytics/knowledge_quarters.py`: motor genérico de períodos exatos, seleção de documentos conhecidos, comparação reportado/derivado, TTM, compatibilidade de regime/conta/descrição/moeda/escala/método DFC e restrições herdadas.
- `marketdata/services/quarterly_research.py`: execução configurável por companhia, cache e checkpoints com hashes de entradas/código/dicionário, tabelas de cobertura e árvore de cálculo.
- `tests/test_knowledge_quarters.py`: 22 testes novos. Scripts de validação, sondagem de fontes e relatório ficam em `scripts/*round6*.py`.
- `indicator_dictionary_v1.json`, `research_config_v1.json` e `accounting_breaks_v1.json`: decisões exclusivas desta pesquisa. Nenhuma companhia ou ticker está fixado no motor produtivo. Os fluxos anteriores, incluindo all/latest/as_of, foram preservados.

Regime consolidado, contas exatas com descrição validada. DRE 3.01 receita; 3.05 resultado antes do financeiro/tributos (EBIT adotado); 3.11 lucro consolidado total; 3.11.01 atribuível aos controladores. DFC 6.01 é FCO, mantendo métodos distintos. BPA 1 é ativo e BPP 2.03 é patrimônio consolidado. ROE usa **lucro total e patrimônio total**, não mistura lucro dos controladores com patrimônio que inclui não controladores.

Estoque não é subtraído. Fluxos usam trimestre exato ou acumulados compatíveis; Q4 deriva anual menos nove meses. Documentos anuais sem duração regular de 12 meses são sinalizados. A implementação produz trimestres de calendário; não força alinhamento de exercícios irregulares. O TTM implementado soma quatro trimestres conhecidos no corte, sem anualização, sem completar lacunas e sem a fórmula alternativa anual+YTD. A alternativa é dispensável nesta rodada e não foi usada como preenchimento.

Margens exigem receita positiva. Crescimento exige receita TTM anterior positiva. ROA/giro/FCO usam média entre ativos atuais e doze meses antes; ROE usa patrimônio total médio equivalente. Ambos os extremos precisam ser positivos, regra conservadora explícita. Numeradores negativos e zeros reportados permanecem; NULL não vira zero. Não há winsorização, imputação ou exclusão por extremos. Razões com módulo superior a 10 recebem somente flag de revisão.

O [CPC 21, item 20](https://www.cpc.org.br/Arquivos/Documentos/288_CPC21_R1.pdf) distingue posições, períodos correntes e acumulados. As razões são convenções da pesquisa, não indicadores certificados pela CVM. A definição de EBIT adotada e as propostas não implementadas estão em `ADVANCED_INDICATORS.md`.

## Disponibilidade temporal

Foram preservados **{stats['stored_documents']:,} documentos**, mas há **zero** combinações companhia–referência–tipo com mais de uma versão no acervo atual. O suporte a versões funciona e foi testado sinteticamente; não foi inventado um teste real de duas versões inexistentes.

Das observações escolhidas, **{stats['first_delivery_missing_observations']:,}** usam versão posterior à primeira e sua própria data de recebimento. Por exemplo, Petrobras DFP 2023 usa versão 2, recebida em **25/03/2024**, sem antecipar para uma primeira entrega ausente. Os demais {stats['company_period_observations']-stats['first_delivery_missing_observations']:,} registros escolhidos têm versão 1. Isso permite uma reconstrução parcial de disponibilidade, não um arquivo completo de vintages.

Há {stats['same_day_multiple_documents_observations']} observações com mais de um documento da companhia na mesma data de recebimento; a resolução é diária e está sinalizada. Cinco períodos possuem ITR e DFP: não geram duas observações. Empates entre tipos no primeiro dia, sem ordenação verificável, ficam restritos. Foram encontrados {stats['missing_original_periods_between_bounds']} trimestres sem documento original entre os extremos observados; não foram confundidos com falha de download nem preenchidos.

O valor corrente fica vinculado ao documento escolhido. Componentes históricos podem usar comparativos já disponíveis no corte atual. `historical_series_comparison.parquet` diferencia estes últimos da série conhecida na divulgação original e informa se aquela divulgação já era conhecida. Crescimento usa a série disponível no corte atual. A validação de **{stats['lineage_edges']:,} vínculos de transformação** encontrou **zero componentes com data futura ou ausente**.

## Cobertura efetiva

Denominador: {stats['company_period_observations']:,} observações possíveis por variável; contagem de companhias significa pelo menos uma observação disponível, não série completa.

| Variável | Companhias com valor | Observações disponíveis |
|---|---:|---:|
{coverage_md}

Detalhes por ano e companhia em `full_coverage_year.csv` e `full_coverage_company.csv`; nomes das companhias sem núcleo em `companies_without_initial_core.csv`. Não se trata de nova exclusão definitiva de companhias: restrições são por variável/período.

## Validações reais e sintéticas

Piloto: Petrobras, WEG, Odontoprev e Hapvida. **{pilot['original_csv_rows_checked']} linhas dos CSVs originais** foram verificadas por CNPJ/CVM, conta, período, versão, valor e escala. **{pilot['independent_calculations_checked']} cálculos** foram recalculados independentemente a partir desses CSVs, todos coincidentes, incluindo trimestres, Q4, TTM, crescimento e razões. Arquivos `pilot_original_csv_checks` e `pilot_independent_calculations` apresentam cada evidência.

Petrobras 2023: receita trimestral em reais 139.068.000.000; 113.840.000.000; 124.828.000.000; 134.258.000.000. O TTM no fechamento é 511.994.000.000. FCO usa diferenças acumuladas; balanço usa posições. Hapvida 2023 inclui prejuízos trimestrais preservados. Odontoprev 2023 contém conflito da conta EBIT: o valor fica indisponível e a restrição alcança TTM/margem dependentes. As contas individuais existem na origem do piloto, mas não alimentam os resultados consolidados.

Lacunas de início da janela produzem TTM indisponível. A tabela de lacunas originais também registra ausências internas. O teste real de múltiplas versões não era possível: há somente uma versão armazenada por documento/período. O corte diante de reapresentações futuras, ausência de conta em versão posterior, métodos DFC incompatíveis, anual curto e conflitos foram exercitados com fixtures sintéticas.

**72 testes aprovados** na regressão direcionada, sem novas dependências (`tests_final.txt`). Uma tentativa inicial teve 13 erros de permissão na criação do diretório temporário padrão; ao usar diretório isolado dentro do workspace, todos passaram. Não eram falhas contábeis. A retomada real reutilizou 277 checkpoints.

## Restrições relevantes

Existem **{diff.height:,} divergências diretas** entre trimestre reportado e diferença de acumulados; {stats['disagreements_up_to_1000_brl']:,} têm diferença absoluta até R$1.000. A tolerância desta execução é R$0,01, externa e explícita. Diferenças pequenas podem envolver arredondamento, mas não foram automaticamente resolvidas; diferenças grandes também ocorrem. `direct_derived_disagreements` preserva ambos os valores e origens. O efeito se propaga aos TTM/razões, reduzindo a cobertura de forma conservadora.

O arquivo de quebras contém 35 pares companhia–evento oriundos da curadoria já existente. A data B3 é usada **como limite conservador de revisão**, não como nova data comprovada de efeito contábil. Componentes que atravessam o limite ficam indisponíveis; não há junção de entidades nem alteração de identidade jurídica. Não houve descoberta automática ou uso de dados posteriores para corrigir valores antigos. A restrição retrospectiva de curadoria pode alterar a composição da amostra e deve ser documentada na pesquisa.

| Motivo | Células afetadas, incluindo auxiliares |
|---|---:|
{reasons_md}

Motivos se sobrepõem; não somar como observações distintas. As restrições originais de contas permanecem intactas na rodada 5; somente as necessárias ao núcleo propagam para esta saída. Ausência de consolidado, calendário irregular, denominadores e lacunas não condenam automaticamente outras variáveis da companhia.

## Ajustes e próximos requisitos

O piloto público comprovou documentos de WEG (desdobramento), Petrobras (dinheiro) e Vale (conversão de instrumento encerrado). Foram sete arquivos oficiais baixados e três consultas JSON B3 com resposta vazia. Há eventos encontrados para três companhias, mas cobertura 2011–2025 insuficiente para as três; 274 não foram consultadas. Ausência de consulta/registro não prova ausência de evento. `ADJUSTMENT_SOURCES.md` detalha campos, profundidade, acesso, limitações e alternativas, com evidências e hashes.

Não há base de eventos completa, calendário operacional, classe representativa selecionada, benchmark ingerido ou motor integral de direitos/frações/deslistagem. Por isso, **não foram calculados retornos ajustados nem regressões**. {stats['observations_receipt_after_2025']} observações têm recebimento posterior a 2025; a cotação atual não cobre sua entrada. `FUTURE_RETURNS.md` especifica primeiro pregão posterior, liquidez passada, horizontes, benchmark e censura. Para o último recebimento, a extensão de 12 meses alcança agosto de 2027 e ainda não está completa no calendário desta execução.

## Artefatos e reprodução

- `document_availability.parquet`, `observations`: documentos e divulgações escolhidas.
- `quarterly_fundamentals.parquet`, `ttm_and_indicators.parquet`, `full_fundamentals.parquet`: dados longos; NULL tem status e razões.
- `transformation_lineage.parquet`, `component_origins.parquet`: fórmulas/componentes até todas as linhas de CSV, inclusive repetições canônicas.
- `full_restrictions.parquet`, `direct_derived_disagreements`, `missing_original_periods`: limites por conta/variável/período.
- `full_coverage_*`, `companies_variable_coverage`: cobertura, sem confundir células com divulgações.
- `advanced_component_candidates`, `ADVANCED_INDICATORS.md`: propostas de ROIC/EBITDA/dívida/Capex/FCF, sem valores aproximados.
- `adjustment_source_coverage`, `adjustment_pilot_*`, `sources`: diagnóstico real de eventos.
- `manifest.json`, `delivery_manifest.json`: parâmetros, hashes e execução retomável.

```powershell
# Processar/retomar somente a camada tratada local, sem downloads
& C:/Users/hcarr/anaconda3/python.exe -B -m marketdata.services.quarterly_research data/research/round6/research_config_v1.json
# Piloto restrito
& C:/Users/hcarr/anaconda3/python.exe -B -m marketdata.services.quarterly_research data/research/round6/research_config_v1.json --companies BR_CVM_009512 BR_CVM_020125 BR_CVM_005410 BR_CVM_024392
& C:/Users/hcarr/anaconda3/python.exe -B scripts/validate_round6_pilot.py
# Atualizar tabelas de diagnóstico e relatório após a execução integral
& C:/Users/hcarr/anaconda3/python.exe -B scripts/finish_round6.py
& C:/Users/hcarr/anaconda3/python.exe -B scripts/build_round6_report.py
```

`scripts/probe_round6_sources.py` repete apenas as dez consultas pontuais do diagnóstico quando desejado; não é necessário para retomar os fundamentos. Uso genérico em `docs/QUARTERLY_RESEARCH.md`.

## Preservação e encerramento

Conferidos por hash **{stats['round5_files_verified_unchanged']} arquivos da rodada 5** e **{len(raw_checks)-1} arquivos brutos**, todos coincidentes com os manifestos anteriores. A comparação do Excel revisado atual com o hash da referência congelada resultou **{reference_matches}**. O atual é `4e3e0b48c71b2bd55a8ed238a310d86828a6364a1aaba054d7d34c0aa671abf9`, enquanto os snapshots das rodadas anteriores registram `32f88c3d3bc7988267285e99d9838c47d0ef0c4c23ac2fadacd20e1283f25919`. A causa dessa diferença de bytes não foi determinada; não é, por si só, comprovação de mudança de conteúdo. Esta rodada não escreveu nos Excel e **não consumiu o arquivo atual como nova seleção**: usou exclusivamente as tabelas congeladas da rodada 5, com integridade verificada. Uma futura importação do Excel atual deve tratar esse fingerprint como versão distinta e conferir suas diferenças antes de misturar referências. O Excel original também tem fingerprint separado.

Mudanças preexistentes não foram revertidas. O relatório de cobertura não equivale a uma certificação geral dos emissores nem elimina limitações das fontes; entrega insumos utilizáveis com restrições explícitas. A próxima etapa é aprovar as convenções e obter cobertura auditável de eventos/proventos, sem reabrir nesta rodada os casos excluídos.
"""
    (R / "REFERENCE_ROUND6.md").write_text(report, encoding="utf8")
    status = subprocess.check_output(["git", "status", "--short"], text=True)
    (R / "git_final.txt").write_text(status, encoding="utf8")
    code_paths = [Path("marketdata/analytics/knowledge_quarters.py"), Path("marketdata/services/quarterly_research.py"), Path("tests/test_knowledge_quarters.py"), *Path("scripts").glob("*round6*.py")]
    delivery = {"run_id": "round6", "completed_at": datetime.now(timezone.utc).isoformat(), "code_sha256": {str(p): compute_file_sha256(p) for p in code_paths},
                "inputs": m["inputs"], "raw_source_sha256": {c["path"]: c["actual_sha256"] for c in raw_checks}, "summary": stats,
                "files_sha256": {str(p.relative_to(R)): compute_file_sha256(p) for p in sorted(R.rglob("*")) if p.is_file() and p.name != "delivery_manifest.json"}}
    dump(R / "delivery_manifest.json", delivery)
    print(json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()
