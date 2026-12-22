"""v2_08 (marketdata; chave SERIE_DE_REFERENCIA_PELO_RAZAO): a série mensal de referência (mktcap_serie_v2, que só alimenta alertas) refeita com os eventos do razão.

A camada roda antes do e01 e só conhece os eventos do FRE 17.3 e da B3. Os curados do e01 (grupamentos e bonificações que só um documento da companhia traz) ficam fora, e
a série erra pelo fator inteiro até a âncora seguinte (011398, grupamento de 100 para 1 de 01/2015). Esta etapa roda depois do e02 e repete o v2_06 e o v2_07, sem mudar o
código deles, com os eventos por espécie que o e02 usa (dados/eventos_especie). O mesmo fator acumulado decide a escala dos ITR/DFP e move a série. O salto de preço de um
evento já conhecido não vira evento inferido de novo: o v2_06 infere os seus a partir desta lista. A camada não é regravada; o que os dois módulos escrevem vai para uma
pasta temporária da saída, apagada no fim. Preço sem negócio desde antes de um evento é levado à base do fim do mês, como no e04 (preco_na_base_do_mes).
Saídas (camada_dados/referencia/): mktcap_mensal.parquet; conferencia_ancoras.parquet; escala_itr_diferente.parquet (ITR/DFP que mudam de escala com o razão);
eventos_desmentidos.parquet (eventos do razão que a âncora seguinte desfaz: a diferença dela é o inverso da razão; "suspeito" quando a segunda também desfaz, senão o
documento só estava atrasado); eventos_inferidos.parquet; eventos_so_da_unit.parquet (eventos da espécie PN que só a unit registra)
"""
import math
import shutil
from datetime import timedelta
from pathlib import Path

import polars as pl

import comum
import v2_06_acoes as acoes
import v2_07_montar as montar

TOL_DESMENTIDO = 0.05                                       # |diferença da âncora + ln razão| (ou um terço de |ln razão|, o menor): a âncora está na base de antes do evento
REINICIAM = ["mudanca_de_capital_nao_datada", "evento_inferido_por_salto"]      # tratamentos do v2_06 em que a série passa a ser a quantidade da âncora
REFERENCIA = comum.BASE / "referencia"
DADOS_ETAPAS = Path(comum._CAM["saida"]) / "dados"
EVENTOS_DO_RAZAO, COMPOSICAO = DADOS_ETAPAS / "eventos_especie.parquet", DADOS_ETAPAS / "eventos_composicao.parquet"
CHAVE = ["company_id", "especie", "data"]


class Pasta:
    """dados/ da camada com desvio: o que o v2_06 e o v2_07 gravam (GRAVADOS) é lido e gravado na pasta nova; o resto vem da camada."""
    GRAVADOS = {"fre_posicoes_descartadas.parquet", "eventos_inferidos.parquet", "acoes_diarias.parquet", "conferencia_ancoras.parquet", "classes_pn.parquet",
                "conferencia_b3_atual.parquet", "eventos_aplicados.parquet", "base_diaria.parquet", "cadastro.parquet", "acoes_por_unit.parquet", "mktcap_mensal.parquet"}

    def __init__(self, camada, nova):
        self.camada, self.nova = camada, nova

    def __truediv__(self, nome):
        return (self.nova if nome in self.GRAVADOS else self.camada) / nome


def escala_diferente(itr, fre, antes, depois):
    """ITR/DFP cuja escala (x1 ou x1000) muda quando o fator acumulado passa dos eventos da camada para os do razão."""
    itr = itr.with_row_index("_linha")                      # dois documentos podem ter a mesma referência e a mesma entrega
    a, b = (acoes.escala_itr(itr, fre, acoes.fator_acumulado(ev)).select("_linha", *CHAVE, "entrega", pl.col("fonte").alias(nome), pl.col("emitidas").alias(f"emitidas_{nome}"))
            for ev, nome in ((antes, "camada"), (depois, "razao")))
    return a.join(b.drop(*CHAVE, "entrega"), on="_linha").filter(pl.col("camada") != pl.col("razao")).drop("_linha").sort(CHAVE)


