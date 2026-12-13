# Revisão independente do desenho da amostra (etapa 6a, EBITDA divulgado)

29/11/2026. Revisão só de leitura. Li `1_amostra.py`, `amostra.csv`, `populacao_por_estrato.csv`, `documentos_candidatos.csv`, `ferramentas/NOTA.md`, `ferramentas/FORMATO_COLETA.md` e `ferramentas/medir_erro.py`. Para medir anos, setores e companhias, li também `data/live/bloco8_3/painel_fundamentos.parquet` e `data/live/bases/viva_20261125_auditoria/base_principal.parquet`. **Não abri nenhum documento da CVM, PDF de `fontes/`, `respostas_html/` nem `piloto_contagens/`.** Não alterei nenhum arquivo.

O arquivo `analytical_wide.parquet` da rodada `vivo_ebitda_dfc2` fica em `C:/motor_execucoes`, fora da pasta a que tenho acesso. Por isso não pude refazer os estratos da população inteira. Onde precisei deles, usei o nível do bloco8_3 como aproximação e digo isso.

## Veredito

**Aprovado com condições.** O sorteio foi feito antes da coleta, com semente fixa, a regra de escolha do documento não olha valores e a substituição é ordenada. Isso está certo. Mas três pontos impedem dizer hoje que o resultado mede "o erro por nível sem viés":

1. **A regra "uma companhia por amostra" muda as probabilidades de seleção, e o estrato de controle é sorteado por último.** Há sinal de que o controle ficou com companhias "mais limpas" do que a população dele (item 1).
2. **Não há pesos.** O medidor só dá resultados por estrato e um total que ele mesmo chama de não ponderado. "Erro por nível" junta estratos com frações de amostragem até 10 vezes diferentes (item 2).
3. **A população de inferência é a base de estudo, não o painel**, e o erro medido é o das companhias que divulgam EBITDA (itens 3 e 5).

Nenhum dos três exige novo sorteio se forem resolvidos como abaixo. O item 1 tem uma alternativa que exige: decidir antes de abrir o primeiro documento.

## 1. Uma companhia por amostra e ordem dos estratos

**Como funciona.** O script embaralha as 3.971 linhas com a semente 20261129, põe a base de estudo na frente e percorre os estratos do menor para o maior: `vazio_outras_causas` (120 linhas), `vazio_dva_difere_dfc` (256), `perdeu_valor` (338), `ganhou_validacao` (343), `so_estimado` (394) e, por último, `controle_validado` (2.520). Uma companhia já escolhida em qualquer estrato não pode entrar em outro.

**Por que isso importa.** Uma companhia que tem um exercício com problema (DVA diferente da DFC, valor perdido etc.) tem boa chance de ser tirada nos estratos pequenos. Ela então não pode mais entrar no controle. O controle fica com companhias que não têm exercício problemático, e o erro delas tende a ser menor. O efeito é otimismo no estrato que serve de referência.

**O que medi (aproximação pelo bloco8_3).** Nos 1.661 exercícios validados da base de estudo, 846 (51%) são de companhias com algum outro exercício não validado. Entre os 25 titulares do controle, são 8 (32%). Se o controle fosse sorteado sem a restrição, a chance de vir 8 ou menos seria de 4,4%. Não é prova: o estrato real usa a rodada dfc2, que não pude ler. Mas o mecanismo existe e o sinal vai na direção esperada.

A mesma regra faz cada companhia valer no máximo um exercício. Os titulares são de companhias com mediana de 12 anos na base, contra 7 na população. Uma companhia com 13 exercícios num estrato tem muito menos que 13 vezes a chance de uma com um exercício. O erro por linha fica, então, mais perto de um erro "por companhia" do que da média das linhas.

**O que fazer (escolha uma, antes da coleta):**

