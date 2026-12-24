"""Auditoria independente da base (F6, itens 1, 2, 3, 5, 8 e 9): os recibos da rodada contra o que as regras decididas mandam.

Uso: python -I conferir_recibos.py --repositorio <raiz, no commit da rodada> --saida <pasta>
         [--preparos <preparo.json da rodada6_0> <da rodada6_1> <da rodada6>] [--ff3 <codigo_da_rodada.json>] [--atribuicao <pasta> ...]
         [--recibos-base <pasta dos recibos da cadeia>] [--base <pasta da base>] [--qualidade <qualidade.json>] [--release <release.json>]
         [--segunda <manifest.json da segunda execução>] [--esperado <esperado.json>]

O que se espera vem de config/fase_f/rodada6.json (chaves do dicionário e regras da FF3), de versionado/live (regras curadas, versões fora) e de
esperado.json (o que só está nas decisões). Insumo que não foi passado dá nao_rodou, e nunca aprovação.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import Relatorio, sha256  # noqa: E402


def le(caminho):
    return json.loads(Path(caminho).read_text("utf8"))


def falhas(pares):
    """Uma linha por conferência que falhou: (o quê, achado, esperado, passou)."""
    return pd.DataFrame([{"o_que": q, "achado": str(a)[:300], "esperado": str(e)[:300]} for q, a, e, ok in pares if not ok])


def git(raiz, *args):
    p = subprocess.run(["git", "-C", str(raiz), *args], capture_output=True, text=True, encoding="utf8")
    return p.stdout.strip() if p.returncode == 0 else None


def preparos(arquivos, raiz, esperado, r):
    p = {Path(a).parent.name + "/" + Path(a).name if Path(a).name == "preparo.json" else Path(a).name: le(a) for a in arquivos}
    primeiro, ultimo = next(iter(p.values())), list(p.values())[-1]
    codigos = {n: x.get("codigo_vivo") for n, x in p.items()}
    r.grava("codigo_dos_preparos", "Os três preparos rodaram com o mesmo código?", len(p),
            falhas([("codigo_vivo igual e gravado", codigos, "um só", len(set(codigos.values())) == 1 and None not in codigos.values()), ("três preparos", len(p), 3, len(p) == 3)]))
    vivas, n = [], 0
    for nome, x in p.items():
        gravadas = x.get("regras_vivas")
        if not gravadas:
            vivas.append((f"{nome}: regras_vivas", gravadas, "gravadas", False))
            continue
        for arquivo, digesto in gravadas.items():
            n += 1
            caminho = raiz / arquivo
            atual = sha256(caminho) if caminho.exists() else None
            # no Windows o checkout pode trazer CRLF: aceita o mesmo conteúdo com a outra quebra de linha
            troca = None
            if caminho.exists():
                cru = caminho.read_bytes().replace(b"\r\n", b"\n")
                troca = {hashlib.sha256(cru).hexdigest(), hashlib.sha256(cru.replace(b"\n", b"\r\n")).hexdigest()}
            vivas.append((f"{nome}: {arquivo}", digesto, atual, digesto is not None and (digesto == atual or digesto in (troca or ()))))
    r.grava("regras_vivas", "Cada arquivo de regra lido no preparo é o do commit?", max(n, len(p)), falhas(vivas))
    pares = []
    for nome, x in p.items():
        contratos = x.get("regras_de_contrato") or {}
        if x is primeiro:
            faltam = [c for c in esperado["contratos"] if not any(str(l).replace("\\", "/").endswith(c) for l in contratos.get("ligadas", []))]
            pares += [(f"{nome}: contratos ligados", contratos, esperado["contratos"], not faltam), (f"{nome}: nada desligado", contratos.get("desligadas"), None, not contratos.get("desligadas")),
                      (f"{nome}: obra de concessão", x.get("obra_concessao"), "regra ligada", bool((x.get("obra_concessao") or {}).get("regra"))),
                      (f"{nome}: juiz do EBITDA", x.get("juiz_ebitda"), "ligado", bool(x.get("juiz_ebitda")))]
        zero = x.get("zero_comparativo") or {}
        pares += [(f"{nome}: zero do comparativo", zero.get("prefixos_trocados"), esperado["prefixos_trocados"], set(esperado["prefixos_trocados"]) <= set(zero.get("prefixos_trocados") or [])),
                  (f"{nome}: quebras da receita", bool(x.get("quebras_receita")), True, bool(x.get("quebras_receita")))]
    r.grava("regras_de_contrato", "As regras de contrato, a obra de concessão, o juiz e o zero do comparativo estão ligados?", len(pares), falhas(pares))
    trava, regras = [], le(raiz / "versionado/live/regras_curadas.json")["rules"]
    documentos = {(str(x["match"]["document_id"]), str(x["match"].get("filing_version"))) for x in regras}
    for nome, x in p.items():
        t = x.get("trava_regras_curadas") or {}
        trava += [(f"{nome}: regras do repositório", t.get("regras_curadas"), len(regras), t.get("regras_curadas") == len(regras)),
                  (f"{nome}: com registro", t.get("com_registro"), True, t.get("com_registro") is True), (f"{nome}: política igual", t.get("politica_igual"), True, t.get("politica_igual") is True)]
        fora = t.get("documentos_de_regra_fora_da_rodada")
        permitidos = esperado["documentos_fora_no_primeiro_preparo"] if x is primeiro else []
        trava.append((f"{nome}: documentos de regra fora da rodada", fora, permitidos, fora is not None and set(fora) <= set(permitidos)))
    t = ultimo.get("trava_regras_curadas") or {}
    trava += [("última rodada: regras aplicadas", t.get("regras_na_rodada"), len(regras), t.get("regras_na_rodada") == len(regras)),
              ("última rodada: documentos", t.get("documentos_na_rodada"), len(documentos), t.get("documentos_na_rodada") == len(documentos))]
    r.grava("regras_curadas", "Toda regra curada chegou ao documento dela?", len(trava), falhas(trava))
    fora = {str(v["document_id"]) for v in le(raiz / "versionado/live/versoes_fora.json")["versoes"]}
    achadas = {str(v) for x in p.values() for v in ((x.get("versoes_fora") or {}).get("versoes") or [])}
    r.grava("versoes_fora", "As versões com erro provado ficaram fora?", len(fora), falhas([("versões fora", sorted(achadas), sorted(fora), fora <= achadas)]))
    com_v1 = [n for n, x in p.items() if x.get("versao1")]
    r.grava("versoes_1", "Um dos preparos trouxe as versões 1 do RAD?", len(p), falhas([("versao1", com_v1, "um preparo", len(com_v1) == 1)]))


def dicionario(raiz, r):
    esperado = le(raiz / "config/fase_f/rodada6.json")["f3_motor"]
    d = le(raiz / esperado["dicionario_novo"])
    chaves = esperado["chaves_do_dicionario_novo"]
    r.grava("dicionario", "O dicionário da rodada tem cada chave decidida, ligada e igual à configuração?", len(chaves),
            falhas([(k, str(d.get(k))[:120], "ligada e igual", d.get(k) == v and (not isinstance(v, dict) or v.get("enabled", True))) for k, v in chaves.items()]))


def ff3(arquivo, raiz, r):
    c, f1 = le(arquivo), le(raiz / "config/fase_f/rodada6.json")["f1_ff3"]
    regras = [*f1["regras_que_tem_de_estar_ligadas"], *f1["regras_que_entram_com_os_prs"]]
    pares = [("completa", c.get("completa"), True, c.get("completa") is True), ("um só código", {k: v["codigo"][:12] for k, v in c["etapas"].items()}, "um", len({v["codigo"] for v in c["etapas"].values()}) == 1)]
    for etapa, v in c["etapas"].items():
        for k in regras:
            valor = v["regras"].get(k)
            pares.append((f"{etapa}: {k}", valor, "ligada", bool(valor) and str(valor).strip().lower() not in ("0", "false", "nao", "não")))
    r.grava("regras_da_ff3", "Toda etapa da FF3 rodou com as regras decididas ligadas e o mesmo código?", len(pares), falhas(pares))


def atribuicao(pastas, r):
    pares = []
    for pasta in map(Path, pastas):
        recibo, sem = le(pasta / "recibo.json"), pd.read_csv(pasta / "sem_causa.csv", dtype=str)
        contado = pd.read_csv(pasta / "por_causa.csv")
        pares += [(f"{pasta.name}: células sem causa", len(sem), 0, sem.empty), (f"{pasta.name}: recibo e tabela concordam", (recibo.get("sem_causa"), recibo.get("mudadas")), (len(sem), int(contado["celulas"].sum())),
                  recibo.get("sem_causa") == len(sem) and recibo.get("mudadas") == int(contado["celulas"].sum()))]
    r.grava("celula_sem_causa", "Toda célula mudada do painel tem causa?", len(pares), falhas(pares))


def cadeia(pasta, r):
    pares = []
    for f in sorted(Path(pasta).rglob("*.json")):
        x = le(f)
        if isinstance(x, dict) and "tudo_ok" in x:
            pares.append((f.relative_to(pasta).as_posix(), x["tudo_ok"], True, x["tudo_ok"] is True))
    r.grava("recibos_da_cadeia", "Todo recibo da cadeia da base diz tudo_ok?", len(pares), falhas(pares))


def arquivos_da_base(base, r):
    base, m = Path(base), le(Path(base) / "manifest.json")
    pares, ausentes = [], []
    for nome, digesto in m["outputs"].items():
        f = base / nome
        if f.exists():
            pares.append((nome, sha256(f), digesto, sha256(f) == digesto))
        else:
            ausentes.append(nome)
    r.grava("sha256_da_base", "Cada arquivo da base é o do manifesto?", len(pares), falhas(pares), nota=f"{len(ausentes)} arquivos do manifesto não estão na pasta" if ausentes else "")
    s = m["summary"]
    b = pd.read_parquet(base / "base_principal.parquet", columns=["company_id"])
    r.grava("contagem_do_manifesto", "Linhas e companhias do manifesto são as da base?", 2,
            falhas([("linhas", len(b), s["observations"], len(b) == s["observations"]), ("companhias", b["company_id"].nunique(), s["companies"], b["company_id"].nunique() == s["companies"])]))
    pares = [(nome, d, "sha256", isinstance(d, str) and re.fullmatch(r"[0-9a-f]{64}", d) is not None) for nome, d in m["inputs"].items()]
    pares += [(nome, sha256(nome), d, sha256(nome) == d) for nome, d in m["inputs"].items() if Path(nome).is_file()]
    r.grava("insumos_do_manifesto", "Cada insumo do manifesto tem sha256, e os que estão no disco conferem?", len(pares), falhas(pares))
    portao = m.get("quality_gate") or {}
    r.grava("portao_no_manifesto", "O portão gravado no manifesto não tem falha?", 1, falhas([("falhas", portao.get("falhas"), [], portao.get("falhas") == [])]))


def qualidade(arquivo, r):
    pares, alertas, n = [], [], 0
    for lado, lista in le(arquivo)["checagens"].items():
        for c in lista:
            n += 1
            nome = f"{lado}: {c['checagem']}"
            pares += [(nome, c["situacao"], "sem falha", str(c["situacao"]).lower() not in ("falha", "fail"))]
            pares += [(f"{nome}, executada", c.get("executada"), True, c.get("executada") is not False)]
            if str(c["situacao"]).lower() == "alerta":
                alertas.append({"o_que": nome, "achado": c.get("descricao")})
    r.grava("portao_de_qualidade", "Nenhum controle falhou nem ficou sem rodar?", n, falhas(pares))
    r.grava("alertas_do_portao", "Que alertas pedem causa com documento?", n, pd.DataFrame(alertas), grave=False)


def versao(arquivo, raiz, esperado, r):
    v = le(arquivo).get("versao") or {}
    tag = v.get("tag") or f"base-{v.get('numero')}"
    commit = git(raiz, "rev-parse", f"{tag}^{{commit}}")
    r.grava("versao", "Saiu Base 4.0 completa, de commit limpo, com a tag no commit registrado?", 1, falhas([
        ("número", v.get("numero"), esperado["versao"], v.get("numero") == esperado["versao"]), ("completa", v.get("completa"), True, v.get("completa") is True),
        ("checkout limpo", v.get("checkout_limpo"), True, v.get("checkout_limpo") is True), ("motivo do X", v.get("motivo"), "escrito", bool(v.get("motivo"))),
        ("tag no commit", commit, v.get("commit"), commit is not None and commit == v.get("commit")),
        ("commit da auditoria", git(raiz, "rev-parse", "HEAD"), v.get("commit"), git(raiz, "rev-parse", "HEAD") == v.get("commit"))]))


def segunda(base, outro, r):
    a, b = le(Path(base) / "manifest.json")["outputs"], le(outro)["outputs"]
    dados = sorted(n for n in set(a) | set(b) if n.endswith((".parquet", ".csv")))
    r.grava("segunda_execucao", "A segunda execução dá os mesmos sha256?", len(dados), falhas([(n, b.get(n), a.get(n), a.get(n) == b.get(n)) for n in dados]))


def principal(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--repositorio", required=True)
    a.add_argument("--saida", required=True)
    a.add_argument("--preparos", nargs="+")
    a.add_argument("--atribuicao", nargs="+")
    for n in ("ff3", "recibos-base", "base", "qualidade", "release", "segunda"):
        a.add_argument(f"--{n}")
    a.add_argument("--esperado", default=str(Path(__file__).resolve().parent / "esperado.json"))
    a = a.parse_args(argv)
    raiz, esperado, r = Path(a.repositorio), le(a.esperado), Relatorio(a.saida)
    passos = [("preparos", a.preparos, lambda: preparos(a.preparos, raiz, esperado, r)), ("ff3", a.ff3, lambda: ff3(a.ff3, raiz, r)), ("atribuicao", a.atribuicao, lambda: atribuicao(a.atribuicao, r)),
              ("recibos-base", a.recibos_base, lambda: cadeia(a.recibos_base, r)), ("base", a.base, lambda: arquivos_da_base(a.base, r)), ("qualidade", a.qualidade, lambda: qualidade(a.qualidade, r)),
              ("release", a.release, lambda: versao(a.release, raiz, esperado, r)), ("segunda", a.segunda and a.base, lambda: segunda(a.base, a.segunda, r))]
    dicionario(raiz, r)
    for nome, tem, passo in passos:
        passo() if tem else r.falta(nome, f"--{nome}", f"--{nome}")
    t = r.fecha("resumo_recibos.csv")
    return int(t["situacao"].isin(["reprova", "nao_rodou"]).any())


if __name__ == "__main__":
    raise SystemExit(principal())
