"""Pendência Eletropaulo 30/06/2018 (formação v12): baixa do RAD/ENET da CVM os documentos da Eletropaulo (CVM 14176) de
06 a 09/2018 que tratam da janela 2018-07-02 a 2018-10-01: resultado do leilão de 04/06/2018, pagamento das ações remanescentes
(direito de venda depois da OPA), aumento de capital por subscrição privada (fato relevante, aviso aos acionistas, ata da RCA,
rateio de sobras e homologação). Registra cada arquivo em fontes.json pelo baixar.py desta pasta; a data de disponibilidade é a
Data_Entrega do índice IPE 2018.

Executar da raiz do projeto:
  python data/audits/formacao_v12_20261017/pendencias/eletropaulo_20180630/baixar_lote.py
Entrada: índice IPE 2018 já baixado no E08 da revisão v11
  (data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/fontes/ipe_cia_aberta_2018.zip, sha256 conferido abaixo).
Saídas: fontes/*.pdf, fontes.json, ipe_eletropaulo_2018.csv (recorte do índice usado). Idempotente.
"""
import csv
import hashlib
import io
import sys
import time
import zipfile
from pathlib import Path

O = Path(__file__).resolve().parent
ROOT = O.parents[4]
sys.path.insert(0, str(O))
import baixar  # noqa: E402

IPE = ROOT / "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/fontes/ipe_cia_aberta_2018.zip"
IPE_SHA = "8bc30f64ec4e2b2ec6805de1fa97afd10d8790d2334a6350b71221661ccdf9ea"
# (protocolo no link do ENET, arquivo, descrição curta)
DOCS = [
    ("626969", "CVM_ELETROPAULO_2018-06-04_FR_resultado_leilao", "Fato Relevante: resultado do leilão da OPA para aquisição do controle"),
    ("630444", "CVM_ELETROPAULO_2018-06-27_CM_acoes_remanescentes", "Comunicado ao Mercado: pagamento das ações remanescentes"),
    ("631766", "CVM_ELETROPAULO_2018-07-06_CM_acoes_remanescentes", "Comunicado ao Mercado: pagamento das ações remanescentes"),
    ("632893", "CVM_ELETROPAULO_2018-07-13_CM_acoes_remanescentes", "Comunicado ao Mercado: pagamento das ações remanescentes"),
    ("634131", "CVM_ELETROPAULO_2018-07-26_FR_aumento_capital", "Fato Relevante: aumento de capital"),
    ("634166", "CVM_ELETROPAULO_2018-07-27_Aviso_aumento_capital", "Aviso aos Acionistas: aumento de capital por subscrição privada deliberado em RCA"),
    ("634167", "CVM_ELETROPAULO_2018-07-27_Aviso_aumento_capital_outros", "Aviso aos Acionistas (outros avisos): aumento de capital por subscrição privada"),
    ("640084", "CVM_ELETROPAULO_2018-09-04_Aviso_rateio_sobras", "Aviso aos Acionistas: rateio de sobras"),
    ("642189", "CVM_ELETROPAULO_2018-09-18_Aviso_fim_sobras", "Aviso aos Acionistas: fim do período de sobras"),
]


def ipe_rows():
    data = IPE.read_bytes()
    if hashlib.sha256(data).hexdigest() != IPE_SHA:
        raise SystemExit("sha256 do índice IPE 2018 diferente do registrado")
    text = zipfile.ZipFile(io.BytesIO(data)).read("ipe_cia_aberta_2018.csv").decode("latin1")
    rows = [r for r in csv.DictReader(io.StringIO(text), delimiter=";")
            if r["Codigo_CVM"].lstrip("0") == "14176" and "2018-06-01" <= r["Data_Entrega"] <= "2018-10-15"]
    with open(O / "ipe_eletropaulo_2018.csv", "w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


def main():
    rows = ipe_rows()
    for proto, name, desc in DOCS:
        hit = [r for r in rows if f"numProtocolo={proto}&" in r["Link_Download"]]
        if len(hit) != 1:
            raise SystemExit(f"{proto}: {len(hit)} linhas no IPE")
        r = hit[0]
        full = (f"Eletropaulo, {desc} (IPE: {r['Categoria']}; {r['Tipo'] or ''}; {r['Especie'] or ''}; assunto "
                f"'{(r['Assunto'] or '').strip()}'; Data_Referencia {r['Data_Referencia']}; protocolo {r['Protocolo_Entrega']}, "
                f"versão {r['Versao']})")
        if any(x["arquivo"].startswith(f"fontes/{name}.") for x in baixar.load()):
            print("já registrado:", name)
            continue
        baixar.main(r["Link_Download"], name + ".pdf", full, r["Data_Entrega"][:10])
        time.sleep(1.0)


if __name__ == "__main__":
    main()
