"""Procura, em todas as companhias, o acumulado publicado numa base que o ano não usa mais.

    python procurar_base_antiga.py PASTA_DOS_ZIPS [BASE_ANTIGA.csv]

PASTA_DOS_ZIPS tem os ``dfp_cia_aberta_AAAA.zip`` e ``itr_cia_aberta_AAAA.zip`` da CVM. O critério está em LEIA_ME.md, na seção "Acumulado na base antiga". Valores em R$ mil."""
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import zipfile

import polars as pl

AQUI = Path(__file__).resolve().parent
RECEITA, BRUTO, EBIT, CONTINUADA, DESCONTINUADA, LUCRO = CONTAS = ("3.01", "3.03", "3.05", "3.09", "3.10", "3.11")
# (acumulado que pode estar na base antiga, começo do trimestre seguinte, fim do trimestre seguinte)
JANELAS = (("03-31", "04-01", "06-30"), ("06-30", "07-01", "09-30"))
CORTE = 0.01  # do valor de doze meses
COLUNAS = ("company_id", "consolidado", "fim", "conta", "publicado", "certo", "descontinuada_publicada", "descontinuada_do_ano", "doze_meses", "doze_meses_publicado", "doze_meses_certo", "ano_anterior_reapresentado")


def ler(caminho):
    c, partes = pl.col, []
    with zipfile.ZipFile(caminho) as z:
        for nome in z.namelist():
            if "_DRE_" not in nome:
                continue
            t = pl.read_csv(z.read(nome), separator=";", encoding="latin-1", quote_char=None, infer_schema=False, truncate_ragged_lines=True).filter(c("CD_CONTA").is_in(CONTAS))
            escala = pl.when(c("ESCALA_MOEDA").str.starts_with("MIL")).then(1.0).otherwise(0.001)
            partes.append(t.select(c("CD_CVM").str.zfill(6).alias("cvm"), pl.lit("_con_" in nome).alias("con"), "CD_CONTA", c("DT_INI_EXERC").alias("ini"), c("DT_FIM_EXERC").alias("fim"),
                                   c("DT_REFER").alias("ref"), c("VERSAO").cast(pl.Int64).alias("versao"), (c("VL_CONTA").cast(pl.Float64) * escala).alias("valor")))
    return pl.concat(partes)


def quadros(pasta):
    """A última versão de cada janela: do documento do próprio período, e como comparativo do ano seguinte."""
    with ProcessPoolExecutor() as processos:
        tudo = pl.concat(processos.map(ler, sorted(Path(pasta).glob("*_cia_aberta_*.zip")))).sort("versao")
    proprias, comparativas = {}, {}
    for cvm, con, conta, ini, fim, ref, _, valor in tudo.iter_rows():
        if fim == ref:
            proprias.setdefault((cvm, con, ini, fim), {})[conta] = valor
        elif int(ref[:4]) == int(fim[:4]) + 1 and ref[5:] == fim[5:]:
            comparativas.setdefault((cvm, con, ini, fim), {})[conta] = valor
    return proprias, comparativas


def casos(proprias, comparativas):
    com_consolidado = {(cvm, ini[:4]) for cvm, con, ini, _ in proprias if con}
    for cvm, con, ano in sorted({(cvm, con, ini[:4]) for cvm, con, ini, _ in proprias if ini.endswith("-01-01")}):
        def ate(fim, comeco="01-01", exercicio=int(ano), de=proprias):
            return de.get((cvm, con, f"{exercicio}-{comeco}", f"{exercicio}-{fim}"))
        if not con and (cvm, ano) in com_consolidado:
            continue  # a base usa o consolidado
        for fim, comeco, fim_seguinte in JANELAS:
            lidos = [ate(fim), ate(fim_seguinte, comeco), ate(fim_seguinte), ate("09-30"), ate("12-31"), ate(fim, de=comparativas), ate(fim, exercicio=int(ano) + 1)]
            if any(q is None or any(q.get(k) is None for k in CONTAS) for q in lidos) or not any(lidos[1].values()):
                continue
            publicado, trimestre, acumulado, nove, anual, comparativo, seguinte = lidos
            certo = {k: acumulado[k] - trimestre[k] for k in CONTAS}
            muda = {k: certo[k] - publicado[k] for k in CONTAS}
            folga = max(3.0, 0.0002 * max(abs(acumulado[k]) for k in (EBIT, CONTINUADA, LUCRO)))
            mesmo_lucro = abs(muda[LUCRO]) <= folga
            mudou_de_lugar = abs(muda[DESCONTINUADA]) > 4 and abs(muda[DESCONTINUADA] + muda[CONTINUADA]) <= folga
            ano_na_base_nova = abs(nove[DESCONTINUADA] - anual[DESCONTINUADA]) <= 3
            comparativo_na_antiga = abs(comparativo[DESCONTINUADA] - publicado[DESCONTINUADA]) <= 3
            if not (mesmo_lucro and mudou_de_lugar and ano_na_base_nova and comparativo_na_antiga):
                continue
            depois, trimestre_depois = ate(fim_seguinte, exercicio=int(ano) + 1), ate(fim_seguinte, comeco, int(ano) + 1)
            if depois is None or trimestre_depois is None or not any(trimestre_depois.values()):
                continue  # falta o documento que diz em que base está o mesmo período do ano seguinte
            folga_depois = max(3.0, 0.0002 * max(abs(depois[k]) for k in (EBIT, CONTINUADA, LUCRO)))
            if any(abs(depois[k] - trimestre_depois[k] - seguinte[k]) > folga_depois for k in (RECEITA, EBIT, DESCONTINUADA, LUCRO)):
                continue  # o mesmo período do ano seguinte também mudou de base: trocar só este misturaria as duas
            # se a DFP do ano refaz o anterior, o mesmo período dele também precisa ir à base nova, desde essa DFP
            antes, refeito = ate("12-31", exercicio=int(ano) - 1), ate("12-31", exercicio=int(ano) - 1, de=comparativas)
            reapresentado = bool(antes and refeito) and abs(antes.get(DESCONTINUADA, 0) - refeito.get(DESCONTINUADA, 0)) > 3
            for conta in (RECEITA, EBIT):
                if conta == RECEITA and abs(muda[BRUTO]) <= folga:
                    continue  # receita e custo trocaram o mesmo valor: não é a operação descontinuada
                doze = anual[conta] + seguinte[conta] - comparativo[conta]
                if abs(muda[conta]) > max(4.0, CORTE * abs(doze)):
                    yield (f"BR_CVM_{cvm}", con, f"{ano}-{fim}", conta, *(f"{v:.0f}" for v in (publicado[conta], certo[conta], publicado[DESCONTINUADA], anual[DESCONTINUADA])),
                           f"{int(ano) + 1}-{fim}", f"{doze:.0f}", f"{doze - muda[conta]:.0f}", reapresentado)


def main(pasta, saida=AQUI / "base_antiga.csv"):
    achados = list(casos(*quadros(pasta)))
    with Path(saida).open("w", encoding="utf8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(COLUNAS)
        escritor.writerows(achados)
    print(len(achados), "contas em", len({a[:3] for a in achados}), "janelas")


if __name__ == "__main__":
    main(*sys.argv[1:])
