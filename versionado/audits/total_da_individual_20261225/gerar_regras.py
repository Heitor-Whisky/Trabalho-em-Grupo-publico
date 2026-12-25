"""Lucro total (3.11) que é o da demonstração individual, isto é, a parte dos controladores, com os minoritários do lado errado da conta.

O mecanismo e o critério estão em LEIA_ME.md. ``linhas.csv`` guarda as linhas dos documentos, como o preparo as lê: o acumulado com o erro e o trimestre isolado de mesmo fim.

    python gerar_regras.py                                       confere que regras_curadas.json tem as regras que este script gera
    python gerar_regras.py --gravar                              grava as regras
    python gerar_regras.py --buscar "PASTA/accounting_released/*.parquet" --saida PASTA
                                                                 lê todas as versões de todos os documentos e grava as linhas dos casos
"""
import argparse
import csv
import glob
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REGRAS = AQUI.parents[1] / "live" / "regras_curadas.json"
PREFIXO = "TOTAL_IS_OWNERS_SHARE_"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
VERSAO = AQUI.name
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order", "canonical_id")
COLUNAS = [*SELETORES[:3], "filing_date", *SELETORES[3:], "account_name", "analytic_value", "source_sha256"]
JANELA = ["document_id", "start_date", "end_date"]
LUCRO = ("3.07", "3.08", "3.09", "3.11", "3.11.01", "3.11.02")
FLUXO = "6.01.01.01"
MUTACAO = "Patrimônio Líquido Consolidado"
FOLGA = Decimal(2000)  # arredondamento de duas parcelas em milhares
FOLGA_DO_FLUXO = Decimal(3000)  # aqui entram três números arredondados
CORTE = Decimal("0.01")


def perto(a, b):
    return a is not None and b is not None and abs(a - b) <= FOLGA


def valores(quadros):
    return {k: Decimal(str(r["analytic_value"])) for k, r in quadros.items() if r["analytic_value"] not in (None, "")}


def total_da_individual(valor):
    """O total publicado é o lucro da individual, as duas partes o somam e a dos minoritários não é zero: a linha dos controladores não pode ser outra que não o total."""
    total, controladores, minoritarios = (valor.get(("True", "DRE", c)) for c in ("3.11", "3.11.01", "3.11.02"))
    return (perto(total, valor.get(("False", "DRE", "3.11"))) and minoritarios is not None and controladores is not None and abs(minoritarios) > FOLGA
            and perto(controladores + minoritarios, total))


def ler_acumulado(quadros):
    """``quadros``: (consolidado, quadro, conta) -> linha. O fluxo de caixa, que parte do resultado antes do imposto, desmente o total e dá a linha dos controladores.
    O total só é provado quando o valor adicionado e a mutação do patrimônio trazem esse mesmo número."""
    valor = valores(quadros)
    if not total_da_individual(valor):
        return None, "o_total_nao_e_o_da_individual"
    total, linha, imposto, fluxo = valor["True", "DRE", "3.11"], valor["True", "DRE", "3.11.01"], valor.get(("True", "DRE", "3.08")), valor.get(("True", "DFC_MI", FLUXO))
    if abs(total - linha) < CORTE * abs(total):
        return None, "diferenca_abaixo_de_1%"
    if imposto is None or fluxo is None or abs(fluxo + imposto - linha) > FOLGA_DO_FLUXO:
        return None, "o_fluxo_de_caixa_nao_desmente"
    outros = {nome: valor.get(("True", quadro, conta)) for nome, quadro, conta in (("o valor adicionado", "DVA", "7.08.04"), ("a mutação do patrimônio", "DMPL", "5.05.01"))}
    return {"total": total, "linha": linha, "fluxo": fluxo, "imposto": imposto, "outros": outros, "provado": all(perto(v, linha) for v in outros.values())}, ""


def janelas(linhas):
    grupos = defaultdict(dict)
    for r in linhas:
        grupos[tuple(str(r[c]) for c in JANELA)][str(r["consolidated"]), r["statement_type"], r["account_code"]] = r
    return dict(sorted(grupos.items()))


