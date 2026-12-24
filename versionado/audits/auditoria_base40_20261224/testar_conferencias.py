"""Prova de que cada conferência da auditoria acusa o erro que diz procurar: planta um erro por vez e exige o caso na tabela dela.

Uso: python -I testar_conferencias.py --base <pasta de uma base já conferida> --cvm <pasta do extrair_cvm.py> --series-b3 <series_b3.parquet>
         --repositorio <raiz> --trabalho <pasta temporária> [--catalogo <documentary_accounts_reviewed.json>]

Na base, todos os erros entram numa cópia só, cada um em outra companhia, e o caso plantado tem de sair na conferência esperada. Nos recibos, um
conjunto certo é inventado (tem de passar inteiro) e cada defeito é plantado sozinho (tem de reprovar a conferência esperada).
"""
import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comparar_bases  # noqa: E402
import conferir_base  # noqa: E402
import conferir_recibos  # noqa: E402


def dia(x, n):
    return (pd.to_datetime(x) + pd.Timedelta(days=n)).strftime("%Y-%m-%d")


def planta(b):
    """(base com os erros, lista de (conferência, companhia, formação))."""
    b = b.copy()
    for c in [c for c in b if c.endswith(("_date", "_available_from"))]:
        b[c] = b[c].astype(object).where(b[c].notna(), None)
    documental = ~b["return_source"].str.startswith(("Yahoo", "B3 COTAHIST"))
    boas = b[b["signal_date"].astype(str).str[:10].between("2021-03-31", "2024-12-31") & ~documental & b["mom_pct"].notna() & b["bm_winsor"].notna()].copy()
    ja = [b.index[b["company_id"] == c] for c in boas["company_id"].drop_duplicates()]
    livres = iter([next(i for i in idx if i in boas.index) for idx in ja])
    feitos = []

    def erro(conferencias, mexe):
        i = next(livres)
        mexe(i)
        for c in conferencias:
            feitos.append((c, b.at[i, "company_id"], str(b.at[i, "signal_date"])[:10]))

    def vezes(coluna, fator):
        return lambda i: b.__setitem__(coluna, b[coluna].where(b.index != i, b[coluna] * fator))

    def poe(coluna, f):
        def mexe(i):
            b.at[i, coluna] = f(b.loc[i])
        return mexe

    divida = conferir_base.coluna_da_divida(b)
    erro(["data_de_formacao"], poe("signal_date", lambda x: dia(x["signal_date"], -40)))
    erro(["idade_do_balanco"], poe("reference_date", lambda x: dia(x["reference_date"], -200)))
    erro(["presenca_minima"], poe("presence", lambda x: 0.5))
    erro(["dado_posterior_ao_sinal"], poe("knowledge_date", lambda x: dia(x["signal_date"], 5)))
    erro(["dado_posterior_ao_sinal"], poe("market_value_date", lambda x: dia(x["signal_date"], 1)))
    erro(["janela_fora_de_ordem"], poe("entry_date", lambda x: x["signal_date"]))
    erro(["documento_fora_do_indice"], poe("observation_document", lambda x: x["observation_document"].rsplit("|", 1)[0] + "|999999999"))
    erro(["valor_ativo", "conta_nao_fecha"], vezes("assets", 1.01))
    erro(["valor_patrimonio", "conta_nao_fecha"], vezes("equity_total", 1.01))
    erro(["valor_receita_acumulada", "conta_nao_fecha"], vezes("revenue_ytd_same_doc", 1.01))
    erro(["valor_caixa"], lambda i: (vezes("cash", 1.5)(i), poe("cash", lambda x: x["cash"] + 5e6)(i)))
    erro(["valor_divida"], lambda i: (poe(divida, lambda x: x[divida] + 5e6)(i), poe("debt_assets_pct", lambda x: 100 * x[divida] / x["assets"])(i)))
    erro(["denominador_nao_positivo"], poe("market_value", lambda x: -1.0))
    erro(["winsorizacao"], poe("roa_pct_winsor", lambda x: (x["roa_pct_winsor"] if x["roa_pct_winsor"] == x["roa_pct_winsor"] else 0.0) + 1))
    erro(["conta_nao_fecha"], poe("return_future_pct", lambda x: x["return_future_pct"] + 30))
    # retorno coerente dentro da linha, e longe da série da B3
    for fonte, conferencia in (("Yahoo", "yahoo_longe_da_b3"), ("B3 COTAHIST close", "retorno_b3_nao_bate")):
        i = next(i for i in boas.index if boas.at[i, "return_source"].startswith(fonte) and boas.at[i, "company_id"] not in {c for _, c, _ in feitos})
        for c, soma in (("return_future_pct", 30), ("return_raw", 0.3)):
            b.at[i, c] += soma
        feitos.append((conferencia, b.at[i, "company_id"], str(b.at[i, "signal_date"])[:10]))
    erro(["momento_longe_da_b3"], poe("mom_pct", lambda x: x["mom_pct"] + 50))
    erro(["valor_de_mercado"], vezes("market_value", 3.0))
    erro(["beta_fora_da_regra_dos_meses"], poe("beta_months", lambda x: 20))
    erro(["beta_longe_da_b3|beta_com_outros_meses"], poe("beta_capm", lambda x: x["beta_capm"] + 1))
    # antes de 2020 não há quadro de capital no balanço: quem acusa é o formulário de referência
    antes = b["signal_date"].astype(str).str[:10].between("2013-03-31", "2018-12-31") & ~documental & b["market_value"].notna()
    i = next(i for i in b.index[antes] if b.at[i, "company_id"] not in {c for _, c, _ in feitos})
    vezes("market_value", 3.0)(i)
    feitos.append(("quantidade_fre", b.at[i, "company_id"], str(b.at[i, "signal_date"])[:10]))
    # documento que só chegou depois da formação: o da formação do ano seguinte da mesma companhia
    i = next(livres)
    seguinte = b[(b["company_id"] == b.at[i, "company_id"]) & (b["signal_date"].astype(str) > dia(b.at[i, "signal_date"], 300))]
    if not seguinte.empty:
        b.at[i, "observation_document"] = seguinte["observation_document"].iloc[0]
        feitos += [(c, b.at[i, "company_id"], str(b.at[i, "signal_date"])[:10]) for c in ("documento_recebido_depois", "documento_trocado")]
    # balanço de três trimestres antes, com o documento certo dele: havia balanço mais novo
    i = next(livres)
    velho = b[(b["company_id"] == b.at[i, "company_id"]) & (b["signal_date"].astype(str) < dia(b.at[i, "signal_date"], -80))]
    if not velho.empty:
        for c in ("observation_document", "reference_date", "knowledge_date"):
            b.at[i, c] = velho[c].iloc[-1]
        feitos.append(("balanco_mais_novo_ignorado", b.at[i, "company_id"], str(b.at[i, "signal_date"])[:10]))
    i = next(livres)
    feitos.append(("chave_repetida", b.at[i, "company_id"], str(b.at[i, "signal_date"])[:10]))
    return pd.concat([b, b.loc[[i]]], ignore_index=True), feitos


