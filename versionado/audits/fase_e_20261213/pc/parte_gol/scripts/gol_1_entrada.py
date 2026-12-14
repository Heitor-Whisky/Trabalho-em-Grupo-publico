"""GOL (019569), passo 1: a entrada de estruturais.json (tipo direitos_economicos, ON pelo preço da PN vezes 1/35), com os documentos e o sha256
conferidos e as frases do estatuto achadas no texto. Decisão do pesquisador de 14/12/2026, cartão "Fração do estatuto". Não grava em
versionado/live. Uso: python gol_1_entrada.py <pasta_provas_gol_20261214> <pasta_provas_e678_do_drive> <saida>"""
import hashlib, json, sys
from pathlib import Path
from marketdata.live.capitalizacao import validar_estruturais
provas, e678 = (Path(a) / "BR_CVM_019569" for a in sys.argv[1:3])
saida = Path(sys.argv[3])
RAD = "https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo={}&numSequencia={}&numVersao=1"
DOCS = [  # (arquivo, sha256 esperado, protocolo, sequência, descrição, frases que o texto tem de trazer)
    (provas / "estatuto_20150323.pdf", "22321fce4898942188953df899236b01f54e7e0ea6f4d2d601bdb0e5a6d4cde9", 460568, 3315,
     "Estatuto Social consolidado aprovado na AGE de 23/03/2015, art. 5º, §3º, alíneas (a) a (d), e §7º (IPE 460568, categoria Estatuto Social, entregue em 2015-03-23)",
     ["direito ao recebimento de dividendos por ação iguais a 35 (trinta e cinco) vezes o valor dos", "à razão de 35 (trinta e cinco) ações ordinárias para 1 (uma) ação preferencial"]),
    (provas / "age_20150323.pdf", "dc5673a06207839c22b32427ba7f3d764406fb978dfcb9a610cbdad95bc2e31d", 460478, 3225,
     "Ata da AGE de 23/03/2015: desdobramento das 143.858.204 ON em 35 para 1 (5.035.037.140 ON) e reforma do estatuto (IPE 460478, entregue em 2015-03-23)",
     ["na proporção de 35 (trinta e cinco) novas ações"]),
    (e678 / "estatuto_20250530.pdf", "88a181acbc7e1baa8e7896350d07d095931b6677991221d328470cbd0b91be63", 1385204, 909916,
     "Estatuto Social da AGE de 30/05/2025, art. 5º, §3º, alínea c (IPE 1385204): a mesma razão vigente em 2025",
     ["direito ao recebimento de dividendos por ação iguais a 35 (trinta e cinco) vezes o valor dos"]),
]
docs, shas = [], []
for arq, sha, prot, seq, desc, frases in DOCS:
    h = hashlib.sha256(arq.read_bytes()).hexdigest()
    if h != sha:
        raise SystemExit(f"{arq}: sha256 {h}, esperado {sha}")
    texto = " ".join(arq.with_suffix(".txt").read_bytes().decode("utf8", "replace").split())
    for f in frases:
        if " ".join(f.split()) not in texto:
            raise SystemExit(f"{arq.name}: frase não achada: {f}")
    docs.append(f"{desc}; {RAD.format(prot, seq)}")
    shas.append(sha)
entrada = {"company_id": "BR_CVM_019569", "entrega": "2015-03-23",
           "regra": {"tipo": "direitos_economicos", "classe": "ON", "classe_do_preco": "PN", "numerador": 1, "denominador": 35},
           "documento": " | ".join(docs), "sha256": " | ".join(shas),
           "motivo": ("direitos_economicos (decisão do pesquisador de 14/12/2026, cartão \"Fração do estatuto\"): a ON da GOL não tem pregão próprio "
                      "(nenhum negócio de GOLL3 no lote padrão nem no fracionário da COTAHIST de 2009 a 03/2026) e o estatuto fixa os direitos "
                      "econômicos da PN em 35 vezes os da ON desde a AGE de 23/03/2015 (desdobramento das ON de 1 para 35: dividendos, reembolso, "
                      "tag along e conversão 35 ON para 1 PN); a ON vale o preço da PN vezes 1/35. A regra já era a da camada correcao_v12_3 "
                      "(122 linhas de 2016-04 a 2026-05, documento 55394); o estatuto de 30/05/2025 mantém a razão.")}
est = json.loads(Path("versionado/live/capitalizacao/estruturais.json").read_text("utf8"))  # o arquivo vigente mais a entrada, só em memória
if any(e.get("company_id") == entrada["company_id"] for lista in ("regras", "pendentes") for e in est[lista]):
    raise SystemExit("a GOL já está em estruturais.json")
est["regras"] = est["regras"] + [entrada]
validar_estruturais(est)
print(f"validar_estruturais passa: estruturais.json vigente ({len(est['regras']) - 1} regras, {len(est['pendentes'])} pendentes) mais a entrada da GOL")
(saida / "entrada_gol_estruturais.json").write_text(json.dumps(entrada, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(entrada, ensure_ascii=False, indent=1))
