"""E9p, passo 7 (cópia do e9l_11_apagar_e9l.py): apaga C:/motor_execucoes/fase_e_20261214/e9p (autorizado pelo Heitor em 14/12/2026 22:45 UTC, cartão "Apagar no PC a pasta de trabalho da prova E9p?": "Apagar agora"; PR 109 mesclado, 145c3c9),
depois de registrar caminho, tamanho e sha256 de cada arquivo. Recusa tudo se houver ponto de reanálise (junction ou link) na árvore;
não segue links. Uso: python e9p_7_apagar_e9p.py <saida apagado.csv>"""
import csv, hashlib, os, shutil, stat, sys
from pathlib import Path
ALVO = Path("C:/motor_execucoes/fase_e_20261214/e9p")
assert ALVO.is_dir() and not ALVO.is_symlink()
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
def reanalise(p):
    return bool(os.lstat(p).st_file_attributes & REPARSE)
assert not reanalise(ALVO), "o alvo é junction"
linhas, total = [], 0
for raiz, dirs, arqs in os.walk(ALVO, followlinks=False):
    for d in dirs:
        assert not reanalise(os.path.join(raiz, d)), f"junction: {os.path.join(raiz, d)}"
    for a in arqs:
        p = os.path.join(raiz, a)
        assert not reanalise(p), f"link: {p}"
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 22), b""):
                h.update(b)
        n = os.path.getsize(p); total += n
        linhas.append({"caminho": Path(p).as_posix(), "bytes": n, "sha256": h.hexdigest()})
with open(sys.argv[1], "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=["caminho", "bytes", "sha256"]); w.writeheader(); w.writerows(sorted(linhas, key=lambda r: r["caminho"]))
print(len(linhas), "arquivos,", round(total / 2**30, 2), "GiB registrados")
shutil.rmtree(ALVO)
print("apagado:", not ALVO.exists())
