import json, sys
d = json.load(open(sys.argv[1], encoding="utf8"))
for k in sys.argv[2:]:
    rs = d["linhas"][k]; print(f"\n##### {k}")
    dirs = {}
    for r in rs:
        if r["tabela"] == "direito_acao":
            key = (r["Especie_Acao"], r["Classe_Acao_Preferencial"], r["Direito_Dividendo"][:300], r["Outras_Caracteristicas_Relevantes"][:400])
            dirs.setdefault(key, []).append(f'{r["Data_Referencia"][:4]}v{r["Versao"]}')
    for key, v in dirs.items(): print("DIR", sorted(set(v))[0], "..", sorted(set(v))[-1], "|", " | ".join(key))
    cap = {}
    for r in rs:
        if r["tabela"] == "capital_social" and r["Tipo_Capital"] in ("Capital Integralizado", "Capital Subscrito", "Capital Emitido"):
            cl = [f'{x["Tipo_Classe_Acao_Preferencial"]}={x["Quantidade_Acoes"]}' for x in rs if x["tabela"] == "capital_social_classe_acao" and x["ID_Capital_Social"] == r["ID_Capital_Social"]]
            cap.setdefault((r["Tipo_Capital"][8:], r["Data_Autorizacao_Aprovacao"], r["Quantidade_Acoes_Ordinarias"], r["Quantidade_Acoes_Preferenciais"], " ".join(cl)), []).append(f'{r["Data_Referencia"][:4]}v{r["Versao"]}({r["ID_Documento"]})')
    for key, v in sorted(cap.items(), key=lambda x: x[1][0]): print("CAP", " ".join(key), "|", " ".join(v[:6]))
    ev = set()
    for r in rs:
        if r["tabela"] == "capital_social_desdobramento":
            ev.add(f'EV {r["Data_Aprovacao"]} {r["Tipo_Evento"]} ON {r["Quantidade_Acoes_Ordinarias_Antes_Aprovacao"]}->{r["Quantidade_Acoes_Ordinarias_Depois_Aprovacao"]} PN {r["Quantidade_Acoes_Preferenciais_Antes_Aprovacao"]}->{r["Quantidade_Acoes_Preferenciais_Depois_Aprovacao"]}')
        if r["tabela"] == "capital_social_aumento":
            ev.add(f'AUM {r["Data_Deliberacao"]} {r["Orgao_Deliberacao_Aumento"]} emis {r["Data_Emissao"]} ON {r["Quantidade_Acoes_Ordinarias"]} PN {r["Quantidade_Acoes_Preferenciais"]}')
    for e in sorted(ev): print(e)
