"""Contract of verificacao.json, written by the independent adversarial verifier of an evidence theme.

{"tema": "E20", "verificador": "independente", "data": "2026-10-05",
 "itens": [{"id": "<company_id>|<formation_date>" or "<theme>-<key>", "veredito": "confirmado" | "refutado" | "inconclusivo",
            "decisao_final": "...", "valor_final": {"return": 0.1234} | null, "motivo": "..."}]}

Rule of every review since v11: a correction (or a decision) enters only when the verifier confirmed the item; refuted and
inconclusive items stay out, and an item proposed by the collector without a verdict is a failure of the theme.
"""
from __future__ import annotations

import json
from pathlib import Path

VERDICTS = {"confirmado", "refutado", "inconclusivo"}
REQUIRED = {"id", "veredito", "decisao_final", "motivo"}


def load_verification(path: Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    problems = [k for k in ("tema", "verificador", "data", "itens") if k not in data]
    if problems:
        raise ValueError(f"verificacao.json sem {problems}")
    for item in data["itens"]:
        missing = REQUIRED - set(item)
        if missing:
            raise ValueError(f"item {item.get('id')}: faltam {sorted(missing)}")
        if item["veredito"] not in VERDICTS:
            raise ValueError(f"item {item['id']}: veredito desconhecido {item['veredito']!r}")
    ids = [i["id"] for i in data["itens"]]
    if len(ids) != len(set(ids)):
        raise ValueError("ids repetidos na verificação")
    return data


def check_verification(path: Path, proposed_ids) -> dict:
    """Which proposed items may enter (confirmed), which stay out, and which have no verdict (a failure)."""
    data = load_verification(path)
    by_id = {i["id"]: i for i in data["itens"]}
    proposed = list(proposed_ids)
    confirmed = [i for i in proposed if by_id.get(i, {}).get("veredito") == "confirmado"]
    out = [i for i in proposed if i in by_id and by_id[i]["veredito"] != "confirmado"]
    without = [i for i in proposed if i not in by_id]
    return {"tema": data["tema"], "confirmados": confirmed, "fora_por_veredito": out, "sem_veredito": without, "ok": not without}
