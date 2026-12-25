"""Parte dos controladores (3.11.01) que repete o lucro total, quando o valor adicionado do mesmo documento dá uma parcela aos minoritários.

O mecanismo e o critério estão em LEIA_ME.md. ``linhas.csv`` guarda as linhas dos documentos, como o preparo as lê: as janelas com o erro e o trimestre isolado de mesmo fim.
``acumulados_anteriores.csv`` guarda o valor adicionado do acumulado anterior do mesmo ano, em todos os documentos que o trazem.

    python gerar_regras.py                                       confere que regras_curadas.json tem as regras que este script gera
    python gerar_regras.py --gravar                              grava as regras
    python gerar_regras.py --buscar "PASTA/accounting_released/*.parquet" --saida PASTA
                                                                 lê todas as versões de todos os documentos e grava os dois arquivos
"""
import argparse
import csv
import glob
import json
from collections import defaultdict
from datetime import date, timedelta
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
FOLGA_DA_DIFERENCA = Decimal(3000)  # aqui entram três números arredondados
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


def ler_trimestre(quadros, acumulado, anterior):
    """O trimestre isolado não tem valor adicionado. Onde o acumulado do documento repete o total, vale o lucro individual do trimestre, se a diferença entre os acumulados do
    valor adicionado o confirma; se não confirma, a divisão fica vazia. ``acumulado`` é a leitura do acumulado do documento; ``anterior``, a parte dos controladores no acumulado
    anterior do mesmo ano, ou None."""
    valor = {k: Decimal(str(r["analytic_value"])) for k, r in quadros.items() if r["analytic_value"] not in (None, "")}
    total, controladores, minoritarios, individual = (valor.get(k) for k in (("True", "3.11"), ("True", "3.11.01"), ("True", "3.11.02"), ("False", "3.11")))
    if total is None or not perto(controladores, total) or not perto(minoritarios or Decimal(0), Decimal(0)):
        return None, "a_divisao_nao_repete_o_total"
    if individual is None or perto(individual, total):
        return None, "a_individual_nao_desmente_o_publicado"
    provada = anterior is not None and abs(acumulado["dono"] - anterior - individual) <= FOLGA_DA_DIFERENCA
    return {"total": total, "dono": individual, "parcela": total - individual, "individual": individual, "provada": provada}, ""


def vespera(dia):
    return str(date.fromisoformat(dia) - timedelta(days=1))


def longa(janela):
    return (date.fromisoformat(janela[2]) - date.fromisoformat(janela[1])).days > 100


def dono_anterior(linhas, companhia, inicio, fim, ate):
    """(parte dos controladores, documento) no valor adicionado do último documento já entregue com o acumulado de ``inicio`` a ``fim``."""
    grupos = defaultdict(dict)
    for r in linhas:
        if (r["company_id"], r["start_date"], r["end_date"]) == (companhia, inicio, fim) and r["filing_date"] <= ate and r["analytic_value"] != "":
            grupos[r["filing_date"], int(r["filing_version"]), r["document_id"]][r["account_code"]] = Decimal(r["analytic_value"])
    for (_, _, documento), valores in sorted(grupos.items(), reverse=True):
        if "7.08.04" in valores:
            return valores["7.08.04"] - valores.get("7.08.04.04", Decimal(0)), documento
    return None, None


def janelas(linhas):
    grupos = defaultdict(dict)
    for r in linhas:
        grupos[tuple(r[c] for c in JANELA)][str(r["consolidated"]), r["account_code"]] = r
    return sorted(grupos.items())


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def ler_csv(nome):
    with (AQUI / nome).open(encoding="utf8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def leituras(outras):
    """[(janela, quadros, leitura, texto)] das janelas com o erro. O lucro individual que outra regra curada de ``outras`` já corrige entra corrigido."""
    grupos, anteriores, saida = dict(janelas(ler_csv("linhas.csv"))), ler_csv("acumulados_anteriores.csv"), []
    for janela, quadros in grupos.items():
        if ("True", "7.08.04") not in quadros:
            continue
        documento, inicio, fim = janela
        individual = quadros.get(("False", "3.11"))
        corrigido = outras.get(individual["canonical_id"], {}).get("corrected_value") if individual else None
        lida, motivo = ler_janela(quadros | {("False", "3.11"): individual | {"analytic_value": corrigido}} if corrigido else quadros)
        if not lida:
            raise SystemExit(f"{documento}, {inicio} a {fim}: {motivo}")
        texto = (f"DRE, {inicio} a {fim}: a parte dos controladores repete o lucro total, {mil(lida['total'])}, mas o valor adicionado (7.08.04) do mesmo documento o divide em "
                 f"{mil(lida['dono'])} dos controladores e {mil(lida['parcela'])} dos não controladores. ")
        if lida["provada"]:
            texto += "O lucro da demonstração individual" + (", já corrigido por outra regra curada," if corrigido else "") + " é igual à parte dos controladores"
        else:
            outro = f"é {mil(lida['individual'])}" if lida["individual"] is not None else "não está no documento"
            texto += f"O lucro da demonstração individual {outro} e não confirma nenhum dos dois valores: a divisão fica vazia"
        saida.append((janela, quadros, lida, texto))
        for outra, trimestre in grupos.items():
            if not longa(janela) or outra[0] != documento or outra[2] != fim or longa(outra):
                continue
            linha = trimestre["True", "3.11"]
            anterior, origem = dono_anterior(anteriores, linha["company_id"], inicio, vespera(outra[1]), linha["filing_date"])
            isolada, _ = ler_trimestre(trimestre, lida, anterior)
            if not isolada:
                continue
            texto = (f"DRE, {outra[1]} a {fim}: a parte dos controladores repete o lucro total, {mil(isolada['total'])}, como no acumulado do mesmo documento, em que o valor adicionado a desmente. "
                     f"O lucro da demonstração individual do trimestre é {mil(isolada['individual'])}")
            texto += (f", igual à parte dos controladores no valor adicionado do acumulado menos a do acumulado anterior (documento {origem})" if isolada["provada"]
                      else ", e a diferença entre os acumulados do valor adicionado não o confirma: a divisão fica vazia")
            saida.append((outra, trimestre, isolada, texto))
    return sorted(saida, key=lambda x: x[0])


def regras(outras):
    saida = []
    for (documento, _, _), quadros, lida, texto in leituras(outras):
        for conta, certo in (("3.11.01", lida["dono"]), ("3.11.02", lida["parcela"])):
            r = quadros.get(("True", conta))
            if r is None or r["analytic_value"] == "" or r["canonical_id"] in outras:
                continue
            saida.append({"rule_id": f"{PREFIXO}{documento}_{r['canonical_id'][:18]}",
                          "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": True},
                          **({"action": "correct", "corrected_value": f"{certo:.0f}"} if lida["provada"] else {"action": "restrict"}), "review_status": "approved",
                          "reason": "owners_share_repeats_total", "category": "documentary_statement_review", "expected_normalized_value": r["analytic_value"],
                          "source_url": RAD.format(documento), "source_sha256": r["source_sha256"], "source_location": f"{texto}. Regra {VERSAO}",
                          "evidence_available_date": r["filing_date"], "review_date": "2026-12-24"})
    return saida


