"""Passo 7a: refaz as formações A e B da capunica numa pasta nova (C:/motor_execucoes/vivo_capunica_refeita/formacao) e prova que são as da capunica.

O mecanismo, em português simples. A cadeia da base compara a formação nova (painel da rodada4) com a da capunica, arquivo por arquivo e sem tolerância. A formação da capunica
ficava em C:/motor_execucoes/vivo_capunica/formacao, apagada em 05/12/2026 com autorização, depois do registro da capunica_base. Ela não depende de nada que se perdeu: a capunica
a fez com a configuração da formação da rodada3 (C:/motor_execucoes/rodada3_formacao, protegida), trocando só a capitalização (pela única,
data/research/ff3_capitalizacao_unica_20261203) e a saída. Refazer com a mesma configuração e os mesmos insumos dá a mesma formação, e este passo prova isso com o que a capunica
gravou no repositório (data/audits/base_capunica_20261204), sem tolerância:
- configuração: a de origem tem o sha256 de formacao/configuracao.json da capunica; a capitalização antiga, a nova e cada insumo mantido têm o sha256 gravado (os mantidos,
  o do manifest da rodada3_formacao, como a capunica conferiu), e o número de insumos é o mesmo; a configuração nova difere da de origem só em
  inputs.market_capitalization e output;
- painel_formacao.parquet: o sha256 de cada execução é o de formacao/comparacao.json da capunica (sha256.painel_A e painel_B; o da B é também o que a base da capunica leu,
  base/configuracao.json e trava.json). Além do sha256, a comparação que a capunica fez contra a rodada3_formacao é refeita: as células diferentes são exatamente as de
  formacao/celulas_<A|B>.csv (230 por execução, só market_value, o antes e o depois iguais aos gravados), sem nenhuma outra;
- os outros arquivos: o mesmo conjunto da rodada3_formacao, e todos fora de painel_formacao.parquet e manifest.json iguais byte a byte a ela (8 por execução, o que a
  comparação da capunica achou); na B, retornos e demonstrações anteriores com o sha256 de base/configuracao.json da capunica;
- manifest.json contra o da rodada3_formacao: mudam só config.inputs.market_capitalization, config.output, market_signals.filled.market_value (com o número da capunica) e a
  identidade do código; os insumos são os mesmos, salvo a capitalização (a única, com o sha256 aprovado). A identidade do código pode diferir da da capunica só em
  marketdata/services/formation_panel.py (a saída do ticker, 8e1095f: com o painel da rodada3, que tem ticker, ela não muda nada; o sha256 do painel e os arquivos iguais
  provam isso).

Executar da raiz, depois de preflight.py --retomar (comum.py mudou com esta retomada) e antes de preflight_base.py:
    python data/audits/rodada4_20261205/refazer_formacao_capunica.py
Grava C:/motor_execucoes/vivo_capunica_refeita/formacao/<A|B>/formacao.json, roda python -m marketdata formation em cada uma (A e depois B, cerca de 30 s cada; o log vai
para base_viva/capunica_refeita/formacao_<A|B>.log) e grava base_viva/capunica_refeita/prova.json (tudo_ok, as conferências e o sha256 de cada arquivo da pasta refeita, que
os passos seguintes conferem: base_comum.approved_refeita).
Rodar de novo não apaga nada: uma configuração que já existe tem de ser byte a byte a que este passo grava, e uma formação já publicada (com manifest.json) não é refeita, só
conferida. Uma pasta de execução sem formacao.json, ou uma saída sem manifest.json, para o passo (apagar pede autorização).
"""
import json
import subprocess
import sys
from pathlib import Path

import polars as pl

from base_comum import B_O, CAP_BASE_CONFIG, CAP_COMPARISON, CAP_FORMATION_CONFIG, REFEITA, REFEITA_IDENTITY, approved_refeita, guard_published, refeita_digests
from comum import (CAP_CAPITALIZATION, O, OLD_FORMATION, PANEL_TABLE, R3_FORMATION, ROOT, _text, approved_preflight, exact_differs, identity, norm, plain, read_json,
                   require_snapshot, sha, write_json)

OUT = B_O / "capunica_refeita"
RUNS = ("A", "B")
MANIFEST = "manifest.json"
# O que a comparação da capunica achou no manifest (formacao/comparacao.json, <run>.manifesto.campos_mudados), fora da identidade do código.
MANIFEST_CHANGES = ["config.inputs.market_capitalization", "config.output", "market_signals.filled.market_value"]
# A única diferença de código admitida contra a identidade que a capunica registrou: a saída do ticker (8e1095f), inócua com o painel da rodada3.
CODE_CHANGES = {"code", "code_identity.marketdata/services/formation_panel.py"}
CELL_KEY = ["company_id", "formation_date"]


