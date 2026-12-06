# Revisão independente da amostra da frente 6a (Fable)

Data: 29/11/2026. A sessão está configurada em `claude-fable-5-2`, conferido nos dados da própria sessão antes de começar. Não consigo ver qual modelo atendeu cada passo.

Revisão só de leitura. Li `1_amostra.py`, `amostra.csv`, `populacao_por_estrato.csv`, `documentos_candidatos.csv`, `ferramentas/FORMATO_COLETA.md` e `ferramentas/NOTA.md`. **Não existe um `LEIA_ME` nesta pasta**; a `NOTA.md` das ferramentas faz esse papel. Não abri nenhum PDF, nem `leitura_piloto/`, nem os `_candidatos.csv`. As seções 1 a 4 foram escritas antes de eu abrir o parecer anterior, a resposta a ele, o `3_probabilidades.py` e os arquivos de pesos. A seção 5 é a comparação, feita depois. Depois dela, voltei às seções 1 a 4 só para três acertos: a contagem de combinações de nível (oito de nove), as reservas de 2014 (conferi que são três) e o item 2 da seção 4, que antes recomendava o peso próprio da reserva e agora remete à seção 5.

## Veredito

**Aprovado, com os pesos.** O sorteio é reproduzível, foi feito antes da coleta e não olha nenhum valor divulgado. A amostra sem pesos não representaria os estratos, porque a chance de cada exercício entrar varia bastante dentro do mesmo estrato (seção 2). Com os pesos por probabilidade de inclusão, ela serve para o que a frente 6a pede. As mudanças que proponho estão na seção 4 e nenhuma exige novo sorteio.

## 1. O que conferi no sorteio

- **Reprodução exata.** Refiz a população e o sorteio com um script meu, a partir dos três arquivos de entrada, com a semente 20261129. As 133 linhas (100 titulares e 33 reservas) saíram idênticas a `amostra.csv`, na mesma ordem.
- **População.** 3.972 exercícios de dezembro, DFP, de 2012 a 2024, com EBIT preenchido. As contagens por estrato batem com `populacao_por_estrato.csv`. As chaves não se repetem no painel nem na rodada `dfc2`, todas as linhas têm par nas duas rodadas e o EBIT é igual nas duas.
- **Estratos.** A classificação cobre oito das nove combinações de nível entre as duas rodadas. A nona é o único exercício em `fora` (BR_CVM_025682, 2022, validado na `bloco8_3` e só estimado na `dfc2`). Ele está na base de estudo e não pode ser sorteado.
- **Sorteio antes da coleta e sem valor divulgado.** Os documentos candidatos são escolhidos por categoria, tipo e data de entrega. Nenhum passo usa valor.

## 2. Como o desenho funciona e o que isso causa

O script dá um número aleatório a cada exercício, põe os da base de estudo na frente e percorre os estratos do menor para o maior. Em cada estrato, pega os primeiros exercícios de companhias ainda não usadas em nenhum estrato. Os primeiros são titulares e os seguintes, reservas. Três consequências:

1. **A população-alvo é só a base de estudo.** Os 1.455 exercícios fora da base (37% da população) têm chance zero. Em 200.000 repetições do sorteio, nenhuma chegou a um exercício de fora da base, e nenhuma esgotou a base antes de completar titulares e reservas. O alvo real são 2.516 exercícios de 327 companhias. Isso é coerente com o objetivo, mas precisa estar escrito: nada do que for medido vale para os exercícios fora da base.
2. **A chance de entrar não é igual dentro do estrato.** Há dois motivos. Uma companhia só entra uma vez, com o primeiro exercício dela que aparecer, então cada exercício de uma companhia com muitos anos no estrato tem menos chance. E quem aparece em um estrato menor, como titular ou como reserva, fica bloqueado nos estratos seguintes. Medi a chance de cada exercício em relação à chance uniforme do estrato:

   | Estrato | Exercícios na base | Companhias | Titulares | Chance relativa (mín. a máx.) |
   |---|---:|---:|---:|---|
   | controle_validado | 1.559 | 276 | 25 | 0,20 a 1,45 |
   | ganhou_validacao | 242 | 69 | 15 | 0,14 a 1,38 |
   | perdeu_valor | 221 | 70 | 20 | 0,09 a 1,37 |
   | so_estimado | 239 | 93 | 15 | 0,27 a 1,54 |
   | vazio_dva_difere_dfc | 164 | 69 | 20 | 0,57 a 1,34 |
   | vazio_outras_causas | 91 | 56 | 5 | 0,94 a 1,06 |

   Sem peso, o resultado de um estrato penderia para companhias com poucos anos nele e para as que não aparecem nos estratos menores. Por isso a escolha de manter a amostra com pesos está certa, e a amostra sem pesos não deve ser usada para falar do estrato.
