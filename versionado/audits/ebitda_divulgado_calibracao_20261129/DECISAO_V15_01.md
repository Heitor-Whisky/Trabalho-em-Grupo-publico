# Decisão V15-01 (06/12/2026)

**DECIDIDO PELO PESQUISADOR (06/12/2026, resposta "1" à pergunta da Sinqia 2019):** a frase "a conta não serve de prova quando parte do lucro atribuído aos controladores: o resultado é `nao_verificavel`" vale pelo que o documento mostra, mesmo quando o rótulo da conta não cita controladores (por exemplo, quando a DRE do mesmo documento mostra que o lucro copiado vem depois da linha dos não controladores). Vale para todas as companhias.

## Caso que levou à pergunta

BR_CVM_022799 (Sinqia), exercício 2019, reserva da rodada 3 (lote 15). As duas leituras gravaram `conciliacao_fecha` = `nao_verificavel` e citaram a frase; o programa, que só vê os rótulos da conta, refazia `sim` e recusava a linha. Dúvida V15-01 em `leitura/reservas/lote_15/comparacao/duvidas.csv`; a conferência da coleta (`coleta_final/conferencia/`) a deu como `nao_decidivel`.

## Efeito no programa

`ferramentas/medir_erro.py`, `validar()`: aceita `conciliacao_fecha` = `nao_verificavel` onde a conta refeita dá `sim`, só quando `observacao` cita a frase (`FRASE_CONTROLADORES`). Nenhum outro resultado muda. Versão anterior em `versoes/antes_V15/medir_erro.py` (sha256 77bf72c1e12b…).

Nenhum valor, campo ou prova muda: a linha fica com o valor no `cvm` e `rotulo_sem_qualificador`, como nas duas leituras.

## Fora desta decisão

V15-02 e V15-03 (a declaração ligada a outra ocorrência do mesmo rótulo; a nota chamada no título da seção) não mudam valor nem prova nesta coleta (a prova final não pode ser mais forte que a da leitura mais fraca) e ficam registradas no relatório como dúvidas.
