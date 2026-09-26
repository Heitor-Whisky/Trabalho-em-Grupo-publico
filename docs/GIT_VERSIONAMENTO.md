# Versionamento do projeto

O Git registra o código produtivo, testes, dependências declaradas, exemplos,
documentação e configurações selecionadas de reprodução. A consolidação de
26/09/2026 registra o estado existente após as rodadas de desenvolvimento;
não tenta atribuir retrospectivamente datas de commit às implementações.

## Dados preservados fora dos commits

Arquivos brutos, bases Parquet/CSV, planilhas de referência, painéis Excel,
respostas dos provedores, ambientes virtuais, caches e saídas temporárias
continuam preservados em disco. Estão excluídos da inclusão automática para
evitar adicionar dezenas de gigabytes e resultados transitórios ao histórico.
Essa exclusão não apaga arquivos nem constitui uma cópia de segurança deles.

Os manifestos dos painéis e o catálogo `ENTREGA_FINAL` identificam as entregas.
Receitas de execução, evidências externas em configuração e relatórios
selecionados podem ser incluídos explicitamente, mesmo sob `data/`.
Os hashes nos manifestos permitem conferir as entradas locais correspondentes.

Uma clonagem apenas do código permite instalar e utilizar o extrator genérico.
Para reproduzir a pesquisa congelada são necessários também seus arquivos
locais preservados e as configurações indicadas em cada relatório. Alguns
caminhos dessas receitas são próprios do ambiente original e precisam ser
relocalizados em outra máquina, mantendo os hashes das entradas.

## Verificação

```powershell
git status --short --branch
git log -5 --oneline
git fsck --full --no-dangling
git remote -v
```

Não há publicação implícita em um commit local. Um remoto só deve ser
configurado e receber dados mediante autorização. Não remover objetos soltos
ou executar limpeza destrutiva apenas para reduzir espaço: podem preservar
material de recuperação ainda não inventariado.