3. **Uma companhia, um exercício.** A amostra mede 100 companhias diferentes, o que é bom para não contar a mesma política de divulgação várias vezes. Em troca, ela não mostra como o erro muda de um ano para outro na mesma companhia.

## 3. Meus pesos, calculados sem ver os do projeto

Escrevi outra implementação do sorteio (vetorizada, com outra semente) e rodei 200.000 repetições. Usei uma propriedade do desenho para reduzir o ruído: dentro do estrato, quando a companhia entra, o exercício escolhido é qualquer um dos dela com a mesma chance. Então a probabilidade do exercício é a probabilidade de a companhia ser titular naquele estrato dividida pelo número de exercícios dela ali. Estimar pela companhia tem erro bem menor do que contar quantas vezes cada exercício saiu.

Conferências internas: a soma das probabilidades dá exatamente a cota em cada estrato (25, 15, 20, 20, 15 e 5), e a contagem direta por exercício concorda com a estimativa pela companhia (correlação de 0,99995 nos 2.516 exercícios; maior diferença de 0,002).

| Estrato | Titulares | Probabilidade (mín. a máx.) | Peso 1/π (mín. a máx.) | Soma dos pesos / tamanho do estrato | Tamanho efetivo |
|---|---:|---|---|---:|---:|
| controle_validado | 25 | 0,0130 a 0,0223 | 44,8 a 76,9 | 0,87 | 24,2 |
| ganhou_validacao | 15 | 0,0355 a 0,0846 | 11,8 a 28,1 | 0,95 | 14,1 |
| perdeu_valor | 20 | 0,0448 a 0,1215 | 8,2 a 22,3 | 1,02 | 18,2 |
| so_estimado | 15 | 0,0169 a 0,0952 | 10,5 a 59,1 | 1,13 | 10,6 |
| vazio_dva_difere_dfc | 20 | 0,0690 a 0,1632 | 6,1 a 14,5 | 1,02 | 18,8 |
| vazio_outras_causas | 5 | 0,0514 a 0,0570 | 17,6 a 19,5 | 1,00 | 5,0 |

O erro de Monte Carlo das minhas probabilidades é de no máximo 1,7% (um erro-padrão relativo). Com 100.000 repetições e contagem direta por exercício, o esperado é até 2,8%.

Os pesos tiram pouco da amostra: o tamanho efetivo fica perto do número de titulares em cinco estratos. A exceção é `so_estimado`, em que um titular pesa 5,6 vezes o menor e o tamanho efetivo cai de 15 para 10,6.

## 4. O que muda

Nenhum ponto pede novo sorteio. Em ordem de importância:

1. **Normalizar os pesos dentro do estrato.** A soma dos pesos 1/π dos titulares vai de 0,87 a 1,13 do tamanho do estrato, só por acaso do sorteio. Para mediana, percentis e parcelas até 1% e 5%, use o peso dividido pela soma dos pesos das vagas medidas naquele estrato. Para juntar estratos, cada estrato entra com o seu tamanho na base (1.559, 242, 221, 239, 164 e 91). O `controle_validado` responde por 62% do total, então o número geral diz quase só dele; os resultados por estrato continuam sendo o principal.
2. **Definir o peso da reserva que entra e o da vaga sem valor.** O peso de titular foi calculado para o titular, não para a reserva que entra no lugar dele. É preciso uma regra igual para todos, fixada antes de abrir os titulares, e para isso é preciso ter a probabilidade também das 33 reservas (calculei as minhas, no anexo). Em qualquer regra, o resultado descreve os exercícios do estrato em que existe o valor divulgado pedido, não o estrato inteiro. As faltas dos titulares saem ao lado, como o `FORMATO_COLETA.md` já manda. A regra que recomendo está na seção 5, porque só a escolhi depois de ver a que o projeto já tinha combinado.
3. **Declarar a população-alvo.** Escrever que a amostra representa os 2.516 exercícios da base de estudo, e que os 1.455 de fora da base e o exercício `fora` não são cobertos.
4. **Declarar que não há nenhum titular de 2014** e só três de 2016. A base tem 171 exercícios de 2014. Pela simulação, um ano inteiro sem titular acontece em 1,3% dos sorteios, e 2014 vazio em 0,14%. Não achei mecanismo que explique: o número aleatório é dado a cada linha antes de qualquer ordenação. É azar do sorteio. Peso não conserta célula vazia, então a amostra não permite falar de 2014 em separado. Entre as 33 reservas há três de 2014 (ordens 23, 18 e 29 em `vazio_dva_difere_dfc`, `so_estimado` e `controle_validado`), que só entram se a substituição chegar nelas. A regra de substituição não deve ser alterada para buscá-las.
5. **Tratar `vazio_outras_causas` como descrição de casos.** Cinco titulares não sustentam percentil. Em `ganhou_validacao` e `so_estimado`, com 15, o p90 é praticamente o segundo maior valor.
6. **Esperar faltas que não são ao acaso.** A lista de documentos só aceita entregas de janeiro a junho do ano seguinte, então quem entrega depois vira falta. Um titular (BR_CVM_025763, 2023) não tem nenhum documento com referência em 31/12 do exercício, e 22 dos 100 não têm press-release com essa referência e dependem das demonstrações completas. Quem não divulga EBITDA sem ajuste também vira falta. Isso é limite da medida, não do sorteio, e as faltas por estrato devem aparecer sempre junto com o erro.
7. **Guardar a rodada `dfc2`.** Os estratos dependem de `C:/motor_execucoes/vivo_ebitda_dfc2/pit/reintegrado/analytical_wide.parquet`, que está em pasta de staging. Se ela for apagada, o sorteio deixa de ser reproduzível. Vale registrar o sha256 dos três arquivos de entrada e não apagar essa pasta antes do fim da frente 6a.

