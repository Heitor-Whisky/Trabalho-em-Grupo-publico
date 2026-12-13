"""Rodada seguinte de reservas: para cada titular cuja vaga ainda esta `substituicao_pendente` na coleta montada
(a reserva dele tambem ficou em falta), entra a proxima reserva livre do mesmo estrato, na ordem do sorteio.
Com mais vagas que reservas livres, as vagas sao atendidas na ordem do titular no sorteio (como em 5_reservas.py);
as que sobram ficam `falta_sem_reserva`. So o coordenador roda.

  python -I -X utf8 6_reservas_rodada.py N     (N = numero da rodada, 2 em diante)

Le so chaves (ferramentas/chaves.csv), as leituras e comparacoes ja feitas (por coleta_final/montar_coleta.py) e as
reservas ja escolhidas. Grava reservas_rodada<N>.csv com as colunas de reservas_escolhidas.csv e mais `rodada`.
"""
import csv, importlib.util, sys
from pathlib import Path

sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location('montar_coleta', D / 'coleta_final' / 'montar_coleta.py')
mc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(mc)

if __name__ == '__main__':
    n = int(sys.argv[1])
    saida = D / f'reservas_rodada{n}.csv'
    if saida.exists():
        sys.exit(f'{saida.name} ja existe: a rodada nao muda')
    linhas, _, erros, chaves = mc.montar()
    if erros:
        sys.exit('coleta com problemas: ' + '; '.join(erros))
    amostra = {k: {'estrato': x['estrato'], 'papel': x['papel'], 'ordem_no_estrato': x['ordem_no_estrato']} for k, x in chaves.items()}
    coleta = {(r['company_id'], r['exercicio']): r for r in linhas}
    vagas, sit_res, problemas, fora = mc.me.montar_vagas(coleta, amostra)
    if problemas or fora:
        sys.exit(f'problemas na coleta: {problemas} {fora}')
    usadas = set(mc.escolhidas_todas())
    pend = {}
    for v in vagas:
        if v['situacao'] == 'substituicao_pendente':
            pend.setdefault(v['estrato'], []).append(v['titular'])
    out = []
    for e, ts in sorted(pend.items()):
        ts.sort(key=lambda k: int(chaves[k]['ordem_no_estrato']))
        livres = sorted([k for k, x in chaves.items() if x['estrato'] == e and x['papel'] == 'reserva' and k not in usadas],
                        key=lambda k: int(chaves[k]['ordem_no_estrato']))
        if sit_res and any(sit_res[k] != 'nao_usada' for k in livres):
            sys.exit(f'reserva livre ja usada na coleta: {e}')
        for t, r in zip(ts, livres):
            out.append({'company_id': r[0], 'companhia': chaves[r]['companhia'], 'exercicio': r[1], 'estrato': e,
                        'ordem_no_estrato': chaves[r]['ordem_no_estrato'], 'substitui_company_id': t[0],
                        'substitui_exercicio': t[1], 'ordem_titular': chaves[t]['ordem_no_estrato'], 'rodada': n})
        print(f'{e}: {len(ts)} vaga(s) pendente(s), {len(livres)} reserva(s) livre(s), {min(len(ts), len(livres))} entra(m)')
    with open(saida, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, list(out[0]) if out else ['company_id'])
        w.writeheader()
        w.writerows(out)
    for o in out:
        print(o['estrato'], o['company_id'], o['exercicio'], '-> substitui', o['substitui_company_id'], o['substitui_exercicio'])
