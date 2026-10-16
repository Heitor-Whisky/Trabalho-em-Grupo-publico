# -*- coding: utf-8 -*-
"""E10 - avisos aos acionistas (IPE/CVM) das subscrições: candidatos, download, texto e leitura da proporção.

Executar da raiz do projeto, por etapa:
    python <pasta>/documentos.py candidatos   -> tabelas/ipe_candidatos_eventos.csv
    python <pasta>/documentos.py baixar [N]   -> fontes/aviso_*.pdf (até N documentos por evento; padrão 2) + fontes.json
    python <pasta>/documentos.py texto        -> textos/*.txt (pdftotext -layout -enc UTF-8)
    python <pasta>/documentos.py extrair      -> tabelas/proporcoes_extraidas.csv (candidatos de proporção e preço por documento)

Índices IPE: fontes/ipe_cia_aberta_2011..2026.zip desta pasta (sha256 em fontes.json) e, para 2010, a cópia de
E08_saidas_opa/fontes/ipe_cia_aberta_2010.zip (sha256 conferido contra o fontes.json do E08; não é baixada de novo).
Eventos: tabelas/eventos_reconstrucao.parquet (reconstruir.py). Entram os eventos de janelas que importam para a base
(incluídas na v9 ou fora só por retorno) em que algum direito negociou até a saída: os sem proporção da B3 (a proporção
vem do aviso) e os com proporção da B3 (o aviso confirma). Documento candidato: mesmo código CVM, entregue entre
150 dias antes do dia ex e o dia ex; prioridade aviso aos acionistas > fato relevante/comunicado > ata do conselho > outros.
"""
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
import time
import unicodedata
import zipfile
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baixar  # noqa: E402

PASTA = Path(__file__).resolve().parent
ROOT = Path.cwd()
TAB = PASTA / "tabelas"
FONTES = PASTA / "fontes"
TEXTOS = PASTA / "textos"
IPE2010 = PASTA.parent / "E08_saidas_opa" / "fontes" / "ipe_cia_aberta_2010.zip"
IPE2010_SHA = "5a59cfe177e36263fe7ba2e722cf45f2f82b5453e516d15d30871e65cfa58be8"
CHAVE = r"(?i)aumento|subscri|prefer[eê]ncia|capitaliza|emiss[aã]o|homologa|direito"
PRIO = {"Aviso aos Acionistas": 0, "Fato Relevante": 1, "Comunicado ao Mercado": 1, "Reunião da Administração": 2}


def ler_ipe(ano):
    p = IPE2010 if ano == 2010 else FONTES / f"ipe_cia_aberta_{ano}.zip"
    if ano == 2010 and hashlib.sha256(p.read_bytes()).hexdigest() != IPE2010_SHA:
        raise SystemExit("IPE 2010 do E08: sha256 difere")
    with zipfile.ZipFile(p) as z:
        txt = z.read(z.namelist()[0]).decode("latin1")
    lines = txt.splitlines()
    header = lines[0].split(";")
    i = header.index("Assunto")
    rows = []
    for ln in lines[1:]:
        parts = ln.split(";")
        if len(parts) > len(header):
            k = len(parts) - len(header)
            parts = parts[:i] + [";".join(parts[i:i + k + 1])] + parts[i + k + 1:]
        if len(parts) == len(header):
            rows.append(parts)
    return pl.DataFrame(rows, schema=header, orient="row").with_columns(pl.lit(str(p.relative_to(ROOT)).replace("\\", "/")).alias("indice_ipe"))


def eventos_alvo():
    E = pl.read_parquet(TAB / "eventos_reconstrucao.parquet")
    J = pl.read_parquet(TAB / "janelas_reconstrucao.parquet").select(
        "company_id", "formation_date", (pl.col("included_main_v9") | pl.col("excluida_so_por_retorno")).alias("importa"))
    E = E.join(J, on=["company_id", "formation_date"], how="left")
    alvo = E.filter(pl.col("importa") & pl.col("direito_observado") & (pl.col("origem") != "d"))
    # DMMO3: o company_id usa o código 27740, mas os documentos da Dommo Energia estão no IPE sob o código 23493
    return alvo.with_columns(pl.col("company_id").str.slice(7).cast(pl.Int64).replace({27740: 23493}).alias("cvm"),
                             pl.when(pl.col("proporcao_fonte") == "registro_b3").then(pl.lit("confirmar_b3")).otherwise(pl.lit("ler_proporcao")).alias("finalidade"))


