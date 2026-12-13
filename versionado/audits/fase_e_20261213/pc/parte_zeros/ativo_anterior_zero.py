"""Fase E (13/12/2026), regra da casca: o ativo total do ano anterior é zero no documento ou é coluna em branco?

Quatro casos em que a M4 (conferência E2) achou assets_prior_year_at_current_cutoff = 0: 020540 na DFP de 2011-12, 026441 na DFP de 2021-12,
027570 e 027650 na DFP de 2025-12.

Para cada um, nos arquivos de dados abertos da CVM já guardados no PC (todas as cópias achadas, de cada safra), lê a conta 1 (Ativo Total) do
balanço patrimonial ativo (BPA), individual e consolidado:
- na DFP do ano: a coluna do exercício anterior (PENÚLTIMO) e a do próprio exercício (ÚLTIMO);
- na DFP do ano anterior: a coluna ÚLTIMO;
- no último ITR antes da DFP (o de setembro do mesmo ano): a coluna ÚLTIMO (30/09) e a comparativa (PENÚLTIMO, que no ITR é o 31/12 do ano anterior);
com a versão, a data de entrega (DT_RECEB do arquivo de documentos) e o ID_DOC. "linha ausente" quer dizer que o arquivo não traz a conta 1
para aquela coluna (coluna em branco); "0" quer dizer que traz o valor zero.

Os arquivos são dados não confiáveis: só lidos com zipfile e csv, nada executado. Uso:
  python -m marketdata conferir --esperar --teto 4 ativo_anterior_zero.py <saida>
"""
import csv
import glob
import hashlib
import io
import sys
import zipfile
from pathlib import Path

CASOS = [("020540", 2011), ("026441", 2021), ("027570", 2025), ("027650", 2025)]
RAIZES = ["C:/motor_execucoes", "C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw"]
COLUNAS = ["caso", "papel", "tipo", "ano_arquivo", "arquivo_zip", "sha256_zip", "grupo", "dt_refer", "ordem_exerc", "dt_fim_exerc",
           "ativo_total", "escala", "versao", "dt_receb", "id_doc", "situacao"]


def zips(tipo: str, ano: int) -> list:
    achados = set()
    for raiz in RAIZES:
        for padrao in (f"{raiz}/**/{tipo}_cia_aberta_{ano}.zip",):
            achados |= {str(Path(p)) for p in glob.glob(padrao, recursive=True)}
    return sorted(achados)


def sha(caminho: str) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def ler(z: zipfile.ZipFile, nome: str):
    if nome not in z.namelist():
        return None
    return csv.DictReader(io.TextIOWrapper(z.open(nome), encoding="latin-1"), delimiter=";")


def linhas(caso: str, papel: str, tipo: str, ano: int, data_ref: str, ordens: tuple) -> list:
    out = []
    caminhos = zips(tipo, ano)
    if not caminhos:
        return [dict(caso=caso, papel=papel, tipo=tipo.upper(), ano_arquivo=ano, situacao="arquivo_ausente_no_pc")]
    cd = str(int(caso))
    for caminho in caminhos:
        z = zipfile.ZipFile(caminho)
        docs = {}
        for r in ler(z, f"{tipo}_cia_aberta_{ano}.csv") or []:
            if str(int(r["CD_CVM"])) == cd and r["DT_REFER"] == data_ref:
                docs[r["VERSAO"]] = r
        base = dict(caso=caso, papel=papel, tipo=tipo.upper(), ano_arquivo=ano, arquivo_zip=caminho, sha256_zip=sha(caminho))
        if not docs:
            out.append(dict(base, dt_refer=data_ref, situacao="documento_ausente_no_arquivo"))
            continue
        for grupo in ("ind", "con"):
            achadas = {}
            for r in ler(z, f"{tipo}_cia_aberta_BPA_{grupo}_{ano}.csv") or []:
                if str(int(r["CD_CVM"])) == cd and r["DT_REFER"] == data_ref and r["CD_CONTA"] == "1":
                    achadas[r["ORDEM_EXERC"]] = r
            for ordem in ordens:
                r = next((v for k, v in achadas.items() if k.upper().startswith(ordem)), None)
                d = docs.get(r["VERSAO"]) if r else max(docs.values(), key=lambda x: int(x["VERSAO"]))
                out.append(dict(base, grupo=grupo, dt_refer=data_ref, ordem_exerc=ordem, dt_fim_exerc=r["DT_FIM_EXERC"] if r else "",
                                ativo_total=r["VL_CONTA"] if r else "", escala=r["ESCALA_MOEDA"] if r else "", versao=d["VERSAO"],
                                dt_receb=d.get("DT_RECEB", ""), id_doc=d.get("ID_DOC", ""),
                                situacao=("zero" if r and float(r["VL_CONTA"]) == 0 else "valor") if r else "linha_ausente"))
    return out


def main(saida: str) -> None:
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    todas = []
    for caso, ano in CASOS:
        todas += linhas(caso, "dfp_do_ano", "dfp", ano, f"{ano}-12-31", ("PEN", "ÚLT"))
        todas += linhas(caso, "dfp_do_ano_anterior", "dfp", ano - 1, f"{ano - 1}-12-31", ("ÚLT",))
        todas += linhas(caso, "ultimo_itr_antes_da_dfp", "itr", ano, f"{ano}-09-30", ("ÚLT", "PEN"))
    with open(saida / "ativo_anterior_zero.csv", "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS, extrasaction="ignore")
        w.writeheader()
        for r in todas:
            w.writerow({c: r.get(c, "") for c in COLUNAS})
    for r in todas:
        print(r.get("caso"), r.get("papel"), r.get("grupo", ""), r.get("ordem_exerc", ""), r.get("ativo_total", ""), r.get("versao", ""),
              r.get("dt_receb", ""), r.get("situacao"), Path(r.get("arquivo_zip", "") or ".").parent.name)


if __name__ == "__main__":
    main(sys.argv[1])