def paths(value) -> list:
    out = [Path(v) for v in value] if isinstance(value, list) else [Path(value)]
    if not all(p.is_absolute() for p in out):
        raise SystemExit(f"caminho relativo na configuração da rodada3_formacao: {value}")
    return out


def flat(value, prefix=""):
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            out |= flat(v, f"{prefix}.{k}" if prefix else str(k))
        return out
    return {prefix: value}


# --- funções puras (testadas em tests/test_rodada4.py) --------------------------------------------------------------------------------------------

def configure(cfg: dict, manifest: dict, recorded: dict, capitalization: str, cap_sha: str, output: str, digest) -> tuple:
    """(configuração nova, resumo, problemas) de uma execução: a configuração da rodada3_formacao (``cfg``, com o ``manifest`` dela) com a capitalização trocada por
    ``capitalization`` e a saída por ``output``, conferida contra o que a capunica gravou (``recorded``: formacao/configuracao.json da capunica, a execução).
    ``digest(caminho)`` dá o sha256 de um arquivo, ou None se ele não existe."""
    problems = []
    inputs = {norm(k): v for k, v in manifest["inputs"].items()}
    rec_cap = recorded["capitalizacao"]
    old_cap = cfg["inputs"]["market_capitalization"]
    if norm(old_cap) != norm(rec_cap["antes"]) or inputs.get(norm(old_cap)) != rec_cap["antes_sha256"]:
        problems.append(f"a capitalização da rodada3_formacao não é a que a capunica trocou: {old_cap}")
    if cap_sha != rec_cap["depois_sha256"]:
        problems.append(f"a capitalização única tem sha256 {cap_sha}, e a capunica leu {rec_cap['depois_sha256']}")
    if manifest.get("code_identity") != recorded.get("codigo_identidade_rodada3"):
        problems.append("a identidade do código do manifest da rodada3_formacao não é a que a capunica registrou")
    checked, bad = 0, []
    for name, value in cfg["inputs"].items():
        for p in paths(value):
            found = digest(p)
            if found is None or inputs.get(norm(p)) != found:
                bad.append(f"{name}: {p}")
            checked += 1
    if bad:
        problems.append(f"insumos ausentes ou diferentes do manifest da rodada3_formacao: {bad}")
    if checked != recorded["insumos_conferidos"]:
        problems.append(f"{checked} insumos conferidos, e a capunica conferiu {recorded['insumos_conferidos']}")
    new = json.loads(json.dumps(cfg))
    new["inputs"]["market_capitalization"] = capitalization
    new["output"] = output
    changed = sorted(k for k in set(cfg) | set(new) if cfg.get(k) != new.get(k))
    changed_inputs = sorted(k for k in set(cfg["inputs"]) | set(new["inputs"]) if cfg["inputs"].get(k) != new["inputs"].get(k))
    if changed != ["inputs", "output"] or changed_inputs != ["market_capitalization"]:
        problems.append(f"a configuração mudou além da capitalização e da saída: {changed} {changed_inputs}")
    summary = {"insumos_conferidos": checked, "capitalizacao": {"antes": old_cap, "depois": capitalization, "depois_sha256": cap_sha,
                                                                "mesmo_caminho_que_a_capunica": norm(capitalization) == norm(rec_cap["depois"])}}
    return new, summary, problems


def manifest_check(old: dict, new: dict, recorded: dict, cap_sha: str) -> dict:
    """O manifest refeito (``new``) contra o da rodada3_formacao (``old``), com o que a comparação da capunica registrou (``recorded``: comparacao.json, a execução)."""
    a, b = flat({k: v for k, v in old.items() if k != "inputs"}), flat({k: v for k, v in new.items() if k != "inputs"})
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    code = sorted(k for k in changed if k == "code" or k.startswith("code_identity"))
    other = [k for k in changed if k not in code]
    filled = b.get("market_signals.filled.market_value")
    expected_filled = ((recorded.get("manifesto") or {}).get("market_value_preenchido") or {}).get("depois")
    ia, ib = ({norm(k): v for k, v in m["inputs"].items()} for m in (old, new))
    cap_old = [k for k in ia if k not in ib]
    cap_new = [k for k in ib if k not in ia]
    inputs_ok = (len(cap_old) == 1 and len(cap_new) == 1 and norm(old["config"]["inputs"]["market_capitalization"]) == cap_old[0]
                 and norm(new["config"]["inputs"]["market_capitalization"]) == cap_new[0] and ib[cap_new[0]] == cap_sha
                 and {k: v for k, v in ia.items() if k != cap_old[0]} == {k: v for k, v in ib.items() if k != cap_new[0]})
    out = {"campos_mudados": other, "codigo_mudado": code, "codigo_fora_do_admitido": [k for k in code if k not in CODE_CHANGES],
           "esperados": MANIFEST_CHANGES, "market_value_preenchido": [filled, expected_filled], "insumos_ok": inputs_ok}
    out["ok"] = other == MANIFEST_CHANGES and not out["codigo_fora_do_admitido"] and filled is not None and filled == expected_filled and inputs_ok
    return out


