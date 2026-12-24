"""New texts of the dictionaries of a panel release and of its base (versionado/live/dicionario_base/<file>.json, 24/12/2026).

The panel release and the base inherit the texts of the previous delivery, and a new rule makes some of them old. One JSON per base version has them, by block:
``base`` (read by configurar-decisoes, marketdata/cadeia_base/decisoes.py) and ``painel`` (read by ``atualizar publicar --textos``), each with
- ``substitui``: {variable: {field: text}}, for variables the dictionary has; only the named fields change;
- ``acrescenta`` (base only; the panel's come from the rules' ``dicionario``): {variable: {definition, unit, formula, limitation}}, for variables it lacks;
- ``retira`` (base only): [variable] entries of columns that left."""
import json
from pathlib import Path

BLOCKS = {"base": ("acrescenta", "substitui", "retira"), "painel": ("substitui",)}


class TextError(ValueError):
    """A file of texts that does not say, field by field, what it changes."""


def read(path, block: str) -> dict:
    """{"acrescenta": {...}, "substitui": {...}, "retira": [...]} of ``block``, checked."""
    path = Path(path)
    try:
        data = json.loads(path.read_text("utf8"))
    except (OSError, ValueError) as error:
        raise TextError(f"textos do dicionário ilegíveis: {path}: {error}") from None
    found = data.get(block) if isinstance(data, dict) else None
    if not isinstance(found, dict) or set(found) - set(BLOCKS[block]):
        raise TextError(f"{path}: falta o bloco {block}, ou ele tem chave fora de {list(BLOCKS[block])}")
    out = {"acrescenta": found.get("acrescenta") or {}, "substitui": found.get("substitui") or {}, "retira": found.get("retira") or []}
    for key in ("acrescenta", "substitui"):
        for name, fields in out[key].items():
            if not isinstance(fields, dict) or not fields or not all(isinstance(v, str) for v in fields.values()):
                raise TextError(f"{path}: {block}.{key}.{name} tem de ser {{campo: texto}}")
    if not isinstance(out["retira"], list) or not all(isinstance(v, str) and v for v in out["retira"]):
        raise TextError(f"{path}: {block}.retira tem de ser uma lista de variáveis")
    names = [*out["acrescenta"], *out["substitui"], *out["retira"]]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise TextError(f"{path}: variável em mais de uma lista do bloco {block}: {twice}")
    return out
