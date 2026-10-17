"""Pendência E03 (v12): verificação independente das linhas propostas (somente leitura fora desta pasta).

Para cada linha de correcoes_propostas.parquet, sem usar a série B3 montada:
1. Fontes: o sha256 de cada arquivo de fontes/ é igual ao de fontes.json, e o texto em textos/ contém os trechos de
   documentos.csv (valor por ação, posição e data ex).
2. COTAHIST à vista (data/research/cotahist_vista_v11_20261004/anos, BDI 02, mercado 010) do código da época (DXCO3 era DTEX3):
   - o número de distribuição muda, dentro de (entrada, saída], só nas datas ex dos documentos (nenhum outro evento);
   - o fator de cotação é 1 em todos os pregões usados;
   - volume (quantidade) nas pontas igual a entry_volume e exit_volume.
3. Retorno com os valores dos documentos: R = C_saida / C_entrada x prod_ex C_ant / (C_ant - D) - 1 (D somado por data ex,
   C_ant = fechamento do pregão anterior ao ex). |R - return| <= 1e-9 e |exit_adjusted/entry_adjusted - 1 - return| <= 1e-12.
4. Chaves: cada linha tem exatamente uma linha de mesma chave em correcoes_v11_2.parquet e em correcoes_retorno_v12.parquet,
   com os mesmos valores numéricos (só a evidência muda); trocadas as linhas, o conjunto não tem chave repetida e
   load_return_corrections (marketdata, leitura) carrega o arquivo proposto.
5. Painel v11.2: return_yahoo_adj_3m = return.

Saída: verificacao.json. Uso (da raiz, P314): python data/audits/formacao_v12_20261017/pendencias/e03_omissoes/verificar.py
"""
import hashlib
import json
import re
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import load_return_corrections

PASTA = Path(__file__).resolve().parent
COTAHIST = Path("data/research/cotahist_vista_v11_20261004/anos")
CORR_V112 = Path("data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet")
CORR_V12 = Path("data/audits/formacao_v12_20261017/correcoes_retorno_v12.parquet")
PAINEL = Path("data/audits/formacao_v11_2_20261005/resultado/painel_formacao.parquet")
CODIGO_EPOCA = {"DXCO3": "DTEX3"}
NUM = ["entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment", "exit_segment", "return"]


def junta(t):
    return re.sub(r"\s+", " ", t)


def cotahist(ticker, de, ate):
    anos = range(int(de[:4]) - (1 if de[5:7] == "01" else 0), int(ate[:4]) + 1)
    return pl.concat([pl.scan_parquet(COTAHIST / f"COTAHIST_VISTA_{a}.parquet")
                      .filter((pl.col("ticker") == ticker) & (pl.col("bdi_code") == "02") & (pl.col("market_type_code") == "010"))
                      .select("date", "close_per_unit", "quantity", "dist_number", "quote_factor", "share_spec", "source_file", "source_line")
                      .collect() for a in anos]).sort("date")


