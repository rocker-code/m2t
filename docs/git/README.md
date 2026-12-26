# Git no ambiente PHP do m2t

Use `m2t [--worktree <caminho>] git <subcomando> [args...]` para rodar Git
no checkout real com o runner do m2t. Você precisa de Git e Docker no host.
Não precisa de PHP no host nem de `m2t init`. A saída e o código de retorno
são os do Git.

Sem `--worktree`, o m2t usa o checkout do diretório atual. Com `--worktree`,
ele usa o checkout que contém o caminho indicado, inclusive se for uma
worktree vinculada. Os caminhos relativos passados ao Git partem do
subdiretório selecionado. Confira o destino antes de alterar o índice:

```sh
m2t --worktree ../minha-worktree git status --porcelain
m2t --worktree ../minha-worktree git diff
m2t --worktree ../minha-worktree git add -- 'arquivo com espaços.txt'
m2t --worktree ../minha-worktree git diff --cached
```

`git add` altera o índice real da worktree selecionada. `status`, `diff` e
`add` funcionam sem `composer.json` e não instalam dependências.

## Composer home

O m2t monta a pasta inteira `~/.composer` em somente leitura como
`COMPOSER_HOME`. Use o fluxo apenas em checkouts confiáveis: código do projeto
executado no runner pode ler o conteúdo montado. O cache gravável fica em
espaço gerenciado pelo m2t.

Para usar outra pasta, adicione `git.composer_home` ao `.m2t/config.json`
na raiz Git, mantendo os demais campos do projeto:

```json
{
  "version": 1,
  "git": {
    "composer_home": "~/.config/composer"
  }
}
```

Use um diretório existente e legível, em caminho absoluto ou iniciado por
`~/`, sem links simbólicos no caminho, sobreposição com outros mounts ou
expansão de variáveis de shell. Não use o HOME inteiro ou a pasta `.ssh`.
Se o m2t indicar que `git.composer_home` não está disponível, confira o
caminho e as permissões no host. O m2t não cria a pasta nem escolhe outra
automaticamente.

## Commit com os hooks do checkout

```sh
m2t --worktree ../minha-worktree git commit -m 'Descreva a mudança'
```

O Git usa os hooks existentes e o índice da worktree selecionada. Para um
projeto Composer, o m2t prepara o `vendor` usando o `composer.json` e
`composer.lock` do projeto e monta esse `vendor` para os hooks. O Composer
home global fornece configuração e autenticação; ele não substitui
nenhum desses dois arquivos. Se precisar baixar dependências, o preparador
do Composer usa um container separado, sem os arquivos SSH do push.
A busca começa na raiz e depois em `src`.
Para outro layout, configure `git.composer_dir` com um caminho relativo
à raiz do checkout, como `"backend/app"`.

O diretório configurado em `core.hooksPath` precisa estar no checkout ou
nos metadados Git montados. Se não estiver acessível, o commit para sem
alterar `HEAD`. Um hook que falha também bloqueia o commit; corrija o erro
indicado pelo hook antes de tentar novamente.

Use `-m` ou `-F` para fornecer a mensagem sem depender do editor do host.
Hooks que precisam de binários ou caminhos exclusivos do host, agentes
de assinatura do host ou executam outro `m2t` via Docker do host não são
compatíveis com esse ambiente.

## Push por SSH

```sh
m2t --worktree ../minha-worktree git push origin HEAD
```

Apenas o subcomando direto `push` recebe rede e os dois arquivos SSH do
host. O remoto precisa usar SSH, por exemplo `git@servidor:projeto.git`
ou `ssh://git@servidor:2222/projeto.git`. O m2t usa a chave escolhida e
verifica o servidor contra o `known_hosts` escolhido. Ambos são montados
em somente leitura. O hook `pre-push` roda antes da publicação; uma
reprovação impede a atualização do remoto.

Por padrão, o m2t usa `~/.ssh/id_rsa` e `~/.ssh/known_hosts`. Exemplo
com uma chave Ed25519, um `known_hosts` dedicado e um projeto Composer
em `src`:

```json
{
  "version": 1,
  "git": {
    "composer_home": "~/.config/composer",
    "composer_dir": "src",
    "ssh_identity": "~/.ssh/id_ed25519",
    "ssh_known_hosts": "~/.ssh/m2t_known_hosts"
  }
}
```

Use arquivos regulares, legíveis, com caminhos absolutos ou iniciados
por `~/`. A chave precisa estar autorizada no servidor e utilizável sem
prompt. `~/.ssh/config`, agentes SSH, senhas e proxies configurados no
host não são importados. Informe usuário, host e porta na URL quando
necessário. Se a verificação do servidor falhar, confirme a identidade
com o administrador e confira a entrada correspondente no `known_hosts`.
O m2t não aceita chaves de host desconhecidas nem atualiza `known_hosts`.
