"""As linhas da Schulz (BR_CVM_014664) que a trava da liquidez da classe segura, conferidas pelos critérios a a h da conferência N
(versionado/audits/conferencia_20261209/pc/parte_n/LEIA_ME.md), iguais para todas as companhias. Só leitura. Não importa o pacote.

Rodar com python -I (os zips do FRE são download dos dados abertos da CVM, dado não confiável: pasta própria, só lidos como texto):

    python -I conferir_trava.py --tabela <capitalizacao_documental_contemporanea.parquet do ensaio da base inteira>
        --classes <liquidez_classe.csv do ensaio> --casos <casos_para_curadoria.csv do ensaio>
        --cotacoes <cotações da B3 em parquet, com quote_factor, share_spec e source_sha256> --fre <pasta com fre_cia_aberta_AAAA.zip> --saida <pasta>
"""
import argparse
import calendar
import csv
import hashlib
import io
import json
import re
import zipfile
from datetime import date
from pathlib import Path

import polars as pl

CID, CNPJ, EMISSOR = "BR_CVM_014664", "84.693.183/0001-68", "SHUL"
TRAVA = ("liquidez_classe_queda_acima_do_limite", "liquidez_classe_alta_acima_do_limite")
EVENTO = re.compile(r"\b(EG|EB|EX|EC|EDB|EBG|EBS)\b")  # ex-grupamento, ex-bonificação ou desdobramento, ex-direitos, ex-cisão e os compostos
MULTIPLO = re.compile(r"vezes|raz[aã]o|propor[cç][aã]o|m[uú]ltiplo|unit", re.I)
ISIN = {"ON": ("OR",), "PN": ("PR", "PA", "PB", "PC", "PD")}


def fim_do_mes(am: str) -> date:
    y, m = int(am[:4]), int(am[5:])
    return date(y, m, calendar.monthrange(y, m)[1])


def meses_atras(am: str, n: int) -> str:
    y, m = int(am[:4]), int(am[5:]) - n
    while m < 1:
        y, m = y - 1, m + 12
    return f"{y}-{m:02d}"


def ler_fre(pasta: Path) -> dict:
    """{ano: {zip, sha256, versoes: [(versao, id, recebido)], direito: {id, versao, linhas}}} da companhia, nos dados abertos."""
    out = {}
    for z in sorted(pasta.glob("fre_cia_aberta_*.zip")):
        ano = int(z.stem[-4:])
        with zipfile.ZipFile(z) as f:
            def tabela(nome):
                with f.open(nome) as h:
                    return [r for r in csv.DictReader(io.TextIOWrapper(h, "latin-1"), delimiter=";") if r.get("CNPJ_CIA", r.get("CNPJ_Companhia")) == CNPJ]
            capa = tabela(f"fre_cia_aberta_{ano}.csv")
            nome = f"fre_cia_aberta_direito_acao_{ano}.csv"
            direito = tabela(nome) if nome in f.namelist() else []
        versoes = sorted((int(r["VERSAO"]), r["ID_DOC"], r["DT_RECEB"]) for r in capa)
        out[ano] = {"zip": z.name, "sha256": hashlib.sha256(z.read_bytes()).hexdigest(), "versoes": versoes, "direito": direito}
    return out


def fre_da_linha(fre: dict, am: str):
    """Critério h: o FRE do ano da linha, ou do anterior, recebido até o mês da linha quando há um; só na falta dele, o do ano da linha recebido
    depois (cartão "FRE de qualquer data", 09/12/2026). Os dados abertos só trazem o direito das ações na última versão de cada ano."""
    ano, fim = int(am[:4]), fim_do_mes(am).isoformat()
    candidatos = []
    for a in (ano, ano - 1):
        x = fre.get(a)
        if not x or not x["direito"]:
            continue
        doc = x["direito"][0]["ID_Documento"]
        recebido = next(r for v, i, r in x["versoes"] if i == doc)
        candidatos.append((a, x, doc, recebido))
    ate = [c for c in candidatos if c[3] <= fim]
    if ate:
        return ate[0]
    return next((c for c in candidatos if c[0] == ano), None)


