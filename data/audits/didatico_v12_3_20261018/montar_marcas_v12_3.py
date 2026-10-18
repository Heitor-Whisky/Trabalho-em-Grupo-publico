"""Marcas por linha da base v12.3 (inputs.row_flags): as da v12.2, mais duas da capitalização corrigida.

Executar da raiz, depois de data/research/ff3_capitalizacao_v12_3_20261018/corrigir.py e da formação v12.3:
    python data/audits/didatico_v12_3_20261018/montar_marcas_v12_3.py
As marcas da v12.2 (data/audits/didatico_v12_2_20261017/marcas_v12_2.csv) não mudam: a contabilidade, as janelas e os sinais de mercado da
formação v12.3 são os da v12.2 (trava da formação v12.3). Acrescenta, nas linhas de formação cujo mês está na tabela de correções
(correcoes_capitalizacao.csv):
1. capitalizacao_direitos_economicos: valor das ON de Gol, Azul e Track & Field pela razão de direitos econômicos (escolha metodológica de
   18/10/2026); cenário sem_direitos_economicos e variante convencao_ff3 da estimação;
2. capitalizacao_corrigida: quantidade corrigida por potência de 10 ou PN pela unit (erros com evidência); cenário sem_capitalizacao_corrigida;
3. capitalizacao_restrita: valor de mercado restrito (nulo) pelas regras 2 e 3 da correção (achado R1 da auditoria independente da v12.3);
   cenário sem_capitalizacao_restrita;
4. evento_societario_sem_alerta: linhas cujo retorno ou fundamento atravessa um evento societário sem alerta de comparabilidade (achado E2
   da auditoria independente: Odontoprev, incorporação com a Bradesco Saúde em maio de 2026; formações de 31/03/2026, janela que atravessa
   o evento, e 30/06/2026, fundamentos anteriores ao evento); cenário sem_evento_societario_sem_alerta.
Saídas: marcas_v12_3.csv e resumo_marcas_v12_3.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V122 = ROOT / "data/audits/didatico_v12_2_20261017/marcas_v12_2.csv"
FIXES = ROOT / "data/research/ff3_capitalizacao_v12_3_20261018/correcoes_capitalizacao.csv"
FORMATION = ROOT / "data/audits/formacao_v12_3_20261018/resultado/painel_formacao.parquet"
KEY = ["company_id", "formation_date"]
TYPES = {"capitalizacao_direitos_economicos": ["direitos_economicos_classe"], "capitalizacao_corrigida": ["escala_potencia_10", "classe_pela_unit"],
         "capitalizacao_restrita": ["transitorio_sem_evidencia", "caso_examinado"]}
EVENTS = [("BR_CVM_020125", "2026-03-31"), ("BR_CVM_020125", "2026-06-30")]


def main():
    marks = pl.read_csv(V122, infer_schema_length=0)
    flags = [c for c in marks.columns if c not in KEY]
    rows = pl.read_parquet(FORMATION, columns=KEY).with_columns(pl.col("formation_date").cast(pl.String), pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes"))
    fixes = pl.read_csv(FIXES, infer_schema_length=0)
    out = marks
    counts = {}
    for name, kind in TYPES.items():
        hit = rows.join(fixes.filter(pl.col("tipo").is_in(kind)).select("company_id", "ano_mes").unique(), on=["company_id", "ano_mes"], how="semi").select(
            KEY).with_columns(pl.lit("true").alias(name))
        counts[name] = hit.height
        out = out.join(hit, on=KEY, how="full", coalesce=True)
    ev = pl.DataFrame({"company_id": [c for c, _ in EVENTS], "formation_date": [d for _, d in EVENTS], "evento_societario_sem_alerta": ["true"] * len(EVENTS)})
    counts["evento_societario_sem_alerta"] = ev.height
    out = out.join(ev, on=KEY, how="full", coalesce=True)
    out = out.with_columns([pl.col(c).fill_null("false") for c in flags + list(TYPES) + ["evento_societario_sem_alerta"]]).sort(KEY)
    if out.select(KEY).is_duplicated().any():
        raise SystemExit("chave repetida")
    same = out.select(marks.columns).join(marks, on=marks.columns, how="semi").height
    target = O / "marcas_v12_3.csv"
    out.write_csv(target)
    summary = {"linhas": out.height, "linhas_v12_2": marks.height, "linhas_v12_2_intactas": same, **counts,
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [V122, FIXES, FORMATION]}, "code_sha256": compute_file_sha256(Path(__file__)),
               "output_sha256": compute_file_sha256(target)}
    (O / "resumo_marcas_v12_3.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1))
    if same != marks.height:
        raise SystemExit("marcas da v12.2 alteradas")


if __name__ == "__main__":
    main()