def eventos_desmentidos(ev, camada, conf):
    """Eventos em que a primeira âncora com projeção, da data ex em diante, difere dela por 1/razão: o documento está na base de antes do evento. Se a segunda âncora
    também o desfaz, o evento é suspeito; se ela confere, o primeiro documento só estava atrasado. A segunda é medida contra a série com o evento: se a primeira reiniciou a
    série na quantidade dela (documento a mais de 120 dias da data ex), a diferença da primeira soma-se à da segunda."""
    anc = conf.filter(pl.col("dif_log").is_not_null(), pl.col("tratamento") != "ancora_movida_para_data_ex") \
        .select("company_id", "especie", pl.col("data").alias("data_ancora"), pl.col("fonte").alias("fonte_ancora"), "ancora", "projetada", "dif_log", "tratamento") \
        .sort("company_id", "especie", "data_ancora", maintain_order=True) \
        .with_columns(pl.col("data_ancora", "fonte_ancora", "dif_log").shift(-1).over("company_id", "especie").name.suffix("_2")).sort("data_ancora", maintain_order=True)
    na_camada = camada.select("company_id", "especie", "data_ex").unique().with_columns(pl.lit(True).alias("na_camada"))
    x = ev.select("company_id", "especie", "data_ex", "razao").sort("data_ex") \
        .join_asof(anc, left_on="data_ex", right_on="data_ancora", by=["company_id", "especie"], strategy="forward", check_sortedness=False)
    ln = pl.col("razao").log()
    tol = pl.min_horizontal(pl.lit(TOL_DESMENTIDO), ln.abs() / 3)
    return x.filter(ln.abs() > acoes.TOL_EVENTO, (pl.col("dif_log") + ln).abs() < tol) \
        .with_columns(((pl.when(pl.col("tratamento").is_in(REINICIAM)).then(pl.col("dif_log")).otherwise(0.0) + pl.col("dif_log_2") + ln).abs() < tol).alias("suspeito")) \
        .join(na_camada, on=["company_id", "especie", "data_ex"], how="left").with_columns(pl.col("na_camada").fill_null(False)).sort("company_id", "especie", "data_ex")


def eventos_so_da_unit(comp):
    """Eventos da unit no razão sem registro igual (razão a 1%, até 10 dias) numa classe PN: a espécie PN do e02 e desta série os aplica só por causa da unit."""
    pn = comp.filter(pl.col("classe").str.starts_with("PN")).select("company_id", pl.col("data_ex").alias("_d"), pl.col("razao_composta").alias("_r"))
    unt = comp.filter(pl.col("classe") == "UNT").select("company_id", "classe", "data_ex", "razao_composta")
    par = unt.join(pn, on="company_id").filter((pl.col("data_ex") - pl.col("_d")).dt.total_days().abs() <= 10, (pl.col("razao_composta") / pl.col("_r") - 1).abs() <= 0.01)
    return unt.join(par, on=["company_id", "data_ex", "razao_composta"], how="anti").sort("company_id", "data_ex")


def preco_na_base_do_mes(mens, ev):
    """A regra v2.13 do e04 (MTIG3), na série: se a data ex cai depois do último negócio e até o fim do mês, o preço ainda está na base de antes do evento e a quantidade já
    está na de depois; o preço é dividido pela razão (011215 06/2016, 021725 01/2017). O fechamento da classe fica como negociado; preco_ajustado_por_evento marca a linha.
    O preço tirado da unit não é ajustado: a linha só tem a data do negócio das classes ON e PN."""
    evs = {}
    for c, e, dx, r in ev.select("company_id", "especie", "data_ex", "razao").sort(pl.all()).iter_rows():
        evs.setdefault((c, e), []).append((dx, r))
    classes = [c.removeprefix("mktcap_") for c in mens.columns if c in {f"mktcap_{k}" for k in ("ON", "PN", "PNA", "PNB", "PNC", "PND")}]
    linhas = []
    for x in mens.iter_rows(named=True):
        f_liq, ajustada, negociadas = 1.0, False, x["mktcap_classes_negociadas"]
        for cl in classes:
            dias = x[f"dias_desde_ultimo_negocio_{cl}"]
            if dias is None:
                continue
            f = math.prod(r for dx, r in evs.get((x["entidade_acoes"], cl[:2]), []) if x["data_mes"] - timedelta(days=dias) < dx <= x["data_mes"])
            if f == 1.0:
                continue
            if x[f"mktcap_{cl}"] is not None:
                negociadas += x[f"mktcap_{cl}"] / f - x[f"mktcap_{cl}"]
                x[f"mktcap_{cl}"] /= f
                ajustada = True
            if x[f"ticker_{cl}"] == x["ticker_mais_liquido"]:
                f_liq, ajustada = f, True
        if ajustada:
            x["mktcap_classes_negociadas"] = negociadas
            x["mktcap_classes_sem_cotacao_estimado"] /= f_liq
            x["preco_mais_liquida"] /= f_liq
            x["mktcap_total"] = negociadas + x["mktcap_classes_sem_cotacao_estimado"]
        linhas.append(x | {"preco_ajustado_por_evento": ajustada})
    return pl.DataFrame(linhas, schema=dict(mens.schema) | {"preco_ajustado_por_evento": pl.Boolean})


