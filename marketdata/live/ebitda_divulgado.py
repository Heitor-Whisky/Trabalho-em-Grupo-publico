"""O EBITDA divulgado no pacote: da coleta da 6a ao catálogo que o juiz do motor lê (pendência 0o, frente EBITDA).

    python -m marketdata atualizar ebitda-divulgado <rotulo> --coleta <coleta.csv> --documentos <documentos_candidatos.csv> \
        --pdfs <pasta dos PDFs baixados> --saida <pasta nova>

O mecanismo, em português simples. O EBITDA que o programa calcula é EBIT mais depreciação e amortização (D&A). A D&A vem da DVA ou da DFC.
Quando as duas discordam além de qualquer leitura aceita, o motor deixa a célula vazia (known_DVA_DFC_scope_divergence). Pela decisão do
pesquisador de 28/11/2026, o EBITDA que a própria companhia divulgou, sem ajuste, é o juiz: vale a fonte cujo EBIT + D&A cabe na tolerância
relativa em torno dele. O divulgado nunca vira o EBITDA calculado; ele só escolhe entre dois valores documentados. O juiz mora no motor
(ResearchIndicators._disclosed_ebitda_judge), ligado pela chave disclosed_ebitda_judge do dicionário, e lê um catálogo próprio de valores
divulgados (DisclosedValues, schema 1) pela configuração disclosed_ebitda_judge. O mesmo catálogo alimenta, pela chave disclosed_ebitda_last_resort
do dicionário, a coluna ebitda_disclosed_* e o divulgado como último recurso dentro do próprio ebitda_* (D9 revista em 08/12/2026).

Este módulo monta esse catálogo a partir de uma coleta no contrato de FORMATO_COLETA.md (versionado/audits/ebitda_divulgado_calibracao_20261129):
- entra só a linha lida com o EBITDA sem ajuste (cvm_valor_reais); o ajustado nunca entra;
- a janela é o exercício da linha, de 1º de janeiro a 31 de dezembro; a companhia com exercício que não é civil sai, com a causa, pela lista
  --exercicio-nao-civil (um CSV com company_id), porque o rótulo do ano não diz que meses o valor cobre;
- a data de conhecimento é a data de entrega do documento no RAD (documentos_candidatos.csv), nunca a da leitura: o juiz só usa o valor
  numa observação cujo corte é igual ou posterior a ela;
- individual_unico entra com consolidated = false: vale só na célula em que a companhia não tem consolidado e o motor já lê o individual
  (ScopePolicy; decisão do pesquisador de 28/12/2026, "Aceitar só sem controladas"). A linha fica listada, para conferência;
- a prova da definição da CVM (cvm_fundamento: declarado, conciliacao ou rotulo_sem_qualificador) vai para o campo proof; o dicionário diz
  quais provas o juiz aceita (accepted_proofs);
- cada linha cita o PDF pelo sha256 da coleta; o arquivo é procurado em --pdfs pelo sha256, e a linha sem arquivo sai com a causa;
- antes de tudo, cada linha da coleta passa pelo contrato (marketdata.live.ebitda_coleta.medicao.validar, o mesmo da medição da 6a): o valor
  em reais tem de ser o impresso vezes a unidade provada pelo texto, o rótulo tem de ser EBITDA/LAJIDA em valor e sem ajuste, a prova tem de
  combinar com a conta e a nota, e assim por diante. Uma linha que reprova para o comando inteiro, com a lista: a coleta não está fechada,
  e nenhum valor dela entra pela metade. Só o estrato e o papel não são conferidos, porque o catálogo não lê a amostra.
O PDF é dado não confiável: só é lido como bytes para o sha256, nunca aberto por outro programa.
"""
import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Iterable, Optional

from marketdata.analytics.disclosed_values import PROOFS, DisclosedValues
from marketdata.live.ebitda_coleta import medicao

MEASURE = "ebitda_disclosed"
CATALOG = "catalogo_ebitda_divulgado.json"
LEFT_OUT = "linhas_fora.csv"
MANIFEST = "manifest.json"


