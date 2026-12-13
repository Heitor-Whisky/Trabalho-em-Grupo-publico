"""Bloco 8, etapa 8.0: controle antes. A formação e a base da v17 refeitas pelo código atual, com as configurações da v17, têm de dar a entrega da v17.

É a âncora da cadeia nova: toda etapa seguinte do Bloco 8 parte de uma formação e de uma base que este controle provou iguais às da v17.
O Bloco 1 (31/10/2026) fez esse controle à mão: a preparação refez os 70 arquivos da base v17 iguais, e a formação ficou dentro de 2,7e-14.

Executar da raiz, em três passos (as rodadas são pesadas: uma por vez, sem testes durante elas):
    python data/audits/bloco8_20261126/controle_antes.py configurar
    python -m marketdata formation C:/motor_execucoes/bloco8_controle/formacao.json
    python -m marketdata prepare-estimation C:/motor_execucoes/bloco8_controle/base.json
    python data/audits/bloco8_20261126/controle_antes.py comparar

configurar: copia formacao_v17.json e prepare_didactic_panel_v17.json para C:/motor_execucoes/bloco8_controle, com os caminhos de `inputs`
tornados absolutos e `output` dentro dessa pasta. Nada mais muda. A base lê a formação da v17, não a refeita: assim cada controle isola um
comando, como no Bloco 1.
comparar: arquivo a arquivo, contra data/audits/formacao_v17_20261030/resultado e data/exports/mestrado_didatico_v17_20261030.
- Parquet: mesmas colunas, tipos e linhas, na mesma ordem. Coluna de ponto flutuante: diferença absoluta até TOLERANCIA_FORMACAO na formação
  e nenhuma na base; NaN e nulo no mesmo lugar. As outras colunas, iguais.
- CSV: a tabela lida como texto, igual. JSON: igual, menos as chaves de execução (VOLATEIS), que dizem onde e quando a rodada correu.
- Arquivo que só a v17 tem: listado, com a razão em SO_NA_V17 (arquivos que a cadeia da v17 acrescentou depois do prepare-estimation).
Saída: controle_antes.json nesta pasta.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
STAGING = Path("C:/motor_execucoes/bloco8_controle")
FORMACAO_V17 = ROOT / "data/audits/formacao_v17_20261030/formacao_v17.json"
BASE_V17 = ROOT / "examples/prepare_didactic_panel_v17.json"
SAIDA_FORMACAO_V17 = ROOT / "data/audits/formacao_v17_20261030/resultado"
SAIDA_BASE_V17 = ROOT / "data/exports/mestrado_didatico_v17_20261030"
TOLERANCIA_FORMACAO = 1e-12  # Bloco 1: até 2,7e-14 contra a v17 com MKL_CBWR=COMPATIBLE
VOLATEIS = {"generated_at", "created_at", "started_at", "finished_at", "config_path", "config", "output", "output_dir", "execution_id",
            "elapsed_seconds", "duration_seconds", "python", "platform", "hostname", "cwd", "code_identity", "code_signature", "run_id"}
SO_NA_V17 = {"LEIA_ME_BASE_DIDATICA_V17.md": "texto da entrega (selo)", "abrir_no_gretl.inp": "passo gretl da cadeia",
             "restricoes_gretl.inp": "passo gretl da cadeia", "base_gretl.csv": "passo gretl da cadeia", "base_gretl.parquet": "passo gretl da cadeia",
             "calendario_gretl.csv": "passo gretl da cadeia", "qualidade": "quality-gate da cadeia"}


def absolutos(valor, pasta):
    if isinstance(valor, str):
        return str((pasta / valor).resolve()).replace("\\", "/")
    if isinstance(valor, list):
        return [absolutos(v, pasta) for v in valor]
    if isinstance(valor, dict):
        return {k: absolutos(v, pasta) for k, v in valor.items()}
    return valor


def configurar():
    if STAGING.exists():
        raise SystemExit(f"{STAGING} já existe: o controle começa numa pasta vazia")
    STAGING.mkdir(parents=True)
    formacao = json.loads(FORMACAO_V17.read_text("utf8"))
    formacao["inputs"] = absolutos(formacao["inputs"], FORMACAO_V17.parent)
    formacao["output"] = str(STAGING / "formacao").replace("\\", "/")
    base = json.loads(BASE_V17.read_text("utf8"))
    base["inputs"] = absolutos(base["inputs"], BASE_V17.parent)
    base["output"] = str(STAGING / "base").replace("\\", "/")
    faltam = [p for cfg in (formacao, base) for p in _caminhos(cfg["inputs"]) if not Path(p).exists()]
    if faltam:
        raise SystemExit(f"insumos ausentes: {faltam}")
    (STAGING / "formacao.json").write_text(json.dumps(formacao, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    (STAGING / "base.json").write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"formacao": str(STAGING / "formacao.json"), "base": str(STAGING / "base.json")}, ensure_ascii=False, indent=1))


def _caminhos(valor):
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, list):
        for v in valor:
            yield from _caminhos(v)
    elif isinstance(valor, dict):
        for v in valor.values():
            yield from _caminhos(v)


def _sem_volateis(valor):
    if isinstance(valor, dict):
        return {k: _sem_volateis(v) for k, v in valor.items() if k not in VOLATEIS}
    if isinstance(valor, list):
        return [_sem_volateis(v) for v in valor]
    return valor


def _parquet(a, b, tolerancia):
    fa, fb = pl.read_parquet(a), pl.read_parquet(b)
    if fa.schema != fb.schema:
        return {"igual": False, "motivo": "esquema", "so_v17": sorted(set(fa.columns) - set(fb.columns)), "so_novo": sorted(set(fb.columns) - set(fa.columns))}
    if fa.height != fb.height:
        return {"igual": False, "motivo": "linhas", "v17": fa.height, "novo": fb.height}
    maior, colunas = 0.0, []
    for c in fa.columns:
        sa, sb = fa[c], fb[c]
        if sa.dtype in (pl.Float32, pl.Float64):
            nulos = (sa.is_null() != sb.is_null()) | (sa.is_nan().fill_null(False) != sb.is_nan().fill_null(False))
            d = (sa - sb).abs().fill_nan(0.0).fill_null(0.0).max() or 0.0
            if nulos.any() or d > tolerancia:
                colunas.append(c)
            maior = max(maior, d)
        elif not sa.equals(sb):
            colunas.append(c)
    return {"igual": not colunas, "maior_diferenca": maior, **({"colunas": colunas} if colunas else {})}


def _arquivo(a, b, tolerancia):
    if a.suffix == ".parquet":
        return _parquet(a, b, tolerancia)
    if a.suffix == ".csv":
        fa, fb = pl.read_csv(a, infer_schema_length=0), pl.read_csv(b, infer_schema_length=0)
        return {"igual": fa.equals(fb)}
    if a.suffix == ".json":
        ja, jb = (_sem_volateis(json.loads(p.read_text("utf8"))) for p in (a, b))
        if a.name == "config_used.json":  # a configuração do controle só difere nos caminhos, que configurar tornou absolutos
            ja, jb = ({k: v for k, v in j.items() if k != "inputs"} for j in (ja, jb))
        return {"igual": ja == jb, **({} if ja == jb else {"chaves": sorted(k for k in set(ja) | set(jb) if ja.get(k) != jb.get(k))} if isinstance(ja, dict) else {})}
    return {"igual": a.read_bytes() == b.read_bytes()}


def _pasta(v17, novo, tolerancia):
    nomes_v17 = {p.name for p in v17.iterdir()}
    nomes_novo = {p.name for p in novo.iterdir()}
    arquivos = {n: _arquivo(v17 / n, novo / n, tolerancia) for n in sorted(nomes_v17 & nomes_novo) if (v17 / n).is_file()}
    so_v17 = {n: SO_NA_V17.get(n, "sem razão") for n in sorted(nomes_v17 - nomes_novo)}
    return {"arquivos": arquivos, "so_na_v17": so_v17, "so_no_novo": sorted(nomes_novo - nomes_v17),
            "aprovado": all(r["igual"] for r in arquivos.values()) and "sem razão" not in so_v17.values() and not (nomes_novo - nomes_v17)}


def _mesmo_conjunto(a, b):
    fa, fb = pl.read_csv(a, infer_schema_length=0), pl.read_csv(b, infer_schema_length=0)
    return fa.columns == fb.columns and fa.sort(fa.columns).equals(fb.sort(fb.columns))


def _snapshots_mesmo_arquivo(a, b):
    """As colunas *_snapshot guardam o caminho do arquivo de preço. As capturas do Yahoo vêm relativas à raiz e são iguais nos dois lados; os insumos
    que a configuração nomeia vêm como ela os escreveu: relativos à pasta da configuração na v17, absolutos no controle. Cada valor tem de ser igual
    ou, resolvido, o mesmo arquivo."""
    fa, fb = pl.read_parquet(a), pl.read_parquet(b)
    resto = [c for c in fa.columns if not c.endswith("_snapshot")]
    if not fa.select(resto).equals(fb.select(resto)):
        return False
    pasta = FORMACAO_V17.parent
    for c in (c for c in fa.columns if c.endswith("_snapshot")):
        for va, vb in set(zip(fa[c].to_list(), fb[c].to_list())):
            if va != vb and (va is None or vb is None or (pasta / va).resolve() != Path(vb).resolve()):
                return False
    return True


def _vif_ultimo_digito(a, b):
    fa, fb = pl.read_parquet(a), pl.read_parquet(b)
    resto = [c for c in fa.columns if c != "vif"]
    return fa.select(resto).equals(fb.select(resto)) and (((fa["vif"] - fb["vif"]).abs() / fa["vif"].abs()).max() or 0.0) <= 1e-15


def _vif_csv(a, b):
    fa, fb = pl.read_csv(a), pl.read_csv(b)
    resto = [c for c in fa.columns if c != "vif"]
    return fa.select(resto).equals(fb.select(resto)) and (((fa["vif"] - fb["vif"]).abs() / fa["vif"].abs()).max() or 0.0) <= 1e-15


def _manifesto_chaves(permitidas):
    return lambda a, b: set(_arquivo(a, b, 0.0).get("chaves", [])) <= permitidas


# Lista fechada: cada diferença aceita tem a causa e a conferência da propriedade exata que a causa explica. Conferido em 26/11/2026.
CAUSAS = {
    ("formacao", "por_data.csv"): ("ordem das linhas: o Bloco 1 (82235d72) fez por_data.csv sair ordenado depois da junção; a v17 saiu desordenada", _mesmo_conjunto),
    ("formacao", "retornos_formacao.parquet"): ("entry_snapshot e exit_snapshot guardam o caminho do arquivo de preço; o controle usa caminhos absolutos", _snapshots_mesmo_arquivo),
    ("formacao", "manifest.json"): ("code: a identidade do código mudou no Bloco 1 (fecho de imports)", _manifesto_chaves({"code"})),
    ("base", "colinearidade.parquet"): ("vif no último dígito (até 1e-15 relativo): diagnóstico, fora da amostra e da estimação", _vif_ultimo_digito),
    ("base", "colinearidade.csv"): ("vif no último dígito, o mesmo de colinearidade.parquet", _vif_csv),
    ("base", "manifest.json"): ("identidade do código, sha da configuração (caminhos absolutos) e sha das saídas, que muda com o vif",
                                _manifesto_chaves({"code_sha256", "configuration_sha256", "outputs", "signature"})),
}


def comparar():
    pastas = {"formacao": (SAIDA_FORMACAO_V17, STAGING / "formacao", TOLERANCIA_FORMACAO), "base": (SAIDA_BASE_V17, STAGING / "base", 0.0)}
    resultado = {etapa: _pasta(*args) for etapa, args in pastas.items()}
    for etapa, (v17, novo, _) in pastas.items():
        for nome, r in resultado[etapa]["arquivos"].items():
            if not r["igual"] and (etapa, nome) in CAUSAS:
                causa, conferir = CAUSAS[(etapa, nome)]
                r["causa"], r["causa_conferida"] = causa, bool(conferir(v17 / nome, novo / nome))
        resultado[etapa]["aprovado"] = (all(r["igual"] or r.get("causa_conferida") for r in resultado[etapa]["arquivos"].values())
                                        and "sem razão" not in resultado[etapa]["so_na_v17"].values() and not resultado[etapa]["so_no_novo"])
    resultado["aprovado"] = resultado["formacao"]["aprovado"] and resultado["base"]["aprovado"]
    (O / "controle_antes.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    falhas = {etapa: {n: r for n, r in resultado[etapa]["arquivos"].items() if not r["igual"] and not r.get("causa_conferida")} for etapa in ("formacao", "base")}
    print(json.dumps({"aprovado": resultado["aprovado"], "falhas": falhas,
                      "so_na_v17": {e: resultado[e]["so_na_v17"] for e in ("formacao", "base")}}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"configurar": configurar, "comparar": comparar}[sys.argv[1]]()
