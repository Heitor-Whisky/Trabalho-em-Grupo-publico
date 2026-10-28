"""Trava da Fase 3 da v16: o módulo marketdata.estimation, aplicado à base v15.5, reproduz a estimação entregue pela cadeia de scripts.

Executar da raiz, no P314, depois de rodar o módulo numa pasta fora do projeto:
    MKL_THREADING_LAYER=sequential python -m marketdata estimate examples/estimate_v15_5.json --output <pasta>
    python data/audits/estimacao_modulo_v16_20261028/trava_modulo_v16.py <pasta>
Compara cada saída com a de data/audits/estimacao_v15_5_20261028 pelas chaves (marketdata.estimation.compare): números iguais até a
tolerância relativa de 1e-9 (a da comparação da v15.3 com a v15.2; a MKL não garante os últimos algarismos) ou absoluta de 1e-12 (para
valores perto de zero: uma previsão de 0,0000115 pp diferiu em 1,4e-14, relativo 1,2e-9), NaN igual a NaN, textos e
inteiros iguais. As únicas diferenças admitidas são as do bootstrap dos efeitos fixos (novo na v16): as linhas com
modelo = efeitos_fixos_companhia_data em bootstrap_selvagem.csv, a coluna modelo nesse arquivo (as linhas da v15.5 são todas do MQO) e a
chave bootstrap_efeitos_fixos_p_menor_que_5pc no resumo das análises. Nos resumo.json fica fora só o campo base (caminho).
Grava trava_modulo_v16.json nesta pasta.
"""
import json
import sys
from pathlib import Path

import pandas as pd

from marketdata.estimation.compare import compare_json, compare_tables
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
OLD = ROOT / "data/audits/estimacao_v15_5_20261028"
LABEL = ["amostra", "winsorizacao", "variante", "dependente", "conjunto"]
REL_TOL, ABS_TOL = 1e-9, 1e-12  # relative of v15.3; absolute floor (pp) for values near zero, where a relative tolerance means nothing
SAME = ["amostra", "dependente", "par", "minimo_treino", "aplicacao_minimo"]
TABLES = [  # (new file, old file, keys)
    ("grade/dentro_da_amostra.csv", "v15_5/dentro_da_amostra.csv", LABEL + ["modelo", "variavel"]),
    ("grade/fora_da_amostra.csv", "v15_5/fora_da_amostra.csv", LABEL + ["minimo_treino", "modelo"]),
    ("grade/fora_da_amostra_por_ano.csv", "v15_5/fora_da_amostra_por_ano.csv", LABEL + ["minimo_treino", "ano", "modelo"]),
    ("grade/previsoes.parquet", "v15_5/previsoes.parquet", LABEL + ["minimo_treino", "company_id", "formation_date"]),
    ("mesma_amostra/comparacao_mesma_amostra.csv", "v15_5_mesma_amostra/comparacao_mesma_amostra.csv", SAME + ["modelo"]),
    ("mesma_amostra/comparacao_mesma_amostra_por_ano.csv", "v15_5_mesma_amostra/comparacao_mesma_amostra_por_ano.csv", SAME + ["ano", "modelo"]),
    ("mesma_amostra/previsoes_mesma_amostra.parquet", "v15_5_mesma_amostra/previsoes_mesma_amostra.parquet", SAME + ["company_id", "formation_date"]),
    ("analises/tabela_principal.csv", "analises_v15_5/tabela_principal.csv", ["conjunto", "modelo", "variavel"]),
    ("analises/magnitudes.csv", "analises_v15_5/magnitudes.csv", ["conjunto", "modelo", "variavel"]),
    ("analises/bootstrap_selvagem.csv", "analises_v15_5/bootstrap_selvagem.csv", ["conjunto", "modelo", "variavel"]),
    ("analises/driscoll_kraay.csv", "analises_v15_5/driscoll_kraay.csv", ["conjunto", "modelo", "variavel"]),
    ("analises/fora_da_amostra_testes.csv", "analises_v15_5/fora_da_amostra_testes.csv", ["conjunto", "minimo_treino", "modelo", "alvo"]),
    ("analises/quintis.csv", "analises_v15_5/quintis.csv", ["conjunto", "minimo_treino", "modelo", "alvo"]),
    ("analises/vif_por_periodo.csv", "analises_v15_5/vif_por_periodo.csv", ["periodo", "conjunto", "transformacao", "variavel"]),
]
JSONS = [("grade/resumo.json", "v15_5/resumo.json", ()), ("mesma_amostra/resumo.json", "v15_5_mesma_amostra/resumo.json", ()),
         ("analises/analises.json", "analises_v15_5/analises_v15_5.json", ("bootstrap_efeitos_fixos_p_menor_que_5pc",))]


def read(path):
    return pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)


def main(new_dir):
    new_dir = Path(new_dir).resolve()
    res = {"pasta_nova": new_dir.as_posix(), "tabelas": {}, "json": {}}
    for new_name, old_name, keys in TABLES:
        old_path = OLD / old_name
        if not old_path.exists():
            res["tabelas"][new_name] = {"ok": None, "nota": f"{old_name} não existe nesta máquina (fora do git)"}
            continue
        new, old = read(new_dir / new_name), read(old_path)
        admitted = {}
        if new_name.endswith("bootstrap_selvagem.csv"):
            old = old.assign(modelo="mqo_efeito_data")[["conjunto", "modelo"] + [c for c in old.columns if c not in ("conjunto",)]]
            admitted = dict(new_rows={"modelo": "efeitos_fixos_companhia_data"})
        r = compare_tables(new, old, keys, rel_tol=REL_TOL, abs_tol=ABS_TOL, **admitted)
        r["sha256_igual"] = compute_file_sha256(new_dir / new_name) == compute_file_sha256(old_path)
        r["ordem_das_colunas_igual"] = list(new.columns) == list(old.columns)
        res["tabelas"][new_name] = r
    for new_name, old_name, extra in JSONS:
        d = compare_json(json.loads((new_dir / new_name).read_text("utf8")), json.loads((OLD / old_name).read_text("utf8")),
                         ignore=("base",), new_keys=extra)
        res["json"][new_name] = {"ok": not d, "diferencas": d[:20], "total": len(d)}
    res["aprovada"] = all(r["ok"] is not False for r in res["tabelas"].values()) and all(r["ok"] for r in res["json"].values())
    (HERE / "trava_modulo_v16.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    for name, r in {**res["tabelas"], **res["json"]}.items():
        print(name, "ok" if r["ok"] else ("ausente" if r["ok"] is None else "DIFERE"),
              {k: r[k] for k in ("linhas_comuns", "so_na_nova", "so_na_anterior", "celulas_diferentes", "maior_diferenca_relativa") if k in r}
              if "linhas_comuns" in r else r.get("diferencas", "")[:3])
    print("aprovada:", res["aprovada"])


if __name__ == "__main__":
    main(sys.argv[1])