Pontos menores, só para registro: ficam fora da população 12 exercícios de dezembro sem EBIT (um deles na base) e as companhias com exercício social que não fecha em dezembro. O leitor vê o estrato, o que o `FORMATO_COLETA.md` já reconhece. A ordem dos números aleatórios depende da ordem das linhas do painel, o que funciona enquanto os arquivos forem os mesmos.

## 5. Comparação, feita depois de escrever as seções 1 a 4

Abri então `3_probabilidades.py`, `pesos_titulares.csv`, `inclusao_por_estrato.csv`, `insumos_sorteio.json`, `RESPOSTA_PARECER.md` e o parecer anterior (`revisao_amostra_independente.md`).

### Os pesos conferem

- **Mesma definição.** `prob_inclusao` é a chance de o exercício sair titular, por linha, com a base na frente, a mesma ordem de estratos, o mesmo limite de reservas e as reservas bloqueando companhias. O script do projeto repete o laço do `1_amostra.py` linha a linha; o meu é vetorizado e estima pela companhia. São duas implementações diferentes da mesma regra.
- **Diferenças do tamanho do ruído.** Nos 100 titulares, a diferença relativa média entre as duas probabilidades é de 0,02%, e a maior é de 4,7% (BR_CVM_018627, 2020, no controle). Dividindo cada diferença pelo erro de simulação das duas contas, o desvio-padrão é 0,99, cinco titulares passam de 2, nenhum passa de 3 e o maior é 2,2. É o que se espera de duas simulações independentes da mesma coisa. Não há desvio sistemático em nenhum estrato.
- **Somas e tamanho efetivo iguais.** Soma dos pesos por estrato: 1.356 contra 1.352 no controle, 230 contra 230, 226 contra 226, 268 contra 270, 168 contra 168 e 91 contra 91. O tamanho efetivo bate em todos (24,2; 14,2; 18,2; 10,6; 18,8; 5,0).
- **Efeito prático nulo.** Depois de normalizar dentro do estrato, trocar os pesos do projeto pelos meus muda a participação de qualquer titular em menos de 0,3 ponto percentual.
- **Insumos.** Os sete sha256 de `insumos_sorteio.json` batem com os arquivos de agora, inclusive o da rodada `dfc2`. O item 7 da seção 4 já está atendido na parte do registro; continua valendo não apagar a pasta de staging.

Uma melhoria opcional: estimar a probabilidade pela companhia e dividir pelo número de exercícios dela no estrato reduz o erro de simulação com as mesmas 100.000 repetições: o máximo cai de 2,8% para cerca de 2,4%, e o ganho é maior nas companhias com muitos exercícios no estrato. Não é necessário, porque o ruído atual já não muda nenhum resultado.

### Onde concordo com o parecer anterior

População-alvo igual à base de estudo, efeito da regra de uma companhia por amostra, estrato de controle sorteado por último, falta de 2014, `vazio_outras_causas` só ilustrativo, erro condicionado a quem divulga e necessidade de dividir pela soma dos pesos. Cheguei a esses pontos sem ler o parecer. A suspeita dele de que o controle ficou com companhias "mais limpas" é o bloqueio entre estratos que medi na seção 2 com a rodada `dfc2`, que ele não pôde ler. Os pesos tratam disso.

### O que acrescento

