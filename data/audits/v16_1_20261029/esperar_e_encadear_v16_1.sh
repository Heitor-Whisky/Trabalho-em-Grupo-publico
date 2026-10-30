#!/bin/sh
# Espera a rodada contábil (rodar_v16_1.sh) terminar e lança a cadeia (cadeia_v16_1.sh) só se ela terminou bem. Lance da raiz:
#   sh data/audits/v16_1_20261029/esperar_e_encadear_v16_1.sh
# Fim bem-sucedido: "== rodada completa fim" no log; desistência: "desisti" (15 tentativas de uma etapa). Em qualquer outro caso a
# espera continua (a rodada tenta de novo sozinha).
cd "$(dirname "$0")/../../.." || exit 1
L=data/audits/v16_1_20261029/rodar_v16_1.log
while :; do
  grep -q "== rodada completa fim" "$L" && break
  grep -q "desisti\|falhou sem interrupção" "$L" && { echo "rodada desistiu ou falhou: cadeia NÃO iniciada"; tail -5 "$L"; exit 2; }
  sleep 60
done
echo "rodada ok $(date +%H:%M), cadeia iniciada"
sh data/audits/v16_1_20261029/cadeia_v16_1.sh > data/audits/v16_1_20261029/cadeia_v16_1.log 2>&1
s=$?
echo "cadeia saiu com $s às $(date +%H:%M)"
tail -15 data/audits/v16_1_20261029/cadeia_v16_1.log
exit $s
