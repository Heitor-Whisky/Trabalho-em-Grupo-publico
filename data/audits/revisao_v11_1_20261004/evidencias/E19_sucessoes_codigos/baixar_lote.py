"""E19: baixa do RAD/ENET da CVM os documentos escolhidos em ipe_casos_e19.csv (fatos relevantes, avisos, comunicados e atas das
trocas de código) e registra cada um em fontes.json pelo baixar.py. A data de disponibilidade é a Data_Entrega do IPE.

Executar da raiz do projeto (depois de extrair_ipe.py):
  python data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos/baixar_lote.py
Idempotente: o que já está registrado não é baixado de novo.
"""
import sys
import time
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
sys.path.insert(0, str(O))
import baixar  # noqa: E402

# (caso, protocolo no link do ENET, arquivo, descrição curta)
DOCS = [
    ("Celesc", "313992", "CVM_CELESC_2011-12-12_FR_reforma_estatutaria", "Celesc, Fato Relevante: proposta de alteração do Estatuto Social"),
    ("Celesc", "314896", "CVM_CELESC_2011-12-19_CM_dispositivos_reforma", "Celesc, Comunicado ao Mercado: principais dispositivos da reforma estatutária"),
    ("Celesc", "315870", "CVM_CELESC_2012-01-02_AGE_proposta", "Celesc, AGE de 18/01/2012: proposta da administração (reforma estatutária)"),
    ("Celesc", "317945", "CVM_CELESC_2012-01-19_CM_reforma_aprovada", "Celesc, Comunicado ao Mercado: reforma estatutária aprovada pela AGE de 18/01/2012"),
    ("Celesc", "321759", "CVM_CELESC_2012-02-28_AGE_ata_2012-01-18", "Celesc, ata da AGE de 18/01/2012 (reforma estatutária)"),
    ("Suzano", "573238", "CVM_SUZANO_2017-07-31_FR_proposta_novo_mercado", "Suzano, Fato Relevante: proposta de migração para o Novo Mercado"),
    ("Suzano", "577209", "CVM_SUZANO_2017-08-28_FR_aprovacao_proposta", "Suzano, Fato Relevante: aprovação da proposta de migração para o Novo Mercado"),
    ("Suzano", "580819", "CVM_SUZANO_2017-09-29_FR_conversao_PN_ON", "Suzano, Fato Relevante: conversão da totalidade das PN em ON e migração para o Novo Mercado"),
    ("Suzano", "581152", "CVM_SUZANO_2017-10-03_AGESP_PNA_ata", "Suzano, ata da AGESP dos titulares de PNA de 29/09/2017"),
    ("Suzano", "581154", "CVM_SUZANO_2017-10-03_AGE_ata", "Suzano, ata da AGE de 29/09/2017 (Novo Mercado e conversão)"),
    ("Suzano", "581149", "CVM_SUZANO_2017-10-03_Aviso_recesso", "Suzano, Aviso aos Acionistas: direito de recesso"),
    ("Suzano", "584649", "CVM_SUZANO_2017-11-06_FR_listagem_novo_mercado", "Suzano, Fato Relevante: listagem no Novo Mercado e término do direito de recesso"),
    ("Santos Brasil", "498559", "CVM_STBP_2016-01-19_CM_novo_mercado", "Santos Brasil, Comunicado ao Mercado: Novo Mercado"),
    ("Santos Brasil", "511678", "CVM_STBP_2016-04-20_CM_novo_mercado", "Santos Brasil, Comunicado ao Mercado: Novo Mercado"),
    ("Santos Brasil", "521187", "CVM_STBP_2016-06-17_AGE_ata", "Santos Brasil, ata da AGE de 17/06/2016 (conversão das PN em ON)"),
    ("Santos Brasil", "521186", "CVM_STBP_2016-06-17_AGESP_ata", "Santos Brasil, ata da AGESP de 17/06/2016 (ratificação da conversão)"),
    ("Santos Brasil", "521307", "CVM_STBP_2016-06-20_Aviso_recesso", "Santos Brasil, Aviso aos Acionistas: direito de recesso"),
    ("Santos Brasil", "528372", "CVM_STBP_2016-08-16_FR_migracao_novo_mercado", "Santos Brasil, Fato Relevante: migração para o Novo Mercado"),
    ("AES Tietê S.A.", "485356", "CVM_AESTIETE_SA_2015-09-22_FR_incorporacao_v5", "AES Tietê S.A. (CVM 18350), Fato Relevante: incorporação da AES Tietê (versão 5)"),
    ("AES Tietê S.A.", "488750", "CVM_AESTIETE_SA_2015-10-26_FR_incorporacao", "AES Tietê S.A. (CVM 18350), Fato Relevante conjunto: incorporação da Tietê aprovada (a AES Tietê Energia, CVM 18970, arquivou o mesmo PDF, byte a byte, no protocolo 488748)"),
    ("AES Tietê S.A.", "488758", "CVM_AESTIETE_SA_2015-10-26_AGE_ata", "AES Tietê S.A. (CVM 18350), ata da AGE de 26/10/2015 (incorporação)"),
    ("AES Tietê S.A.", "496485", "CVM_AESTIETE_SA_2015-12-28_CM_condicoes", "AES Tietê S.A. (CVM 18350), Comunicado: cumprimento das condições suspensivas da reorganização"),
    ("AES Tietê Energia", "496933", "CVM_AESTIETE_ENERGIA_2016-01-05_CM_units", "AES Tietê Energia (CVM 18970), Comunicado: liquidação e negociação das units"),
    ("Cambuci", "715598", "CVM_CAMBUCI_2019-10-10_FR_proposta_conversao", "Cambuci, Fato Relevante: proposta de conversão das PN em ON"),
    ("Cambuci", "721193", "CVM_CAMBUCI_2019-11-13_AGE_ata", "Cambuci, ata da AGE (conversão das PN em ON e reforma estatutária)"),
    ("Cambuci", "721197", "CVM_CAMBUCI_2019-11-13_AGESP_ata", "Cambuci, ata da AGESP (conversão das PN em ON)"),
    ("Cambuci", "722642", "CVM_CAMBUCI_2019-11-22_Aviso_recesso", "Cambuci, Aviso aos Acionistas: direito de recesso (conversão)"),
    ("Cambuci", "726698", "CVM_CAMBUCI_2019-12-17_CM_conversao", "Cambuci, Comunicado ao Mercado: esclarecimentos sobre a conversão das ações"),
    ("Cambuci", "726907", "CVM_CAMBUCI_2019-12-18_CM_conversao", "Cambuci, Comunicado ao Mercado: conversão das ações"),
    ("Metal Leve", "265399", "CVM_LEVE_2010-11-10_FR_reorganizacao", "Mahle Metal Leve, Fato Relevante: estatuto, aquisição da Mahle Participações e aumento de capital"),
    ("Metal Leve", "267403", "CVM_LEVE_2010-11-30_FR_novo_mercado", "Mahle Metal Leve, Fato Relevante: migração para o Novo Mercado"),
    ("Metal Leve", "267784", "CVM_LEVE_2010-12-03_AGE_ata", "Mahle Metal Leve, ata da AGE (Novo Mercado, aumento de capital, conversão)"),
    ("Metal Leve", "267786", "CVM_LEVE_2010-12-03_AGESP_ata", "Mahle Metal Leve, ata da AGESP (conversão da totalidade das PN em ON)"),
    ("Metal Leve", "267837", "CVM_LEVE_2010-12-03_Aviso_retirada", "Mahle Metal Leve, Aviso aos Acionistas: direito de retirada"),
    ("Metal Leve", "271393", "CVM_LEVE_2011-01-05_Aviso_recesso_PN_preferencia", "Mahle Metal Leve, Aviso aos Acionistas: recesso, negociação com as PN e direito de preferência"),
    ("GPA", "271193", "CVM_GPA_2011-01-04_CM_conversao_PNB_PNA", "GPA, Comunicado ao Mercado: conversão da última parcela de PNB em PNA"),
    ("GPA", "282693", "CVM_GPA_2011-03-31_AGOE_ata", "GPA, ata da AGO/E de 31/03/2011"),
    ("GPA", "282726", "CVM_GPA_2011-03-31_Aviso_subscricao", "GPA, Aviso aos Acionistas: subscrição/prioridade"),
]


def main():
    ipe = pl.read_csv(O / "ipe_casos_e19.csv", infer_schema_length=0)
    for caso, proto, name, desc in DOCS:
        hit = ipe.filter((pl.col("caso") == caso) & pl.col("Link_Download").str.contains(f"numProtocolo={proto}&", literal=True))
        if hit.height != 1:
            raise SystemExit(f"{caso} {proto}: {hit.height} linhas no IPE")
        r = hit.row(0, named=True)
        full = (f"{desc} (IPE: {r['Categoria']}; {r['Tipo'] or ''}; {r['Especie'] or ''}; assunto '{(r['Assunto'] or '').strip()}'; "
                f"Data_Referencia {r['Data_Referencia']}; protocolo {r['Protocolo_Entrega'] or proto}, versão {r['Versao']})")
        if any(x["arquivo"].startswith(f"fontes/{name}.") for x in baixar.load()):
            print("já registrado:", name)
            continue
        baixar.main(r["Link_Download"], name + ".pdf", full, r["Data_Entrega"][:10])
        time.sleep(1.0)


if __name__ == "__main__":
    main()
