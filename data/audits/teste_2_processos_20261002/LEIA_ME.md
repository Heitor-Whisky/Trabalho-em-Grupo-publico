# Teste de reintegração com 2 processos (02/10/2026)

**Objetivo:** confirmar se a reintegração completa cabe na memória da máquina com 2 processos em paralelo, agora que o contrato processa uma observação por vez.

**Como:** rodada reapresentada da v10d, a mais pesada, reintegrada a partir das mesmas partições de origem para uma pasta de teste. Foi usado `executar_limitado.py reintegrar … --workers 2 --piso 4` ([rodar_teste.py](rodar_teste.py)), com a memória registrada a cada segundo em [memoria.csv](memoria.csv).

**Resultado: não coube.** O vigia interrompeu a execução aos 48 segundos, na 7ª companhia, quando a memória livre chegou ao piso de 4 GB ([resumo.json](resumo.json)).
- **Memória livre no início:** 14 GB. Os outros programas abertos ocupavam cerca de 20 GB dos 34 GB, entre eles ChatGPT (5,3 GB), VS Code (2,0 GB), Comet (1,9 GB) e Node (1,3 GB).
- **Grupo de processos (pai e 2 trabalhadores):** chegou a 10,1 GB, com duas companhias médias ao mesmo tempo. As maiores ainda nem tinham começado.
- **Saídas parciais:** as 7 partições gravadas, cerca de 109 MB, foram apagadas depois do teste.

**Conclusão:** a regra continua sendo 1 processo (`--workers 1 --piso 2`).
- Com o uso de memória atual, 2 processos chegam ao piso logo nas primeiras companhias.
- Com mais memória livre, 2 processos podem caber, mas isso não foi confirmado. As duas maiores companhias juntas somariam cerca de 13 a 15 GB, mais o piso.
- **Melhoria possível, não testada:** reiniciar o trabalhador a cada companhia (`max_tasks_per_child=1`), para que a memória retida por um processo não passe para a companhia seguinte.
