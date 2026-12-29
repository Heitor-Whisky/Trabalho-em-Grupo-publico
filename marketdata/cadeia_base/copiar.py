"""Etapa 10: a base aprovada (<staging>/base/resultado) copiada para <base_nova>, onde o release a lê (o registro). Cópia fiel de
data/audits/rodada5_base_20261212/copiar_base.py com o portão da 3ª revisão independente (repositório privado, commit bed99965; registro da rodada5_base
aprovado por Heitor em 12/12/2026 15:28 UTC).

A trava que vale é a variante decidida em ``trava`` na configuração (rodada5: aceitar, com motivos próprios, com o nome pela trilha), com tudo_ok, a cadeia
de evidência aprovada, o sha256 atual de cada evidência (causas, capturas, provas) igual ao registrado e a identidade dos módulos que ela gravou igual à
atual; outro resumo da trava não serve. Os arquivos da base têm de ter o sha256 que essa trava registrou, e os arquivos congelados têm de estar como o preflight os viu. A cópia vai primeiro
para uma pasta .partial, conferida pelo sha256, e só então ganha o nome final. Vão junto a configuração (base_rodada.json), o CSV de correções da v17
que ela cita e as três camadas que ela lê do staging (metadados.parquet, equivalencia_escopo_b3.csv, marcas.csv), para a base publicada não depender
de C:/motor_execucoes. A pasta de destino não pode existir. Antes do nome final grava partida.json, de onde a cadeia seguinte parte.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

from marketdata.cadeia_base.base import approved_base_config
from marketdata.cadeia_base import capitalizacao as _capitalizacao, decisoes as _decisoes, mercado as _mercado, retornos as _retornos, sinais as _sinais, trava as _trava
from marketdata.cadeia_base.comum import LAYER_OUTPUTS, PANEL_TABLE, START, absolute, approved_preflight, assert_writable, guard_published, identity, lookup, modules, read_json, sha, write_json
from marketdata.cadeia_base.insumos import ETAPAS, ETAPAS_CAPITALIZACAO, ETAPAS_DECISOES, ETAPAS_MERCADO, ETAPAS_RETORNOS, ETAPAS_SINAIS, registros, vigia_limpa

def start(c, source: Path, recorded: dict) -> dict:
    """A partida da cadeia seguinte (comum.previous_approval): o sha256 da base copiada e da formação e das camadas do último passo com formação, que é a pasta que ela
    põe em ``staging_anterior``, com o método dos passos próprios (versao.step_method). A formação B e as marcas têm de ser as que a base copiada leu."""
    from marketdata.live.versao import step_method

    before = read_json(c.OLD_CHAIN / START) if (c.OLD_CHAIN / START).exists() else {}
    where = _sinais.result(c)
    read = read_json(source / "manifest.json")["inputs"]
    used = {where["formacao"] / "B/resultado" / PANEL_TABLE, where["camadas"] / "marcas.csv"}
    wrong = [str(p) for p in used if lookup(c, read, p) != sha(p)]
    if wrong:
        sys.exit(f"a base a copiar não leu a formação ou as marcas do último passo: {wrong}")
    return {"tudo_ok": True, "staging": absolute(c, where["formacao"].parent), "base_nova": absolute(c, c.NEW_BASE), "base": recorded,
            "metodo_dos_passos": step_method(c.raw, before.get("metodo_dos_passos"), _capitalizacao.table_manifest(c) if _capitalizacao.ligada(c) else None,
                                             _mercado.assembly(c) if _mercado.ligada(c) else None),
            "formacao": {r: sha(where["formacao"] / r / "resultado" / PANEL_TABLE) for r in ("A", "B")}, "camadas": {n: sha(where["camadas"] / n) for n in LAYER_OUTPUTS}}


CARRIED = ("value_corrections", "lineage", "scope_equivalence", "row_flags")


def stale_evidence(c, summary: dict) -> list:
    """3ª revisão independente: as evidências que a trava registrou (causas da pasta da variante, capturas dos cenários, provas por recálculo) com o sha256 de
    agora diferente do registrado, ou ausentes."""
    folder = c.O / (summary.get("pasta_saida") or "_sem_pasta_")
    files = {f"causas/{n}": folder / "causas" / n for n in summary.get("sha256_causas") or {}}
    recorded = {f"causas/{n}": h for n, h in (summary.get("sha256_causas") or {}).items()}
    for k, h in ((summary.get("evidencia") or {}).get("sha256") or {}).items():
        files[k], recorded[k] = c.O / k, h
    if not recorded:
        return ["sem evidências registradas"]
    return sorted(k for k, path in files.items() if not path.exists() or sha(path) != recorded[k])


def approved_lock(c, path: Path = None) -> dict:
    """A trava aprovada: a variante decidida, com tudo_ok, a cadeia de evidência e a identidade dos módulos iguais às atuais. Senão, sai com o motivo."""
    decided = _trava.decided(c)
    path = path or c.O / f"trava_{decided['nome']}.json"
    if not path.exists():
        sys.exit(f"a trava não aprovou a base nova: {path.name} não existe")
    summary = read_json(path)
    variant = summary.get("variante") or {}
    current = identity(c, *modules(*_trava.IDENTITY))
    recorded = summary.get("identidade") or {}
    problems = [name for name, bad in (("tudo_ok", not summary.get("tudo_ok")),
                                       ("variante", variant.get("nome") != decided["nome"] or variant.get("aceita_so_elegibilidade") is not decided["aceita"]
                                        or variant.get("motivos_proprios_dos_cenarios") is not decided["motivos_proprios"]),
                                       ("evidencia", not (summary.get("evidencia") or {}).get("ok")),
                                       ("nome_pela_trilha", variant.get("nome_pela_trilha") is not decided["nome_pela_trilha"]),
                                       ("evidencias_mudaram", bool(stale_evidence(c, summary))),
                                       ("identidade", any(recorded.get(k) != v for k, v in current.items()))) if bad]
    if problems:
        sys.exit(f"a trava não aprovou a base nova ({path.name}): {', '.join(problems)}")
    return summary


def main(c, so_conferir_trava: str = None):
    """``so_conferir_trava``: o portão sozinho, sem copiar nada; "" confere a trava decidida, um caminho confere outro resumo (controle negativo)."""
    if so_conferir_trava is not None:
        approved_lock(c, Path(so_conferir_trava) if so_conferir_trava else None)
        print("trava aprovada")
        return
    if c.PROVA:
        raise SystemExit("configuração de prova: a cópia não roda (a base já está registrada)")
    summary = approved_lock(c)
    skip = {"copiar"} | (set() if _decisoes.ligadas(c) else set(ETAPAS_DECISOES)) | (set() if _capitalizacao.ligada(c) else set(ETAPAS_CAPITALIZACAO))
    skip |= (set() if _mercado.ligada(c) else set(ETAPAS_MERCADO)) | (set() if _retornos.ligada(c) else set(ETAPAS_RETORNOS)) | (set() if _sinais.ligada(c) else set(ETAPAS_SINAIS))
    dirty = vigia_limpa(c, registros([e for e in ETAPAS if e not in skip]))
    if dirty:
        sys.exit(f"a vigia dos insumos não aprovou todas as etapas (aberturas/<etapa>.json): {dirty}")
    guard_published(c)
    approved_base_config(c)
    approved_preflight(c)
    source = c.RUN_BASE / "resultado"
    recorded = summary.get("sha256", {})
    names = [n for n in recorded if n != "base.json"]
    if not names or any(sha(source / n) != recorded[n] for n in names) or sha(c.RUN_BASE / "base.json") != recorded.get("base.json"):
        sys.exit(f"a base em {c.RUN_BASE} não é a que a trava aprovou: rode a trava de novo")
    base_dir = c.RUN_BASE
    if _capitalizacao.ligada(c) or _mercado.ligada(c) or _retornos.ligada(c):  # a base do último passo próprio, só com a conferência dele aprovada
        base_dir, recorded = _sinais.current(c)
        source = base_dir / "resultado"
    if _decisoes.ligadas(c):  # B3 da fase F (cartão de 19/12/2026, "Dois passos"): vai a base com as decisões, só com a conferência delas aprovada
        decided = _decisoes.approved_decisions(c)
        base_dir, source, recorded = _decisoes.folder(c), _decisoes.folder(c) / "resultado", decided["sha256"]
    used = read_json(base_dir / "base.json")["inputs"]
    read = read_json(source / "manifest.json")["inputs"]
    moved = [k for k in CARRIED if lookup(c, read, used[k]) != sha(used[k])]
    if moved:  # revisão do PR 275, A1: a cópia leva o insumo que o preparo leu, e o recibo da conferência só cobre a saída dele
        sys.exit(f"insumo mudado depois do preparo da base ({', '.join(moved)}): rode o preparo e a conferência de novo")
    beginning = start(c, source, recorded)
    partial = c.NEW_BASE.with_name(c.NEW_BASE.name + ".partial")
    assert_writable(c, c.NEW_BASE, partial)
    if c.NEW_BASE.exists() or partial.exists():
        sys.exit(f"{c.NEW_BASE} (ou .partial) já existe")
    targets = {base_dir / "base.json": partial / "base_rodada.json", **{Path(used[k]): partial / Path(used[k]).name for k in CARRIED}}
    shutil.copytree(source, partial)
    for a, b in targets.items():
        if b.exists():
            sys.exit(f"a saída da base já tem {b.name}: a cópia ficou em {partial}")
        shutil.copy2(a, b)
    pairs = [(p, partial / p.relative_to(source)) for p in sorted(source.rglob("*")) if p.is_file()] + list(targets.items())
    bad = [str(b) for a, b in pairs if sha(a) != sha(b)]
    if bad:
        sys.exit(f"cópia diferente do original: {bad}")
    write_json(c.O / START, beginning)  # antes do nome final: uma base publicada nunca fica sem a partida
    for i in range(10):  # o OneDrive pode segurar a pasta por alguns segundos
        try:
            os.replace(partial, c.NEW_BASE)
            break
        except PermissionError:
            time.sleep(min(0.1 * 2 ** i, 15))
    else:
        sys.exit(f"não consegui renomear {partial}: a cópia conferida ficou lá")
    approved_preflight(c)
    print(json.dumps({"pasta": c.NEW_BASE.relative_to(c.ROOT).as_posix(), "arquivos": len(pairs), "base_principal.parquet": recorded.get("base_principal.parquet")},
                     ensure_ascii=False))