def candidatos():
    ipe = pl.concat([ler_ipe(a) for a in range(2010, 2027)]).with_columns(
        pl.col("Codigo_CVM").cast(pl.Int64), pl.col("Data_Entrega").str.slice(0, 10).str.to_date(strict=False).alias("entrega"),
        pl.col("Versao").cast(pl.Int64, strict=False).fill_null(0))
    # Nos índices de 2010-2014 (e em parte de 2015 e 2022-2026) o protocolo e a versão vêm vazios: a chave passa a ser o
    # protocolo RAD do link (numProtocolo-numSequencia); fica a última versão de cada documento.
    lk = pl.col("Link_Download")
    ipe = ipe.with_columns(lk.str.extract(r"numProtocolo=(\d+)").alias("_np"), lk.str.extract(r"numSequencia=(\d+)").alias("_ns"),
                           lk.str.extract(r"numVersao=(\d+)").cast(pl.Int64, strict=False).fill_null(0).alias("_nv"))
    ipe = ipe.with_columns(pl.when(pl.col("Protocolo_Entrega") == "").then(pl.lit("RAD") + pl.col("_np") + "-" + pl.col("_ns"))
                           .otherwise(pl.col("Protocolo_Entrega")).alias("Protocolo_Entrega"))
    ipe = ipe.sort("Versao", "_nv").group_by("Protocolo_Entrega").last().drop("_np", "_ns", "_nv")
    txt = pl.concat_str([pl.col("Categoria"), pl.col("Tipo"), pl.col("Especie"), pl.col("Assunto")], separator=" | ", ignore_nulls=True)
    ipe = ipe.with_columns(txt.alias("texto"))
    ev = eventos_alvo().select("company_id", "cvm", "name", "source_ticker", "formation_date", "data_ex", "direito_ticker", "finalidade",
                               "percentual_usado", "b3_preco_subscricao", "b3_data_com")
    j = ev.join(ipe, left_on="cvm", right_on="Codigo_CVM", how="inner").filter(
        (pl.col("entrega") >= pl.col("data_ex") - dt.timedelta(days=150)) & (pl.col("entrega") <= pl.col("data_ex")))
    j = j.with_columns(
        pl.when(pl.col("texto").str.contains(CHAVE)).then(pl.col("Categoria").replace_strict(PRIO, default=3, return_dtype=pl.Int64))
        # nos índices antigos o assunto do aviso costuma vir vazio: aviso e fato relevante sem palavra-chave entram depois dos demais
        .when(pl.col("Categoria").is_in(["Aviso aos Acionistas", "Fato Relevante"])).then(pl.lit(5))
        .otherwise(pl.lit(9)).alias("prio"),
        (pl.col("data_ex") - pl.col("entrega")).dt.total_days().alias("dias_antes_ex"))
    j = j.filter(pl.col("prio") < 9).sort(["company_id", "data_ex", "prio", "dias_antes_ex"])
    j = j.with_columns(pl.int_range(pl.len()).over(["company_id", "data_ex"]).alias("ordem"))
    j.select("company_id", "name", "source_ticker", "formation_date", "data_ex", "direito_ticker", "finalidade", "percentual_usado",
             "b3_preco_subscricao", "Categoria", "Tipo", "Especie", "Assunto", "Data_Entrega", "Data_Referencia", "Protocolo_Entrega", "Versao",
             "Link_Download", "indice_ipe", "prio", "dias_antes_ex", "ordem").write_csv(TAB / "ipe_candidatos_eventos.csv")
    sem = ev.join(j.select("company_id", "data_ex").unique(), on=["company_id", "data_ex"], how="anti")
    print(j.height, "candidatos;", j.select("company_id", "data_ex").unique().height, "eventos com candidato;", sem.height, "sem candidato")
    print(sem.select("company_id", "source_ticker", "data_ex", "finalidade"))


