#!/bin/sh
# Retoma a rodada v11_2 até concluir: o vigia de memória interrompe os processos quando a memória livre cai abaixo do piso e a
# regeneração recomeça dos pontos de controle por companhia (mesma configuração; os pontos continuam válidos).
cd "$(dirname "$0")/../../.." || exit 1
export SCOPE_POLICY="$PWD/data/audits/v11_20261004/scope_policy_v11.json" MKL_THREADING_LAYER=sequential PYTHONUTF8=1
L=data/audits/v11_2_20261005
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  echo "== tentativa $i $(date +%H:%M:%S)" >> $L/rodar_ate_o_fim.log
  sh data/audits/desempenho_20261003/executar_amostra.sh v11_2 atual 3 4 > $L/execucao_v11_2_t$i.log 2>&1
  if grep -q "v11_2 fim" $L/execucao_v11_2_t$i.log; then echo "== concluído $(date +%H:%M:%S)" >> $L/rodar_ate_o_fim.log; exit 0; fi
  if grep -qE "Traceback|SystemExit" $L/execucao_v11_2_t$i.log && ! grep -q "interrompendo" $L/execucao_v11_2_t$i.log; then echo "== falha sem interrupção de memória $(date +%H:%M:%S)" >> $L/rodar_ate_o_fim.log; exit 1; fi
  sleep 20
done
echo "== desisti depois de 15 tentativas" >> $L/rodar_ate_o_fim.log; exit 2