def _rows(path: Path) -> list[dict]:
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _sha256(path: Path) -> str:
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _protocol_number(text: str) -> Optional[str]:
    found = re.search(r"numProtocolo=(\d+)", text or "")
    return found.group(1) if found else None


def entregas(documentos: Iterable[dict]) -> dict:
    """(company_id, protocolo) e (company_id, número do protocolo no link do RAD) -> (data de entrega, link). Duas entregas diferentes para a
    mesma chave param: a data de conhecimento não pode ser escolhida."""
    out = {}
    for d in documentos:
        value = (d["entrega"], d["link"])
        for key in [(d["company_id"], d["protocolo"]), (d["company_id"], "num:" + (_protocol_number(d["link"]) or ""))]:
            if not key[1] or key[1] == "num:":
                continue
            if out.setdefault(key, value)[0] != value[0]:
                raise ValueError(f"duas datas de entrega para {key}: {out[key][0]} e {value[0]}")
    return out


def pdfs_por_sha256(pasta: Optional[Path]) -> dict:
    if pasta is None:
        return {}
    return {_sha256(p): p for p in sorted(Path(pasta).rglob("*")) if p.is_file() and p.suffix.lower() == ".pdf"}


def registro(linha: dict, entrega: tuple, arquivo: Optional[Path], revisado_em: str) -> dict:
    """Uma linha lida da coleta como registro do catálogo (DisclosedValues, schema 1)."""
    ano = int(linha["exercicio"])
    entregue, link = entrega
    pagina = linha.get("pagina") or ""
    locator = (f"p. {pagina}; impresso {linha['cvm_valor_impresso']} ({linha['unidade_literal'] or linha['unidade']}); "
               f"rótulo {linha['cvm_rotulo_literal']!r}; coluna {linha['coluna_literal']!r}")
    return {
        "id": f"ebitda_divulgado|{linha['company_id']}|{ano}|{linha['sha256'][:16]}",
        "company_id": linha["company_id"],
        "document_key": f"{linha['company_id']}|IPE|{linha['protocolo']}",
        "filing_version": 1,
        "filing_date": entregue,
        "period_start": f"{ano}-01-01",
        "period_end": f"{ano}-12-31",
        "measure": MEASURE,
        "definition": "EBITDA sem ajuste impresso pela companhia (FORMATO_COLETA da 6a, campos cvm_*)",
        "consolidated": linha["escopo"] == "consolidado",
        "currency": "BRL",
        "scale": "UNIDADE",
        "factor_to_brl": 1,
        "value_original": linha["cvm_valor_reais"],
        "available_date": entregue,
        "reviewed_at": revisado_em,
        "status": "validated",
        "proof": linha["cvm_fundamento"],
        "source": {"uri": link, "locator": locator, "local_file": str(arquivo) if arquivo else "", "sha256": linha["sha256"],
                   "availability_basis": f"entrega no RAD em {entregue} (documentos_candidatos.csv); {linha['tipo_documento']}"},
        "limitations": ["duas leituras independentes e um comparador (6a); o valor em reais é o impresso vezes a unidade provada",
                        "janela do exercício civil; exercício não civil fica fora pela lista --exercicio-nao-civil"],
    }


def contrato(coleta: Path) -> list[dict]:
    """As linhas da coleta, depois do contrato da 6a (FORMATO_COLETA.md): colunas completas, uma linha por companhia e exercício e nenhuma
    linha reprovada por medicao.validar. Qualquer problema para, com a lista inteira."""
    linhas = medicao.ler_tabela(coleta, medicao.COLUNAS)
    chaves = [(r["company_id"], r["exercicio"]) for r in linhas]
    repetidas = sorted({k for k in chaves if chaves.count(k) > 1})
    problemas = [f"{k[0]}/{k[1]}: chave repetida" for k in repetidas]
    problemas += [f"{r['company_id']}/{r['exercicio']}: {m}" for r in linhas for m in medicao.validar(r)]
    if problemas:
        raise ValueError(f"a coleta não passa no contrato da 6a ({len(problemas)} problemas): " + " | ".join(problemas))
    return linhas