def main():
    falhas, itens = [], []
    fontes = json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))
    for f in fontes:
        if hashlib.sha256((PASTA / f["arquivo"]).read_bytes()).hexdigest() != f["sha256"]:
            falhas.append(f"sha256 diferente: {f['arquivo']}")
    doc = pl.read_csv(PASTA / "documentos.csv", infer_schema_length=0)
    for r in doc.iter_rows(named=True):
        t = junta((PASTA / "textos" / (Path(r["arquivo"]).stem + ".txt")).read_text(encoding="utf-8"))
        for x in r["trechos"].split(" | "):
            if junta(x) not in t:
                falhas.append(f"trecho ausente em {r['arquivo']}: {x}")
    caixa = doc.filter(pl.col("valor_documento") != "").with_columns(pl.col("valor_documento").cast(pl.Float64))

    prop = load_return_corrections(PASTA / "correcoes_propostas.parquet")
    c112, c12 = pl.read_parquet(CORR_V112), pl.read_parquet(CORR_V12)
    painel = pl.scan_parquet(PAINEL).select("company_id", "formation_date", "return_yahoo_adj_3m").collect()
    for r in prop.iter_rows(named=True):
        k = (pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == r["formation_date"])
        tk = r["provider_symbol"].replace(".SA", "")
        fd, ent, sai = str(r["formation_date"]), str(r["entry"]), str(r["exit"])
        ev = (caixa.filter((pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == fd))
              .group_by("data_ex").agg(pl.col("valor_documento").sum().alias("D")).sort("data_ex"))
        q = cotahist(CODIGO_EPOCA.get(tk, tk), ent, sai)
        jan = q.filter((pl.col("date") >= ent) & (pl.col("date") <= sai))
        e, s = jan.row(0, named=True), jan.row(-1, named=True)
        if e["date"] != ent or s["date"] != sai:
            falhas.append(f"{tk} {fd}: ponta sem pregão na COTAHIST")
        mudancas = jan.filter(pl.col("dist_number") != pl.col("dist_number").shift(1))["date"].to_list()
        if mudancas != ev["data_ex"].to_list():
            falhas.append(f"{tk} {fd}: mudanças de distribuição {mudancas} diferentes das datas ex dos documentos {ev['data_ex'].to_list()}")
        if (jan["quote_factor"] != 1).any():
            falhas.append(f"{tk} {fd}: fator de cotação diferente de 1")
        fator, detalhe = s["close_per_unit"] / e["close_per_unit"], []
        for x in ev.iter_rows(named=True):
            ant = q.filter(pl.col("date") < x["data_ex"]).row(-1, named=True)
            marca = q.filter(pl.col("date") == x["data_ex"])["share_spec"].item()
            fator *= ant["close_per_unit"] / (ant["close_per_unit"] - x["D"])
            detalhe.append(dict(data_ex=x["data_ex"], D=x["D"], pregao_anterior=ant["date"], fechamento_anterior=ant["close_per_unit"], especificacao_ex=marca))
        ret = fator - 1
        orig112, orig12 = c112.filter(k), c12.filter(k)
        p = painel.filter(k)
        checks = {
            "retorno_documento_igual_linha": abs(ret - r["return"]) <= 1e-9,
            "razao_ajustados_igual_linha": abs(r["exit_adjusted"] / r["entry_adjusted"] - 1 - r["return"]) <= 1e-12,
            "volumes_pontas": e["quantity"] == r["entry_volume"] and s["quantity"] == r["exit_volume"] and r["entry_volume"] > 0 and r["exit_volume"] > 0,
            "uma_linha_v11_2": orig112.height == 1, "uma_linha_v12": orig12.height == 1,
            "mesmos_valores_v11_2": orig112.height == 1 and all(orig112[c][0] == r[c] for c in NUM + ["entry", "exit", "correction_type", "provider_symbol"]),
            "mesmos_valores_v12": orig12.height == 1 and all(orig12[c][0] == r[c] for c in NUM + ["entry", "exit", "correction_type", "provider_symbol"]),
            "evidencia_estende_vigente": orig112.height == 1 and r["evidence"].startswith(orig112["evidence"][0]),
            "painel_v11_2_igual": p.height == 1 and abs(p["return_yahoo_adj_3m"][0] - r["return"]) <= 1e-12,
        }
        for nome, ok in checks.items():
            if not ok:
                falhas.append(f"{tk} {fd}: {nome}")
        itens.append(dict(ticker=tk, formation_date=fd, entrada=ent, saida=sai, fechamento_entrada=e["close_per_unit"], fechamento_saida=s["close_per_unit"],
                          cotahist_entrada=f"{e['source_file']} linha {e['source_line']}", cotahist_saida=f"{s['source_file']} linha {s['source_line']}",
                          proventos=detalhe, retorno_documento=ret, retorno_linha=r["return"], dif=ret - r["return"], **checks))
    for nome, base in [("v11_2", c112), ("v12", c12)]:
        troca = pl.concat([base.join(prop.select("company_id", "formation_date"), on=["company_id", "formation_date"], how="anti"), prop])
        if troca.select("company_id", "formation_date").is_duplicated().any() or troca.height != base.height:
            falhas.append(f"troca em {nome}: chave repetida ou contagem diferente")
    out = dict(linhas=prop.height, falhas=falhas, aprovado=not falhas, itens=itens)
    (PASTA / "verificacao.json").write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("linhas:", prop.height, "| falhas:", len(falhas))
    for f in falhas:
        print("  ", f)
    for i in itens:
        print(f"  {i['ticker']} {i['formation_date']}: documento {i['retorno_documento']:.10f} linha {i['retorno_linha']:.10f} dif {i['dif']:.1e}")


if __name__ == "__main__":
    main()