def nome_arquivo(r):
    return f"aviso_{r['source_ticker']}_{r['data_ex']}_{r['Protocolo_Entrega']}.pdf"


def baixar_docs(n=2):
    c = pl.read_csv(TAB / "ipe_candidatos_eventos.csv", infer_schema_length=0).with_columns(pl.col("ordem").cast(pl.Int64), pl.col("prio").cast(pl.Int64))
    # até n documentos por evento, preferindo os de prioridade 0-1; atas do conselho só quando faltam avisos
    sel = c.filter(pl.col("ordem") < n)
    feitos = 0
    for r in sel.iter_rows(named=True):
        nome = nome_arquivo(r)
        if (FONTES / nome).exists():
            baixar.registrar(r["Link_Download"], nome, desc(r), r["Data_Entrega"][:10])
            continue
        try:
            baixar.baixar(r["Link_Download"], nome, desc(r), r["Data_Entrega"][:10])
            feitos += 1
            time.sleep(0.6)
        except Exception as ex:  # noqa: BLE001
            print("falhou", nome, ex)
    print(feitos, "baixados")


def vazio(p):
    b = p.read_bytes()
    return len(b) < 6000 and b"ENET Download de Documento" in b


def refazer():
    """O ENET às vezes devolve uma página vazia (~4 kB). Apaga essas, tira o registro e baixa de novo (até 4 tentativas,
    alternando ENET e ENETCONSULTA, que servem o mesmo documento)."""
    c = pl.read_csv(TAB / "ipe_candidatos_eventos.csv", infer_schema_length=0)
    por_nome = {nome_arquivo(r): r for r in c.iter_rows(named=True)}
    ruins = [p for p in sorted(FONTES.glob("aviso_*.pdf")) if vazio(p)]
    print(len(ruins), "páginas vazias")
    ok = 0
    for p in ruins:
        r = por_nome.get(p.name)
        if r is None:
            continue
        for k in range(4):
            reg = json.loads(baixar.REG.read_text("utf8"))
            baixar.REG.write_text(json.dumps([x for x in reg if x["arquivo"] != f"fontes/{p.name}"], ensure_ascii=False, indent=1), encoding="utf-8")
            p.unlink(missing_ok=True)
            url = r["Link_Download"] if k % 2 == 0 else r["Link_Download"].replace("/ENET/", "/ENETCONSULTA/")
            try:
                baixar.baixar(url, p.name, desc(r), r["Data_Entrega"][:10])
            except Exception as ex:  # noqa: BLE001
                print("falhou", p.name, ex)
            if p.exists() and not vazio(p):
                ok += 1
                break
            time.sleep(2)
        else:
            print("vazia após 4 tentativas:", p.name)
    print(ok, "recuperados")


def desc(r):
    return (f"CVM RAD/ENET IPE: {r['name']}, {r['Categoria']} ({r['Tipo'] or ''} {r['Especie'] or ''}) entregue em {r['Data_Entrega'][:10]}, "
            f"protocolo {r['Protocolo_Entrega']}: {r['Assunto'][:160]}")


def texto():
    TEXTOS.mkdir(exist_ok=True)
    n = 0
    for p in sorted(FONTES.glob("aviso_*.pdf")) + sorted(FONTES.glob("ipe_LUPA_*.pdf")):
        out = TEXTOS / (p.stem + ".txt")
        if out.exists():
            continue
        head = p.read_bytes()[:5]
        if head.startswith(b"%PDF"):
            subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(p), str(out)], check=False, capture_output=True)
        else:  # alguns documentos do ENET vêm em HTML ou texto
            raw = p.read_bytes()
            try:
                s = raw.decode("utf-8")
            except UnicodeDecodeError:
                s = raw.decode("latin1")
            s = re.sub(r"<[^>]+>", " ", s)
            out.write_text(s, encoding="utf-8")
        n += 1
    print(n, "textos extraídos")


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"[ \t\r\f\v]+", " ", s.replace(" ", " "))


def num_br(x):
    x = x.strip().rstrip(".,")
    if "," in x:
        x = x.replace(".", "").replace(",", ".")
    elif x.count(".") > 1:
        x = x.replace(".", "")
    try:
        return float(x)
    except ValueError:
        return None


