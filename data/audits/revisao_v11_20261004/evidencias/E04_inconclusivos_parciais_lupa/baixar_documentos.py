"""Baixa do RAD/CVM os avisos aos acionistas, fatos relevantes e atas que definem os proventos e a subscrição do E04.

Lê ipe_candidatos.csv (gerado por listar_ipe.py) e baixa só as linhas selecionadas abaixo (por alvo, data de entrega,
categoria e trecho do assunto). Cada download vai para fontes/ e é registrado em fontes.json (baixar.py).

Uso (da raiz do projeto): python .../baixar_documentos.py
"""
import re
import sys
import time
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
from baixar import baixar  # noqa: E402

# (alvo, data de entrega, categoria, trecho do assunto ou tipo)
SELECAO = [
    ("BRAP3_2014", "2014-04-28", "Fato Relevante", "dividendos"),
    ("BRAP3_2020", "2020-11-11", "Aviso aos Acionistas", "dividendos"),
    ("BRAP3_2020", "2020-10-30", "Fato Relevante", "dividendos"),
    ("BRAP3_2020", "2020-11-27", "Reunião da Administração", "Pagamento de dividendos"),
    ("CSNA3_2013", "2013-11-13", "Aviso aos Acionistas", "Dividendos"),
    ("CSNA3_2013", "2013-11-13", "Reunião da Administração", "dividendos"),
    ("VLID3_2025", "2025-02-18", "Aviso aos Acionistas", "Dividendos"),
    ("VLID3_2025", "2025-03-13", "Aviso aos Acionistas", "Dividendos"),
    ("VLID3_2025", "2025-02-18", "Reunião da Administração", "Dividendos"),
    ("TPIS3_2023", "2023-04-27", "Aviso aos Acionistas", "Dividendos"),
    ("TPIS3_2023", "2023-04-27", "Fato Relevante", "Grupamento"),
    ("TPIS3_2023", "2023-04-27", "Assembleia", "Conselho Fiscal"),
    ("GRND3_2017", "2017-04-10", "Aviso aos Acionistas", "Dividendos"),
    ("GRND3_2017", "2017-04-27", "Aviso aos Acionistas", "distribuição"),
    ("GRND3_2017", "2017-06-08", "Assembleia", "Destinação"),
    ("CYRE3_2015", "2015-04-28", "Aviso aos Acionistas", "Dividendos"),
    ("CYRE3_2015", "2015-04-28", "Assembleia", "Resultados"),
    ("LEVE3_2014", "2014-04-23", "Aviso aos Acionistas", "Dividendos"),
    ("LEVE3_2014", "2014-04-23", "Assembleia", "Destinação"),
    ("LEVE3_2014", "2014-04-23", "Reunião da Administração", "juros"),
    ("HBOR3_2025", "2025-12-30", "Fato Relevante", "Dividendos"),
    ("HBOR3_2025", "2025-12-30", "Reunião da Administração", "Dividendos"),
    ("LUPA3_2014", "2014-07-22", "Aviso aos Acionistas", "aumento do capital"),
    ("LUPA3_2014", "2014-07-22", "Reunião da Administração", "aumento do capital"),
    ("LUPA3_2014", "2014-08-22", "Aviso aos Acionistas", "prorrogação"),
    ("LUPA3_2014", "2014-09-03", "Aviso aos Acionistas", "Subscrição"),
    ("LUPA3_2014", "2014-09-15", "Aviso aos Acionistas", "Rateio"),
    ("LUPA3_2014", "2014-09-30", "Aviso aos Acionistas", "Fim"),
    ("LUPA3_2014", "2014-10-02", "Aviso aos Acionistas", "Restituição"),
    ("LUPA3_2014", "2014-09-30", "Reunião da Administração", "Homologação"),
    ("LUPA3_2014", "2014-07-25", "Comunicado ao Mercado", "atípicas"),
    ("LUPA3_2014", "2014-07-14", "Fato Relevante", "acordo de investimento"),
]


def vazio(p: Path) -> bool:
    b = p.read_bytes()
    return len(b) < 6000 and b"ENET Download de Documento" in b


def curto(s, n=40):
    return re.sub(r"[^0-9A-Za-zÀ-ú]+", "_", str(s or ""))[:n].strip("_")


def main():
    c = pl.read_csv(PASTA / "ipe_candidatos.csv", infer_schema_length=0)
    feitos = 0
    for alvo, entrega, cat, trecho in SELECAO:
        x = c.filter((pl.col("alvo") == alvo) & (pl.col("Data_Entrega") == entrega) & (pl.col("Categoria") == cat)
                     & pl.col("Assunto").fill_null("").str.to_lowercase().str.contains(trecho.lower(), literal=True))
        if x.height == 0:
            print("SEM LINHA:", alvo, entrega, cat, trecho)
            continue
        for i, r in enumerate(x.iter_rows(named=True)):
            url = r["Link_Download"]
            nome = f"{alvo}_{entrega}_{curto(cat, 12)}_{curto(r['Tipo'], 12)}_{curto(r['Assunto'], 30)}_{i}.bin"
            desc = (f"RAD/CVM {r['Nome_Companhia']}: {cat} | {r['Tipo']} | {r['Especie']} | assunto: {r['Assunto']} | "
                    f"data de referência {r['Data_Referencia']} | protocolo {r['Protocolo_Entrega']} v{r['Versao']}")
            for tentativa in range(4):  # o ENET às vezes devolve uma página vazia (~4 kB); repete até vir o documento
                try:
                    destino = baixar(url, nome, desc, entrega, refazer=tentativa > 0)
                except Exception as e:  # registra a falha e segue
                    print("FALHA", alvo, entrega, cat, url, e)
                    break
                if not vazio(destino):
                    feitos += 1
                    break
                time.sleep(2)
            else:
                print("PÁGINA VAZIA APÓS 4 TENTATIVAS:", nome)
    print("baixados:", feitos)


if __name__ == "__main__":
    main()
