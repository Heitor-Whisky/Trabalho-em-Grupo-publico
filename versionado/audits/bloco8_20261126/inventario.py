"""Bloco 8, etapa 8.0: inventário dos insumos da formação e da base v17. Diz, para cada insumo, de onde veio e o que o Bloco 8 faz com ele.

Executar da raiz: python data/audits/bloco8_20261126/inventario.py
Lê formacao_v17.json e prepare_didactic_panel_v17.json (só o bloco `inputs`) e o histórico do git (o commit que acrescentou cada arquivo).
Não lê nenhum dado.

Classes (o que o Bloco 8 faz):
- renovavel: fonte de fora, baixada em safra datada (8.2);
- derivado: construído das fontes por receita (8.1, e a capitalização em 8.3);
- curado: camada de decisões do pesquisador, congelada por chave; vale nas linhas antigas, e as linhas novas saem pendentes de curadoria;
- trilha: calculado da trilha contábil (painel, linhagem); refeito sobre o painel vivo (8.6);
- entrega: saída de um passo anterior da própria cadeia (o painel, a formação);
- anterior: entrega da versão anterior, lida para comparar.
Saídas: inventario_mercado.json nesta pasta.
"""
import json
import subprocess
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CONFIGS = {"formacao": ROOT / "data/audits/formacao_v17_20261030/formacao_v17.json", "base": ROOT / "examples/prepare_didactic_panel_v17.json"}

# (classe, produtor, nota). O produtor é o script que gerou o arquivo, ou "externo" quando veio de fora do repositório.
CLASSES = {
    ("formacao", "panel"): ("entrega", "release-panel v17", "No Bloco 8: o painel PIT do release vivo."),
    ("formacao", "prices"): ("derivado", "data/research/precos_yahoo_v12_20261017/consolidar.py (commit 362da319)",
                             "Yahoo diário de 360 símbolos, de 2010-01-04 a 2026-10-01. Fonte renovável: o gráfico do Yahoo por símbolo (sources/yahoo.py)."),
    ("formacao", "sources"): ("derivado", "data/research/precos_yahoo_v12_20261017/consolidar.py", "Fonte de cada símbolo dos preços."),
    ("formacao", "candidates"): ("derivado", "candidatos v14 + RUMO3 (preparar_insumos_formacao_v16.py); v14 vem de preparar_candidatos_v12.py com as correções da v13 e da v14",
                                 "Papéis, classes, janelas de validade e antecessores. Renovação: janelas abertas até o corte novo, papéis novos (BRST3 da 027693, ATMP3, CYRE4)."),
    ("formacao", "supplementary_prices"): ("derivado", "séries B3 da formação v14 + 10 símbolos da v15 + RUMO3 da v16",
                                           "Retorno total da B3 (COTAHIST + proventos) dos papéis sem Yahoo ou com Yahoo trocado. Construtor: services/b3_total_return.py."),
    ("formacao", "risk_free"): ("renovavel", "fontes cdi (BCB SGS 12)", "CDI diário até 2026-10-01."),
    ("formacao", "liquidity_volumes"): ("derivado", "volumes v14 + RUMO3 (preparar_insumos_formacao_v16.py)", "Volume financeiro diário da liquidez, da COTAHIST."),
    ("formacao", "liquidity_successions"): ("curado", "gerar_listas_formacao_v17.py", "Sucessões de liquidez (11 da v12.1 + 5 da v17), decisão por documento."),
    ("formacao", "return_corrections"): ("curado", "gerar_listas_formacao_v17.py", "Correções de retorno (330 da v12.1 + 7 da v17), por (companhia, formação)."),
    ("formacao", "market_factors"): ("renovavel", "fontes nefin", "Fatores NEFIN até 2026-09-08."),
    ("formacao", "market_capitalization"): ("derivado", "externo: projeto irmão FF3 v2.23 (commit beaf48e3), corrigido em v12.3, v15, v15.3 e v17 (corrigir.py)",
                                            "Valor de mercado documental. Decisão de 26/11/2026: construída neste repositório pela mesma regra (8.3); as correções curadas continuam."),
    ("formacao", "signal_reference_series"): ("derivado", "construir.py de cada pasta serie_b3_* (v15 refez três origens com os eventos documentados)",
                                              "Séries B3 de referência dos sinais (momento, beta, correções de evento)."),
    ("base", "panel"): ("entrega", "formation", "Painel da formação."),
    ("base", "returns"): ("entrega", "formation", "Retornos da formação."),
    ("base", "fallback_panel"): ("entrega", "formation", "Demonstrações anteriores da formação."),
    ("base", "scale_panel"): ("entrega", "release-panel v17", "Painel contábil, para a escala."),
    ("base", "lineage"): ("trilha", "data/audits/didatico_v17_20261030/preparar_metadados_v17.py", "Linhagem das regressoras pela trilha PIT."),
    ("base", "universe"): ("curado", "data/research/round19 (v16)", "Universo de companhias. A atualização viva usa round20 (com a 027693)."),
    ("base", "registry"): ("curado", "data/research/round19 (v16)", "Planilha de referência das companhias. A atualização viva usa round20."),
    ("base", "previous_sample"): ("anterior", "base v16.2", "Amostra anterior, para as contagens de mudança."),
    ("base", "window_alerts"): ("curado", "formação v12.1", "Alertas de janela de retorno."),
    ("base", "documents"): ("trilha", "data/audits/v16_20261028", "Documentos da CVM do painel. A atualização viva tem documentos.parquet por release."),
    ("base", "comparability_alerts"): ("curado", "gerar_alertas_comparabilidade_v17.py", "483 alertas da v16 + 30 da v17."),
    ("base", "value_corrections"): ("curado", "gerar_correcoes_valor_v17.py", "Correções de valor (FCO em três níveis, giro)."),
    ("base", "row_flags"): ("curado", "montar_marcas_v17.py", "Marcas por linha: camadas curadas e, dentro delas, a marca de TTM da trilha (ttm_rotas_divergentes), que é refeita."),
    ("base", "fca_archives"): ("renovavel", "ZIPs do FCA guardados (revisao_v11_1)", "FCA por ano; a safra da CVM traz o FCA do ano."),
    ("base", "v9_window_alerts"): ("curado", "didatico_v12_1", "Alertas das janelas testadas por provento."),
    ("base", "v9_returns"): ("curado", "didatico_v12_1", "Retornos das janelas testadas por provento."),
    ("base", "e10_reconstructions"): ("curado", "revisao_v11 (E10)", "Reconstruções de subscrição de direitos."),
    ("base", "scope_equivalence"): ("trilha", "equivalencia_escopo_b3_v17.py", "Regra B3 de equivalência de escopo, teste sobre a trilha PIT."),
}