NUM = r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)"
PAR = r"(?:\((?:[^()]|\([^()]*\))*\)\s*)?"  # parênteses opcionais, com um nível de aninhamento
PADROES = [
    # 'percentual de X%' / 'proporção de X%' / 'X% (...) sobre/da/do ... ações/participação/posição'
    ("percentual", re.compile(r"(?:percentual|propor[çc][ãa]o|equivalente)\s+(?:de|a|esta que ser[áa])\s+" + NUM + r"\s*%", re.I)),
    ("percentual", re.compile(NUM + r"\s*%\s*" + PAR + r"(?:do|da|das|dos|de|sobre|em rela[çc][ãa]o)\s+(?:o |a |à |ao )?(?:total |quantidade |n[úu]mero |posi[çc][ãa]o |participa[çc][ãa]o )?(?:de |das |dos |da |do )?(?:a[çc][õo]es|acion|seu|sua|respectiv|participa|posi)", re.I)),
    # 'proporção (de|esta que será) X (...) nova(s) ação(ões)' (X novas por ação antiga)
    ("proporcao", re.compile(r"propor[çc][ãa]o\s+(?:de|esta que ser[áa]|equivalente a)\s+" + NUM + r"\s*" + PAR + r"(?:de\s+)?(?:nova|novas)\s+a[çc]", re.I)),
    # 'X (...) nova(s) ação(ões) [...] para cada Y (...) ação(ões)'
    ("nova_por_antiga", re.compile(NUM + r"\s*" + PAR + r"(?:de\s+)?(?:nova|novas)?\s*a[çc](?:ão|ões|ao|oes)[^.;:%]{0,90}?para\s+cada\s+" + NUM + r"\s*" + PAR + r"a[çc]", re.I)),
    ("fator", re.compile(r"fator\s+de\s+(?:propor[çc][ãa]o|subscri[çc][ãa]o)[^0-9]{0,40}" + NUM, re.I)),
    # 'direito à/de subscrição de X nova(s) ação(ões)', 'poderá subscrever X novas ações', 'à razão de X novas ações'
    ("proporcao", re.compile(r"(?:direito\s+(?:[àa]|de)\s+subscri[çc][ãa]o\s+de|direito\s+de\s+subscrever|poder[áa]o?\s+subscrever|[àa]\s+raz[ãa]o\s+(?:de\s+)?)\s*(?:até\s+)?"
                             + NUM + r"\s*" + PAR + r"(?:de\s+)?(?:nova|novas)\s+a[çc]", re.I)),
    # 'direito de subscrição de X% das ações', 'poderão subscrever X% em/das ações'
    ("percentual", re.compile(r"(?:direito\s+(?:[àa]|de)\s+subscri[çc][ãa]o\s+de|direito\s+de\s+subscrever|poder[áa]o?\s+subscrever)\s*(?:até\s+)?"
                              + NUM + r"\s*%", re.I)),
]
NAO_PROPORCAO = re.compile(r"(?i)dilui|desconto|des[áa]gio|[áa]gio|juros|cupom|taxa|rendimento|dividendo|ipca|cdi|selic|varia[çc][ãa]o|cota[çc][ãa]o|integraliza")
PRECO = re.compile(r"(?:pre[çc]o\s+(?:de\s+)?(?:emiss[ãa]o|subscri[çc][ãa]o)|ao\s+pre[çc]o|valor\s+de\s+emiss[ãa]o)[^R]{0,120}R\$\s*" + NUM, re.I)