def planta_documentos(b, feitos, cvm, nova):
    """Doze meses e versão substituída: grava em ``nova`` uma cópia dos dados da CVM em que quatro documentos foram substituídos, e erra o valor das linhas deles."""
    t = {p.stem: pd.read_parquet(p) for p in Path(cvm).glob("*.parquet") if not p.stem.endswith("_rad")}
    chave = ["company_id", "tipo", "DT_REFER", "VERSAO"]
    com_contas = set(t["contas"][chave].drop_duplicates().itertuples(index=False, name=None))
    o = b["observation_document"].str.split("|", expand=True)
    doc = pd.Series(list(zip(o[0], o[1], o[2], pd.to_numeric(o[3]))), index=b.index)
    boas = b[doc.isin(com_contas) & b["signal_date"].astype(str).str[:10].between("2021-03-31", "2024-12-31") & b[["revenue_ttm", "net_income_total_ttm", "cfo_ttm"]].notna().all(axis=1)]
    livres = iter(boas[~boas["company_id"].isin({c for _, c, _ in feitos})].drop_duplicates("company_id").index)

    def erro(conferencias, coluna):
        i = next(livres)
        b.at[i, coluna] = b.at[i, coluna] * 1.05 + 5e7
        feitos.extend((c, b.at[i, "company_id"], str(b.at[i, "signal_date"])[:10]) for c in conferencias)
        return i

    for coluna in ("revenue_ttm", "net_income_total_ttm", "cfo_ttm"):
        erro(["doze_meses_nao_refeito"], coluna)
    b.at[i := next(livres), "cfo_ttm"] = float("nan")
    feitos.append(("doze_meses_vazio", b.at[i, "company_id"], str(b.at[i, "signal_date"])[:10]))

    def do_documento(tabela, i):
        return pd.MultiIndex.from_frame(tabela[chave]).isin([doc[i]])

    # substituída, com o pacote do RAD: as mesmas conferências das outras têm de acusar
    com_pacote = [erro(["valor_ativo"], "assets"), erro(["doze_meses_nao_refeito"], "revenue_ttm")]
    # substituída, sem o pacote: sobrou a versão seguinte
    sem_pacote = [erro(["substituido_sem_pacote", "substituido_difere_da_que_sobrou"], "assets"), erro(["substituido_sem_pacote", "doze_meses_versao_substituida"], "revenue_ttm")]
    for nome in ("contas", "janelas"):
        rad = [t[nome][do_documento(t[nome], i)] for i in com_pacote]
        t[f"{nome}_rad"] = pd.concat(rad)
        for i in com_pacote + sem_pacote:
            t[nome].loc[do_documento(t[nome], i), "VERSAO"] += 1
    for nome, tabela in t.items():
        tabela.to_parquet(nova / f"{nome}.parquet")


