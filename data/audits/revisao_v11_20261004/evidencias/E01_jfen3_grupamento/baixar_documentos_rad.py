"""Seleciona no índice IPE 2026 da CVM os documentos da João Fortes (código CVM 7811) sobre o grupamento
e baixa cada um do RAD/ENET para fontes/, registrando em fontes.json.

Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E01_jfen3_grupamento/baixar_documentos_rad.py
"""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pandas as pd

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
from baixar import baixar  # noqa: E402

IPE = PASTA / "fontes" / "ipe_cia_aberta_2026.zip"


def indice_jfen() -> pd.DataFrame:
    z = zipfile.ZipFile(IPE)
    df = pd.read_csv(io.BytesIO(z.read("ipe_cia_aberta_2026.csv")), sep=";", encoding="latin1",
                     dtype=str, on_bad_lines="warn")
    j = df[df["Codigo_CVM"].astype(str).str.lstrip("0") == "7811"].copy()
    j = j[~j["Categoria"].str.contains("Valores Mobili", na=False)]
    return j.sort_values(["Data_Entrega", "Protocolo_Entrega"])


def main() -> None:
    j = indice_jfen()
    j.to_csv(PASTA / "indice_ipe_2026_joao_fortes.csv", index=False, encoding="utf-8")
    texto = (j["Assunto"].fillna("") + " " + j["Tipo"].fillna("")).str.lower()
    alvo = j[texto.str.contains("grupament") | j["Categoria"].isin(["Fato Relevante", "Comunicado ao Mercado",
                                                                     "Aviso aos Acionistas"])]
    for _, r in alvo.iterrows():
        cat = str(r["Categoria"]).split()[0].lower()
        tipo = str(r["Tipo"]).replace(" ", "_").replace("/", "-")[:20]
        esp = str(r["Especie"]).replace(" ", "_")[:30] if isinstance(r["Especie"], str) else "doc"
        prot = r["Protocolo_Entrega"]
        nome = f"{r['Data_Entrega']}_{cat}_{tipo}_{esp}_{prot}.bin"
        desc = (f"RAD/CVM João Fortes: {r['Categoria']} | {r['Tipo']} | {r['Especie']} | assunto: {r['Assunto']} | "
                f"data de referência {r['Data_Referencia']} | protocolo {prot} v{r['Versao']}")
        baixar(r["Link_Download"], nome, desc, data_disp=r["Data_Entrega"])


if __name__ == "__main__":
    main()
