"""Gera requirements.lock: o fechamento das dependências do projeto (runtime + yahoo + collectors + dev) como resolvidas no ambiente.

Executar da raiz, com o Python do ambiente da pesquisa (Anaconda P314): python scripts/gerar_lock.py
Lê os metadados instalados de marketdata-mestrado (instalação editável do pacote marketdata) e percorre as dependências com os marcadores do ambiente; os pacotes
do Conda que o projeto não usa ficam de fora.
"""
import platform
import sys
from datetime import date
from importlib.metadata import PackageNotFoundError, distribution

from packaging.markers import default_environment
from packaging.requirements import Requirement


def closure(root="marketdata-mestrado", extras=frozenset({"yahoo", "collectors", "dev"})):
    env = default_environment()
    seen, stack = {}, [(root, set(extras))]
    while stack:
        name, wanted = stack.pop()
        try:
            dist = distribution(name)
        except PackageNotFoundError:
            continue
        key = dist.metadata["Name"].lower().replace("_", "-")
        if key in seen and wanted <= seen[key][1]:
            continue
        seen[key] = (dist.version, seen.get(key, (None, set()))[1] | wanted)
        for raw in dist.requires or []:
            req = Requirement(raw)
            if req.marker:
                if "extra" in str(req.marker):
                    if not any(req.marker.evaluate(dict(env, extra=e)) for e in wanted):
                        continue
                elif not req.marker.evaluate(dict(env, extra="")):
                    continue
            stack.append((req.name, set(req.extras)))
    seen.pop(root, None)
    return {k: v[0] for k, v in sorted(seen.items())}


def main():
    pins = closure()
    head = [f"# {platform.system()}, Python {platform.python_version()} ({sys.prefix}); resolved {date.today().isoformat()}.",
            "# Project runtime + dev + yahoo + collectors dependency closure; excludes unrelated Conda packages."]
    open("requirements.lock", "w", encoding="utf8").write("\n".join(head + [f"{k}=={v}" for k, v in pins.items()]) + "\n")
    print(len(pins), "pacotes")


if __name__ == "__main__":
    main()