def cells_check(old: pl.DataFrame, new: pl.DataFrame, recorded: pl.DataFrame) -> dict:
    """A comparação da capunica refeita: as células de painel_formacao.parquet que diferem, sem tolerância, entre a rodada3_formacao (``old``) e a refeita (``new``), contra
    as gravadas em formacao/celulas_<run>.csv (``recorded``: company_id, formation_date, coluna, classe, antes, depois, em texto). Têm de ser as mesmas células, com o mesmo
    antes e o mesmo depois (número contra número, vazio só com vazio), e as mesmas linhas e colunas nas duas formações."""
    day = lambda f: f.with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
    old, new = day(old), day(new)
    out = {"colunas_iguais": old.columns == new.columns and old.schema == new.schema,
           "linhas": [old.height, new.height], "linhas_so_na_antiga": old.join(new, on=CELL_KEY, how="anti").height,
           "linhas_so_na_nova": new.join(old, on=CELL_KEY, how="anti").height}
    common = [c for c in old.columns if c in new.columns and c not in CELL_KEY]
    both = old.select(CELL_KEY + common).join(new.select(CELL_KEY + common), on=CELL_KEY, how="inner", suffix="@novo")
    parts = []
    for c in common:
        d = both.filter(exact_differs(c, f"{c}@novo", old.schema[c], new.schema[c]))
        if d.height:
            parts.append(d.select(*CELL_KEY, pl.lit(c).alias("coluna"), _text(c, old.schema[c]).alias("antes"), _text(f"{c}@novo", new.schema[c]).alias("depois")))
    schema = {"company_id": pl.String, "formation_date": pl.String, "coluna": pl.String, "antes": pl.String, "depois": pl.String}
    found = pl.concat(parts) if parts else pl.DataFrame(schema=schema)
    want = recorded.select(*CELL_KEY, "coluna", "antes", "depois")
    empty = lambda col: pl.col(col).is_null() | (pl.col(col) == "")
    number = lambda col: pl.col(col).cast(pl.Float64, strict=False)
    # o mesmo valor: os dois vazios, o mesmo texto ou o mesmo número (o CSV gravou o número em texto); um vazio contra um valor nunca é igual
    same = lambda a, b: ((empty(a) & empty(b)) | (~empty(a) & ~empty(b) & (pl.col(a).eq_missing(pl.col(b)) | (number(a) == number(b)).fill_null(False))))
    mismatch = found.join(want, on=[*CELL_KEY, "coluna"], how="inner", suffix="@gravada").filter(~(same("antes", "antes@gravada") & same("depois", "depois@gravada")))
    only_found = found.join(want, on=[*CELL_KEY, "coluna"], how="anti")
    only_recorded = want.join(found, on=[*CELL_KEY, "coluna"], how="anti")
    out |= {"celulas": found.height, "celulas_gravadas": want.height, "colunas": sorted(found["coluna"].unique().to_list()),
            "por_classe_gravada": dict(sorted(recorded.group_by("classe").len().iter_rows())) if recorded.height else {},
            "so_na_refeita": only_found.head(20).rows(), "so_na_gravada": only_recorded.head(20).rows(), "valor_diferente": mismatch.head(20).rows()}
    out["ok"] = (out["colunas_iguais"] and not out["linhas_so_na_antiga"] and not out["linhas_so_na_nova"] and out["linhas"][0] == out["linhas"][1]
                 and not only_found.height and not only_recorded.height and not mismatch.height)
    return out