def prova_base(a, trabalho):
    b = pd.read_parquet(Path(a.base) / "base_principal.parquet").reset_index(drop=True)
    com_erro, feitos = planta(b)
    pasta, cvm = trabalho / "base", trabalho / "cvm"
    pasta.mkdir(parents=True, exist_ok=True)
    cvm.mkdir(exist_ok=True)
    planta_documentos(com_erro, feitos, a.cvm, cvm)
    for c in com_erro.select_dtypes("object"):
        if c.endswith(("_date", "_available_from")):
            com_erro[c] = com_erro[c].map(lambda x: None if x is None else str(x)[:10])
    com_erro.to_parquet(pasta / "base_principal.parquet")
    conferir_base.principal(["--base", str(pasta), "--cvm", str(cvm), "--series-b3", a.series_b3, "--saida", str(trabalho / "saida_base"), "--repositorio", a.repositorio,
                             "--metadados", str(Path(a.base) / "metadados_regressoras.parquet"), "--limites", str(Path(a.base) / "limites_winsorizacao.parquet"), *(["--catalogo", a.catalogo] if a.catalogo else [])])
    comparar_bases.principal(["--nova", str(pasta / "base_principal.parquet"), "--anterior", str(Path(a.base) / "base_principal.parquet"), "--saida", str(trabalho / "saida_base")])
    casa = {"valor_ativo", "valor_patrimonio", "valor_receita_acumulada", "valor_caixa", "valor_divida"}
    feitos += [("contabil_mudou_no_mesmo_documento", c, d) for n, c, d in feitos if n in casa]
    ruins = []
    for conferencia, cia, formacao in feitos:
        arquivos = [trabalho / "saida_base" / f"{n}.csv" for n in conferencia.split("|")]  # com "|", basta uma delas acusar
        t = pd.concat([pd.DataFrame(columns=["company_id", "signal_date"]), *[pd.read_csv(f, dtype=str) for f in arquivos if f.stat().st_size > 2]])
        achou = (t["company_id"].eq(cia) & t["signal_date"].astype(str).str[:10].eq(formacao)).any()
        print("acusou " if achou else "FALHOU ", conferencia, cia, formacao)
        if not achou:
            ruins.append(conferencia)
    return ruins


