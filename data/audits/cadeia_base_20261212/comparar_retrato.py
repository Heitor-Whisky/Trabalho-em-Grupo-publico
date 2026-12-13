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
- arquivo novo que o retrato não tem (aberturas/<etapa>.csv, a lista da vigia) fica listado, sem reprovar;
- o id da execução da trava-mestra (campo "execucao" nos JSON, coluna "execucao" nos CSVs) muda a cada execução: o JSON é comparado sem o campo, e o
  CSV sem a coluna, com as mesmas linhas na mesma ordem (conferência estrita da revisão do PR 74, M4);
- um sha256 citado num recibo pode diferir quando o arquivo citado foi aceito por uma das regras acima (igual trocando pastas, só código, só a
  execução): o comparador guarda o par (sha256 da referência, sha256 da prova) de cada arquivo aceito e aceita o campo que troca um pelo outro,
  até não aceitar mais nada (um recibo pode citar outro). Assim a prova chega a tudo_ok sozinha, sem leitura à mão das diferenças.
Grava o resultado (tudo_ok, iguais, recibos com campo de código diferente, diferentes, ausentes, sem par) e sai com código 1 se algo reprova.
"""
import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

CODE_FIELDS = {"identidade"}
RUN_FIELD = "execucao"  # o id da execução da trava-mestra (marketdata/validation/delivery_lock.py)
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


def drop_run(value):
    if isinstance(value, dict):
        return {k: drop_run(v) for k, v in value.items() if k != RUN_FIELD}
    if isinstance(value, list):
        return [drop_run(v) for v in value]
    return value


def strip(value: dict, name: str) -> dict:
    out = {k: v for k, v in drop_run(value).items() if k not in CODE_FIELDS}
    if name.endswith("preflight.json"):
        for *parents, last in PREFLIGHT_FIELDS:
            node = out
            for k in parents:
                node = node.get(k, {}) if isinstance(node, dict) else {}
            if isinstance(node, dict):
                node.pop(last, None)
    return out


def same_without_run(a: str, b: str) -> bool:
    """Dois CSVs iguais tirando a coluna do id da execução: o mesmo cabeçalho e as mesmas linhas, na mesma ordem."""
    ra, rb = list(csv.reader(io.StringIO(a))), list(csv.reader(io.StringIO(b)))
    if not ra or not rb or ra[0] != rb[0] or RUN_FIELD not in ra[0] or len(ra) != len(rb):
        return False
    i = ra[0].index(RUN_FIELD)
    cut = lambda rows: [r[:i] + r[i + 1:] for r in rows]
    return cut(ra) == cut(rb)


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

    res = {"iguais": 0, "iguais_trocando_pastas": 0, "csv_sem_execucao": [], "recibos_so_codigo": {}, "sha_citado_de_arquivo_aceito": {},
           "diferentes": [], "ausentes": [], "sem_par": [], "novos": []}
    pares = {}  # sha256 da referência -> sha256 da prova, de cada arquivo aceito
    pendentes = []  # recibos JSON com campo diferente: voltam depois que os arquivos citados forem aceitos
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
            new_sha = sha(path)
            if new_sha == item["sha256"]:
                res["iguais"] += 1
                continue
            try:
                text = undo(path.read_bytes().decode("utf8"))  # bytes: sem trocar \r\n
            except UnicodeDecodeError:
                text = None
            if text is not None and hashlib.sha256(text.encode("utf8")).hexdigest() == item["sha256"]:
                res["iguais_trocando_pastas"] += 1
                pares[item["sha256"]] = new_sha
                continue
            old = old_base / name
            old_ok = old.exists() and sha(old) == item["sha256"]
            if name.endswith(".csv") and text is not None and old_ok and same_without_run(old.read_bytes().decode("utf8"), text):
                res["csv_sem_execucao"].append(f"{label}/{name}")
                pares[item["sha256"]] = new_sha
                continue
            if name.endswith(".json") and text is not None and old_ok:
                pendentes.append((f"{label}/{name}", name, json.loads(old.read_text("utf8")), json.loads(text), item["sha256"], new_sha))
                continue
            res["diferentes"].append({"arquivo": f"{label}/{name}", "sha256_antes": item["sha256"], "sha256_depois": new_sha, "copia_antiga_igual_ao_retrato": old_ok})
        res["novos"] += [f"{label}/{p.relative_to(base).as_posix()}" for p in sorted(base.rglob("*"))
                         if p.is_file() and p.relative_to(base).as_posix() not in listed and "__pycache__" not in p.parts]
    # recibos: aceita campo igual, ou sha256 de um arquivo aceito; repete enquanto algum recibo entra (um recibo cita outro)
    while True:
        rest = []
        for key, name, a, b, sha_a, sha_b in pendentes:
            fa, fb = flat(strip(a, name)), flat(strip(b, name))
            fields = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
            open_fields = [k for k in fields if not (isinstance(fa.get(k), str) and pares.get(fa[k]) == fb.get(k))]
            if open_fields:
                rest.append((key, name, a, b, sha_a, sha_b, open_fields))
                continue
            if fields:
                res["sha_citado_de_arquivo_aceito"][key] = fields
            res["recibos_so_codigo"][key] = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
            pares[sha_a] = sha_b
        if len(rest) == len(pendentes):
            res["diferentes"] += [{"arquivo": r[0], "campos": r[6][:30]} for r in rest]
            break
        pendentes = [r[:6] for r in rest]
    res["tudo_ok"] = not res["diferentes"] and not res["ausentes"]
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({k: (v if not isinstance(v, (list, dict)) else len(v)) for k, v in res.items()}, ensure_ascii=False))
    if not res["tudo_ok"]:
        sys.exit("a cadeia do pacote não reproduz a dos scripts (prova_equivalencia.json)")


if __name__ == "__main__":
    main()