def longa(janela):
    return (date.fromisoformat(janela[2]) - date.fromisoformat(janela[1])).days > 100


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def ler_csv():
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def leituras(grupos):
    """[(janela, quadros, contas novas, texto)]; None na conta que fica vazia. O trimestre isolado não tem fluxo de caixa: ele segue o acumulado do documento."""
    saida = []
    for janela, quadros in grupos.items():
        if ("True", "DFC_MI", FLUXO) not in quadros:
            continue
        documento, inicio, fim = janela
        lida, motivo = ler_acumulado(quadros)
        if not lida:
            raise SystemExit(f"{documento}, {inicio} a {fim}: {motivo}")
        dono = valores(quadros)["False", "DRE", "3.11"]
        texto = (f"DRE, {inicio} a {fim}: o lucro total publicado, {mil(lida['total'])}, é o da demonstração individual, isto é, a parte dos controladores, embora haja minoritários. "
                 f"O fluxo de caixa parte de {mil(lida['fluxo'])} antes do imposto; com o imposto de {mil(lida['imposto'])}, dá {mil(lida['linha'])}, o número que está na linha dos controladores. ")
        if lida["provado"]:
            novas = {"3.07": lida["fluxo"], "3.09": lida["linha"], "3.11": lida["linha"], "3.11.02": lida["linha"] - dono}
            texto += "O valor adicionado e a mutação do patrimônio trazem o mesmo total"
        else:
            novas = dict.fromkeys(("3.07", "3.09", "3.11", "3.11.02"))
            texto += ("Os outros quadros não o confirmam (" + "; ".join(f"{nome}: {mil(v) if v is not None else 'sem o número'}" for nome, v in lida["outros"].items())
                      + "), e o total fica vazio, com o resultado antes do imposto montado para chegar a ele")
        saida.append((janela, quadros, novas | {"3.11.01": dono}, texto + ". Os controladores recebem o lucro da individual"))
        for outra, trimestre in grupos.items():
            if longa(janela) and outra[0] == documento and outra[2] == fim and not longa(outra) and total_da_individual(valores(trimestre)):
                valor = valores(trimestre)
                texto = (f"DRE, {outra[1]} a {fim}: o lucro total publicado, {mil(valor['True', 'DRE', '3.11'])}, é o da demonstração individual, como no acumulado do mesmo documento, em que o "
                         "fluxo de caixa o desmente. O total fica vazio, com o resultado antes do imposto montado para chegar a ele. Os controladores recebem o lucro da individual")
                saida.append((outra, trimestre, dict.fromkeys(("3.07", "3.09", "3.11", "3.11.02")) | {"3.11.01": valor["False", "DRE", "3.11"]}, texto))
    return sorted(saida, key=lambda x: x[0])


def regras(ocupadas):
    saida = []
    for (documento, _, _), quadros, novas, texto in leituras(janelas(ler_csv())):
        for conta, certo in sorted(novas.items()):
            r = quadros.get(("True", "DRE", conta))
            if r is None or r["analytic_value"] == "" or r["canonical_id"] in ocupadas:
                continue
            saida.append({"rule_id": f"{PREFIXO}{documento}_{r['canonical_id'][:18]}",
                          "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": True},
                          **({"action": "restrict"} if certo is None else {"action": "correct", "corrected_value": f"{certo:.0f}"}), "review_status": "approved",
                          "reason": "total_is_owners_share", "category": "documentary_statement_review", "expected_normalized_value": r["analytic_value"],
                          "source_url": RAD.format(documento), "source_sha256": r["source_sha256"], "source_location": f"{texto}. Regra {VERSAO}",
                          "evidence_available_date": r["filing_date"], "review_date": "2026-12-25"})
    return saida


def escrever(caminho, linhas):
    with open(caminho, "w", encoding="utf8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, COLUNAS, lineterminator="\n", extrasaction="ignore")
        escritor.writeheader()
        for r in sorted(linhas, key=lambda r: tuple(str(r[c]) for c in ("document_id", "start_date", "end_date", "consolidated", "statement_type", "account_code"))):
            valor = r["analytic_value"]
            escritor.writerow(r | {"analytic_value": "" if valor in (None, "") else f"{Decimal(str(valor)).normalize():f}"})


def achar(grupos, ocupadas):
    """As janelas do critério em ``grupos``, com o trimestre isolado de mesmo fim; fora a que já tem o lucro tratado por outra regra."""
    achados = {j for j, q in grupos.items() if ler_acumulado(q)[0] and q["True", "DRE", "3.11"]["canonical_id"] not in ocupadas}
    fins = {(j[0], j[2]) for j in achados if longa(j)}
    return achados | {j for j, q in grupos.items() if not longa(j) and (j[0], j[2]) in fins and total_da_individual(valores(q))}


def buscar(padrao, pasta):
    import polars as pl
    arquivos = sorted(glob.glob(padrao))
    if not arquivos:
        raise SystemExit(f"nenhum arquivo em {padrao}")
    ocupadas = {r["match"].get("canonical_id") for r in json.loads(REGRAS.read_text(encoding="utf8"))["rules"] if not r["rule_id"].startswith(PREFIXO)}
    conta, quadro, consolidado = pl.col("account_code"), pl.col("statement_type"), pl.col("consolidated")
    interessa = ((quadro == "DRE") & (consolidado & conta.is_in(LUCRO) | ~consolidado & (conta == "3.11"))
                 | consolidado & ((quadro == "DFC_MI") & (conta == FLUXO) | (quadro == "DVA") & (conta == "7.08.04")
                                  | (quadro == "DMPL") & (conta == "5.05.01") & (pl.col("equity_column") == MUTACAO)))
    linhas = []
    for arquivo in arquivos:
        lidas = pl.scan_parquet(arquivo).select(COLUNAS).filter(interessa).with_columns(pl.col("document_id", "filing_version", "start_date", "end_date", "filing_date").cast(pl.String)).collect()
        com_parcela = lidas.filter((conta == "3.11.02") & (pl.col("analytic_value").fill_null(0) != 0)).select(JANELA).unique()
        grupos = janelas(lidas.join(com_parcela, on=JANELA, how="semi").iter_rows(named=True))
        linhas += [r for j in achar(grupos, ocupadas) for r in grupos[j].values()]
    pasta.mkdir(parents=True, exist_ok=True)
    escrever(pasta / "linhas.csv", linhas)
    print(len({tuple(r[c] for c in JANELA) for r in linhas}), "janelas em", len({r["document_id"] for r in linhas}), "documentos")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gravar", action="store_true")
    parser.add_argument("--buscar", help="padrão dos parquets de linhas liberadas")
    parser.add_argument("--saida", type=Path, default=Path("achadas"), help="pasta em que a busca grava as linhas")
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
