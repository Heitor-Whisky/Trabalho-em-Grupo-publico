"""E20 (revisão v11.2): baixa do RAD/ENET da CVM os documentos escolhidos em ipe_casos_e20.csv (fatos relevantes, avisos,
comunicados e atas das três conversões de PN em ON) e registra cada um em fontes.json pelo baixar.py. A data de disponibilidade é a
Data_Entrega do IPE.

Executar da raiz do projeto (depois de extrair_ipe.py):
  python data/audits/revisao_v11_2_20261005/evidencias/E20_conversoes_pn_on/baixar_lote.py
Idempotente: o que já está registrado não é baixado de novo. Os três fatos relevantes principais (protocolos 299526, 587312 e
740566) já estavam no E08 da revisão v11 (data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/fontes); são baixados de novo
pelo mesmo link e o sha256 é comparado com o registrado no fontes.json do E08 (campo "conferencia_e08" acrescentado ao registro).
"""
import json
import sys
import time
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
ROOT = O.parents[4]
sys.path.insert(0, str(O))
import baixar  # noqa: E402

E08 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa"
# (caso, protocolo no link do ENET, arquivo, descrição curta, arquivo do E08 ou None)
DOCS = [
    ("Ultrapar", "283462", "CVM_ULTRAPAR_2011-04-04_FR_proposta_conversao", "Ultrapar, Fato Relevante: acordo de acionistas condicionado à conversão das PN em ON (proposta)", None),
    ("Ultrapar", "295964", "CVM_ULTRAPAR_2011-06-28_AGE_ata", "Ultrapar, ata da AGE de 28/06/2011 (Novo Mercado, conversão da totalidade das PN em ON)", None),
    ("Ultrapar", "295966", "CVM_ULTRAPAR_2011-06-28_AGESP_ata", "Ultrapar, ata da AGESP dos titulares de PN de 28/06/2011 (conversão)", None),
    ("Ultrapar", "295970", "CVM_ULTRAPAR_2011-06-28_Aviso_conversao_retirada", "Ultrapar, Aviso aos Acionistas: conversão de ações e direito de retirada", None),
    ("Ultrapar", "299526", "CVM_ULTRAPAR_2011-08-01_FR_data_conversao", "Ultrapar, Fato Relevante: data da conversão de cada PN em uma ON e da listagem no Novo Mercado", "UGPA4_2011-08-01_fr_299526.pdf"),
    ("Ultrapar", "301144", "CVM_ULTRAPAR_2011-08-10_Aviso_dividendos", "Ultrapar, Aviso aos Acionistas: dividendos (RCA de 10/08/2011)", None),
    ("Ultrapar", "301117", "CVM_ULTRAPAR_2011-08-10_RCA_ata_dividendos", "Ultrapar, ata do Conselho de Administração de 10/08/2011: distribuição de dividendos", None),
    ("Ultrapar", "302046", "CVM_ULTRAPAR_2011-08-17_CM_custodia", "Ultrapar, Comunicado ao Mercado: custódia das ações (conversão)", None),
    ("Eletropaulo", "579257", "CVM_ELETROPAULO_2017-09-12_FR_aprovacao_AGE", "Eletropaulo, Fato Relevante: aprovação em AGE da migração ao Novo Mercado", None),
    ("Eletropaulo", "579373", "CVM_ELETROPAULO_2017-09-12_AGE_ata", "Eletropaulo, ata da AGE de 12/09/2017 (Novo Mercado e conversão das PN em ON)", None),
    ("Eletropaulo", "579374", "CVM_ELETROPAULO_2017-09-12_AGESP_ata", "Eletropaulo, ata da AGESP dos titulares de PN de 12/09/2017 (ratificação da conversão)", None),
    ("Eletropaulo", "580586", "CVM_ELETROPAULO_2017-09-28_Aviso_retirada", "Eletropaulo, Aviso aos Acionistas: direito de retirada", None),
    ("Eletropaulo", "584358", "CVM_ELETROPAULO_2017-11-01_Aviso_retirada", "Eletropaulo, Aviso aos Acionistas: direito de retirada, migração ao Novo Mercado", None),
    ("Eletropaulo", "584683", "CVM_ELETROPAULO_2017-11-06_Aviso_migracao", "Eletropaulo, Aviso aos Acionistas: migração ao Novo Mercado e pagamento do direito de retirada", None),
    ("Eletropaulo", "587312", "CVM_ELETROPAULO_2017-11-22_FR_conversao", "Eletropaulo, Fato Relevante: conversão das PN (ELPL4) em ON (ELPL3), Novo Mercado a partir de 27/11/2017", "ELPL4_2017-11-22_fr_587312.pdf"),
    ("Eletropaulo", "590272", "CVM_ELETROPAULO_2017-12-13_Aviso_dividendos_JCP", "Eletropaulo, Aviso aos Acionistas: dividendos/juros sobre capital próprio", None),
    ("GPA", "723440", "CVM_GPA_2019-11-28_FR_proposta_novo_mercado", "GPA, Fato Relevante: aprovação da proposta de migração ao Novo Mercado", None),
    ("GPA", "728324", "CVM_GPA_2019-12-30_AGE_ata", "GPA, ata da AGE de 30/12/2019 (Novo Mercado e conversão das PN em ON)", None),
    ("GPA", "728326", "CVM_GPA_2019-12-30_AGESP_ata", "GPA, ata da AGESP dos titulares de PN de 30/12/2019 (ratificação da conversão)", None),
    ("GPA", "728331", "CVM_GPA_2019-12-30_FR_aprovacao_migracao", "GPA, Fato Relevante: aprovação da migração ao Novo Mercado", None),
    ("GPA", "728584", "CVM_GPA_2020-01-03_Aviso_recesso", "GPA, Aviso aos Acionistas: direito de recesso", None),
    ("GPA", "734656", "CVM_GPA_2020-02-06_Aviso_resultado_recesso", "GPA, Aviso aos Acionistas: resultado do direito de recesso", None),
    ("GPA", "739469", "CVM_GPA_2020-02-19_Aviso_aumento_capital", "GPA, Aviso aos Acionistas: aumento de capital por subscrição (dentro da janela de 2019-12-31)", None),
    ("GPA", "737958", "CVM_GPA_2020-02-14_FR_admissao_novo_mercado", "GPA, Fato Relevante: aprovação da admissão ao Novo Mercado", None),
    ("GPA", "740566", "CVM_GPA_2020-02-21_FR_data_migracao", "GPA, Fato Relevante: data da migração ao Novo Mercado (conversão de cada PN em uma ON a partir de 02/03/2020)", "PCAR4_2020-02-21_fr_740566.pdf"),
    ("GPA", "741981", "CVM_GPA_2020-03-02_CM_migracao", "GPA, Comunicado ao Mercado: migração para o Novo Mercado", None),
]


