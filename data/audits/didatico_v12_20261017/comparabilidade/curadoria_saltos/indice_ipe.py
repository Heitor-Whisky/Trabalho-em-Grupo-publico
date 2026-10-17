"""Índice IPE (fatos relevantes, comunicados, avisos e reuniões da administração) das companhias dos 56 saltos, sem filtro de assunto.

Executar da raiz: python data/audits/didatico_v12_20261017/comparabilidade/curadoria_saltos/indice_ipe.py
Lê, só para leitura, as cópias anuais do índice IPE do E08 (e do E13 onde houver), as mesmas que o E13b usou. Grava ipe_saltos.csv:
as entradas entregues de 45 dias antes de ref_anterior a 75 dias depois de reference_date de cada salto, com o protocolo e o link do RAD.
"""
import io
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EV = ROOT / "data/audits/revisao_v11_20261004/evidencias"
CATS = {"Fato Relevante", "Comunicado ao Mercado", "Aviso aos Acionistas", "Reunião da Administração", "Assembleia"}
ALIAS = {23493: 27740}


def main():
    s = pd.read_csv(O / "saltos_v12.csv", parse_dates=["ref_anterior", "reference_date"])
    cods = {int(c[-6:]) for c in s.company_id} | set(ALIAS)
    partes = []
    for ano in range(2010, 2027):
        f = EV / "E08_saidas_opa/fontes" / f"ipe_cia_aberta_{ano}.zip"
        if not f.exists():
            f = EV / "E13_eventos_comparabilidade/fontes" / f"ipe_cia_aberta_{ano}.zip"
        z = zipfile.ZipFile(f)
        n = [x for x in z.namelist() if x.endswith(".csv")][0]
        d = pd.read_csv(io.BytesIO(z.read(n)), sep=";", encoding="latin1", dtype=str, on_bad_lines="skip")
        d = d[pd.to_numeric(d.Codigo_CVM, errors="coerce").isin(cods) & d.Categoria.isin(CATS)]
        partes.append(d.assign(indice=str(f.relative_to(ROOT)).replace("\\", "/")))
    ipe = pd.concat(partes, ignore_index=True)
    ipe["cod_painel"] = pd.to_numeric(ipe.Codigo_CVM).replace(ALIAS)
    ipe["entrega"] = pd.to_datetime(ipe.Data_Entrega, errors="coerce")
    ipe["numProtocolo"] = ipe.Link_Download.fillna("").str.extract(r"numProtocolo=(\d+)")[0]
    out = []
    for r in s.itertuples():
        x = ipe[(ipe.cod_painel == int(r.company_id[-6:])) & (ipe.entrega >= r.ref_anterior - pd.Timedelta(days=45))
                & (ipe.entrega <= r.reference_date + pd.Timedelta(days=75))]
        out.append(x.assign(salto_id=r.salto_id, company_id=r.company_id))
    cols = ["salto_id", "company_id", "Nome_Companhia", "Categoria", "Tipo", "Especie", "Assunto", "Data_Referencia", "Data_Entrega",
            "Protocolo_Entrega", "Versao", "numProtocolo", "Link_Download", "indice"]
    o = pd.concat(out, ignore_index=True)
    o[[c for c in cols if c in o.columns]].to_csv(O / "ipe_saltos.csv", index=False, encoding="utf-8")
    print(len(o))


if __name__ == "__main__":
    main()