def grava(caminho, x):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(x, ensure_ascii=False), encoding="utf8")


def recibos_certos(raiz):
    """Um conjunto inventado de recibos que segue todas as regras."""
    le = conferir_recibos.le
    esperado = le(Path(__file__).resolve().parent / "esperado.json")
    regras = le(raiz / "versionado/live/regras_curadas.json")["rules"]
    documentos = {(str(x["match"]["document_id"]), str(x["match"].get("filing_version"))) for x in regras}
    vivas = {f"versionado/live/{c}": conferir_recibos.sha256(raiz / "versionado/live" / c) for c in esperado["contratos"]}
    base = {"codigo_vivo": "a" * 64, "regras_vivas": vivas, "quebras_receita": {"quebras": 1}, "zero_comparativo": {"prefixos_trocados": esperado["prefixos_trocados"]},
            "trava_regras_curadas": {"regras_curadas": len(regras), "regras_na_rodada": len(regras), "documentos_na_rodada": len(documentos), "documentos_de_regra_fora_da_rodada": {}, "com_registro": True, "politica_igual": True}}
    um, dois, tres = (copy.deepcopy(base) for _ in range(3))
    um |= {"regras_de_contrato": {"ligadas": [f"versionado/live/{c}" for c in esperado["contratos"]]}, "obra_concessao": {"regra": "x"}, "juiz_ebitda": {"catalogo": "x"},
           "versoes_fora": {"versoes": [v["document_id"] for v in le(raiz / "versionado/live/versoes_fora.json")["versoes"]]}}
    um["trava_regras_curadas"]["documentos_de_regra_fora_da_rodada"] = {d: 1 for d in esperado["documentos_fora_no_primeiro_preparo"]}
    tres["versao1"] = {"x": "y"}
    f1 = le(raiz / "config/fase_f/rodada6.json")["f1_ff3"]
    ligadas = {k: True for k in [*f1["regras_que_tem_de_estar_ligadas"], *f1["regras_que_entram_com_os_prs"]]}
    return {"preparo1.json": um, "preparo2.json": dois, "preparo3.json": tres, "ff3.json": {"completa": True, "etapas": {e: {"codigo": "b" * 64, "regras": dict(ligadas)} for e in ("e02", "e04")}},
            "cadeia/trava.json": {"tudo_ok": True}, "cadeia/partida.json": {"tudo_ok": True},
            "qualidade.json": {"checagens": {"painel": [{"checagem": "x", "situacao": "ok", "executada": True}], "base": [{"checagem": "y", "situacao": "alerta", "executada": True, "descricao": "z"}]}}}


