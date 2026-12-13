"""E7, passo 3: o FRE dos dados abertos da CVM (C:/motor_execucoes/fre_capital_20261207, zips 2010-2026; dados não confiáveis, só zipfile e
csv) das companhias da trava: direito de cada espécie e classe (direito_acao), capital integralizado com a divisão das classes, e os
eventos (desdobramento, grupamento, bonificação; aumentos com data de deliberação). Todas as versões, de qualquer ano. CNPJ pelo índice do
IPE. Uso: python -I e7_3_fre.py <saida> <codigo_cvm>... Saída: fre_e7.json e fre_e7.txt."""
import csv, hashlib, io, json, re, sys, zipfile
from pathlib import Path
csv.field_size_limit(10**9)
S = Path(sys.argv[1]); codigos = [x.zfill(6) for x in sys.argv[2:]]
FRE = Path("C:/motor_execucoes/fre_capital_20261207"); IPE = Path("C:/motor_execucoes/trava_provas_20261210/baixados/ipe")
cnpj = {}
for p in sorted(IPE.glob("ipe_cia_aberta_*.zip")):
    z = zipfile.ZipFile(p)
    for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="latin-1"), delimiter=";"):
        k = r["Codigo_CVM"].zfill(6)
        if k in codigos:
            cnpj.setdefault(re.sub(r"\D", "", r["CNPJ_Companhia"]), k)
TAB = {"direito_acao": ["Especie_Acao", "Classe_Acao_Preferencial", "Direito_Dividendo", "Direito_Voto", "Conversibilidade", "Direito_Reembolso_Capital",
                        "Percentual_Tag_Along", "Outras_Caracteristicas_Relevantes"],
       "capital_social": ["ID_Capital_Social", "Tipo_Capital", "Data_Autorizacao_Aprovacao", "Quantidade_Acoes_Ordinarias", "Quantidade_Acoes_Preferenciais"],
       "capital_social_classe_acao": ["ID_Capital_Social", "Tipo_Classe_Acao_Preferencial", "Quantidade_Acoes"],
       "capital_social_desdobramento": ["Data_Aprovacao", "Tipo_Evento", "Quantidade_Acoes_Ordinarias_Antes_Aprovacao", "Quantidade_Acoes_Preferenciais_Antes_Aprovacao",
                                        "Quantidade_Acoes_Ordinarias_Depois_Aprovacao", "Quantidade_Acoes_Preferenciais_Depois_Aprovacao"],
       "capital_social_aumento": ["Data_Deliberacao", "Orgao_Deliberacao_Aumento", "Data_Emissao", "Quantidade_Acoes_Ordinarias", "Quantidade_Acoes_Preferenciais", "Fator_Cotacao"]}
out = {k: [] for k in codigos}; zips = {}
for p in sorted(FRE.glob("fre_cia_aberta_20*.zip")):
    zips[p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
    z = zipfile.ZipFile(p); ano = p.stem[-4:]
    for t, cols in TAB.items():
        n = f"fre_cia_aberta_{t}_{ano}.csv"
        if n not in z.namelist(): continue
        for r in csv.DictReader(io.TextIOWrapper(z.open(n), encoding="latin-1"), delimiter=";"):
            k = cnpj.get(re.sub(r"\D", "", r["CNPJ_Companhia"]))
            if k:
                out[k].append({"tabela": t, "zip": p.name, "Data_Referencia": r["Data_Referencia"], "Versao": r["Versao"], "ID_Documento": r["ID_Documento"],
                               **{c: re.sub(r"\s+", " ", r.get(c) or "")[:1200] for c in cols}})
(S / "fre_e7.json").write_text(json.dumps({"zips_sha256": zips, "cnpj": cnpj, "linhas": out}, ensure_ascii=False, indent=1), "utf8")
with open(S / "fre_e7.txt", "w", encoding="utf8") as f:
    for k, rs in out.items():
        f.write(f"\n===== {k} ({len(rs)})\n")
        for r in sorted(rs, key=lambda r: (r["tabela"], r["Data_Referencia"], int(r["Versao"] or 0))):
            f.write(" | ".join(f"{a}={b}" for a, b in r.items() if b and a != "zip") + "\n")
print({k: len(v) for k, v in out.items()})
