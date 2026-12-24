"""Preenche os números pendentes da documentação da Base 4.0 e resume o que mudou contra a base anterior.

    python scripts/documentar_base.py --nova <pasta da base> --anterior <pasta da base anterior> --saida <pasta>
        [--auditadas] [--atribuicao <pasta de atualizar atribuir>] [--capitalizacao <pasta da base inteira>] [--mercado <pasta do mercado estendido>]
        [--painel <painel_fundamentos.parquet>] [--rotulo-anterior rodada5] [--gravar]

No texto, cada número é uma marca: ``<!--n:nome-->pendente<!--/n-->``. O programa mede, troca o que está entre as marcas e deixa a marca, então
pode rodar de novo. O que não tem insumo volta a ser ``pendente``: o texto depende só dos arquivos dados, nunca da passada anterior. Sem
``--gravar``, os documentos preenchidos saem em ``<saida>/docs``; com ele, em ``docs/pesquisa/base_4_0``, e só se a base for mesmo a 4.0.

Antes de medir, confere o sha256 de cada ``base_principal.parquet`` com o manifesto da base e refaz, da tabela, as contagens que o manifesto traz.
Para na primeira diferença. A comparação linha a linha é a da auditoria independente (comparar_bases.py), para não haver duas contas.

Saída em ``--saida``: numeros.json (cada número com o valor, a fonte e, no pendente, o que faltou), resumo.md, valores_de_mercado.csv, a pasta
``comparacao`` e, sem ``--gravar``, ``docs``. Sai com 1 se algum número ficou pendente. Só lê as bases e a rodada.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs/pesquisa/base_4_0"
AUDITORIA = ROOT / "versionado/audits/auditoria_base40_20261224"
FASE_F = ROOT / "config/fase_f/rodada6.json"
PENDENTE = "pendente"
MARCA = re.compile(r"(<!--n:([a-z0-9_]+)-->)(.*?)(<!--/n-->)")
COLUNAS_DA_4_0 = {"gross_debt_without_leases", "capitalizacao_prova_posterior", "retorno_yahoo_sem_serie_b3", "situacao_emissor_fca_na_data"}
YAHOO, B3 = "yahoo_chart_adjusted_close", "b3_cotahist_total_return"
CONJUNTOS = {"basico": "Básico", "ampliado": "Ampliado", "opcional": "Opcional", "mercado": "Mercado", "mercado_anterior": "Mercado anterior"}
DIVULGADO = {"divulgado", "divulgado_sem_par"}
OBRA = "inclui_obra_de_concessao"
LADOS = {"pit": "visão da época", "restated": "visão reapresentada"}
# grupos de causa que a documentação cita, pelo começo do nome da causa em por_causa.csv
CAUSAS = {"versao1": "versao1_rad", "zero": "zero_comparativo", "obra": "capex_obra_concessao", "ebitda": "juiz_ebitda_divulgado"}
SEM_CAUSA = "sem_causa"
FORA_DA_LISTA = "não está em diferencas_vigente.csv"


class Erro(SystemExit):
    pass


def numero(n) -> str:
    return f"{n:,}".replace(",", ".")


def data(d) -> str:
    return f"{str(d)[8:10]}/{str(d)[5:7]}/{str(d)[:4]}"


def tabela(cabecalho: list, linhas: list) -> str:
    celula = lambda x: numero(x) if isinstance(x, int) else str(x)
    return "\n".join("| " + " | ".join(l) + " |" for l in [cabecalho, ["---"] * len(cabecalho), *[[celula(x) for x in linha] for linha in linhas]])


class Numeros(dict):
    """nome: {texto, valor, fonte} ou {texto: pendente, falta}."""

    def poe(self, nome: str, valor, fonte: str, texto: str | None = None):
        if nome in self:
            raise Erro(f"número repetido: {nome}")
        self[nome] = {"texto": texto or (numero(valor) if isinstance(valor, int) else str(valor)), "valor": valor, "fonte": fonte}

    def falta(self, nomes, insumo: str):
        for nome in nomes:
            self[nome] = {"texto": PENDENTE, "falta": insumo}


def abrir_base(pasta: Path) -> tuple[pl.DataFrame, dict]:
    """A base e o resumo do manifesto, depois de conferir o sha256 e as contagens."""
    arquivo, manifesto = pasta / "base_principal.parquet", json.loads((pasta / "manifest.json").read_text("utf8"))
    declarado, lido = manifesto["outputs"]["base_principal.parquet"], hashlib.sha256(arquivo.read_bytes()).hexdigest()
    if isinstance(declarado, dict):
        declarado = declarado["sha256"]
    if declarado != lido:
        raise Erro(f"{arquivo}: o sha256 não é o do manifesto")
    base, resumo = pl.read_parquet(arquivo), manifesto["summary"]
    fontes = dict(base["entry_price_source_3m"].value_counts().iter_rows())
    contas = [("observations", base.height, resumo["observations"]), ("companies", base["company_id"].n_unique(), resumo["companies"]),
              ("rows_by_price_source", fontes, resumo["rows_by_price_source"]),
              *[(f"complete_{k}", int(base[f"complete_{k}"].sum()), n) for k, n in resumo["complete_by_feature_set"].items()],
              *[(m, int(base[m].sum()), n) for m, n in resumo["row_flags"].items() if m in base.columns]]
    if diferentes := [c for c in contas if c[1] != c[2]]:
        raise Erro(f"{pasta}: a tabela não dá as contagens do manifesto (nome, tabela, manifesto): {diferentes}")
    return base, resumo


def da_base(base: pl.DataFrame, resumo: dict, n: Numeros):
    fonte = "base_principal.parquet"
    n.poe("linhas", base.height, fonte)
    n.poe("companhias", base["company_id"].n_unique(), fonte)
    for conjunto in CONJUNTOS:
        n.poe(f"conjunto_{conjunto}", int(base[f"complete_{conjunto}"].sum()), fonte)
    precos = base["entry_price_source_3m"]
    n.poe("janelas_yahoo", int((precos == YAHOO).sum()), fonte)
    n.poe("janelas_b3", int((precos == B3).sum()), fonte)
    n.poe("janelas_documento", int((~precos.is_in([YAHOO, B3])).sum()), fonte)
    n.poe("janelas_sem_rotulo", base.filter(pl.col("return_future_pct").is_not_null() & pl.col("return_cross_check").is_null()).height, fonte)
    for nome, coluna in (("linhas_prova_posterior", "capitalizacao_prova_posterior"), ("linhas_yahoo_sem_b3", "retorno_yahoo_sem_serie_b3")):
        n.poe(nome, int(base[coluna].sum()), fonte) if coluna in base.columns else n.falta([nome], f"a coluna {coluna}, que só a Base 4.0 tem")
    ultima = lambda coluna: data(base.filter(pl.col(coluna).is_not_null())["exit_date"].max())
    n.poe("ultima_saida", ultima("return_future_pct"), fonte)
    n.poe("cdi_ate", ultima("risk_free_pct"), fonte)
    n.poe("fatores_ate", ultima("ret_ff3_pct"), fonte)
    n.poe("linhas_sem_fator", int((base["factor_status_3m"] == "nefin_sem_cobertura").sum()), fonte)


def marcas(nova: dict, antes: dict) -> list:
    a, d = antes["row_flags"], nova["row_flags"]
    return [[f"`{m}`", a.get(m, "não existia"), d.get(m, "não existe mais")] for m in sorted({*a, *d}) if a.get(m) != d.get(m)]


def comparar(nova: Path, anterior: Path, auditadas: bool, saida: Path) -> dict:
    """A comparação da auditoria; devolve as tabelas que ela grava."""
    sys.path.insert(0, str(AUDITORIA))
    try:
        import comparar_bases
    finally:
        sys.path.remove(str(AUDITORIA))
    pasta = saida / "comparacao"
    argumentos = ["--nova", nova / "base_principal.parquet", "--anterior", anterior / "base_principal.parquet", "--saida", pasta, "--repositorio", ROOT]
    if auditadas:
        argumentos += ["--auditadas", nova / "observacoes_auditadas.parquet"]
    comparar_bases.principal([str(x) for x in argumentos])
    ler = lambda nome: pl.read_csv(pasta / f"{nome}.csv", infer_schema_length=0)
    return {nome: ler(nome) for nome in ("linhas_que_sairam", "linhas_que_entraram", "companhias", "celulas", "contagens")}


def da_comparacao(c: dict, n: Numeros):
    fonte = "comparar_bases.py da auditoria"
    entraram, sairam, celulas = c["linhas_que_entraram"], c["linhas_que_sairam"], c["celulas"]
    n.poe("linhas_entraram", entraram.height, fonte)
    n.poe("linhas_entraram_novas", entraram.filter(pl.col("causa") == "formação nova").height, fonte)
    n.poe("linhas_sairam", sairam.height, fonte)
    n.poe("companhias_apareceram", c["companhias"].filter(pl.col("apareceu") == "True").height, fonte)
    n.poe("companhias_sumiram", c["companhias"].filter(pl.col("sumiu") == "True").height, fonte)
    valor = celulas.filter(pl.col("variavel") == "market_value")
    n.poe("valores_de_mercado", valor.height, fonte)
    n.poe("valores_de_mercado_5", valor.filter(pl.col("relativo").cast(pl.Float64) > 0.05).height, fonte)


def valores_de_mercado(celulas: pl.DataFrame, pasta: Path, saida: Path) -> list:
    """Cada valor de mercado mudado com a correção que a base inteira gravou: o mesmo mês da formação, linha mensal, e o mesmo valor novo."""
    lista = (pl.read_csv(pasta / "diferencas_vigente.csv", infer_schema_length=0).filter(pl.col("finalidade") == "mensal")
             .select("company_id", "ano_mes", pl.col("me_base_inteira").cast(pl.Float64), pl.coalesce("correcao_base_inteira", pl.lit("FF3 2.25, sem correção do registro")).alias("motivo")))
    mudados = celulas.filter(pl.col("variavel") == "market_value").with_columns(pl.col("signal_date").str.slice(0, 7).alias("ano_mes"), pl.col("antes", "depois").cast(pl.Float64))
    j = mudados.join(lista, on=["company_id", "ano_mes"], how="left", maintain_order="left")
    igual = ((pl.col("depois") - pl.col("me_base_inteira")).abs() <= 1e-6 * pl.col("depois").abs()) | (pl.col("depois").is_null() & pl.col("me_base_inteira").is_null())
    j = j.with_columns(pl.when(pl.col("motivo").is_not_null() & igual).then(pl.col("motivo")).otherwise(pl.lit(FORA_DA_LISTA)).alias("motivo"))
    j.select("company_id", "signal_date", "ticker_depois", "tipo", "antes", "depois", "relativo", "motivo").write_csv(saida / "valores_de_mercado.csv")
    conta = j.group_by("motivo").agg(pl.len().alias("linhas"), pl.col("company_id").n_unique().alias("companhias")).sort(["linhas", "motivo"], descending=[True, False])
    return [list(l) for l in conta.iter_rows()]


def da_atribuicao(pasta: Path, rotulo_anterior: str, n: Numeros) -> list:
    """As células do painel por causa: [causa, células e companhias na visão da época, células e companhias na reapresentada]."""
    recibo = json.loads((pasta / "recibo.json").read_text("utf8"))
    if recibo["anterior"] != rotulo_anterior:
        raise Erro(f"{pasta}: a comparação é contra {recibo['anterior']}, não {rotulo_anterior}")
    novas = {json.loads((ROOT / r).read_text("utf8"))["id"] for r in json.loads(FASE_F.read_text("utf8"))["f3_motor"]["regras_release_novas"]}
    if faltam := novas - set(recibo["regras_novas"]):
        raise Erro(f"{pasta}: a comparação não recebeu como novas as regras {sorted(faltam)}")
    t = pl.read_csv(pasta / "por_companhia.csv", schema_overrides={"celulas": pl.Int64})
    if (soma := int(t["celulas"].sum())) != recibo["mudadas"]:
        raise Erro(f"{pasta}: por_companhia.csv soma {soma} células e o recibo diz {recibo['mudadas']}")
    fonte = "atualizar atribuir"
    conta = lambda f: (int(f["celulas"].sum()), f["company_id"].n_unique())
    for lado in LADOS:
        n.poe(f"celulas_{lado}", conta(t.filter(pl.col("lado") == lado))[0], fonte)
    n.poe("celulas_sem_causa", recibo["sem_causa"], fonte)
    for nome, comeco in CAUSAS.items():
        grupo = t.filter(pl.col("causa").str.starts_with(comeco))
        for lado in LADOS:
            n.poe(f"celulas_{nome}_{lado}", conta(grupo.filter(pl.col("lado") == lado))[0], fonte)
    causas = sorted({*t["causa"].to_list(), *novas}, key=lambda c: (c == SEM_CAUSA, -conta(t.filter(pl.col("causa") == c))[0], c))
    return [[f"`{c}`", *[x for lado in LADOS for x in conta(t.filter((pl.col("causa") == c) & (pl.col("lado") == lado)))]] for c in causas]


def do_painel(arquivo: Path, n: Numeros):
    painel, fonte = pl.read_parquet(arquivo, columns=["ebitda_ttm__source", "capex_ttm__concession_works", "supplier_finance_short", "supplier_finance_long"]), "painel_fundamentos.parquet"
    n.poe("ebitda_divulgado", int(painel["ebitda_ttm__source"].is_in(list(DIVULGADO)).sum()), fonte)
    n.poe("capex_com_obra", int((painel["capex_ttm__concession_works"] == OBRA).sum()), fonte)
    n.poe("risco_sacado", painel.filter(pl.any_horizontal(pl.col("supplier_finance_short", "supplier_finance_long").is_not_null())).height, fonte)


def preencher(texto: str, numeros: dict) -> tuple[str, set]:
    usados = {m[1] for m in MARCA.findall(texto)}
    if sobram := usados - set(numeros):
        raise Erro(f"marca sem número: {sorted(sobram)}")
    if texto.count("<!--n:") != len(MARCA.findall(texto)) or texto.count("<!--/n-->") != texto.count("<!--n:"):
        raise Erro("marca aberta sem fechar, ou com nome inválido")
    trocar = lambda m: m[1] + numeros[m[2]]["texto"] + m[4]
    return MARCA.sub(trocar, texto), usados


def resumo(n: Numeros, antes: dict, nova: dict, c: dict, mercado: list | None, causas: list | None) -> str:
    v = lambda nome: n[nome]["texto"]
    partes = [
        "# O que mudou contra a base anterior", "Gerado por `scripts/documentar_base.py`. As regras estão em [REGRAS.md](REGRAS.md).",
        "## Amostra",
        tabela(["", "Antes", "Agora"], [["Linhas", antes["observations"], v("linhas")], ["Companhias", antes["companies"], v("companhias")],
                                       *[[f"Conjunto {r.lower()}", antes["complete_by_feature_set"].get(k, "não existia"), v(f"conjunto_{k}")] for k, r in CONJUNTOS.items()]]),
        f"Entraram {v('linhas_entraram')} linhas, {v('linhas_entraram_novas')} delas de formação que a base anterior não tinha. Saíram {v('linhas_sairam')}. "
        f"Companhias novas na amostra: {v('companhias_apareceram')}. Companhias que sumiram dela: {v('companhias_sumiram')}."]
    if c["linhas_que_sairam"].height:
        motivos = c["linhas_que_sairam"].with_columns(pl.col("motivo").fill_null("sem motivo lido")).group_by("motivo").len().sort(["len", "motivo"], descending=[True, False])
        partes += ["### Linhas que saíram, por motivo", tabela(["Motivo", "Linhas"], [[m, k] for m, k in motivos.iter_rows()])]
    fontes = sorted({*antes["rows_by_price_source"], *nova["rows_by_price_source"]})
    partes += ["## Fonte do retorno", tabela(["Fonte", "Antes", "Agora"], [[f"`{f}`", antes["rows_by_price_source"].get(f, 0), nova["rows_by_price_source"].get(f, 0)] for f in fontes]),
               "## Valores da base, por variável",
               "Só as linhas que estão nas duas bases, e só diferença acima de uma parte em um milhão. A causa é a que se vê de fora, pela auditoria; `sem causa aqui` se procura no recibo da rodada.",
               tabela(["Variável", "Mudança", "Causa", "Linhas", "Companhias"], [[f"`{l['variavel']}`", l["tipo"], l["causa"], int(l["celulas"]), int(l["companhias"])] for l in c["contagens"].iter_rows(named=True)])
               if c["contagens"].height else "Nenhum valor mudou.",
               "## Valor de mercado", f"Mudaram {v('valores_de_mercado')} linhas, {v('valores_de_mercado_5')} delas em mais de 5%.",
               tabela(["Motivo", "Linhas", "Companhias"], mercado) if mercado else ("Nenhum valor mudou." if mercado is not None else f"Por motivo: {PENDENTE}, falta a pasta da capitalização."),
               "## Marcas", tabela(["Marca", "Antes", "Agora"], linhas) if (linhas := marcas(nova, antes)) else "Nenhuma contagem mudou.",
               "## Células do painel, por regra",
               tabela(["Causa", *[f"{x}, {y}" for y in ("visão da época", "reapresentada") for x in ("Células", "Companhias")]], causas) if causas is not None else f"Por regra: {PENDENTE}, falta a pasta de `atualizar atribuir`."]
    return "\n\n".join(partes) + "\n"


def executar(a) -> int:
    saida = Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)
    base, nova = abrir_base(a.nova)
    if a.gravar and (faltam := COLUNAS_DA_4_0 - set(base.columns)):
        raise Erro(f"--gravar só com a Base 4.0: faltam as colunas {sorted(faltam)}")
    _, antes = abrir_base(a.anterior)
    n = Numeros()
    da_base(base, nova, n)
    c = comparar(a.nova, a.anterior, a.auditadas, saida)
    da_comparacao(c, n)
    if a.mercado:
        n.poe("ultimo_pregao", data(json.loads((a.mercado / "manifest.json").read_text("utf8"))["fim"]), "manifest.json do mercado estendido")
    else:
        n.falta(["ultimo_pregao"], "--mercado")
    causas = da_atribuicao(a.atribuicao, a.rotulo_anterior, n) if a.atribuicao else None
    if causas is None:
        n.falta([*[f"celulas_{l}" for l in LADOS], "celulas_sem_causa", *[f"celulas_{x}_{l}" for x in CAUSAS for l in LADOS]], "--atribuicao")
    do_painel(a.painel, n) if a.painel else n.falta(["ebitda_divulgado", "capex_com_obra", "risco_sacado"], "--painel")
    mercado = valores_de_mercado(c["celulas"], a.capitalizacao, saida) if a.capitalizacao else None
    if mercado is None:
        n.falta(["valores_de_mercado_sem_motivo"], "--capitalizacao")
    else:
        n.poe("valores_de_mercado_sem_motivo", sum(l[1] for l in mercado if l[0] == FORA_DA_LISTA), "diferencas_vigente.csv")

    textos, usados = {}, set()
    for arquivo in sorted(DOCS.glob("*.md")):
        textos[arquivo.name], nomes = preencher(arquivo.read_text("utf8"), n)
        usados |= nomes
    textos["RESUMO_CONTRA_A_3_0.md"] = resumo(n, antes, nova, c, mercado, causas)
    destino = DOCS if a.gravar else saida / "docs"
    destino.mkdir(parents=True, exist_ok=True)
    for nome, texto in textos.items():
        (destino / nome).write_text(texto, encoding="utf8", newline="\n")
    (saida / "numeros.json").write_text(json.dumps(n, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    pendentes = {k: x["falta"] for k, x in n.items() if x["texto"] == PENDENTE}
    print(f"{len(n) - len(pendentes)} números medidos, {len(usados)} nomes usados nos documentos, {len(pendentes)} pendentes; documentos em {destino}")
    for nome, falta in pendentes.items():
        print(f"  pendente {nome}: falta {falta}")
    return int(bool(pendentes))


def principal(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for nome in ("nova", "anterior", "saida"):
        p.add_argument(f"--{nome}", type=Path, required=True)
    for nome in ("atribuicao", "capitalizacao", "mercado", "painel"):
        p.add_argument(f"--{nome}", type=Path)
    p.add_argument("--rotulo-anterior", default="rodada5")
    p.add_argument("--auditadas", action="store_true", help="a pasta da base nova tem observacoes_auditadas.parquet, com o motivo de cada linha que saiu")
    p.add_argument("--gravar", action="store_true", help="grava em docs/pesquisa/base_4_0; recusado se a base não for a 4.0")
    return executar(p.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(principal())
