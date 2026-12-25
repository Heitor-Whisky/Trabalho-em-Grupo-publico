"""Parte dos controladores (3.11.01) que repete o lucro total, quando o valor adicionado do mesmo documento dá uma parcela aos minoritários.

O mecanismo e o critério estão em LEIA_ME.md. ``linhas.csv`` guarda as linhas dos documentos, como o preparo as lê.

    python gerar_regras.py                                       confere que regras_curadas.json tem as regras que este script gera
    python gerar_regras.py --gravar                              grava as regras
    python gerar_regras.py --buscar "PASTA/accounting_released/*.parquet" --saida linhas.csv
                                                                 lê todas as versões de todos os documentos e grava as linhas das janelas com o erro
"""
import argparse
import csv
import glob
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REGRAS = AQUI.parents[1] / "live" / "regras_curadas.json"
PREFIXO = "OWNERS_REPEAT_TOTAL_"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
VERSAO = AQUI.name
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order", "canonical_id")
COLUNAS = [*SELETORES[:3], "filing_date", *SELETORES[3:], "account_name", "analytic_value", "source_sha256"]
JANELA = ["document_id", "start_date", "end_date"]
DVA = ("7.08.04", "7.08.04.01", "7.08.04.02", "7.08.04.03", "7.08.04.04")
FOLGA = Decimal(2000)  # arredondamento de duas parcelas em milhares
CORTE = Decimal("0.01")


def perto(a, b):
    return a is not None and b is not None and abs(a - b) <= FOLGA


def ler_janela(quadros):
    """O total, a parte dos controladores e se o lucro da demonstração individual a confirma; ou o motivo de não mexer. ``quadros``: (consolidado, conta) -> linha."""
    valor = {k: Decimal(str(r["analytic_value"])) for k, r in quadros.items() if r["analytic_value"] not in (None, "")}
    total, controladores, minoritarios = (valor.get(("True", c)) for c in ("3.11", "3.11.01", "3.11.02"))
    adicionado, parcela = valor.get(("True", "7.08.04")), valor.get(("True", "7.08.04.04"))
    if total is None or not perto(controladores, total) or not perto(minoritarios or Decimal(0), Decimal(0)):
        return None, "a_divisao_nao_repete_o_total"
    if not parcela or abs(parcela) <= FOLGA or abs(parcela) < CORTE * abs(total):
        return None, "o_valor_adicionado_nao_separa_os_minoritarios"
    dono = total - parcela
    if not perto(adicionado, total) or not perto(sum(valor.get(("True", c), Decimal(0)) for c in DVA[1:]), total) or perto(dono, Decimal(0)):
        return None, "o_valor_adicionado_nao_fecha"
    individual = valor.get(("False", "3.11"))
    if perto(individual, total):
        return None, "a_individual_confirma_o_publicado"
    return {"total": total, "dono": dono, "parcela": parcela, "individual": individual, "provada": perto(individual, dono)}, ""


def janelas(linhas):
    grupos = defaultdict(dict)
    for r in linhas:
        grupos[tuple(r[c] for c in JANELA)][str(r["consolidated"]), r["account_code"]] = r
    return sorted(grupos.items())


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def regras(ocupadas):
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        grupos = janelas(csv.DictReader(arquivo))
    saida = []
    for (documento, inicio, fim), quadros in grupos:
        lida, motivo = ler_janela(quadros)
        if not lida:
            raise SystemExit(f"{documento}, {inicio} a {fim}: {motivo}")
        texto = (f"DRE, {inicio} a {fim}: a parte dos controladores repete o lucro total, {mil(lida['total'])}, mas o valor adicionado (7.08.04) do mesmo documento o divide em "
                 f"{mil(lida['dono'])} dos controladores e {mil(lida['parcela'])} dos não controladores. ")
        if lida["provada"]:
            texto += "O lucro da demonstração individual é igual à parte dos controladores"
        else:
            outro = f"é {mil(lida['individual'])}" if lida["individual"] is not None else "não está no documento"
            texto += f"O lucro da demonstração individual {outro} e não confirma nenhum dos dois valores: a divisão fica vazia"
        for conta, certo in (("3.11.01", lida["dono"]), ("3.11.02", lida["parcela"])):
            r = quadros.get(("True", conta))
            if r is None or r["analytic_value"] == "" or r["canonical_id"] in ocupadas:
                continue
            saida.append({"rule_id": f"{PREFIXO}{documento}_{r['canonical_id'][:18]}",
                          "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": True},
                          **({"action": "correct", "corrected_value": f"{certo:.0f}"} if lida["provada"] else {"action": "restrict"}), "review_status": "approved",
                          "reason": "owners_share_repeats_total", "category": "documentary_statement_review", "expected_normalized_value": r["analytic_value"],
                          "source_url": RAD.format(documento), "source_sha256": r["source_sha256"], "source_location": f"{texto}. Regra {VERSAO}",
                          "evidence_available_date": r["filing_date"], "review_date": "2026-12-24"})
    return saida


def buscar(padrao, saida):
    import polars as pl
    arquivos = sorted(glob.glob(padrao))
    if not arquivos:
        raise SystemExit(f"nenhum arquivo em {padrao}")
    ocupadas = {r["match"].get("canonical_id") for r in json.loads(REGRAS.read_text(encoding="utf8"))["rules"] if not r["rule_id"].startswith(PREFIXO)}
    conta, quadro = pl.col("account_code"), pl.col("statement_type")
    achadas = {}
    for arquivo in arquivos:
        linhas = (pl.scan_parquet(arquivo).select(COLUNAS)
                  .filter((quadro == "DRE") & ((conta == "3.11") | pl.col("consolidated") & conta.is_in(["3.11.01", "3.11.02"])) | (quadro == "DVA") & pl.col("consolidated") & conta.is_in(DVA))
                  .with_columns(pl.col("document_id", "filing_version", "start_date", "end_date", "filing_date").cast(pl.String)).collect())
        com_parcela = linhas.filter((conta == "7.08.04.04") & (pl.col("analytic_value").fill_null(0) != 0)).select(JANELA).unique()
        for janela, quadros in janelas(linhas.join(com_parcela, on=JANELA, how="semi").iter_rows(named=True)):
            if ler_janela(quadros)[0] and quadros["True", "3.11.01"]["canonical_id"] not in ocupadas:
                achadas[janela] = quadros
    with open(saida, "w", encoding="utf8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, COLUNAS, lineterminator="\n")
        escritor.writeheader()
        for _, quadros in sorted(achadas.items()):
            for _, r in sorted(quadros.items()):
                valor = r["analytic_value"]
                escritor.writerow(r | {"analytic_value": "" if valor is None else f"{Decimal(str(valor)).normalize():f}"})
    print(len(achadas), "janelas em", len({j[0] for j in achadas}), "documentos")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gravar", action="store_true")
    parser.add_argument("--buscar", help="padrão dos parquets de linhas liberadas")
    parser.add_argument("--saida", type=Path, default=Path("linhas.csv"))
    args = parser.parse_args()
    if args.buscar:
        return buscar(args.buscar, args.saida)
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO)]
    novas = regras({r["match"].get("canonical_id") for r in outras})
    if args.gravar:
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main()
