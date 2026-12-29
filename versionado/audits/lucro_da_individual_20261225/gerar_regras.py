"""Lucro da demonstração individual (3.11) que o valor adicionado e a mutação do patrimônio do mesmo documento desmentem, nas companhias que também publicam o consolidado.

O mecanismo e o critério estão em LEIA_ME.md. ``linhas.csv`` guarda as linhas dos documentos; buscar.py as tira dos dados abertos. Sem argumento, confere que regras_curadas.json tem
as regras que este script gera; com ``--gravar``, grava. ``--situacao`` diz o que aconteceu com cada janela."""
import csv
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
import sys

AQUI = Path(__file__).resolve().parent
REGRAS = AQUI.parents[1] / "live" / "regras_curadas.json"
INDIVIDUAL, DIVISAO = "INDIVIDUAL_PROFIT_CONTRADICTED_", "SPLIT_AFTER_INDIVIDUAL_PROVEN_"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
VERSAO = AQUI.name
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order", "canonical_id")
CONTROLADORES, MINORITARIOS = "Patrimônio Líquido", "Participação dos Não Controladores"
FOLGA = Decimal(2000)  # arredondamento de duas parcelas em milhares


def janelas():
    grupos = defaultdict(dict)
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        for r in csv.DictReader(arquivo):
            grupos[r["document_id"], r["start_date"], r["end_date"]][r["consolidated"], r["statement_type"], r["account_code"], r["equity_column"]] = r
    return dict(sorted(grupos.items()))


def perto(a, b):
    return a is not None and b is not None and abs(a - b) <= FOLGA


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def dos_controladores(v):
    """A parte dos controladores no consolidado, já com as regras do catálogo: (valor, de onde vem). A linha da DRE vale quando as duas partes somam o total; se não somam, a mutação, se ela soma."""
    total, dono, resto = (v.get(("True", "DRE", c, "")) for c in ("3.11", "3.11.01", "3.11.02"))
    if total is None:  # o catálogo esvaziou o total: a parte publicada não prova nada, mas ainda pode repetir o lucro da individual
        return dono, "a parte dos controladores na demonstração do resultado consolidada"
    if perto((dono or 0) + (resto or 0), total):
        return dono or Decimal(0), "a parte dos controladores na demonstração do resultado consolidada"
    pela_mutacao, outros = v.get(("True", "DMPL", "5.05.01", CONTROLADORES)), v.get(("True", "DMPL", "5.05.01", MINORITARIOS)) or 0
    if pela_mutacao is not None and perto(pela_mutacao + outros, total):
        return pela_mutacao, "a parte dos controladores na mutação do patrimônio consolidada, que soma o lucro total"
    if not dono and not resto:
        return total, "o lucro do consolidado, que não separa minoritários"
    return None, ""


def ler(quadros, corrigidas):
    """(valor certo, provas, motivo). O lucro que o valor adicionado e a mutação repetem precisa de mais um quadro, e o consolidado não pode repetir o publicado."""
    v = {k: corrigidas.get(r["canonical_id"], Decimal(r["analytic_value"])) if r["analytic_value"] else None for k, r in quadros.items()}
    publicado, certo = v["False", "DRE", "3.11", ""], v.get(("False", "DMPL", "5.05.01", CONTROLADORES))
    if not perto(certo, v.get(("False", "DVA", "7.08.04", ""))):
        return None, [], "o valor adicionado e a mutação não concordam"
    dono, onde = dos_controladores(v)
    if perto(dono, publicado):
        return None, [], "o consolidado repete o lucro publicado"
    provas = [onde] if perto(dono, certo) else []
    provas += [f"o fluxo de caixa ({r['account_name']})" for k, r in quadros.items() if k[0] == "False" and k[1].startswith("DFC") and perto(v[k], certo)]
    return (certo, provas, "") if provas else (None, [], "nenhum outro quadro confirma")


def contas_certas(certo, quadros):
    """Como na regra das contas que o documento desmente: as contas entre o resultado antes do imposto e o lucro que nada confirma ficam vazias."""
    v = {k: Decimal(r["analytic_value"]) if r["analytic_value"] else None for k, r in quadros.items() if k[0] == "False"}
    antes, fluxo = v.get(("False", "DRE", "3.07", "")), next((x for k, x in v.items() if k[1].startswith("DFC")), None)
    if perto(v.get(("False", "DRE", "3.09", "")), certo):
        return {"3.10": None, "3.11": certo} if v.get(("False", "DRE", "3.10", "")) else {"3.11": certo}
    return ({} if perto(antes, fluxo) else {"3.07": None}) | {"3.08": None, "3.09": None, "3.10": None, "3.11": certo}