1. **Peso da reserva: manter a regra combinada e rodar a outra ao lado.** O parecer anterior e a resposta dizem que a reserva herda o peso do titular que substitui. A alternativa é a reserva entrar com o peso do próprio exercício. O mecanismo: herdar trata a reserva como um preenchimento do titular que faltou, e o estrato continua com os mesmos pesos; o peso próprio trata a reserva como sorteada por conta própria, e uma reserva de companhia com muitos exercícios, ou muito bloqueada por estratos anteriores, passa a pesar mais. Nenhuma das duas é exata, porque a chance de uma reserva entrar depende de quais titulares faltam, e isso não é sorteio. Medi o pior caso do peso próprio: no `controle_validado`, a segunda reserva (BR_CVM_020524, 2023) tem peso 167, contra 45 a 77 dos titulares. Se ela entrar, passa a responder por 11% do estrato (hoje o máximo é 5,7%) e o tamanho efetivo cai de 24,2 para 21,5. Nos outros cinco estratos, a entrada das três primeiras reservas muda o tamanho efetivo em menos de 0,5. **Recomendo manter o peso herdado como principal**, porque já foi combinado antes da coleta e não concentra o estrato em um caso, **e mostrar o resultado com o peso próprio ao lado.** Se os dois diferirem muito em algum estrato, o relatório diz isso. Para rodar o segundo, falta gravar a probabilidade das 33 reservas, que hoje não está em `pesos_titulares.csv`.
2. **Ajuste dos pesos às populações conhecidas: sim.** A resposta ao parecer deixou esta escolha em aberto. O mecanismo: a soma dos pesos 1/π dos titulares deveria dar o tamanho do estrato, mas por acaso do sorteio dá de 0,87 a 1,13 dele. Dividir pela soma dos pesos dentro do estrato resolve isso para mediana, percentis e parcelas. Ao juntar estratos em um nível ou no total, cada estrato deve entrar com o tamanho conhecido na base (1.559, 242, 221, 239, 164 e 91), e não com a soma dos pesos sorteados. Sem isso, o `controle_validado` entraria com 13% a menos do que pesa e o `so_estimado` com 13% a mais. É a regra do item 1 da seção 4, e também precisa ser fixada antes de abrir os titulares.
3. **Correção pequena.** O parecer anterior fala em 3.971 linhas embaralhadas. São 3.972: a linha `fora` também recebe número aleatório, só não é sorteada.

### Resumo final

| Pergunta | Resposta |
|---|---|
| Amostra aprovada? | Sim, com os pesos por probabilidade de inclusão. Sem novo sorteio |
| Os pesos conferem? | Sim. Duas implementações independentes, diferenças dentro do ruído da simulação |
| O que muda | Duas regras a fixar antes de abrir os titulares: ajustar os pesos ao tamanho conhecido de cada estrato, e manter o peso herdado da reserva como principal com o peso próprio ao lado. Para a segunda, gravar a probabilidade das 33 reservas. O resto (população-alvo, ausência de 2014, faltas por estrato) já estava no parecer anterior e continua valendo |

Os scripts desta conferência ficaram fora do repositório, em pasta temporária da sessão. Não alterei nenhum arquivo além deste e não mexi em `pesos_conferencia/`, que é de outra conferência.

## Anexo: probabilidades dos 133 sorteados

`pi_fable` é a minha probabilidade de sair titular (200.000 repetições), `peso_fable` é o inverso dela, `pi_projeto` é a de `pesos_titulares.csv` e `z` é a diferença relativa dividida pelo erro de simulação das duas contas. As reservas não têm probabilidade no arquivo do projeto.