def montar(coleta: Path, documentos: Path, pdfs: Optional[Path], revisado_em: str, nao_civil: Iterable[str] = (),
           verificar: bool = True) -> tuple[dict, list[dict]]:
    """O catálogo e as linhas que ficam fora, cada uma com a causa. Com ``verificar``, o catálogo passa por DisclosedValues, que confere o
    sha256 de cada PDF; sem ele (só para testes sem os PDFs), local_file fica vazio e o catálogo não é carregável."""
    datas = entregas(_rows(documentos))
    arquivos = pdfs_por_sha256(pdfs) if verificar else {}
    nao_civil = set(nao_civil)
    linhas = contrato(coleta)
    records, fora = [], []
    for linha in linhas:
        chave = {"company_id": linha["company_id"], "exercicio": linha["exercicio"], "papel": linha.get("papel", "")}
        if linha["situacao"] != "lido":
            fora.append(chave | {"causa": "falta_na_coleta:" + (linha.get("motivo_falta") or "")})
            continue
        if not linha.get("cvm_valor_reais"):
            fora.append(chave | {"causa": "sem_ebitda_sem_ajuste"})
            continue
        if linha["cvm_fundamento"] not in PROOFS:
            raise ValueError(f"prova desconhecida em {chave}: {linha['cvm_fundamento']!r}")
        if linha.get("periodo") != "exercicio":
            fora.append(chave | {"causa": "periodo_nao_e_exercicio"})
            continue
        if linha["company_id"] in nao_civil:
            fora.append(chave | {"causa": "exercicio_nao_civil"})
            continue
        entrega = datas.get((linha["company_id"], linha["protocolo"])) or datas.get((linha["company_id"], "num:" + (_protocol_number(linha["protocolo"]) or "")))
        if entrega is None:
            fora.append(chave | {"causa": "sem_data_de_entrega"})
            continue
        if not entrega[0] <= revisado_em:
            raise ValueError(f"entrega depois da revisão em {chave}: {entrega[0]}")
        arquivo = arquivos.get(linha["sha256"])
        if verificar and arquivo is None:
            fora.append(chave | {"causa": "pdf_nao_encontrado"})
            continue
        records.append(registro(linha, entrega, arquivo, revisado_em))
        if linha["escopo"] != "consolidado":
            fora.append(chave | {"causa": "no_catalogo_so_onde_nao_ha_consolidado:" + linha["escopo"]})
    ids = [r["id"] for r in records]
    if len(ids) != len(set(ids)):
        raise ValueError("dois registros com o mesmo id")
    catalog = {"schema_version": 1, "version": f"ebitda_divulgado_{revisado_em}", "records": records}
    if verificar:
        DisclosedValues(catalog)
    return catalog, fora


def executar(rotulo: str, coleta: Path, documentos: Path, pdfs: Path, saida: Path, revisado_em: str,
             nao_civil: Optional[Path] = None) -> dict:
    saida = Path(saida)
    if saida.exists():
        raise SystemExit(f"--saida já existe: {saida}")
    lista = [r["company_id"] for r in _rows(nao_civil)] if nao_civil else []
    catalog, fora = montar(coleta, documentos, pdfs, revisado_em, lista)
    saida.mkdir(parents=True)
    (saida / CATALOG).write_text(json.dumps(catalog, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    with (saida / LEFT_OUT).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["company_id", "exercicio", "papel", "causa"])
        w.writeheader()
        w.writerows(fora)
    manifest = {"rotulo": rotulo, "registros": len(catalog["records"]), "fora": len(fora),
                "por_prova": {p: sum(r["proof"] == p for r in catalog["records"]) for p in PROOFS},
                "insumos_sha256": {str(p): _sha256(p) for p in [coleta, documentos] + ([nao_civil] if nao_civil else [])},
                "catalogo_sha256": DisclosedValues(catalog).digest}
    (saida / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return manifest