def extrair():
    c = pl.read_csv(TAB / "ipe_candidatos_eventos.csv", infer_schema_length=0)
    rows = []
    for r in c.iter_rows(named=True):
        t = TEXTOS / (Path(nome_arquivo(r)).stem + ".txt")
        if not t.exists():
            continue
        s = norm(t.read_text(encoding="utf-8", errors="replace"))
        flat = s.replace("\n", " ")
        achados = []
        for tipo, rx in PADROES:
            for m in rx.finditer(flat):
                if tipo == "nova_por_antiga":
                    a, b = num_br(m.group(1)), num_br(m.group(2))
                    val = a / b if a and b else None
                elif tipo in ("fator", "proporcao"):
                    val = num_br(m.group(1))
                else:
                    v = num_br(m.group(1))
                    val = v / 100 if v is not None else None
                if val is None or val <= 0 or val > 100000:
                    continue
                if NAO_PROPORCAO.search(flat[max(0, m.start() - 90): m.start()]):  # diluição, desconto, juros... logo antes
                    continue
                ctx = flat[max(0, m.start() - 160): m.end() + 80]
                achados.append({"tipo": tipo, "direitos_por_acao": val, "trecho": ctx})
        precos = [num_br(m.group(1)) for m in PRECO.finditer(flat)]
        b3 = float(r["percentual_usado"]) / 100 if r["percentual_usado"] not in (None, "") else None
        pct_txt = None
        if b3 is not None:  # o percentual da B3 aparece no texto? (vários formatos de decimal)
            v = b3 * 100
            alvo = [f"{v:.{k}f}".replace(".", ",") for k in range(2, 11)] + [f"{b3:.{k}f}".replace(".", ",") for k in range(4, 13)]
            pct_txt = next((a for a in alvo if a in flat or a.rstrip("0") in flat), None)
        rows.append({"company_id": r["company_id"], "source_ticker": r["source_ticker"], "data_ex": r["data_ex"], "direito_ticker": r["direito_ticker"],
                     "finalidade": r["finalidade"], "documento": f"fontes/{nome_arquivo(r)}", "categoria": r["Categoria"], "data_entrega": r["Data_Entrega"][:10],
                     "assunto": r["Assunto"][:200], "n_achados": len(achados),
                     "proporcoes": "; ".join(sorted({f"{a['direitos_por_acao']:.10g}" for a in achados})),
                     "primeiro_trecho": achados[0]["trecho"] if achados else None, "precos_subscricao": "; ".join(sorted({f"{p:.10g}" for p in precos if p})),
                     "b3_direitos_por_acao": b3, "b3_percentual_no_texto": pct_txt, "achados_json": json.dumps(achados, ensure_ascii=False)})
    out = pl.DataFrame(rows, infer_schema_length=None)
    out.write_csv(TAB / "proporcoes_extraidas.csv")
    print(out.height, "documentos lidos;", out.filter(pl.col("n_achados") > 0).height, "com proporção candidata")


if __name__ == "__main__":
    etapa = sys.argv[1]
    if etapa == "candidatos":
        candidatos()
    elif etapa == "baixar":
        baixar_docs(int(sys.argv[2]) if len(sys.argv) > 2 else 2)
    elif etapa == "refazer":
        refazer()
    elif etapa == "extra":  # candidatos adicionais escolhidos na revisão: TICKER:AAAA-MM-DD:ordem[,ordem...]
        c = pl.read_csv(TAB / "ipe_candidatos_eventos.csv", infer_schema_length=0)
        for a in sys.argv[2:]:
            tk, d, ords = a.split(":")
            for o in ords.split(","):
                x = c.filter((pl.col("source_ticker") == tk) & (pl.col("data_ex") == d) & (pl.col("ordem") == o))
                for r in x.iter_rows(named=True):
                    nome = nome_arquivo(r)
                    for k in range(4):
                        try:
                            baixar.baixar(r["Link_Download"] if k % 2 == 0 else r["Link_Download"].replace("/ENET/", "/ENETCONSULTA/"), nome, desc(r), r["Data_Entrega"][:10])
                        except Exception as ex:  # noqa: BLE001
                            print("falhou", nome, ex)
                        p = FONTES / nome
                        if p.exists() and not vazio(p):
                            break
                        reg = json.loads(baixar.REG.read_text("utf8"))
                        baixar.REG.write_text(json.dumps([y for y in reg if y["arquivo"] != f"fontes/{nome}"], ensure_ascii=False, indent=1), encoding="utf-8")
                        p.unlink(missing_ok=True)
                        time.sleep(2)
                    print(nome, (FONTES / nome).exists())
    elif etapa == "texto":
        texto()
    elif etapa == "extrair":
        extrair()