def conferir_eventos(ev):
    ruins = ev.filter(pl.col("data_ex").is_null() | pl.col("razao").is_null() | ~(pl.col("razao") > 0) | pl.col("razao").is_nan())
    if ruins.height:
        raise SystemExit(f"eventos_especie com data nula ou razão nula, zero ou negativa: {ruins.rows()[:20]}")


def main():
    if not comum.SERIE_DE_REFERENCIA_PELO_RAZAO:
        print("SERIE_DE_REFERENCIA_PELO_RAZAO desligada: a série de referência é a da camada")
        return
    razao = pl.read_parquet(EVENTOS_DO_RAZAO).select("company_id", "especie", "data_ex", "razao", pl.lit("RAZAO").alias("label"), pl.lit("razao").alias("fonte"))
    conferir_eventos(razao)
    camada = acoes.eventos_especie()
    REFERENCIA.mkdir(parents=True, exist_ok=True)
    tmp = REFERENCIA / "tmp"
    if tmp.exists():                                        # sobra de uma execução interrompida desta etapa
        shutil.rmtree(tmp)
    tmp.mkdir()
    pasta = Pasta(comum.DADOS, tmp)
    acoes.DADOS = montar.DADOS = pasta
    acoes.registrar = montar.registrar = lambda *a, **k: None          # o manifesto da camada não é regravado
    esc = escala_diferente(acoes.ancoras_itr(), acoes.ancoras_fre(acoes.snapshots_fre()), camada, razao)
    acoes.eventos_especie = lambda: razao
    acoes.main()
    montar.main()
    conf = pl.read_parquet(tmp / "conferencia_ancoras.parquet")
    des = eventos_desmentidos(razao, camada, conf)
    mens = preco_na_base_do_mes(pl.read_parquet(tmp / "mktcap_mensal.parquet"), razao)
    saidas = {"mktcap_mensal": mens, "conferencia_ancoras": conf, "escala_itr_diferente": esc, "eventos_desmentidos": des,
              "eventos_inferidos": pl.read_parquet(tmp / "eventos_inferidos.parquet"), "eventos_so_da_unit": eventos_so_da_unit(pl.read_parquet(COMPOSICAO))}
    for nome, df in saidas.items():
        df.write_parquet(REFERENCIA / f"{nome}.parquet")
    print("ITR/DFP que mudam de escala:", esc.height, "| eventos do razão desmentidos pela âncora seguinte:", des.height, "| suspeitos:", des["suspeito"].sum(),
          "| fora da camada:", (~des["na_camada"]).sum(), "| só da unit:", saidas["eventos_so_da_unit"].height,
          "| linhas com o preço levado à base do mês:", mens["preco_ajustado_por_evento"].sum())
    print("pasta temporária (MB):", round(sum(p.stat().st_size for p in tmp.iterdir()) / 1e6, 1))
    comum.registrar("v2_08_serie_referencia", [EVENTOS_DO_RAZAO, COMPOSICAO, comum.DADOS / "eventos.parquet", comum.DADOS / "mktcap_mensal.parquet"],
                    [REFERENCIA / f"{nome}.parquet" for nome in saidas])
    try:                                                    # no Windows, um arquivo ainda aberto impediria a limpeza; as saídas já estão registradas
        shutil.rmtree(tmp)
    except OSError as e:
        print("aviso: a pasta temporária ficou:", tmp, e)


if __name__ == "__main__":
    main()
