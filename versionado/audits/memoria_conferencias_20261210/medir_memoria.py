"""Medição de memória das conferências e da rodada (10/12/2026), no PC, pelo próprio comando novo:

    python -m marketdata conferir --teto 4 data/audits/memoria_conferencias_20261210/medir_memoria.py <pasta de saída>

Só leitura de C:/motor_execucoes/vivo_rodada4; saídas temporárias na pasta de saída, apagadas depois de comparadas.
1. os picos que a própria rodada4 registrou (regeneração por companhia, reintegração por partição) e a menor memória livre do vigia;
2. as maiores partições da integração, por tamanho descomprimido;
3. o custo de ler o contrato de reintegração (com a trava de provas) em Python;
4. o contrato da rodada4 aplicado pelo caminho novo (aplicar_contrato: um processo por partição, gravando em disco) às 3 maiores partições de
   cada visão, com o pico de cada uma, e a saída comparada célula a célula com a trilha da rodada4 (resultado idêntico);
5. o jeito antigo das conferências K2/K3 (apply_contract em memória, com a partição guardada) contra o novo, numa partição média.
"""
import json
import re
import sys
from pathlib import Path

from marketdata.live import conferencia as cf
from marketdata.services.bounded_pool import parquet_uncompressed_gb

R4 = Path("C:/motor_execucoes/vivo_rodada4")
AQUI = Path(__file__).resolve().parent
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
VISOES = {"pit": "", "restated": "_reapresentado"}
res_path = OUT / "resumo_memoria.json"
res = json.loads(res_path.read_text("utf8")) if res_path.exists() else {}


def salvar():
    res_path.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")


# 1. picos registrados na rodada4
if "rodada4" not in res:
    picos = {}
    for ck in sorted(R4.rglob("regeneration_checkpoints.json")):
        dados = json.loads(ck.read_text("utf8"))
        linhas = [(c, r.get("task_peak_gb"), r.get("process_peak_gb")) for c, r in dados.items() if isinstance(r, dict)]
        linhas.sort(key=lambda x: -(x[1] or x[2] or 0))
        picos[str(ck.relative_to(R4))] = {"companhias": len(linhas), "maiores": linhas[:8]}
    for ck in sorted(R4.rglob("checkpoints.json")):
        dados = json.loads(ck.read_text("utf8"))
        feitos = dados.get("completed") or {}
        linhas = sorted(((n, r.get("process_peak_gb"), r.get("seconds")) for n, r in feitos.items()), key=lambda x: -(x[1] or 0))
        picos[str(ck.relative_to(R4))] = {"particoes": len(linhas), "maiores": linhas[:8]}
    livres = []
    for log in R4.rglob("memoria*.log"):
        for m in re.finditer(r"livre=([\d.]+)GB", log.read_text("utf8", errors="replace")):
            livres.append(float(m.group(1)))
    res["rodada4"] = {"picos": picos, "menor_memoria_livre_gb": min(livres) if livres else None, "leituras_do_vigia": len(livres)}
    salvar()
    print("1 ok", flush=True)

# 2. maiores partições
grandes = {}
for v in VISOES:
    pasta = R4 / v / "regeneracao/integration_partitions"
    tamanhos = sorted(((p.stem, parquet_uncompressed_gb(p)) for p in pasta.glob("*.parquet")), key=lambda x: -x[1])
    grandes[v] = tamanhos
res["maiores_particoes_gb"] = {v: [(c, round(g, 2)) for c, g in t[:10]] for v, t in grandes.items()}
salvar()

# 3. custo do contrato
for v, suf in VISOES.items():
    chave = f"contrato_{v}"
    if chave not in res:
        res[chave] = cf.tarefa("medir_memoria_lib", "custo_do_contrato", {"contrato": str(R4 / "insumos" / f"dependency_contract_reintegracao_v17{suf}.json")}, caminho=AQUI)
        salvar()
        print(chave, res[chave], flush=True)

# 4. caminho novo nas 3 maiores de cada visão, contra a trilha
res.setdefault("caminho_novo", {})
for v, suf in VISOES.items():
    contrato = R4 / "insumos" / f"dependency_contract_reintegracao_v17{suf}.json"
    for cia, gb in grandes[v][:3]:
        chave = f"{v}|{cia}"
        if chave in res["caminho_novo"]:
            continue
        destino = OUT / f"novo_{v}_{cia}.parquet"
        recibo = cf.aplicar_contrato(R4 / v / "regeneracao/integration_partitions" / f"{cia}.parquet", contrato, destino)
        trilha = R4 / v / "reintegrado/partitions" / f"{cia}.parquet"
        recibo["descomprimido_gb"] = round(gb, 2)
        recibo["contra_a_trilha"] = cf.comparar_celulas(destino, trilha) if trilha.exists() else "trilha ausente"
        destino.unlink()
        res["caminho_novo"][chave] = recibo
        salvar()
        print(chave, {k: recibo[k] for k in ("pico_gb", "segundos", "descomprimido_gb")}, flush=True)

# 5. antigo x novo numa partição média (a 20ª maior do PIT)
if "antigo_x_novo" not in res:
    cia, gb = grandes["pit"][19]
    origem = R4 / "pit/regeneracao/integration_partitions" / f"{cia}.parquet"
    contrato = R4 / "insumos/dependency_contract_reintegracao_v17.json"
    antigo = cf.tarefa("medir_memoria_lib", "jeito_antigo", {"origem": str(origem), "contrato": str(contrato), "destino": str(OUT / "antigo.parquet")}, caminho=AQUI)
    novo = cf.aplicar_contrato(origem, contrato, OUT / "novo.parquet")
    res["antigo_x_novo"] = {"company_id": cia, "descomprimido_gb": round(gb, 2), "antigo": antigo, "novo": novo,
                            "mesma_saida": cf.comparar_celulas(OUT / "antigo.parquet", OUT / "novo.parquet")}
    (OUT / "antigo.parquet").unlink()
    (OUT / "novo.parquet").unlink()
    salvar()
print(json.dumps({k: res[k] for k in ("caminho_novo", "antigo_x_novo") if k in res}, ensure_ascii=False, default=str)[:4000])