def escrever(caminho, linhas):
    with open(caminho, "w", encoding="utf8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, COLUNAS, lineterminator="\n")
        escritor.writeheader()
        for r in sorted(linhas, key=lambda r: tuple(str(r[c]) for c in ("document_id", "start_date", "end_date", "consolidated", "account_code"))):
            valor = r["analytic_value"]
            escritor.writerow(r | {"analytic_value": "" if valor is None else f"{Decimal(str(valor)).normalize():f}"})


def buscar(padrao, pasta):
    import polars as pl
    arquivos = sorted(glob.glob(padrao))
    if not arquivos:
        raise SystemExit(f"nenhum arquivo em {padrao}")
    ocupadas = {r["match"].get("canonical_id") for r in json.loads(REGRAS.read_text(encoding="utf8"))["rules"] if not r["rule_id"].startswith(PREFIXO)}
    conta, quadro = pl.col("account_code"), pl.col("statement_type")

    def lidas(filtro):
        for arquivo in arquivos:
            yield (pl.scan_parquet(arquivo).select(COLUNAS).filter(filtro)
                   .with_columns(pl.col("document_id", "filing_version", "start_date", "end_date", "filing_date").cast(pl.String)).collect())

    lucro = (quadro == "DRE") & ((conta == "3.11") | pl.col("consolidated") & conta.is_in(["3.11.01", "3.11.02"]))
    adicionado = (quadro == "DVA") & pl.col("consolidated") & conta.is_in(DVA)
    achadas = {}
    for linhas in lidas(lucro | adicionado):
        com_parcela = linhas.filter((conta == "7.08.04.04") & (pl.col("analytic_value").fill_null(0) != 0)).select(JANELA).unique()
        for janela, quadros in janelas(linhas.join(com_parcela, on=JANELA, how="semi").iter_rows(named=True)):
            if ler_janela(quadros)[0] and quadros["True", "3.11.01"]["canonical_id"] not in ocupadas:
                achadas[janela] = quadros
    # O trimestre isolado de mesmo fim, no mesmo documento, e o valor adicionado do acumulado anterior.
    fins = {(j[0], j[2]): j[1] for j in achadas if longa(j)}
    trimestres, anteriores = [], set()
    for linhas in lidas(lucro & pl.col("document_id").cast(pl.String).is_in(sorted({d for d, _ in fins}))):
        for r in linhas.iter_rows(named=True):
            if (r["document_id"], r["end_date"]) in fins and not longa((None, r["start_date"], r["end_date"])):
                trimestres.append(r)
                anteriores.add((r["company_id"], fins[r["document_id"], r["end_date"]], vespera(r["start_date"])))
    antes = [r for linhas in lidas(adicionado & pl.col("company_id").is_in(sorted({c for c, _, _ in anteriores}))) for r in linhas.iter_rows(named=True)
             if (r["company_id"], r["start_date"], r["end_date"]) in anteriores]
    pasta.mkdir(parents=True, exist_ok=True)
    escrever(pasta / "linhas.csv", [r for quadros in achadas.values() for r in quadros.values()] + trimestres)
    escrever(pasta / "acumulados_anteriores.csv", antes)
    print(len(achadas), "janelas em", len({j[0] for j in achadas}), "documentos;", len(trimestres), "linhas de trimestre isolado;", len(antes), "do acumulado anterior")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gravar", action="store_true")
    parser.add_argument("--buscar", help="padrão dos parquets de linhas liberadas")
    parser.add_argument("--saida", type=Path, default=Path("achadas"), help="pasta em que a busca grava os dois arquivos")
    args = parser.parse_args()
    if args.buscar:
        return buscar(args.buscar, args.saida)
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO)]
    novas = regras({r["match"].get("canonical_id"): r for r in outras})
    if args.gravar:
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main()
