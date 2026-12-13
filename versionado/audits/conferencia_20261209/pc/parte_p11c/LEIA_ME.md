# P11c: 008605 (Metalgráfica Iguaçu), quando a emissão de 06/09/2022 a R$ 1,09 foi integralizada

Data: 11/12/2026.

**Escopo:** só leitura, pelo `conferir --teto 4`, sem RAD e sem baixar nada.

**Fontes, todas já no PC:**
- todas as cópias do ITR 2022, do DFP 2022 e do FRE 2022 dos dados abertos (safras 20261104, 20261124 e 20261207, os insumos da 2.24 e `fre_capital_20261207`), com sha256 em `documentos_abertos_p11c.json`;
- os trechos do FRE v4 e v6 do RAD (coleta local), em `fre_rad_p11c.json`;
- o IPE 2022 e 2023 dos dados abertos (`baixados/ipe`), em `ipe_p11c.json`;
- a COTAHIST 2022 e 2023, em `capital_e_pregoes_p11c.json`.

## 1. A data da integralização

**ITR 3T22.** Há uma só versão: ID 122077, v1, entregue em 14/11/2022, igual em todas as cópias. Ela se contradiz:

| campo do ITR 3T22 (posição 30/09/2022) | valor |
|---|---:|
| composição do capital, ON integralizadas | 122.190.540 |
| BP, 2.03.01 Capital Social Realizado | 22.940.728 (o mesmo de 31/03 e 30/06) |
| DMPL, 5.04.01 Aumentos de Capital | +133.100.000 |
| DMPL, 5.04.08 Capital Social a Integralizar | −133.100.000 |
| DMPL, saldo final do capital integralizado | 22.940.728 |

As demonstrações do próprio ITR mostram o aumento subscrito e nada integralizado em 30/09. A composição do capital conta como integralizadas as ações só subscritas.

**DFP 2022.** A v1 (125424, 25/04/2023) não traz composição; a v2 (126106, 10/05/2023) é a posição em 31/12/2022:

| campo do DFP 2022 v2 (posição 31/12/2022) | valor |
|---|---:|
| BP, 2.03.01 Capital Social Realizado | 122.499.165 |
| DMPL, 5.04.01 Aumentos de Capital | +133.100.000 |
| DMPL, 5.04.08 Capital Social a Integralizar | −33.541.563 |
| composição do capital, ON integralizadas | 91.418.464 |

**A conta fecha.** Integralizaram-se R$ 99.558.437, e 99.558.437 / 1,09 = 91.338.016 ações. Somadas às 80.448 antigas, dão 91.418.464, exatamente a composição do DFP.

**FRE.**
- v4 (22/09/2022): ainda sem o aumento.
- v6 (21/11/2022): integralizado 80.448 ON e 160.896 PN (aprovação de 24/05/2022), e "Capital Subscrito" de 122.110.092 ON aprovado em 06/09/2022, com prazo de integralização de 24 meses.
- v7 a v10 (24/03 a 12/04/2023): constam do índice dos dados abertos, mas os dados abertos guardam só o conteúdo da v11.
- v11 (10/05/2023): integralizado 122.190.540 ON, R$ 156.040.727,62, com aprovação de 06/09/2022. É a posição na entrega, depois de 31/12.

**IPE.**
- Assembleia: AGE de 06/09/2022 (ata, estatuto e protocolo de incorporação de ações).
- Conselho: ata do Conselho com assunto "Aumento do Capital Social no limite do capital autorizado", referência 06/09/2022, entregue em 07/10/2022.
- Avisos aos acionistas: de 21/09 (direito de recesso), 10/10 e 17/10 (encerramento do prazo do direito de retirada).
- Os metadados não dão a data do pagamento, e ler o conteúdo exigiria o RAD.

**Resposta 1.** Subscrição até 30/09/2022, com a deliberação em 06/09. Integralização de 91.338.016 ON entre 01/10 e 31/12/2022, e do resto (30.772.076 ON, R$ 33,5 mi) depois de 31/12, até 10/05/2023 no máximo. Com os dados abertos, o dia exato dentro do 4º trimestre não se determina.

## 2. Qual documento estava certo em cada data

- **Em 30/09/2022:**
  - o FRE v6 (80.448 integralizadas e o aumento como subscrito) está certo e concorda com o BP e a DMPL do próprio ITR;
  - a composição do capital do ITR 3T22 está errada: conta 122,19 mi de ações que ainda estavam a integralizar.
- **Em 21/11/2022 (entrega do FRE v6):** nenhum documento diz o contrário de 80.448. Também nenhum prova que nada foi pago entre 01/10 e 21/11; o FRE não tem data de posição.
- **Em 31/12/2022:** o DFP v2 está certo (91.418.464), e o BP, a DMPL e a composição fecham entre si.
- **Em 10/05/2023:** o FRE v11 está certo para a data dele (122.190.540).

## 3. O negócio de 20/10/2022 e a proposta de NA

**O negócio:** a MTIG4 negociou no lote padrão em 06/10 (23,00), 11/10 (23,00) e 20/10 (100 ações a 23,00), o último. No fracionário, até 21/10. Nenhum pregão tem marcador no ESPECI: sempre "PN", sem "ex" de subscrição.

**Frente aos eventos:**
- **Deliberação (06/09) e subscrição (até 30/09):** o negócio foi depois.
- **Integralização (entre 01/10 e 31/12):** não se sabe se foi antes ou depois de 20/10. O único documento posterior ao negócio que fala da posição, o FRE v6 de 21/11, ainda dá 80.448 integralizadas.

**A objeção da coordenação não se sustenta.** Ela supunha a emissão integralizada em 30/09, mas as demonstrações do próprio ITR mostram o contrário: a composição do ITR conta ações subscritas. Por esse lado, o argumento da parte A continua de pé. Não há documento com integralização antes de 20/10, e os dois documentos que cercam o negócio (o BP de 30/09 e o FRE de 21/11) dão 80.448.

**Uma nuance, que é o pesquisador quem decide.** Se o "evento" que separa antes e depois for a subscrição, e não a integralização, então o negócio de 20/10 é posterior ao evento, e a proposta de NA perde o argumento de antes contra depois.
- O que ela mantém é o de preço: R$ 23,00 em 100 PN, para 91,4 mi de ON emitidas a R$ 1,09, com patrimônio líquido negativo de R$ 7,8 mi em 31/12.
- A regra vigente (`liquidez_classe.medir`) não olha a quantidade da classe que recebe o preço. Ela dá 23,00 às duas classes e uma linha de R$ 2,1 bi.

**Consequência para a triagem da parte B da P11.** A linha 008605 2022-12 saiu lá como `mensal_errada`, porque a composição do ITR 3T22 dava 122,19 mi. Com esta leitura, as duas linhas estão certas: a mensal pelo FRE v6 vigente (80.448) e a dezembro pelo DFP (91.418.464). A classe correta é `ambas_certas`.

**Uma cautela geral.** A composição do capital do ITR pode contar ações subscritas e não integralizadas. A triagem da parte B usou essa composição como documento da mensal de 2020 em diante, e as linhas `ambas_certas` e `mensal_errada` que dependem dela pedem a mesma conferência com o BP 2.03.01 e a DMPL.
