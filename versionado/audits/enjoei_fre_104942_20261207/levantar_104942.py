"""O FRE 104942 da Enjoei (BR_CVM_025259) no pacote FRE 2020 da CVM: a linha que atesta a substituição do FRE 105300 no registro do erro provado.

O levantamento de 07/12/2026 (data/audits/escala_v15_3_documentos_20261207) achou o FRE 105300, documento de quebra da Enjoei, sem quantidade nos
dados abertos (versão substituída). O LEIA_ME de lá cita o FRE 2020 versão 16 (ID 104942) com 197.855.783 ações ON, mas o documentos.csv não tem
linha dele: nenhum arquivo diz numa linha só que o 104942 está em fre_cia_aberta_2020.zip, com o sha256 desse zip. Este script grava essa linha,
no formato de documentos.csv, em <saida>/documento.csv. A pasta escala_v15_3_documentos_20261207 não é editada.

Os zips são dados não confiáveis: rode com python -I, fora da pasta deles; o script só lê CSV de dentro do zip.

Uso (na raiz do repositório, no PC):
  python -I -X utf8 data/audits/enjoei_fre_104942_20261207/levantar_104942.py --saida data/audits/enjoei_fre_104942_20261207 ^
      C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_2020.zip
Depois: em data/live/capitalizacao/erro_provado_fontes.json, na substituição da Enjoei, atestado_em passa a ser o documento.csv gravado e o campo
pendente sai; rode capitalizacao.montar_erro_provado e grave erro_provado.csv (ver data/live/capitalizacao/LEIA_ME.md).
"""
import argparse
import csv
import hashlib
import io
import sys
import zipfile
from pathlib import Path

CIA, DOC, ANO = "BR_CVM_025259", "104942", "2020"
COLUNAS = ["company_id", "id_doc", "tipo_ff3", "versao_ff3", "ref_ff3", "pub_ff3", "q_on_ff3", "papeis", "meses_em_que_o_ff3_leu", "tipo_pacote",
           "versao", "dt_refer", "dt_receb", "qt_on", "qt_total", "qt_on_tesouraria", "fonte_quantidade", "escala_moeda",
           "escala_quantidade_no_pacote", "razao_qt_pacote_sobre_q_ff3", "zip", "zip_sha256", "outros_zips_com_o_documento", "versoes_nos_zips",
           "situacao", "causa"]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def ler(zf, nome):
    return csv.DictReader(io.TextIOWrapper(zf.open(nome), encoding="latin-1", newline=""), delimiter=";")


def num(s):
    return None if s in (None, "") else float(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", required=True)
    ap.add_argument("zip")
    a = ap.parse_args()
    z = Path(a.zip)
    if z.name != f"fre_cia_aberta_{ANO}.zip":
        raise SystemExit(f"esperado fre_cia_aberta_{ANO}.zip, veio {z.name}")
    row = dict.fromkeys(COLUNAS, "")
    row.update(company_id=CIA, id_doc=DOC, papeis="prova_da_quebra_105300", zip=z.as_posix(), zip_sha256=sha256(z),
               escala_quantidade_no_pacote="não informada: o CSV de quantidade não tem coluna de escala", outros_zips_com_o_documento=0)
    with zipfile.ZipFile(z) as zf:
        idx = [r for r in ler(zf, f"fre_cia_aberta_{ANO}.csv") if r["ID_DOC"] == DOC]
        cap = sorted((r for r in ler(zf, f"fre_cia_aberta_capital_social_{ANO}.csv")
                      if r["ID_Documento"] == DOC and r["Tipo_Capital"] == "Capital Integralizado"),
                     key=lambda r: r["Data_Autorizacao_Aprovacao"])
    if len(idx) != 1 or idx[0]["CD_CVM"] != CIA.removeprefix("BR_CVM_"):
        row.update(situacao="faltante", causa=f"{len(idx)} linhas com ID_DOC {DOC} no índice, ou de outra companhia")
    else:
        h = idx[0]
        row.update(tipo_pacote=h["CATEG_DOC"], versao=h["VERSAO"], dt_refer=h["DT_REFER"], dt_receb=h["DT_RECEB"], versoes_nos_zips=h["VERSAO"])
        unico = bool(cap) and (len(cap) == 1 or cap[-1]["Data_Autorizacao_Aprovacao"] != cap[-2]["Data_Autorizacao_Aprovacao"])
        if not unico:
            row.update(situacao="encontrado_sem_quantidade", causa=f"{len(cap)} linhas de capital integralizado sem uma aprovação mais recente única")
        else:
            u = cap[-1]
            row.update(qt_on=num(u["Quantidade_Acoes_Ordinarias"]), qt_total=num(u["Quantidade_Total_Acoes"]),
                       fonte_quantidade=f"fre_cia_aberta_capital_social_{ANO}.csv (Capital Integralizado, aprovação mais recente, "
                                        f"{u['Data_Autorizacao_Aprovacao']}{'' if len(cap) < 2 else f', de {len(cap)}'})",
                       situacao="encontrado")
    saida = Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)
    with open(saida / "documento.csv", "w", encoding="utf8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUNAS, lineterminator="\n")
        w.writeheader()
        w.writerow(row)
    print({k: row[k] for k in ("id_doc", "versao", "dt_receb", "qt_on", "zip_sha256", "situacao", "causa")}, file=sys.stderr)


if __name__ == "__main__":
    main()
