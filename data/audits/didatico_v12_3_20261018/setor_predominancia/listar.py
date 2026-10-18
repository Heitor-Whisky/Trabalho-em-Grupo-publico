"""Lista as demonstrações financeiras anuais completas (IPE da CVM) das companhias "Emp. Adm. Part. - Sem Setor Principal" da base v12.2.

Executar da raiz: python data/audits/didatico_v12_3_20261018/setor_predominancia/listar.py
Lê, só para leitura, as cópias anuais do índice IPE do E08 (e do E13 onde houver) e a base v12.2. Grava candidatos.csv: uma linha por
companhia e exercício com a demonstração anual completa mais recente entregue (Categoria "Dados Econômico-Financeiros", tipos
"Demonstrações Financeiras Anuais Completas" ou "Demonstrações Financeiras em Padrões Internacionais"), com o protocolo e o link do RAD,
e a marca escolhido para o primeiro, o do meio e o último exercício do período da companhia na base. A RJ Capital (3 linhas de 2013-2014,
nenhuma no conjunto mercado) fica fora do levantamento.
"""
import io
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EV = ROOT / "data/audits/revisao_v11_20261004/evidencias"
BASE = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet"
TYPES = ["Demonstrações Financeiras Anuais Completas", "Demonstrações Financeiras em Padrões Internacionais"]
SKIP = {"BR_CVM_022330"}


def main():
    b = pd.read_parquet(BASE, columns=["company_id", "name", "sector", "formation_date"])
    b = b[b.sector.str.contains("Sem Setor Principal") & ~b.company_id.isin(SKIP)]
    span = b.groupby(["company_id", "name"]).formation_date.agg(["min", "max"]).reset_index()
    cods = {int(c[-6:]): c for c in span.company_id}
    parts = []
    for ano in range(2012, 2027):
        f = EV / "E08_saidas_opa/fontes" / f"ipe_cia_aberta_{ano}.zip"
        if not f.exists():
            f = EV / "E13_eventos_comparabilidade/fontes" / f"ipe_cia_aberta_{ano}.zip"
        z = zipfile.ZipFile(f)
        d = pd.read_csv(io.BytesIO(z.read([x for x in z.namelist() if x.endswith(".csv")][0])), sep=";", encoding="latin1", dtype=str, on_bad_lines="skip")
        d = d[pd.to_numeric(d.Codigo_CVM, errors="coerce").isin(cods) & d.Categoria.eq("Dados Econômico-Financeiros") & d.Tipo.isin(TYPES)]
        parts.append(d.assign(indice=str(f.relative_to(ROOT)).replace("\\", "/")))
    ipe = pd.concat(parts, ignore_index=True)
    ipe["company_id"] = pd.to_numeric(ipe.Codigo_CVM).map(cods)
    ipe["exercicio"] = pd.to_datetime(ipe.Data_Referencia, errors="coerce").dt.year
    ipe["tipo_ordem"] = ipe.Tipo.map({t: i for i, t in enumerate(TYPES)})
    ipe = ipe.dropna(subset=["exercicio"]).sort_values(["company_id", "exercicio", "tipo_ordem", "Data_Entrega"])
    ipe = ipe.groupby(["company_id", "exercicio"]).tail(1)  # latest delivery of the preferred type
    out = ipe.merge(span, on="company_id")
    out = out[(out.exercicio >= out["min"].dt.year - 1) & (out.exercicio <= out["max"].dt.year)]
    pick = []
    for cid, g in out.groupby("company_id"):
        ys = sorted(g.exercicio.astype(int).unique())
        pick += [(cid, y) for y in {ys[0], ys[len(ys) // 2], ys[-1]}]
    out["escolhido"] = [(c, int(y)) in set(pick) for c, y in zip(out.company_id, out.exercicio)]
    out["numProtocolo"] = out.Link_Download.str.extract(r"numProtocolo=(\d+)")[0]
    cols = ["company_id", "name", "exercicio", "Tipo", "Data_Referencia", "Data_Entrega", "Versao", "Protocolo_Entrega", "numProtocolo", "Link_Download",
            "escolhido", "indice"]
    out[cols].sort_values(["company_id", "exercicio"]).to_csv(O / "candidatos.csv", index=False, encoding="utf-8")
    print(out[out.escolhido][["company_id", "name", "exercicio", "Tipo"]].to_string())


if __name__ == "__main__":
    main()
