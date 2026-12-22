"""E5al: linhas prontas para cancelamentos_curados_2_25.csv e fluxos_curados_2_25.csv, a partir dos 11 documentos baixados.
Cada trecho é conferido contra o texto extraído (pdftotext -enc UTF-8 -layout), com espaços normalizados; url e sha256 vêm do índice do download.
Uso: e5al_linhas.py <indice.csv do download> <pasta texto> <zip IPE 2025> <zip IPE 2026> <saida>"""
import csv, io, re, sys, zipfile
from pathlib import Path
IDX, TXT, Z25, Z26, OUT = sys.argv[1:6]; OUT = Path(OUT); OUT.mkdir(parents=True, exist_ok=True)
man = {r["protocolo"]: r for r in csv.DictReader(open(IDX, encoding="utf-8"))}
meta = {}
for z in (Z25, Z26):
    zf = zipfile.ZipFile(z)
    for r in csv.DictReader(io.TextIOWrapper(zf.open(zf.namelist()[0]), encoding="latin-1"), delimiter=";"):
        p = re.search(r"numProtocolo=(\d+)", r["Link_Download"]).group(1)
        if p in man: meta[p] = r
norm = lambda s: re.sub(r"\s+", " ", s).strip()
def trecho(p, t):
    if norm(t) not in norm(open(f"{TXT}/{p}.txt", encoding="utf-8").read()): raise SystemExit(f"trecho não encontrado em {p}: {t[:60]}")
    return t
def tipo(p): m = meta[p]; return m["Categoria"] + ("/" + m["Tipo"] if m["Tipo"] else "")
C = ["company_id","especie","ref_tesouraria","quantidade_cancelada","efeito","data_deliberacao","documento_tipo","documento_titulo","documento_data_entrega","numProtocolo","url","sha256","trecho_literal","observacao"]
canc = [
 dict(company_id="BR_CVM_020362", especie="ON", ref_tesouraria="2026-09-30", quantidade_cancelada="2000000", efeito="cancelamento_aprovado", data_deliberacao="2026-11-11", p="1587840",
      t="o cancelamento de 2.000.000 (dois milhões) ações ordinárias, sem valor nominal, de emissão da Companhia e mantidas em sua tesouraria, sem redução do capital social",
      obs="E5al. O capital passa a 139.800.000 ON (mesma ata). Tesouraria depois, pela ata, com base no escriturador de 10/11/2026: 1.329.258 ON; o ITR de 30/09/2026 menos o cancelado dá 1.329.000."),
 dict(company_id="BR_CVM_024848", especie="ON", ref_tesouraria="2026-09-30", quantidade_cancelada="6306587", efeito="cancelamento_aprovado", data_deliberacao="2026-11-04", p="1584151",
      t="o cancelamento de 6.306.587 (seis milhões, trezentas e seis mil, quinhentas e oitenta e sete) ações ordinárias de emissão da Companhia, mantidas em tesouraria",
      obs="E5al. O Comunicado ao Mercado da mesma data (1584227) diz que 5.875.358 ações permanecem em tesouraria e que o capital passa de 308.245.068 para 301.938.481 ON; o ITR de 30/09/2026 (12.181.945) menos o cancelado dá 5.875.358."),
]
with open(OUT / "e5al_cancelamentos_curados_linhas.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=C); w.writeheader()
    for r in canc:
        p = r["p"]; m = man[p]
        w.writerow({**{k: r[k] for k in C[:6]}, "documento_tipo": tipo(p), "documento_titulo": meta[p]["Assunto"], "documento_data_entrega": meta[p]["Data_Entrega"],
                    "numProtocolo": p, "url": m["url"], "sha256": m["sha256"], "trecho_literal": trecho(p, r["t"]), "observacao": r["obs"]})
trecho("1584227", "As 5.875.358 (cinco milhões, oitocentas e setenta e cinco mil, trezentas e cinquenta e oito) ações que permanecem em tesouraria")
trecho("1584227", "Com o cancelamento, a quantidade de ações representativas do capital social será reduzida de 308.245.068 para 301.938.481 ações ordinárias")
trecho("1587840", "o capital social da Companhia passa a ser dividido em 139.800.000 (cento e trinta e nove milhões e oitocentas mil) ações ordinárias")
trecho("1587840", "(ii) 1.329.258 ações ordinárias, nominativas, escriturais e sem valor nominal, de emissão da Companhia mantidas em tesouraria")
F = ["company_id","especie","data_fluxo","delta_fre","quantidade_documento_especie","efeito","classe_do_ato","documento_tipo","documento_titulo","documento_data_entrega","numProtocolo","url","sha256","trecho_literal","observacao","total_depois_especie","trecho_total","data_das_acoes","trecho_das_acoes"]
p = "1350804"; m = man[p]
fl = dict(company_id="BR_CVM_016101", especie="ON", data_fluxo="2025-03-24", delta_fre="", quantidade_documento_especie="18639332", efeito="confere",
          classe_do_ato="homologação/verificação do aumento concluído", documento_tipo=meta[p]["Categoria"] + " - " + meta[p]["Tipo"], documento_titulo=meta[p]["Assunto"],
          documento_data_entrega=meta[p]["Data_Entrega"], numProtocolo=p, url=m["url"], sha256=m["sha256"],
          trecho_literal=trecho(p, "a verificação da subscrição privada e integralização das 18.639.332 (dezoito milhões, seiscentas e trinta e nova mil, trezentas e trinta e duas) novas ações ordinárias ora emitidas"),
          observacao="E5al. NÃO CARREGÁVEL COMO ESTÁ: nenhum FRE lido tem fluxo da 016101 depois de 2023-01-03 (acoes_docs_fluxos da _e5ak), então não há delta_fre; o efeito confere exige delta_fre. Conversão das debêntures da 17ª emissão, homologada na RCA de 24/03/2025; Aviso aos Acionistas 1350801.",
          total_depois_especie="134575629",
          trecho_total=trecho(p, "dividido em 134.575.629 (cento e trinta e quatro mil, quinhentas e setenta e cinco e seiscentas e vinte e nove) ações ordinárias"),
          data_das_acoes="", trecho_das_acoes=trecho("1350801", "As novas Ações somente poderão ser negociadas pelos respectivos titulares após 90 (noventa) dias contados desta data (data da Conversão)"))
trecho(p, "dividido em 115.936.297 (cento e quinze milhões, novecentos e trinta e seis mil, duzentas e noventa e sete) ações ordinárias")
with open(OUT / "e5al_fluxos_curados_linha_016101.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=F); w.writeheader(); w.writerow(fl)
for t in ("da Klabin, com a emissão de 561.789.275", "353.616.415", "agrupadas na proporção de 1 (uma) ação ordinária e 4 (quatro) ações preferenciais", "em 6 de maio de 2024 (data-base)", "serão creditadas aos acionistas em 9 de maio de 2024"):
    trecho("1222602", t)
for t in ("Units KLBN11 20.688.273", "Units KLBN11 Desdobrament 6 2.065.804", "Ações PN Desdobrament 6 9.593", "Units KLBN11 22.754.077", "Ações PN 9.593"):
    trecho("1290633", t)
print("ok: trechos conferidos; tes Klabin fim de 05/2024: ON", 22754077, "PN", 4 * 22754077 + 9593)
