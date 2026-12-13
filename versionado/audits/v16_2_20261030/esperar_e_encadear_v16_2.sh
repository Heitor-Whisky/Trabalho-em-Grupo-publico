#!/bin/sh
# Espera a rodada contábil (rodar_v16_2.sh) terminar e lança a cadeia (cadeia_v16_2.sh) só se ela terminou bem. Lance da raiz:
#   sh data/audits/v16_2_20261030/esperar_e_encadear_v16_2.sh
# Fim bem-sucedido: "== rodada completa fim" no log; desistência: "desisti" (15 tentativas de uma etapa). Em qualquer outro caso a
# espera continua (a rodada tenta de novo sozinha).
cd "$(dirname "$0")/../../.." || exit 1
L=data/audits/v16_2_20261030/rodar_v16_2.log
while :; do
  grep -q "== rodada completa fim" "$L" && break
  grep -q "desisti\|falhou sem interrupção" "$L" && { echo "rodada desistiu ou falhou: cadeia NÃO iniciada"; tail -5 "$L"; exit 2; }
  sleep 60
done
echo "rodada ok $(date +%H:%M), cadeia iniciada"
sh data/audits/v16_2_20261030/cadeia_v16_2.sh > data/audits/v16_2_20261030/cadeia_v16_2.log 2>&1
s=$?
echo "cadeia saiu com $s às $(date +%H:%M)"
tail -15 data/audits/v16_2_20261030/cadeia_v16_2.log
exit $s