def main():
    p = argparse.ArgumentParser()
    for k in ("tabela", "classes", "casos", "fre", "saida"):
        p.add_argument("--" + k, required=True)
    p.add_argument("--cotacoes", required=True, nargs="+")
    a = p.parse_args()
    saida = Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)
    casos = pl.read_csv(a.casos, infer_schema_length=0).filter((pl.col("company_id") == CID) & pl.col("caso").is_in(TRAVA))
    classes = pl.read_csv(a.classes, infer_schema_length=0).filter(pl.col("company_id") == CID)
    tabela = pl.read_parquet(a.tabela).filter((pl.col("company_id") == CID) & (pl.col("finalidade") == "mensal"))
    cot = pl.concat([pl.read_parquet(c).select("date", "ticker", "bdi_code", "share_spec", "close_raw", "trades_count", "quote_factor", "isin",
                                              "source_file", "source_sha256").with_columns(pl.col("date").cast(pl.String).str.to_date(), pl.col("bdi_code").cast(pl.String))
                     for c in a.cotacoes]).unique(["date", "ticker", "bdi_code"])
    cot = cot.filter(pl.col("ticker").str.starts_with(EMISSOR) & pl.col("isin").str.starts_with("BR" + EMISSOR) & (pl.col("bdi_code") == "02")).sort("date")
    fre = ler_fre(Path(a.fre))
    linhas, proposta = [], []
    for am in sorted(casos["ano_mes"].to_list()):
        r = tabela.filter(pl.col("ano_mes") == am).row(0, named=True)
        on = classes.filter((pl.col("ano_mes") == am) & (pl.col("classe") == "ON")).row(0, named=True)
        fim, ini = fim_do_mes(am), date.fromisoformat(meses_atras(am, 11) + "-01")
        janela = cot.filter((pl.col("date") >= ini) & (pl.col("date") <= fim))
        mes = janela.filter(pl.col("date") >= date.fromisoformat(am + "-01"))
        serie = {k: janela.filter(pl.col("isin").str.slice(9, 2).is_in(v) & pl.col("ticker").str.contains(r"^[A-Z]{4}\d$")) for k, v in ISIN.items()}
        pn_mes = mes.filter(pl.col("ticker") == EMISSOR + "4")
        q_pn, p_pn = float(r["classe_pn_fora_do_conjunto"]), float(r["p_PN"])
        x = {"company_id": CID, "ano_mes": am, "caso": casos.filter(pl.col("ano_mes") == am)["caso"][0],
             "q_ON": r["q_ON"], "p_ON": r["p_ON"], "ultimo_negocio_ON": on["ultima_data"], "meses_com_negocio_ON": on["meses_anteriores_com_negocio"],
             "q_PN": q_pn, "p_PN": p_pn, "pregoes_PN_no_mes": pn_mes.height,
             "valor_hoje": float(r["me_documental"]), "valor_pela_regra": (float(r["q_ON"]) + q_pn) * p_pn}
        x["variacao"] = round(x["valor_pela_regra"] / x["valor_hoje"] - 1, 4)
        # a: fator de cotação 1 em todos os pregões da janela de 12 meses, nas duas séries
        x["a_fator_de_cotacao_1"] = bool((janela["quote_factor"] == 1).all()) and janela.height > 0
        # b1: a referência é a classe mais líquida medida (a de mais pregões na janela); b2: ela negociou no mês
        mais = max(serie, key=lambda k: serie[k].height)
        x["b1_referencia_e_a_mais_liquida"] = mais == "PN" and abs(float(r["preco_mais_liquida"]) - p_pn) < 1e-9 and \
            pn_mes.height > 0 and abs(pn_mes["close_raw"][-1] - p_pn) < 1e-9
        x["b2_referencia_negociou_no_mes"] = pn_mes.height > 0
        # c: o tipo do ISIN da série é o da classe
        x["c_tipo_do_isin"] = set(serie["ON"]["ticker"].unique()) <= {EMISSOR + "3"} and set(serie["PN"]["ticker"].unique()) == {EMISSOR + "4"}
        # d: nenhuma unit (nem outro papel do emissor além das duas ações) negocia na janela
        x["d_sem_unit"] = set(janela["ticker"].unique()) <= {EMISSOR + "3", EMISSOR + "4"}
        # e: as quantidades das duas classes vêm do mesmo documento e da mesma data, inteiras, e a tabela as marca como comprovadas
        mesmo = all(r[k + "_ON"] == r[k + "_PN"] for k in ("doc", "versao", "tipo_doc", "pub"))
        x["documento_da_quantidade"] = f"ON e PN: {r['tipo_doc_ON']} {r['doc_ON']} v{r['versao_ON']} entregue em {r['pub_ON']}"
        x["e_quantidades_do_mesmo_documento"] = bool(mesmo and float(r["q_ON"]).is_integer() and q_pn.is_integer() and r["quantidade_comprovada_completa"]
                                                     and str(r["recon_status_ON"]).startswith("reconciliada") and str(r["recon_status_PN"]).startswith("reconciliada")
                                                     and r["n_mov_nao_comprovados_ON"] == 0 and r["n_mov_nao_comprovados_PN"] == 0 and r["pub_ON"] <= fim)
        # f: sem marcador de grupamento, bonificação, desdobramento ou cisão depois da data do documento da quantidade, até o fim do mês
        depois = janela.filter((pl.col("date") > r["pub_ON"]) & pl.col("share_spec").str.contains(EVENTO.pattern))
        x["f_sem_marcador_depois_do_documento"] = depois.height == 0
        ultimo = cot.filter((pl.col("date") <= fim) & pl.col("share_spec").str.contains(EVENTO.pattern))
        x["ultimo_marcador_ate_o_mes"] = f"{ultimo['date'][-1]} {ultimo['ticker'][-1]} {ultimo['share_spec'][-1].strip()}" if ultimo.height else ""
        # h: o FRE traz o direito das duas classes e não há múltiplo entre elas
        f = fre_da_linha(fre, am)
        if f is None:
            x |= {"h_fre_sem_multiplo": False, "fre": "", "fre_sha256": "", "direito_ON": "", "direito_PN": "", "fre_anterior_com_o_mesmo_direito": "",
                  "h_nota": "os dados abertos não trazem o direito das ações no ano da linha nem no anterior"}
        else:
            ano, dados, doc, recebido = f
            d = {("ON" if e["Especie_Acao"].startswith("Ordin") else "PN"): e for e in dados["direito"]}
            texto = {k: " ".join(v for c, v in e.items() if c not in ("CNPJ_Companhia", "Nome_Companhia")) for k, e in d.items()}
            x |= {"h_fre_sem_multiplo": set(d) == {"ON", "PN"} and len(dados["direito"]) == 2 and not any(MULTIPLO.search(t) for t in texto.values()),
                  "fre": f"FRE {doc} v{d['ON']['Versao']} ref {ano} recebido em {recebido}, tabela direito_acao de {dados['zip']} (dados abertos da CVM)",
                  "fre_sha256": dados["sha256"], "direito_ON": d["ON"]["Direito_Dividendo"], "direito_PN": d["PN"]["Direito_Dividendo"],
                  "h_nota": "recebido até o mês" if recebido <= fim.isoformat() else "recebido depois do mês (cartão FRE de qualquer data)"}
            # o FRE citado foi recebido depois do mês: o mais recente dos dados abertos recebido até o mês, se diz o mesmo, mostra que já era público
            x["fre_anterior_com_o_mesmo_direito"] = ""
            if recebido > fim.isoformat():
                for a0 in sorted(fre, reverse=True):
                    y = fre[a0]
                    if not y["direito"] or a0 >= ano:
                        continue
                    doc0 = y["direito"][0]["ID_Documento"]
                    rec0 = next(r0 for _v, i0, r0 in y["versoes"] if i0 == doc0)
                    d0 = {("ON" if e["Especie_Acao"].startswith("Ordin") else "PN"): e["Direito_Dividendo"] for e in y["direito"]}
                    if rec0 <= fim.isoformat() and d0 == {k: e["Direito_Dividendo"] for k, e in d.items()}:
                        x["fre_anterior_com_o_mesmo_direito"] = f"FRE {doc0} v{y['direito'][0]['Versao']} ref {a0} recebido em {rec0} ({y['zip']}, sha256 {y['sha256']})"
                        break
        criterios = [k for k in x if k[:2] in ("a_", "b1", "b2", "c_", "d_", "e_", "f_", "h_") and k != "h_nota"]
        x["grupo"] = "2_mesma_base_por_acao_provada" if all(x[k] for k in criterios) else "3_falta_prova:" + "+".join(k for k in criterios if not x[k])
        linhas.append(x)
        if x["grupo"].startswith("2"):
            arquivos = janela.select("source_file", "source_sha256").unique().sort("source_file")
            proposta.append({
                "company_id": CID, "ano_mes": am,
                "documento": f"{x['fre']} | {' e '.join(arquivos['source_file'])} (FATCOT e ESPECI)",
                "sha256": x["fre_sha256"],
                "motivo": (f"Mesma base por ação: o FRE diz que a PN (Preferencial Classe U) recebe dividendo 10% maior que o da ON, sem múltiplo entre as classes; "
                           f"fator de cotação 1 nas séries SHULACNOR e SHULACNPR em toda a janela ({meses_atras(am, 11)} a {am}); o preço de referência "
                           f"({p_pn}) é o da PN (SHUL4), a mais líquida, negociada em {pn_mes.height} pregões do mês; a ON (SHUL3) negociou em "
                           f"{on['meses_anteriores_com_negocio']} dos 11 meses anteriores e o preço dela ({r['p_ON']}) é do negócio de {on['ultima_data']}; "
                           f"nenhuma unit nem outro papel do emissor na janela. As quantidades das duas classes vêm do mesmo documento "
                           f"({r['tipo_doc_ON']} {r['doc_ON']} v{r['versao_ON']}, de {r['pub_ON']}): {int(r['q_ON'])} ON e {int(q_pn)} PN em circulação, "
                           f"sem marcador de grupamento, bonificação, desdobramento ou cisão (EG/EB/EX/EC) depois dele"
                           + (f" (o último é de {x['ultimo_marcador_ate_o_mes']})" if x["ultimo_marcador_ate_o_mes"] else "") + ". "
                           + (f"O FRE citado foi recebido depois do mês; o mesmo texto do direito já estava no {x['fre_anterior_com_o_mesmo_direito']}. "
                              if x["fre_anterior_com_o_mesmo_direito"] else "") +
                           f"A PN entra na linha pela regra de estrutura classe_a_somar (FRE 25917 v4); cartão \"Aplicar, pelo preço da líquida\", 24/12/2026."),
                "cotahist": [{"arquivo": n, "sha256": s} for n, s in arquivos.iter_rows()],
                "documento_da_quantidade": x["documento_da_quantidade"],
                "tipo_de_prova": "criterios_a_h + direito: " + ("FRE recebido até o mês" if x["h_nota"] == "recebido até o mês" else "FRE de qualquer data (cartão de 09/12/2026)"),
                "classes_que_mudam": f"ON q={r['q_ON']} {r['p_ON']}->{p_pn} passa_a_preco_da_mais_liquida | PN q={q_pn} {p_pn}->{p_pn} mais_liquida (somada pela estrutura)"})
    pl.DataFrame(linhas).write_csv(saida / "classificacao_trava.csv")
    (saida / "proposta_liquidez_conferida_schulz.json").write_text(json.dumps(proposta, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    (saida / "fre_lidos.json").write_text(json.dumps({str(k): {"zip": v["zip"], "sha256": v["sha256"], "versoes": v["versoes"], "direito": v["direito"]}
                                                      for k, v in fre.items()}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    for x in linhas:
        print(x["ano_mes"], x["grupo"], x["variacao"], x["fre"][:60])


if __name__ == "__main__":
    main()
