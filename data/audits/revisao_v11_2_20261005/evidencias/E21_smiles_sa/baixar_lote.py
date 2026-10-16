"""E21: baixa do RAD/ENET da CVM os documentos escolhidos em ipe_smiles.csv (avisos aos acionistas de proventos, fatos relevantes
da redução de capital de 2014, atas de AGO/E e de RCA que declararam proventos, e os documentos da reorganização de 2017) e
registra cada um em fontes.json pelo baixar.py. A data de disponibilidade é a Data_Entrega do IPE. Cópia adaptada do
baixar_lote.py da E19.

Executar da raiz do projeto (depois de extrair_ipe.py):
  python data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/baixar_lote.py
Idempotente: o que já está registrado não é baixado de novo.
"""
import sys
import time
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
sys.path.insert(0, str(O))
import baixar  # noqa: E402

S, F = "Smiles S.A. (023140)", "Smiles Fidelidade (024252)"
# (emissor, protocolo no link do ENET, arquivo, descrição curta)
DOCS = [
    # proventos (avisos aos acionistas, na ordem das marcas ex da COTAHIST)
    (S, "389852", "SMLE_2013-08-08_Aviso_dividendos_jcp", "Smiles S.A., Aviso aos Acionistas: dividendos intermediários e JCP (ex 2013-08-09)"),
    (S, "409094", "SMLE_2014-02-04_Aviso_destinacao_resultado", "Smiles S.A., Aviso aos Acionistas: proposta de destinação do resultado de 2013"),
    (S, "421116", "SMLE_2014-04-24_AGOE_proposta", "Smiles S.A., proposta da administração para a AGO/E de 30/04/2014 (dividendos e redução de capital)"),
    (S, "422706", "SMLE_2014-04-30_Aviso_dividendos", "Smiles S.A., Aviso aos Acionistas: distribuição de dividendos (ex 2014-05-02)"),
    (S, "422720", "SMLE_2014-04-30_FR_reducao_capital", "Smiles S.A., Fato Relevante: aprovação em AGO/E de redução de capital"),
    (S, "423588", "SMLE_2014-05-02_AGOE_ata_2014-04-30", "Smiles S.A., ata da AGO/E de 30/04/2014 (dividendos e redução de capital)"),
    (S, "431246", "SMLE_2014-07-03_FR_pagamento_reducao_capital", "Smiles S.A., Fato Relevante: pagamento referente à redução de capital (ex 2014-07-04)"),
    (S, "450356", "SMLE_2014-12-18_RCA_ata_jcp", "Smiles S.A., ata da RCA de 18/12/2014 (JCP)"),
    (S, "450358", "SMLE_2014-12-18_Aviso_jcp", "Smiles S.A., Aviso aos Acionistas: JCP (ex 2014-12-23)"),
    (S, "465782", "SMLE_2015-04-17_Aviso_dividendos", "Smiles S.A., Aviso aos Acionistas: dividendos da AGO/E de 17/04/2015 (ex 2015-04-20)"),
    (S, "465807", "SMLE_2015-04-17_AGOE_ata", "Smiles S.A., ata da AGO/E de 17/04/2015 (destinação do resultado de 2014)"),
    (S, "475785", "SMLE_2015-06-29_RCA_ata_jcp", "Smiles S.A., ata da RCA de 29/06/2015 (aumento de capital; dividendos/JCP)"),
    (S, "475786", "SMLE_2015-06-29_Aviso_jcp", "Smiles S.A., Aviso aos Acionistas: dividendos/JCP (ex 2015-06-30)"),
    (S, "494004", "SMLE_2015-12-08_RCA_ata_jcp", "Smiles S.A., ata da RCA de 08/12/2015 (dividendos/JCP)"),
    (S, "494005", "SMLE_2015-12-08_Aviso_jcp", "Smiles S.A., Aviso aos Acionistas: dividendos/JCP (ex 2015-12-10)"),
    (S, "495254", "SMLE_2015-12-14_Aviso_jcp", "Smiles S.A., Aviso aos Acionistas: dividendos/JCP (ex 2015-12-16)"),
    (S, "513395", "SMLE_2016-04-29_AGOE_ata", "Smiles S.A., ata da AGO/E de 29/04/2016 (destinação do resultado de 2015)"),
    (S, "513409", "SMLE_2016-04-29_Aviso_dividendos", "Smiles S.A., Aviso aos Acionistas: distribuição de dividendos (ex 2016-05-02)"),
    (S, "530033", "SMLE_2016-09-05_Aviso_jcp", "Smiles S.A., Aviso aos Acionistas: dividendos/JCP (ex 2016-10-03)"),
    (S, "542998", "SMLE_2016-12-26_Aviso_jcp", "Smiles S.A., Aviso aos Acionistas: dividendos/JCP (ex 2017-01-02)"),
    (S, "552581", "SMLE_2017-03-17_AGOE_ata", "Smiles S.A., ata da AGO/E de 17/03/2017 (destinação do resultado de 2016)"),
    (S, "552953", "SMLE_2017-03-21_Aviso_dividendos_v3", "Smiles S.A., Aviso aos Acionistas: dividendos/JCP, versão 3 (ex 2017-03-20)"),
    (S, "566955", "SMLE_2017-06-06_RCA_ata", "Smiles S.A., ata da RCA de 06/06/2017 (avaliadoras da incorporação; pagamento de proventos)"),
    (S, "566957", "SMLE_2017-06-06_Aviso_jcp", "Smiles S.A., Aviso aos Acionistas: dividendos/JCP (ex 2017-07-03)"),
    (S, "580763", "SMLE_2017-09-29_Aviso_jcp", "Smiles S.A., Aviso aos Acionistas: dividendos/JCP (ex 2017-10-05)"),
    # reorganização de 2017
    (S, "566989", "SMLE_2017-06-06_FR_reorganizacao_v2", "Smiles S.A., Fato Relevante: reorganização societária (incorporação pela Smiles Fidelidade), versão 2"),
    (S, "568002", "SMLE_2017-06-09_FR_reorganizacao", "Smiles S.A., Fato Relevante: reorganização societária (relação de troca, condições)"),
    (S, "568006", "SMLE_2017-06-09_AGE_proposta", "Smiles S.A., proposta da administração para a AGE de 30/06/2017 (incorporação pela Smiles Fidelidade)"),
    (S, "569762", "SMLE_2017-06-30_AGE_ata", "Smiles S.A., ata da AGE de 30/06/2017 (aprovação da incorporação)"),
    (S, "569764", "SMLE_2017-06-30_FR_reorganizacao", "Smiles S.A., Fato Relevante de 30/06/2017: reorganização societária"),
    (S, "569794", "SMLE_2017-07-01_FR_aprovacao_incorporacao", "Smiles S.A., Fato Relevante: aprovação da incorporação da Companhia pela Smiles Fidelidade S.A."),
    (S, "573899", "SMLE_2017-08-04_FR_termino_retirada", "Smiles S.A., Fato Relevante: término do prazo de retirada e ratificação da incorporação"),
    (S, "583028", "SMLE_2017-10-18_FR_novo_ticker", "Smiles S.A., Fato Relevante: negociação sob novo ticker na B3"),
    (F, "582715", "SMLS_2017-07-01_AGE_ata_abertura_capital", "Smiles Fidelidade (CVM 24252), ata da AGE de 01/07/2017 (abertura de capital; incorporação)"),
    (F, "583029", "SMLS_2017-10-18_FR_codigo_negociacao", "Smiles Fidelidade (CVM 24252), Fato Relevante: código de negociação na B3"),
]


def main():
    ipe = pl.read_csv(O / "ipe_smiles.csv", infer_schema_length=0)
    for emissor, proto, name, desc in DOCS:
        hit = ipe.filter((pl.col("emissor") == emissor) & pl.col("Link_Download").str.contains(f"numProtocolo={proto}&", literal=True))
        if hit.height != 1:
            raise SystemExit(f"{emissor} {proto}: {hit.height} linhas no IPE")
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