def files_check(old_files: dict, new_files: dict, recorded_equal: int) -> dict:
    """Os arquivos da execução refeita (``new_files``: nome -> sha256) contra os da rodada3_formacao (``old_files``): o mesmo conjunto, e todos fora de painel_formacao.parquet
    e manifest.json iguais (``recorded_equal``: quantos a comparação da capunica achou iguais)."""
    equal = sorted(n for n in set(old_files) & set(new_files) if old_files[n] == new_files[n])
    differ = sorted(n for n in set(old_files) & set(new_files) if old_files[n] != new_files[n])
    out = {"so_na_rodada3": sorted(set(old_files) - set(new_files)), "so_na_refeita": sorted(set(new_files) - set(old_files)), "iguais": equal, "diferentes": differ,
           "iguais_na_capunica": recorded_equal}
    out["ok"] = (not out["so_na_rodada3"] and not out["so_na_refeita"] and differ == sorted([PANEL_TABLE, MANIFEST]) and len(equal) == recorded_equal)
    return out


# --- execução --------------------------------------------------------------------------------------------------------------------------------------

def digest(path) -> str | None:
    return sha(path) if Path(path).is_file() else None


def files_of(folder: Path) -> dict:
    return {p.relative_to(folder).as_posix(): sha(p) for p in sorted(folder.rglob("*")) if p.is_file() and not p.is_symlink()}


def write_configs(recorded: dict) -> dict:
    """Valida as duas configurações antes de gravar qualquer uma; grava a que falta e confere byte a byte a que já existe."""
    cap_sha = sha(CAP_CAPITALIZATION)
    plans, summary = {}, {}
    for run in RUNS:
        origin = R3_FORMATION / run / "formacao.json"
        rec = recorded[run]
        problems = []
        if norm(origin) != norm(rec["origem"]) or digest(origin) != rec["origem_sha256"]:
            problems.append(f"{origin} não tem o sha256 da origem que a capunica gravou ({rec['origem_sha256']})")
        cfg = json.loads(origin.read_text("utf8"))
        manifest = read_json(R3_FORMATION / run / "resultado" / MANIFEST)
        new, info, more = configure(cfg, manifest, rec, plain(CAP_CAPITALIZATION), cap_sha, str(OLD_FORMATION / run / "resultado"), digest)
        problems += more
        if problems:
            raise SystemExit(f"{run}: {problems}")
        text = json.dumps(new, ensure_ascii=False, indent=1) + "\n"
        target = OLD_FORMATION / run / "formacao.json"
        if target.exists():
            if target.read_text("utf8") != text:
                raise SystemExit(f"{target} já existe e difere da configuração que este passo grava: não apago (peça autorização ao pesquisador)")
        elif (OLD_FORMATION / run).exists():
            raise SystemExit(f"{OLD_FORMATION / run} existe sem formacao.json: não apago (peça autorização ao pesquisador)")
        plans[run] = (target, text)
        summary[run] = {"origem": str(origin).replace("\\", "/"), "origem_sha256": rec["origem_sha256"], "configuracao": str(target).replace("\\", "/"), **info}
    for run, (target, text) in plans.items():
        if not target.exists():
            target.parent.mkdir(parents=True)
            target.write_text(text, encoding="utf8")
        summary[run]["configuracao_sha256"] = sha(target)
    return summary


def run_formation(run: str) -> dict:
    result = OLD_FORMATION / run / "resultado"
    if (result / MANIFEST).exists():
        return {"executada": False, "nota": "a saída já estava publicada: só conferida"}
    if result.exists():
        raise SystemExit(f"{result} existe sem manifest.json: execução incompleta ou alheia; apagar pede autorização")
    log = OUT / f"formacao_{run}.log"
    with log.open("w", encoding="utf8") as handle:
        done = subprocess.run([sys.executable, "-m", "marketdata", "formation", str(OLD_FORMATION / run / "formacao.json")], cwd=ROOT, stdout=handle,
                              stderr=subprocess.STDOUT, text=True, encoding="utf8")
    if done.returncode:
        raise SystemExit(f"formação {run} saiu com código {done.returncode}: veja {log}")
    return {"executada": True, "log": str(log.relative_to(ROOT)).replace("\\", "/")}