- **(a) Manter a amostra e calcular as probabilidades de inclusão.** O algoritmo é determinístico dada a sequência aleatória. Rodar o mesmo `1_amostra.py` com 10.000 sementes e contar quantas vezes cada linha sai titular dá a probabilidade de inclusão de cada linha da população. O peso de cada titular é o inverso dela. Isso corrige os dois efeitos acima, não exige reabrir nada e pode ser feito antes da coleta (não usa valor divulgado). **É a minha recomendação.**
- (b) Refazer o sorteio sem a restrição entre estratos (uma companhia por estrato, não por amostra) ou sortear o controle primeiro. Isso exige descartar o sorteio atual, o que só é aceitável porque nenhum documento titular foi lido. As reservas já usadas no piloto teriam de ser registradas.

Em qualquer caso, rode a medida também com a restrição de "companhias distintas" anotada no relatório, para o leitor saber que a unidade é companhia-exercício com no máximo um exercício por companhia.

## 2. Pesos e erro por nível

Os estratos são transições entre duas rodadas, não níveis. O nível de cada estrato:

| Estrato | População (base) | Titulares | Fração | Nível na dfc2 | Nível no bloco8_3 (titulares) |
|---|---:|---:|---:|---|---|
| controle_validado | 1.559 | 25 | 1,6% | validado | 25 validados |
| ganhou_validacao | 242 | 15 | 6,2% | validado | 10 estimados, 5 vazios |
| perdeu_valor | 221 | 20 | 9,0% | vazio | 12 estimados, 8 validados |
| so_estimado | 239 | 15 | 6,3% | estimado | 11 estimados, 4 vazios |
| vazio_dva_difere_dfc | 164 | 20 | 12,2% | vazio | 20 vazios |
| vazio_outras_causas | 91 | 5 | 5,5% | vazio | 5 vazios |

Consequências:

- **"Validado" na dfc2** junta controle (peso 62 por titular) e ganhou (peso 16). Sem peso, o ganhou responde por 37,5% da média; na população, por 13%.
- **"Validado" no bloco8_3** junta o controle e 8 titulares de `perdeu_valor`, que têm peso 11 cada. Sem peso, o perdeu responde por 24% da média; na população, por cerca de 8%.
- O `TODOS_NAO_PONDERADO` do medidor não deve aparecer em nenhum texto como erro da base.

**O que fazer:** acrescentar ao `medir_erro.py` um resumo por nível e rodada com peso igual ao inverso da probabilidade de inclusão (item 1a) ou, no mínimo, N_h/n_h por estrato, usando a população da base. O total e os percentis ponderados vêm daí. Isso não toca em valor e pode ser escrito e testado no sintético antes da coleta. As reservas que substituem herdam o peso do titular.

## 3. População de inferência

Todos os 133 sorteados são da base de estudo (`na_base` = True). Isso decorre da ordenação (base primeiro) e de cada estrato ter linhas da base em número maior que a cota. As 1.455 linhas do painel fora da base nunca podem ser sorteadas. Está certo se o objetivo é a base, mas o relatório deve dizer "erro na base de estudo" e usar a população da base (2.517 linhas) nos pesos, não a do painel (3.972).

## 4. Cobertura de anos e setores

**Anos.** Nenhum titular de 2014 (171 exercícios na base). 2016 tem 3. O resto vai de 6 a 12. Para a média geral, isso não é viés: é acaso do sorteio. Mas não permite medir o erro por ano nem separar Instrução 527 e Resolução 156 com alguma precisão (2022 a 2024 têm 25 titulares). Se o erro por período normativo for uma pergunta, ela precisa de sorteio próprio.

**Setores** (macrossetor da base, titulares contra população da base): Consumo 29% contra 26%, Commodities 17% contra 17%, Utilidades 16% contra 13%, Indústria e transporte 15% contra 16%, Construção e imobiliário 10% contra 15%, Tecnologia e telecom 10% contra 7%, Saúde e educação 3% contra 6%, holdings sem setor 0 contra 0,4%. Diferenças compatíveis com o acaso para n = 100. Sem estratificação por setor, nenhum resultado por setor terá precisão.

## 5. Companhias financeiras e holdings

A base de estudo não tem bancos nem seguradoras: as 545 linhas sem setor são todas de fora da base e nenhuma foi sorteada. Correto.

