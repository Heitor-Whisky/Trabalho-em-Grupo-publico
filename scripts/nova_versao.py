"""Copia configurações e cadeia de uma versão para a seguinte, com cada substituição conferida (P10 da revisão geral da v16.2).

Uso, da raiz:
    python scripts/nova_versao.py --anterior v16_1 --atual v16_2 --nova v17 --data 20261101            # só simula e confere
    python scripts/nova_versao.py --anterior v16_1 --atual v16_2 --nova v17 --data 20261101 --executar # grava

Uma cadeia cita duas versões: a dela e a anterior. Por isso a atual vira a nova, e depois a anterior vira a atual. Saem das pastas da atual
(versionado/audits/<etapa>_<atual>_<data>; até 13/12/2026, data/audits) os arquivos versionados no git: scripts .py e .sh e as configurações JSON (cadeia, política de escopo,
preparação, formação, release e configs/). Entram também examples/prepare_didactic_panel_<atual>.json e examples/estimate_<atual>.json.
Ficam de fora os resultados gravados, como selos, comparações e resumos, e as travas (trava_*): a trava de uma versão nova é uma
configuração de marketdata/validation/delivery_lock.py, que este script não gera.

As conferências são assert, e qualquer uma que falhe para tudo antes de gravar:
- cada troca soma ao texto exatamente as ocorrências que tirou, e o termo antigo some do arquivo;
- o termo principal da atual aparece em pelo menos um arquivo;
- cada JSON continua válido, e cada .py continua compilando;
- nenhum destino existe.
Só copia e troca texto: não roda nada e não sabe o que mudou na versão. O que falta fazer à mão sai no fim.
"""
import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGES = (("versionado/audits", ""), ("versionado/audits", "formacao_"), ("versionado/audits", "didatico_"), ("versionado/audits", "estimacao_"),
          ("versionado/exports", ""), ("versionado/exports", "mestrado_didatico_"))
SCRIPTS = (".py", ".sh")
CONFIGS = re.compile(r"(cadeia|formacao|preparar|scope_policy|release_panel|lacunas|reintegrar|run)_.*\.json")
LOCKS = "trava_"
START, END = r"(?<![A-Za-z0-9])", r"(?![0-9]|[_.][0-9])"  # v16_2 não casa com v16_20261028 nem com v16_2_20261030
FOLDER_START = r"(?<![A-Za-z0-9_])"  # a pasta da base não casa com auditoria_independente_v16_2_20261030
PATH_ARG = re.compile(r"(data|versionado|examples)/.*\.(py|sh|json)")
TO_DO = """
O que falta fazer à mão:
1. git add nas pastas novas de versionado/ (data/ fica fora do git).
2. Conferir, em cada configuração, as chaves que descrevem a versão: method_version, flattened_from, labels, guide, release, expected_previous,
   allowed_changes, allowed_new_keys, allowed_columns e renamed_keys.
3. Reescrever a descricao da cadeia e os comentários dos scripts: as trocas acertam nomes, não o que o texto diz.
4. Escrever a configuração da trava-mestra (marketdata/validation/delivery_lock.py) e os passos dela na cadeia: as travas não são copiadas.
5. Rever datas por extenso, e as versões antigas listadas acima: insumo herdado fica; referência esquecida, não.
6. Escrever os LEIA_ME e atualizar o catálogo, os guias e os índices ao fim da entrega.
7. Conferir a cadeia sem rodar: python scripts/rodar_entrega.py <cadeia> --listar
Roteiro completo: docs/operacao/COMO_FAZER_UMA_VERSAO.md
"""


def folders(version, root=ROOT):
    """{(parent, prefix): folder name} of a version, one folder per stage."""
    found = {}
    for parent, prefix in STAGES:
        names = sorted(p.name for p in (root / parent).glob(f"{prefix}{version}_*") if re.fullmatch(rf"{prefix}{version}_\d{{8}}", p.name))
        assert len(names) <= 1, names
        if names:
            found[(parent, prefix)] = names[0]
    return found


def version_rules(old, new):
    """(pattern, replacement) of the forms a version takes in the chain: v16_2, v16.2, didactic-panel-16.2 and the constants V162 and D162."""
    digits, new_digits = old[1:], new[1:]
    dotted, new_dotted = digits.replace("_", r"\."), new_digits.replace("_", ".")
    return [(START + old + END, new), (START + "v" + dotted + END, "v" + new_dotted), ("panel-" + dotted + END, "panel-" + new_dotted),
            ("(?<=[A-Z])" + digits.replace("_", "") + END, new_digits.replace("_", ""))]


def rules(previous, current, new, date, root=ROOT):
    """Ordered replacements: the current version first, so that a name of the previous one turned into the current is not replaced again."""
    current_folders, previous_folders = folders(current, root), folders(previous, root)
    assert current_folders, f"nenhuma pasta da versão {current}"
    assert set(previous_folders) <= set(current_folders), f"etapa da {previous} sem pasta na {current}: {sorted(set(previous_folders) - set(current_folders))}"
    ordered = [(FOLDER_START + name, f"{stage[1]}{new}_{date}") for stage, name in current_folders.items()] + version_rules(current, new)
    ordered += [(FOLDER_START + name, current_folders[stage]) for stage, name in previous_folders.items()] + version_rules(previous, current)
    return list(dict.fromkeys(ordered))