def _caminhos(valor):
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, list):
        for v in valor:
            yield from _caminhos(v)


def _commit(path: Path):
    rel = path.relative_to(ROOT).as_posix()
    out = subprocess.run(["git", "log", "--diff-filter=A", "--format=%h %ad %s", "--date=short", "--", rel], capture_output=True, text=True,
                         encoding="utf8", cwd=ROOT).stdout.strip().splitlines()
    tracked = bool(subprocess.run(["git", "ls-files", "--", rel], capture_output=True, text=True, encoding="utf8", cwd=ROOT).stdout.strip())
    return (out[-1] if out else None), tracked


def main():
    linhas, sem_classe = [], []
    for etapa, cfg_path in CONFIGS.items():
        cfg = json.loads(cfg_path.read_text("utf8"))
        for chave, valor in cfg["inputs"].items():
            if (etapa, chave) not in CLASSES:
                sem_classe.append(f"{etapa}.{chave}")
                continue
            classe, produtor, nota = CLASSES[(etapa, chave)]
            for caminho in _caminhos(valor):
                path = (cfg_path.parent / caminho).resolve()
                commit, versionado = _commit(path) if path.exists() else (None, False)
                linhas.append({"etapa": etapa, "chave": chave, "arquivo": path.relative_to(ROOT).as_posix(), "existe": path.exists(),
                               "versionado": versionado, "acrescentado_em": commit, "classe": classe, "produtor": produtor, "nota": nota})
    if sem_classe:
        raise SystemExit(f"insumo sem classe no inventário: {sem_classe}")
    faltam = [r["arquivo"] for r in linhas if not r["existe"]]
    resumo = {c: sum(1 for r in linhas if r["classe"] == c) for c in sorted({r["classe"] for r in linhas})}
    saida = {"descricao": __doc__.split("\n")[0], "resumo_por_classe": resumo, "ausentes": faltam, "insumos": linhas}
    (O / "inventario_mercado.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({"insumos": len(linhas), "por_classe": resumo, "ausentes": faltam}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
