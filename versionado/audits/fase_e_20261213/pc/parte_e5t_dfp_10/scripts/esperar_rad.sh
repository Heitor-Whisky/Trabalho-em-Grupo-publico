# testa a conexão com o RAD a cada 5 min; quando responde, baixa; se algum falhar, volta a esperar. Para em 6 h ou com 403/429
E=C:/motor_execucoes/fase_e_20261214/e5t; D=C:/motor_execucoes/dfp_rad_e5t_20261220; fim=$(( $(date +%s) + 21600 ))
while [ $(date +%s) -lt $fim ]; do
  h=$(curl -s -o /dev/null -m 60 -A "Mozilla/5.0" -w "%{http_code}" https://www.rad.cvm.gov.br/ENET/frmConsultaExternaCVM.aspx); echo "$(date -Is) RAD http=$h"
  case $h in 403|429) echo "PARADA: RAD recusou"; exit 3;; 200|302)
    RAD_PAUSA=2 C:/Users/hcarr/anaconda3/envs/P314/python.exe -I -X utf8 $E/baixar.py $E/lista.csv $D 15
    n=$(ls $D/*.zip 2>/dev/null | wc -l); echo "$n de 10"; [ "$n" = 10 ] && exit 0; grep -q nao_zip $D/indice.csv && exit 4;; esac
  sleep 300
done; echo "6 h sem completar"; exit 5