def prove(run: str, comparison: dict, base_config: dict, cap_sha: str) -> dict:
    old_dir, new_dir = R3_FORMATION / run / "resultado", OLD_FORMATION / run / "resultado"
    rec = comparison[run]
    old_files, new_files = files_of(old_dir), files_of(new_dir)
    out = {"arquivos": files_check(old_files, new_files, rec["iguais"])}
    panel = new_files.get(PANEL_TABLE)
    out["painel"] = {"sha256": panel, "gravado_pela_capunica": comparison["sha256"][f"painel_{run}"]}
    out["painel"]["ok"] = panel is not None and panel == out["painel"]["gravado_pela_capunica"]
    recorded_cells = pl.read_csv(CAP_FORMATION_CONFIG.parent / f"celulas_{run}.csv", infer_schema_length=0)
    out["celulas"] = cells_check(pl.read_parquet(old_dir / PANEL_TABLE), pl.read_parquet(new_dir / PANEL_TABLE), recorded_cells)
    out["celulas"]["igual_a_comparacao_da_capunica"] = (out["celulas"]["celulas"] == rec["por_celula"][PANEL_TABLE]["celulas"]
                                                        and out["celulas"]["por_classe_gravada"] == rec["por_celula"][PANEL_TABLE]["por_classe"])
    new_manifest = read_json(new_dir / MANIFEST)
    out["manifesto"] = manifest_check(read_json(old_dir / MANIFEST), new_manifest, rec, cap_sha)
    out["manifesto"]["configuracao_lida_e_a_gravada"] = new_manifest.get("config") == read_json(OLD_FORMATION / run / "formacao.json")
    checks = [out["arquivos"]["ok"], out["painel"]["ok"], out["celulas"]["ok"], out["celulas"]["igual_a_comparacao_da_capunica"], out["manifesto"]["ok"],
              out["manifesto"]["configuracao_lida_e_a_gravada"]]
    if run == "B":
        swapped = base_config["trocados"]
        out["lidos_pela_base"] = {k: {"sha256": new_files.get(f), "gravado": swapped[k]["sha256"], "ok": new_files.get(f) == swapped[k]["sha256"]}
                                  for k, f in (("panel", PANEL_TABLE), ("returns", "retornos_formacao.parquet"), ("fallback_panel", "demonstracoes_anteriores.parquet"))}
        out["painel_rodada3"] = {"sha256": old_files.get(PANEL_TABLE), "gravado": swapped["panel"]["sha256_antes"]}
        out["painel_rodada3"]["ok"] = old_files.get(PANEL_TABLE) == swapped["panel"]["sha256_antes"]
        checks += [all(v["ok"] for v in out["lidos_pela_base"].values()), out["painel_rodada3"]["ok"]]
    out["ok"] = all(checks)
    return out


def main():
    guard_published()
    approved_preflight()
    require_snapshot()
    if (O / REFEITA).exists():  # já provada e intacta: não regrava prova.json, que está na identidade dos passos 7 a 15
        try:
            done = approved_refeita()
        except SystemExit:
            done = None
        if done is not None:
            print(json.dumps({"tudo_ok": True, "nota": f"{REFEITA} já aprovado e a pasta refeita intacta: nada refeito"}, ensure_ascii=False))
            return
    recorded = read_json(CAP_FORMATION_CONFIG)
    comparison = read_json(CAP_COMPARISON)
    base_config = read_json(CAP_BASE_CONFIG)
    if not comparison.get("tudo_ok") or not all(comparison[r].get("ok") for r in RUNS):
        raise SystemExit(f"{CAP_COMPARISON} não é uma comparação aprovada")
    OUT.mkdir(parents=True, exist_ok=True)
    (O / REFEITA).unlink(missing_ok=True)
    result = {"tudo_ok": False, "pasta": str(OLD_FORMATION).replace("\\", "/"), "origem": str(R3_FORMATION).replace("\\", "/"),
              "configuracao": write_configs(recorded), "execucao": {}}
    for run in RUNS:  # uma de cada vez
        result["execucao"][run] = run_formation(run)
    require_snapshot()
    cap_sha = sha(CAP_CAPITALIZATION)
    for run in RUNS:
        result[run] = prove(run, comparison, base_config, cap_sha)
    require_snapshot()
    result["tudo_ok"] = all(result[r]["ok"] for r in RUNS)
    result["sha256"] = refeita_digests()
    result["identidade"] = identity(*REFEITA_IDENTITY)
    write_json(O / REFEITA, result)
    print(json.dumps({"tudo_ok": result["tudo_ok"], **{r: {k: result[r][k]["ok"] for k in ("arquivos", "painel", "celulas", "manifesto")} for r in RUNS}},
                     ensure_ascii=False))
    if not result["tudo_ok"]:
        sys.exit(f"a formação refeita não é provadamente a da capunica: veja {REFEITA}")


if __name__ == "__main__":
    main()