| Estrato | Papel | Ordem | Companhia | Exercício | Exercícios da companhia no estrato | pi_fable | peso_fable | pi_projeto | z |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| vazio_outras_causas | titular | 1 | BR_CVM_004030 | 2020 | 5 | 0.05140 | 19.46 | 0.05164 | 0.33 |
| vazio_outras_causas | titular | 2 | BR_CVM_008656 | 2013 | 1 | 0.05614 | 17.81 | 0.05624 | 0.12 |
| vazio_outras_causas | titular | 3 | BR_CVM_022055 | 2024 | 2 | 0.05589 | 17.89 | 0.05562 | -0.33 |
| vazio_outras_causas | titular | 4 | BR_CVM_020575 | 2023 | 1 | 0.05696 | 17.56 | 0.05601 | -1.05 |
| vazio_outras_causas | titular | 5 | BR_CVM_025089 | 2024 | 3 | 0.05433 | 18.41 | 0.05458 | 0.33 |
| vazio_outras_causas | reserva | 6 | BR_CVM_015458 | 2012 | 1 | 0.05660 | 17.67 |  |  |
| vazio_outras_causas | reserva | 7 | BR_CVM_008753 | 2023 | 3 | 0.05358 | 18.67 |  |  |
| vazio_outras_causas | reserva | 8 | BR_CVM_024694 | 2023 | 1 | 0.05656 | 17.68 |  |  |
| vazio_dva_difere_dfc | titular | 1 | BR_CVM_014346 | 2024 | 3 | 0.13770 | 7.26 | 0.13708 | -0.54 |
| vazio_dva_difere_dfc | titular | 2 | BR_CVM_013781 | 2013 | 5 | 0.11779 | 8.49 | 0.11824 | 0.43 |
| vazio_dva_difere_dfc | titular | 3 | BR_CVM_025070 | 2022 | 5 | 0.11793 | 8.48 | 0.11707 | -0.82 |
| vazio_dva_difere_dfc | titular | 4 | BR_CVM_005380 | 2021 | 2 | 0.12228 | 8.18 | 0.12349 | 1.06 |
| vazio_dva_difere_dfc | titular | 5 | BR_CVM_018660 | 2017 | 13 | 0.06903 | 14.49 | 0.06829 | -0.92 |
| vazio_dva_difere_dfc | titular | 6 | BR_CVM_011762 | 2018 | 1 | 0.16324 | 6.13 | 0.16121 | -1.41 |
| vazio_dva_difere_dfc | titular | 7 | BR_CVM_008397 | 2017 | 1 | 0.16159 | 6.19 | 0.16238 | 0.55 |
| vazio_dva_difere_dfc | titular | 8 | BR_CVM_003980 | 2021 | 4 | 0.11491 | 8.70 | 0.11676 | 1.78 |
| vazio_dva_difere_dfc | titular | 9 | BR_CVM_019615 | 2023 | 10 | 0.07508 | 13.32 | 0.07430 | -0.92 |
| vazio_dva_difere_dfc | titular | 10 | BR_CVM_002437 | 2018 | 2 | 0.14889 | 6.72 | 0.15051 | 1.32 |
| vazio_dva_difere_dfc | titular | 11 | BR_CVM_009512 | 2020 | 5 | 0.11754 | 8.51 | 0.11652 | -0.98 |
| vazio_dva_difere_dfc | titular | 12 | BR_CVM_026034 | 2022 | 1 | 0.16186 | 6.18 | 0.16069 | -0.82 |
| vazio_dva_difere_dfc | titular | 13 | BR_CVM_018821 | 2012 | 6 | 0.10897 | 9.18 | 0.10868 | -0.29 |
| vazio_dva_difere_dfc | titular | 14 | BR_CVM_020621 | 2015 | 1 | 0.14586 | 6.86 | 0.14775 | 1.39 |
| vazio_dva_difere_dfc | titular | 15 | BR_CVM_019305 | 2021 | 6 | 0.10940 | 9.14 | 0.10938 | -0.02 |
| vazio_dva_difere_dfc | titular | 16 | BR_CVM_020010 | 2012 | 3 | 0.11336 | 8.82 | 0.11268 | -0.64 |
| vazio_dva_difere_dfc | titular | 17 | BR_CVM_025208 | 2024 | 4 | 0.12794 | 7.82 | 0.12808 | 0.13 |
| vazio_dva_difere_dfc | titular | 18 | BR_CVM_017914 | 2013 | 3 | 0.13782 | 7.26 | 0.13618 | -1.42 |
| vazio_dva_difere_dfc | titular | 19 | BR_CVM_013773 | 2019 | 1 | 0.14725 | 6.79 | 0.14874 | 1.09 |
| vazio_dva_difere_dfc | titular | 20 | BR_CVM_021016 | 2013 | 2 | 0.11082 | 9.02 | 0.11036 | -0.42 |
| vazio_dva_difere_dfc | reserva | 21 | BR_CVM_007595 | 2024 | 2 | 0.13558 | 7.38 |  |  |
| vazio_dva_difere_dfc | reserva | 22 | BR_CVM_020966 | 2019 | 1 | 0.16160 | 6.19 |  |  |
| vazio_dva_difere_dfc | reserva | 23 | BR_CVM_020800 | 2014 | 1 | 0.16092 | 6.21 |  |  |
| vazio_dva_difere_dfc | reserva | 24 | BR_CVM_024392 | 2024 | 1 | 0.16362 | 6.11 |  |  |
| vazio_dva_difere_dfc | reserva | 25 | BR_CVM_025445 | 2024 | 3 | 0.13758 | 7.27 |  |  |
| vazio_dva_difere_dfc | reserva | 26 | BR_CVM_020478 | 2018 | 3 | 0.13806 | 7.24 |  |  |
| perdeu_valor | titular | 1 | BR_CVM_014826 | 2023 | 5 | 0.05683 | 17.60 | 0.05638 | -0.59 |
| perdeu_valor | titular | 2 | BR_CVM_020435 | 2019 | 9 | 0.07730 | 12.94 | 0.07726 | -0.05 |
| perdeu_valor | titular | 3 | BR_CVM_005770 | 2018 | 5 | 0.04485 | 22.30 | 0.04531 | 0.68 |
| perdeu_valor | titular | 4 | BR_CVM_010472 | 2013 | 6 | 0.09096 | 10.99 | 0.09160 | 0.69 |
| perdeu_valor | titular | 5 | BR_CVM_025011 | 2021 | 2 | 0.11495 | 8.70 | 0.11477 | -0.16 |
| perdeu_valor | titular | 6 | BR_CVM_019763 | 2018 | 11 | 0.06945 | 14.40 | 0.06794 | -1.85 |
| perdeu_valor | titular | 7 | BR_CVM_015253 | 2024 | 1 | 0.12154 | 8.23 | 0.12300 | 1.15 |
| perdeu_valor | titular | 8 | BR_CVM_020605 | 2015 | 8 | 0.08173 | 12.23 | 0.07997 | -1.99 |
| perdeu_valor | titular | 9 | BR_CVM_022691 | 2017 | 2 | 0.11489 | 8.70 | 0.11483 | -0.05 |
| perdeu_valor | titular | 10 | BR_CVM_016632 | 2013 | 1 | 0.12050 | 8.30 | 0.12316 | 2.13 |
| perdeu_valor | titular | 11 | BR_CVM_020028 | 2024 | 3 | 0.10852 | 9.21 | 0.10830 | -0.21 |
| perdeu_valor | titular | 12 | BR_CVM_021440 | 2020 | 5 | 0.09680 | 10.33 | 0.09525 | -1.60 |
| perdeu_valor | titular | 13 | BR_CVM_014460 | 2023 | 12 | 0.06609 | 15.13 | 0.06777 | 2.16 |
| perdeu_valor | titular | 14 | BR_CVM_020087 | 2018 | 6 | 0.09096 | 10.99 | 0.09155 | 0.64 |
| perdeu_valor | titular | 15 | BR_CVM_014869 | 2018 | 4 | 0.10268 | 9.74 | 0.10111 | -1.56 |
| perdeu_valor | titular | 16 | BR_CVM_021180 | 2012 | 2 | 0.11482 | 8.71 | 0.11613 | 1.19 |
| perdeu_valor | titular | 17 | BR_CVM_022551 | 2017 | 1 | 0.12144 | 8.23 | 0.12188 | 0.34 |
| perdeu_valor | titular | 18 | BR_CVM_021040 | 2022 | 4 | 0.10248 | 9.76 | 0.10401 | 1.54 |
| perdeu_valor | titular | 19 | BR_CVM_020125 | 2019 | 5 | 0.09614 | 10.40 | 0.09546 | -0.71 |
| perdeu_valor | titular | 20 | BR_CVM_025550 | 2022 | 2 | 0.11574 | 8.64 | 0.11418 | -1.39 |
| perdeu_valor | reserva | 21 | BR_CVM_020745 | 2023 | 4 | 0.07855 | 12.73 |  |  |
| perdeu_valor | reserva | 22 | BR_CVM_000701 | 2021 | 4 | 0.10262 | 9.74 |  |  |
| perdeu_valor | reserva | 23 | BR_CVM_019550 | 2013 | 1 | 0.12180 | 8.21 |  |  |
| perdeu_valor | reserva | 24 | BR_CVM_020842 | 2016 | 1 | 0.12190 | 8.20 |  |  |
| perdeu_valor | reserva | 25 | BR_CVM_025259 | 2023 | 2 | 0.11466 | 8.72 |  |  |
| perdeu_valor | reserva | 26 | BR_CVM_009342 | 2015 | 3 | 0.09792 | 10.21 |  |  |
| ganhou_validacao | titular | 1 | BR_CVM_026050 | 2023 | 4 | 0.07464 | 13.40 | 0.07555 | 1.05 |
| ganhou_validacao | titular | 2 | BR_CVM_011312 | 2016 | 5 | 0.05890 | 16.98 | 0.05842 | -0.62 |
| ganhou_validacao | titular | 3 | BR_CVM_018465 | 2019 | 8 | 0.03553 | 28.14 | 0.03599 | 0.77 |
| ganhou_validacao | titular | 4 | BR_CVM_013471 | 2020 | 2 | 0.08072 | 12.39 | 0.08180 | 1.14 |
| ganhou_validacao | titular | 5 | BR_CVM_019453 | 2023 | 5 | 0.07188 | 13.91 | 0.07104 | -0.99 |
| ganhou_validacao | titular | 6 | BR_CVM_025690 | 2022 | 3 | 0.07078 | 14.13 | 0.06967 | -1.28 |
| ganhou_validacao | titular | 7 | BR_CVM_002429 | 2024 | 5 | 0.07209 | 13.87 | 0.07054 | -1.82 |
| ganhou_validacao | titular | 8 | BR_CVM_004669 | 2021 | 5 | 0.06493 | 15.40 | 0.06607 | 1.43 |
| ganhou_validacao | titular | 9 | BR_CVM_026026 | 2022 | 4 | 0.07503 | 13.33 | 0.07585 | 0.94 |
| ganhou_validacao | titular | 10 | BR_CVM_002577 | 2020 | 1 | 0.08464 | 11.81 | 0.08484 | 0.19 |
| ganhou_validacao | titular | 11 | BR_CVM_019739 | 2013 | 13 | 0.05272 | 18.97 | 0.05321 | 0.70 |
| ganhou_validacao | titular | 12 | BR_CVM_022357 | 2016 | 7 | 0.06645 | 15.05 | 0.06606 | -0.49 |
| ganhou_validacao | titular | 13 | BR_CVM_008672 | 2020 | 4 | 0.07536 | 13.27 | 0.07352 | -2.08 |
| ganhou_validacao | titular | 14 | BR_CVM_016993 | 2020 | 6 | 0.06934 | 14.42 | 0.06938 | 0.05 |
| ganhou_validacao | titular | 15 | BR_CVM_006211 | 2022 | 6 | 0.06889 | 14.52 | 0.06886 | -0.04 |
| ganhou_validacao | reserva | 16 | BR_CVM_003069 | 2021 | 5 | 0.07210 | 13.87 |  |  |
| ganhou_validacao | reserva | 17 | BR_CVM_016306 | 2018 | 6 | 0.04692 | 21.31 |  |  |
| ganhou_validacao | reserva | 18 | BR_CVM_011592 | 2024 | 5 | 0.06540 | 15.29 |  |  |
| ganhou_validacao | reserva | 19 | BR_CVM_006343 | 2023 | 6 | 0.06919 | 14.45 |  |  |
| ganhou_validacao | reserva | 20 | BR_CVM_009393 | 2021 | 4 | 0.07487 | 13.36 |  |  |
| so_estimado | titular | 1 | BR_CVM_004081 | 2019 | 1 | 0.09522 | 10.50 | 0.09715 | 1.71 |
| so_estimado | titular | 2 | BR_CVM_020788 | 2012 | 9 | 0.06665 | 15.00 | 0.06736 | 0.90 |
| so_estimado | titular | 3 | BR_CVM_014109 | 2020 | 5 | 0.06993 | 14.30 | 0.06965 | -0.34 |
| so_estimado | titular | 4 | BR_CVM_022519 | 2021 | 13 | 0.05628 | 17.77 | 0.05624 | -0.05 |
| so_estimado | titular | 5 | BR_CVM_010456 | 2019 | 7 | 0.06376 | 15.68 | 0.06323 | -0.67 |
| so_estimado | titular | 6 | BR_CVM_021431 | 2022 | 13 | 0.05638 | 17.74 | 0.05608 | -0.41 |
| so_estimado | titular | 7 | BR_CVM_020060 | 2012 | 6 | 0.07614 | 13.13 | 0.07636 | 0.26 |
| so_estimado | titular | 8 | BR_CVM_004537 | 2013 | 1 | 0.01691 | 59.14 | 0.01690 | -0.02 |
| so_estimado | titular | 9 | BR_CVM_006700 | 2023 | 7 | 0.07301 | 13.70 | 0.07276 | -0.30 |
| so_estimado | titular | 10 | BR_CVM_023310 | 2018 | 3 | 0.08689 | 11.51 | 0.08687 | -0.02 |
| so_estimado | titular | 11 | BR_CVM_024716 | 2024 | 1 | 0.09472 | 10.56 | 0.09483 | 0.10 |
| so_estimado | titular | 12 | BR_CVM_016101 | 2013 | 5 | 0.06139 | 16.29 | 0.06170 | 0.40 |
| so_estimado | titular | 13 | BR_CVM_016292 | 2018 | 6 | 0.03960 | 25.25 | 0.04078 | 1.88 |
| so_estimado | titular | 14 | BR_CVM_019992 | 2020 | 5 | 0.07964 | 12.56 | 0.08143 | 2.05 |
| so_estimado | titular | 15 | BR_CVM_019836 | 2013 | 3 | 0.06060 | 16.50 | 0.06096 | 0.45 |
| so_estimado | reserva | 16 | BR_CVM_025984 | 2021 | 2 | 0.07071 | 14.14 |  |  |
| so_estimado | reserva | 17 | BR_CVM_023574 | 2022 | 2 | 0.01763 | 56.73 |  |  |
| so_estimado | reserva | 18 | BR_CVM_022187 | 2014 | 1 | 0.02817 | 35.50 |  |  |
| so_estimado | reserva | 19 | BR_CVM_020702 | 2013 | 2 | 0.06997 | 14.29 |  |  |
| so_estimado | reserva | 20 | BR_CVM_022799 | 2019 | 4 | 0.07356 | 13.60 |  |  |
| controle_validado | titular | 1 | BR_CVM_025569 | 2024 | 4 | 0.02198 | 45.49 | 0.02200 | 0.03 |
| controle_validado | titular | 2 | BR_CVM_017671 | 2016 | 11 | 0.01506 | 66.41 | 0.01485 | -0.53 |
| controle_validado | titular | 3 | BR_CVM_018627 | 2020 | 13 | 0.01984 | 50.41 | 0.01890 | -2.04 |
| controle_validado | titular | 4 | BR_CVM_014664 | 2020 | 12 | 0.02015 | 49.64 | 0.02000 | -0.32 |
| controle_validado | titular | 5 | BR_CVM_008575 | 2015 | 12 | 0.01663 | 60.14 | 0.01620 | -1.02 |
| controle_validado | titular | 6 | BR_CVM_017329 | 2012 | 13 | 0.01980 | 50.51 | 0.01988 | 0.18 |
| controle_validado | titular | 7 | BR_CVM_025763 | 2023 | 4 | 0.02194 | 45.58 | 0.02237 | 0.89 |
| controle_validado | titular | 8 | BR_CVM_011398 | 2020 | 8 | 0.02098 | 47.65 | 0.02171 | 1.59 |
| controle_validado | titular | 9 | BR_CVM_026077 | 2021 | 3 | 0.02205 | 45.35 | 0.02171 | -0.68 |
| controle_validado | titular | 10 | BR_CVM_025518 | 2021 | 4 | 0.02203 | 45.40 | 0.02194 | -0.18 |
| controle_validado | titular | 11 | BR_CVM_021636 | 2015 | 10 | 0.01436 | 69.64 | 0.01479 | 1.14 |
| controle_validado | titular | 12 | BR_CVM_019879 | 2019 | 13 | 0.01985 | 50.38 | 0.01971 | -0.31 |
| controle_validado | titular | 13 | BR_CVM_025747 | 2021 | 3 | 0.02231 | 44.83 | 0.02195 | -0.71 |
| controle_validado | titular | 14 | BR_CVM_020494 | 2015 | 9 | 0.02072 | 48.25 | 0.02103 | 0.67 |
| controle_validado | titular | 15 | BR_CVM_014443 | 2017 | 13 | 0.01993 | 50.19 | 0.02033 | 0.91 |
| controle_validado | titular | 16 | BR_CVM_021300 | 2013 | 5 | 0.01681 | 59.48 | 0.01677 | -0.10 |
| controle_validado | titular | 17 | BR_CVM_013366 | 2015 | 12 | 0.02016 | 49.59 | 0.02031 | 0.33 |
| controle_validado | titular | 18 | BR_CVM_007870 | 2015 | 13 | 0.01987 | 50.33 | 0.02016 | 0.65 |
| controle_validado | titular | 19 | BR_CVM_021946 | 2018 | 6 | 0.01667 | 59.98 | 0.01651 | -0.39 |
| controle_validado | titular | 20 | BR_CVM_018724 | 2021 | 13 | 0.01969 | 50.80 | 0.01977 | 0.19 |
| controle_validado | titular | 21 | BR_CVM_024112 | 2017 | 3 | 0.01300 | 76.93 | 0.01281 | -0.48 |
| controle_validado | titular | 22 | BR_CVM_020362 | 2012 | 11 | 0.01602 | 62.41 | 0.01535 | -1.63 |
| controle_validado | titular | 23 | BR_CVM_017892 | 2021 | 13 | 0.01992 | 50.21 | 0.02007 | 0.34 |
| controle_validado | titular | 24 | BR_CVM_021490 | 2019 | 6 | 0.01301 | 76.84 | 0.01295 | -0.17 |
| controle_validado | titular | 25 | BR_CVM_018350 | 2013 | 3 | 0.02214 | 45.17 | 0.02191 | -0.45 |
| controle_validado | reserva | 26 | BR_CVM_006815 | 2021 | 4 | 0.01893 | 52.83 |  |  |
| controle_validado | reserva | 27 | BR_CVM_020524 | 2023 | 6 | 0.00598 | 167.13 |  |  |
| controle_validado | reserva | 28 | BR_CVM_025453 | 2021 | 1 | 0.01496 | 66.84 |  |  |
| controle_validado | reserva | 29 | BR_CVM_004057 | 2014 | 3 | 0.02240 | 44.64 |  |  |
| controle_validado | reserva | 30 | BR_CVM_012572 | 2024 | 9 | 0.01371 | 72.96 |  |  |
| controle_validado | reserva | 31 | BR_CVM_025330 | 2024 | 4 | 0.02168 | 46.12 |  |  |
| controle_validado | reserva | 32 | BR_CVM_017450 | 2021 | 6 | 0.00762 | 131.31 |  |  |
| controle_validado | reserva | 33 | BR_CVM_002461 | 2020 | 10 | 0.01519 | 65.83 |  |  |