def main():
    ipe = pl.read_csv(O / "ipe_casos_e20.csv", infer_schema_length=0)
    e08 = {Path(r["arquivo"]).name: r for r in json.loads((E08 / "fontes.json").read_text("utf8"))}
    for caso, proto, name, desc, e08_name in DOCS:
        hit = ipe.filter((pl.col("caso") == caso) & pl.col("Link_Download").str.contains(f"numProtocolo={proto}&", literal=True))
        if hit.height != 1:
            raise SystemExit(f"{caso} {proto}: {hit.height} linhas no IPE")
        r = hit.row(0, named=True)
        full = (f"{desc} (IPE: {r['Categoria']}; {r['Tipo'] or ''}; {r['Especie'] or ''}; assunto '{(r['Assunto'] or '').strip()}'; "
                f"Data_Referencia {r['Data_Referencia']}; protocolo {r['Protocolo_Entrega'] or proto}, versão {r['Versao']})")
        if not any(x["arquivo"].startswith(f"fontes/{name}.") for x in baixar.load()):
            baixar.main(r["Link_Download"], name + ".pdf", full, r["Data_Entrega"][:10])
            time.sleep(1.0)
        else:
            print("já registrado:", name)
        if e08_name:
            reg = baixar.load()
            me = next(x for x in reg if x["arquivo"].startswith(f"fontes/{name}."))
            ref = e08[e08_name]
            me["conferencia_e08"] = {"arquivo_e08": f"data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/{ref['arquivo']}",
                                     "url_e08": ref["url"], "sha256_e08": ref["sha256"], "data_disponibilidade_e08": ref["data_disponibilidade"],
                                     "mesma_url": ref["url"] == me["url"], "mesmo_sha256": ref["sha256"] == me["sha256"],
                                     "mesma_data_disponibilidade": ref["data_disponibilidade"] == me["data_disponibilidade"]}
            baixar.REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf8")
            print("E08:", name, me["conferencia_e08"]["mesmo_sha256"], me["conferencia_e08"]["mesma_url"])


if __name__ == "__main__":
    main()