Duas holdings merecem atenção, sem mudança de regra: **Bradespar** (controle, macrossetor Commodities) tem resultado formado quase todo por equivalência patrimonial, e o EBITDA dela, se divulgado, mede pouca coisa operacional; e **Embpar** (`vazio_outras_causas`) é de setor "sem setor principal" em parte do período. A regra igual para todas é: ficam na amostra, e o relatório mostra o resultado com e sem as companhias cujo setor na CVM é "Emp. Adm. Part." (15 dos 133 sorteados). Não sugiro tirar ninguém depois do sorteio.

## 6. Tamanho

Com 20 casos por estrato, uma parcela de 50% (por exemplo, "erro até 1%") tem intervalo de 95% de mais ou menos 22 pontos. No nível validado da dfc2 (40 titulares, efetivo menor depois dos pesos) é de mais ou menos 15 a 20 pontos. `vazio_outras_causas`, com 5, só dá casos.

Isso basta para achar erro grosseiro de nível (por exemplo, a DFC sistematicamente acima do divulgado) e para comparar DVA e DFC nos mesmos casos (`_pareado`). Não basta para calibrar um limite fino nem para dizer que o erro "é menor que 1%" em mais de 90% das linhas. O relatório deve trazer intervalos, de preferência por bootstrap dentro do estrato com os pesos.

## 7. Reservas e faltas

As reservas são n/3 (no mínimo 3) por estrato, na ordem do sorteio, e a substituição é por ordem. Bem desenhado. Dois cuidados:

- **Falta que depende do erro.** Empresas que não divulgam EBITDA (em geral as menores, ou as com resultado ruim) são substituídas por quem divulga. O erro medido é o das que divulgam. O `FORMATO_COLETA.md` já diz isso; o relatório deve mostrar a taxa de falta dos titulares por estrato ao lado de cada erro, e o peso da reserva continua o do titular.
- **Reservas podem acabar.** Com 3 reservas para 5 a 20 titulares, uma taxa de não divulgação de 30% num estrato esgota as reservas. Combine antes o que acontece: a vaga fica como `falta_sem_reserva` (já previsto) e **não** se sorteia reserva nova depois de ver resultados.

O piloto do localizador foi feito com 16 PDFs de reservas. Isso não quebra a cegueira (não houve comparação com valores calculados), mas registre na nota que essas reservas tiveram as linhas contadas antes da coleta.

## 8. Reprodutibilidade

- O sorteio depende da ordem das linhas depois dos `merge`, porque `rng.random(len(a))` é atribuído nessa ordem. Ele só se repete com os mesmos três arquivos de entrada. Um deles (`C:/motor_execucoes/vivo_ebitda_dfc2/...`) está fora do repositório e da pasta do projeto. Grave o sha256 dos três insumos e a versão do pandas e do numpy junto da amostra.
- Os estratos usam a rodada `vivo_ebitda_dfc2`, que não foi publicada. Se a regra da DFC mudar antes da publicação, os estratos ficam presos a esta rodada. O medidor já compara as duas rodadas; mantenha isso.
- Uma linha do estrato `fora` (na base) ficou de fora sem motivo escrito. Anote o motivo.
- O limite de 1% que define `vazio_dva_difere_dfc` é escolha de projeto; registre que foi fixado antes da coleta.

## O que precisa mudar antes da primeira leitura de titular

1. Decidir entre 1a (calcular probabilidades de inclusão por simulação do próprio script, recomendado) e 1b (novo sorteio sem restrição entre estratos).
2. Acrescentar ao medidor o resumo ponderado por nível e rodada, com a população da base de estudo.
3. Gravar o sha256 dos insumos do sorteio e o motivo da linha `fora`.
4. Registrar no relatório: população = base de estudo; unidade = companhia-exercício, no máximo um por companhia; erro condicionado à divulgação; intervalos de confiança; resultado com e sem holdings.

Pontos que não mudam o desenho, mas o relatório deve dizer: falta de 2014, precisão insuficiente para resultados por ano, setor ou norma, e o estrato `vazio_outras_causas` só ilustrativo.