def prova_recibos(a, trabalho):
    raiz = Path(a.repositorio)
    certos = recibos_certos(raiz)

    def roda(nome, recibos, sem_causa=0, outro_manifesto=None, release=None, dado_trocado=False):
        pasta = trabalho / "recibos" / nome
        for n, x in recibos.items():
            grava(pasta / n, x)
        grava(pasta / "atribuicao/recibo.json", {"mudadas": 5, "sem_causa": sem_causa})
        (pasta / "atribuicao/sem_causa.csv").write_text("lado,company_id\n" + "pit,x\n" * sem_causa, encoding="utf8")
        (pasta / "atribuicao/por_causa.csv").write_text("lado,causa,celulas\npit,y,5\n", encoding="utf8")
        nova = pasta / "base"
        nova.mkdir(parents=True, exist_ok=True)
        tabela = pd.DataFrame({"company_id": ["a", "a", "b"]})
        tabela.to_parquet(nova / "base_principal.parquet")
        m = {"inputs": {"insumo.parquet": "c" * 64}, "outputs": {"base_principal.parquet": hashlib.sha256((nova / "base_principal.parquet").read_bytes()).hexdigest()},
             "summary": {"observations": 3, "companies": 2}, "quality_gate": {"falhas": []}}
        grava(nova / "manifest.json", m)
        grava(pasta / "segunda.json", outro_manifesto or m)
        if dado_trocado:
            tabela.head(2).to_parquet(nova / "base_principal.parquet")
        cabeca = conferir_recibos.git(raiz, "rev-parse", "HEAD")
        grava(pasta / "release.json", {"versao": {"numero": "4.0", "completa": True, "checkout_limpo": True, "motivo": ["x"], "commit": cabeca, "tag": "HEAD"} | (release or {})})
        saida = trabalho / "saida_recibos" / nome
        conferir_recibos.principal(["--repositorio", str(raiz), "--saida", str(saida), "--preparos", *[str(pasta / f"preparo{i}.json") for i in (1, 2, 3)], "--ff3", str(pasta / "ff3.json"),
                                    "--atribuicao", str(pasta / "atribuicao"), "--recibos-base", str(pasta / "cadeia"), "--base", str(nova), "--qualidade", str(pasta / "qualidade.json"),
                                    "--release", str(pasta / "release.json"), "--segunda", str(pasta / "segunda.json")])
        t = pd.read_csv(saida / "resumo_recibos.csv")
        return set(t.loc[t["situacao"].isin(["reprova", "nao_rodou"]), "conferencia"])

    def com(arquivo, mexe):
        x = copy.deepcopy(certos)
        mexe(x[arquivo])
        return x

    ruins = [f"certo:{c}" for c in roda("certo", certos)]
    defeitos = {
        "codigo_dos_preparos": dict(recibos=com("preparo2.json", lambda x: x.update(codigo_vivo="d" * 64))),
        "regras_vivas": dict(recibos=com("preparo3.json", lambda x: x["regras_vivas"].update({"versionado/live/veiculo.json": "0" * 64}))),
        "regras_de_contrato": dict(recibos=com("preparo1.json", lambda x: x["regras_de_contrato"]["ligadas"].pop())),
        "regras_curadas": dict(recibos=com("preparo3.json", lambda x: x["trava_regras_curadas"].update(regras_na_rodada=7121))),
        "versoes_fora": dict(recibos=com("preparo1.json", lambda x: x["versoes_fora"]["versoes"].pop())),
        "versoes_1": dict(recibos=com("preparo3.json", lambda x: x.pop("versao1"))),
        "regras_da_ff3": dict(recibos=com("ff3.json", lambda x: x["etapas"]["e04"]["regras"].update(MOVIMENTO_SEM_DOCUMENTO_NA=False))),
        "recibos_da_cadeia": dict(recibos=com("cadeia/trava.json", lambda x: x.update(tudo_ok=False))),
        "portao_de_qualidade": dict(recibos=com("qualidade.json", lambda x: x["checagens"]["base"][0].update(executada=False))),
        "celula_sem_causa": dict(recibos=certos, sem_causa=2),
        "versao": dict(recibos=certos, release={"commit": "e" * 40}),
        "segunda_execucao": dict(recibos=certos, outro_manifesto={"outputs": {"base_principal.parquet": "f" * 64}}),
        "sha256_da_base": dict(recibos=certos, dado_trocado=True),
        "contagem_do_manifesto": dict(recibos=certos, dado_trocado=True),
    }
    for conferencia, caso in defeitos.items():
        reprovou = roda(conferencia, **caso)
        ok = conferencia in reprovou and reprovou <= {conferencia, "sha256_da_base", "contagem_do_manifesto"}
        print("acusou " if ok else "FALHOU ", conferencia, sorted(reprovou))
        if not ok:
            ruins.append(conferencia)
    return ruins


def principal(argv=None):
    a = argparse.ArgumentParser()
    for n in ("base", "cvm", "series-b3", "repositorio", "trabalho"):
        a.add_argument(f"--{n}", required=True)
    a.add_argument("--catalogo")
    a = a.parse_args(argv)
    trabalho = Path(a.trabalho)
    ruins = prova_base(a, trabalho) + prova_recibos(a, trabalho)
    print("conferências que não acusaram:", ruins or "nenhuma")
    return int(bool(ruins))


if __name__ == "__main__":
    raise SystemExit(principal())