def substitute(text, ordered):
    """Text with the replacements applied, each one checked; returns (text, {pattern: replacements})."""
    counts = {}
    for pattern, new in ordered:
        before = text.count(new)
        text, n = re.subn(pattern, lambda _: new, text)
        assert text.count(new) == before + n, (pattern, new, before, n)
        assert not re.search(pattern, text), pattern
        counts[pattern] = n
    return text, counts


def sources(current, root=ROOT):
    """Tracked scripts and configurations of a version, relative to the root."""
    stages = [f"{parent}/{name}" for (parent, _), name in folders(current, root).items() if parent == "versionado/audits"]
    listed = subprocess.run(["git", "ls-files", "--", *stages, f"examples/prepare_didactic_panel_{current}.json", f"examples/estimate_{current}.json"],
                            cwd=root, capture_output=True, text=True, encoding="utf8", check=True).stdout.splitlines()
    chosen = []
    for item in listed:
        path = Path(item)
        inside = path.parts[3:-1] if path.parts[0] == "data" else ()
        if inside not in ((), ("configs",), ("painel",)) or path.name.startswith(LOCKS):
            continue
        if path.suffix in SCRIPTS or path.parts[0] == "examples" or CONFIGS.fullmatch(path.name):
            chosen.append(item)
    return chosen


def plan(previous, current, new, date, root=ROOT):
    """[(target relative path, text)] and the replacement counts; every check runs here, before anything is written."""
    ordered = rules(previous, current, new, date, root)
    files, totals = [], Counter()
    for item in sources(current, root):
        target, _ = substitute(item, ordered)
        text, counts = substitute((root / item).read_bytes().decode("utf8"), ordered)
        totals.update(counts)
        assert not (root / target).exists(), target
        if target.endswith(".json"):
            json.loads(text)
        elif target.endswith(".py"):
            compile(text, target, "exec")
        files.append((target, text))
    main_terms = [version_rules(current, new)[0][0], *(FOLDER_START + name for name in folders(current, root).values())]
    assert any(totals[p] for p in main_terms), f"{current} não aparece nos arquivos"
    return files, totals


def other_versions(files, new, current):
    """Versions still cited in the new files, besides the new one and the current one (now the previous)."""
    cited = Counter(v for _, text in files for v in re.findall(START + r"v\d+(?:_\d{1,2}(?![0-9]))*", text))
    return {v: n for v, n in sorted(cited.items()) if v not in (new, current)}


def missing_chain_files(files, root=ROOT):
    """Files named by the steps of the new chains that were neither copied nor exist: usually the locks, which are not copied."""
    targets = {target for target, _ in files}
    missing = set()
    for target, text in files:
        if Path(target).name.startswith("cadeia_") and target.endswith(".json"):
            for step in json.loads(text)["passos"]:
                missing |= {a for a in step["comando"] if PATH_ARG.fullmatch(a) and a not in targets and not (root / a).exists()}
    return sorted(missing)


def main(argv=None):
    if not __debug__:
        raise SystemExit("rode sem -O: as conferências deste script são assert")
    parser = argparse.ArgumentParser(description="Copia configurações e cadeia de uma versão para a seguinte, com substituição conferida")
    parser.add_argument("--anterior", required=True, help="versão anterior à atual, por exemplo v16_1")
    parser.add_argument("--atual", required=True, help="versão copiada, por exemplo v16_2")
    parser.add_argument("--nova", required=True, help="versão criada, por exemplo v17")
    parser.add_argument("--data", required=True, help="data das pastas novas, AAAAMMDD; uma etapa que saia em outro dia é renomeada à mão")
    parser.add_argument("--executar", action="store_true", help="grava os arquivos; sem esta opção, só simula e confere")
    args = parser.parse_args(argv)
    for version in (args.anterior, args.atual, args.nova):
        assert re.fullmatch(r"v\d+(_\d{1,2})?", version), version
    assert re.fullmatch(r"\d{8}", args.data), args.data
    files, totals = plan(args.anterior, args.atual, args.nova, args.data)
    for target, text in files:
        print(target)
        if args.executar:
            path = ROOT / target
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(text.encode("utf8"))
    print(f"\n{len(files)} arquivos, {sum(totals.values())} trocas conferidas" + ("." if args.executar else "; nada gravado (use --executar)."))
    print(f"Outras versões citadas (ocorrências): {other_versions(files, args.nova, args.atual)}")
    missing = missing_chain_files(files)
    if missing:
        print("Passos da cadeia que apontam para arquivo que não existe:\n  " + "\n  ".join(missing))
    print(TO_DO)


if __name__ == "__main__":
    sys.exit(main())
