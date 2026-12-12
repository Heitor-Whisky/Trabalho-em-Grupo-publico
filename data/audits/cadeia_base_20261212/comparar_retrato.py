"""Prova de equivalência da cadeia da base no pacote (12/12/2026): a saída de ``python -m marketdata cadeia-base config/cadeia_base/rodada5_base.json``
contra a dos scripts que rodaram a base da rodada5 (data/audits/rodada5_base_20261212, vivo_rodada5_base), arquivo por arquivo, pelo sha256.

Executar da raiz, depois da cadeia do pacote com config/cadeia_base/rodada5_base_prova.json, que grava staging e recibos em pastas com o sufixo
_prova (as da referência ficam intocadas):
    python data/audits/cadeia_base_20261212/comparar_retrato.py <retrato_referencia.json> [--sufixo _prova] [--saida <arquivo.json>]

O retrato é o que o PC gravou em 12/12/2026 (pc/parte_r5f/retrato_referencia.json): sha256 de todo arquivo de C:/motor_execucoes/vivo_rodada5_base
e de data/audits/rodada5_base_20261212. Regra:
- todo arquivo do retrato tem de existir de novo, com o mesmo sha256; num arquivo de texto, antes trocando no conteúdo o nome das pastas da
  prova pelo das pastas da referência (os recibos guardam caminhos);
- salvo os recibos JSON da cadeia, que podem diferir só nos campos que registram o código que os gravou: "identidade" (os scripts viraram módulos do
  pacote) e, no preflight.json, "checagens.congelados" (sai o sha256 de montar.py e da trava do Bloco 8, entram a configuração da linhagem e as
  tabelas curadas que eles liam), "checagens.git.commit" e "checagens.disco_e_trava.livre_gb" (o momento da execução). O resto do JSON tem de ser igual, campo a campo; a cópia antiga é lida na pasta da referência, se ainda igual ao retrato;
- os scripts (.py) e os logs da pasta antiga não têm par: ficam listados, sem reprovar;
- arquivo novo que o retrato não tem (aberturas/<etapa>.csv, a lista da vigia) fica listado, sem reprovar.
Grava o resultado (tudo_ok, iguais, recibos com campo de código diferente, diferentes, ausentes, sem par) e sai com código 1 se algo reprova.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

CODE_FIELDS = {"identidade"}
# no preflight.json, além do código: o commit, o disco livre e a retomada, que registram o momento da execução
PREFLIGHT_FIELDS = {("checagens", "congelados"), ("checagens", "git", "commit"), ("checagens", "disco_e_trava", "livre_gb"), ("checagens", "livres", "retomar"),
                    ("checagens", "livres", "staging_existe")}  # retomar e staging_existe: a referência pode ter rodado com --retomar
UNPAIRED = (".py", ".log")


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def strip(value: dict, name: str) -> dict:
    out = {k: v for k, v in value.items() if k not in CODE_FIELDS}
    if name.endswith("preflight.json"):
        for *parents, last in PREFLIGHT_FIELDS:
            node = out
            for k in parents:
                node = node.get(k, {}) if isinstance(node, dict) else {}
            if isinstance(node, dict):
                node.pop(last, None)
    return out


def flat(value, prefix=""):
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            out |= flat(v, f"{prefix}.{k}" if prefix else str(k))
        return out
    return {prefix: value}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("retrato", type=Path)
    ap.add_argument("--sufixo", default="_prova", help="a cadeia do pacote gravou em <raiz><sufixo> (config/cadeia_base/rodada5_base_prova.json)")
    ap.add_argument("--saida", type=Path, default=Path("data/audits/cadeia_base_20261212/prova_equivalencia.json"))
    args = ap.parse_args()
    retrato = json.loads(args.retrato.read_text("utf8"))
    renames = [(Path(r["raiz"]).name + args.sufixo, Path(r["raiz"]).name) for r in retrato["raizes"].values()]

    def undo(text: str) -> str:  # os caminhos da prova voltam aos da referência, em qualquer forma (relativa, absoluta, com barra invertida)
        for new, old in renames:
            text = text.replace(new, old)
        return text

    res = {"iguais": 0, "iguais_trocando_pastas": 0, "recibos_so_codigo": {}, "diferentes": [], "ausentes": [], "sem_par": [], "novos": []}
    for label, root in retrato["raizes"].items():
        old_base = Path(root["raiz"])
        base = old_base.with_name(old_base.name + args.sufixo)
        listed = {item["caminho"] for item in root["lista"]}
        for item in root["lista"]:
            name, path = item["caminho"], base / item["caminho"]
            if name.endswith(UNPAIRED) or name.startswith(("logs/", "aberturas/")):
                res["sem_par"].append(f"{label}/{name}")
                continue
            if not path.exists():
                res["ausentes"].append(f"{label}/{name}")
                continue
            if sha(path) == item["sha256"]:
                res["iguais"] += 1
                continue
            try:
                text = undo(path.read_bytes().decode("utf8"))  # bytes: sem trocar \r\n
            except UnicodeDecodeError:
                text = None
            if text is not None and hashlib.sha256(text.encode("utf8")).hexdigest() == item["sha256"]:
                res["iguais_trocando_pastas"] += 1
                continue
            old = old_base / name
            if name.endswith(".json") and text is not None and old.exists() and sha(old) == item["sha256"]:
                a, b = json.loads(old.read_text("utf8")), json.loads(text)
                fa, fb = flat(strip(a, name)), flat(strip(b, name))
                fields = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
                if not fields:
                    res["recibos_so_codigo"][f"{label}/{name}"] = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
                    continue
                res["diferentes"].append({"arquivo": f"{label}/{name}", "campos": fields[:30]})
                continue
            res["diferentes"].append({"arquivo": f"{label}/{name}", "sha256_antes": item["sha256"], "sha256_depois": sha(path),
                                      "copia_antiga_igual_ao_retrato": old.exists() and sha(old) == item["sha256"]})
        res["novos"] += [f"{label}/{p.relative_to(base).as_posix()}" for p in sorted(base.rglob("*"))
                         if p.is_file() and p.relative_to(base).as_posix() not in listed and "__pycache__" not in p.parts]
    res["tudo_ok"] = not res["diferentes"] and not res["ausentes"]
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({k: (v if not isinstance(v, (list, dict)) else len(v)) for k, v in res.items()}, ensure_ascii=False))
    if not res["tudo_ok"]:
        sys.exit("a cadeia do pacote não reproduz a dos scripts (prova_equivalencia.json)")


if __name__ == "__main__":
    main()