def regra(prefixo, r, certo, texto):
    return {"rule_id": f"{prefixo}{r['document_id']}_{r['canonical_id'][:18]}",
            "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"},
            **({"action": "restrict"} if certo is None else {"action": "correct", "corrected_value": f"{certo:f}"}), "review_status": "approved",
            "reason": "individual_profit_contradicted" if prefixo == INDIVIDUAL else "owners_split_proven_by_equity_statement", "category": "documentary_statement_review",
            "expected_normalized_value": r["analytic_value"], "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
            "source_location": f"DRE, {r['start_date']} a {r['end_date']}: {texto}. Regra {VERSAO}", "evidence_available_date": r["filing_date"], "review_date": "2026-12-25"}


def regras(outras):
    """([regra], {janela: situação})"""
    corrigidas = {r["match"].get("canonical_id"): Decimal(r["corrected_value"]) if r["action"] == "correct" else None for r in outras}
    saida, situacao = [], {}
    for janela, quadros in janelas().items():
        lucro = quadros["False", "DRE", "3.11", ""]
        if lucro["canonical_id"] in corrigidas:
            situacao[janela] = "o catálogo já corrige"
            continue
        certo, provas, motivo = ler(quadros, corrigidas)
        situacao[janela] = motivo or "corrigida"
        if certo is None:
            continue
        texto = (f"o lucro (3.11) da individual é {mil(Decimal(lucro['analytic_value']))} na demonstração do resultado e {mil(certo)} no valor adicionado e na mutação do patrimônio do mesmo documento. "
                 f"Confirmam: {'; '.join(provas)}")
        for conta, valor in contas_certas(certo, quadros).items():
            r = quadros.get(("False", "DRE", conta, ""))
            if r and r["canonical_id"] not in corrigidas:
                saida.append(regra(INDIVIDUAL, r, valor, texto + ("" if valor is not None else ". O documento não mostra qual conta acima do lucro está errada: esta fica vazia")))
        saida += divisao(quadros, corrigidas, certo, situacao, janela)
    return saida, situacao


def divisao(quadros, corrigidas, certo, situacao, janela):
    """Com a individual provada, a divisão do consolidado que não soma o total corrigido recebe a da mutação (decisão "Usar a mutação do patrimônio")."""
    partes = [quadros.get(("True", "DRE", c, "")) for c in ("3.11", "3.11.01", "3.11.02")]
    if not all(partes) or partes[0]["canonical_id"] not in corrigidas or any(p["canonical_id"] in corrigidas for p in partes[1:]):
        return []
    total = corrigidas[partes[0]["canonical_id"]]
    publicadas = [Decimal(p["analytic_value"]) for p in partes[1:]]
    mutacao = [Decimal(quadros["True", "DMPL", "5.05.01", c]["analytic_value"]) for c in (CONTROLADORES, MINORITARIOS) if ("True", "DMPL", "5.05.01", c) in quadros]
    if total is None or len(mutacao) != 2 or perto(sum(publicadas), total) or not any(publicadas) or not perto(sum(mutacao), total) or not perto(mutacao[0], certo):
        return []
    situacao[janela] = "corrigida, com a divisão do consolidado"
    texto = (f"o lucro total certo é {mil(total)}, e as partes publicadas somam {mil(sum(publicadas))}. A mutação do patrimônio do mesmo documento traz {mil(mutacao[0])} dos controladores e "
             f"{mil(mutacao[1])} dos minoritários, que somam o total, e o lucro da individual, provado, confirma a parte dos controladores")
    return [regra(DIVISAO, p, valor, texto) for p, valor in zip(partes[1:], mutacao) if valor != Decimal(p["analytic_value"])]


def main(argumentos):
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith((INDIVIDUAL, DIVISAO))]
    novas, situacao = regras(outras)
    if "--situacao" in argumentos:
        for janela, texto in situacao.items():
            print(*janela, texto)
    if "--gravar" in argumentos:
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith((INDIVIDUAL, DIVISAO))] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main(sys.argv[1:])
