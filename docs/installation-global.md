# Instalação global do m2t

A distribuição é por usuário Linux. Instala CLI, scripts, Compose e a skill própria
uma vez para todos os projetos; cada worktree mantém o isolamento já existente.
Os comandos estão disponíveis na `main`. O instalador exige uma imagem publicada
para a mesma revisão; se ela faltar, falha sem trocar a versão ativa.

A publicação de imagens ocorre somente em pushes de tags `v*`. O instalador
continua resolvendo o commit atual da `main`: se esse commit ainda não tiver
uma tag publicada com sucesso, a instalação/atualização não terá a imagem
`sha-<7 caracteres>` correspondente e falhará preservando a versão ativa.
O alias `latest` não substitui a verificação de revisão e digest do instalador.

## Pré-requisitos e acesso privado

Tenha Python 3, GitHub CLI (`gh`), curl, Bash, utilitários Linux/coreutils
(`readlink`, `flock`, `sha256sum`, `realpath`, `timeout`) e Docker com daemon e
plugin Compose funcionando. O instalador não instala esses programas ou agentes.

O repositório e a imagem são privados. Use seu acesso existente com
`gh auth login` e confira `gh auth status`. Para GHCR, configure suas credenciais
existentes com `docker login ghcr.io` e uma identidade autorizada a ler o pacote.
Não cole tokens em documentação, issues ou comandos compartilhados.
A autorização do conector GitHub no ChatGPT não autentica seu terminal.

## Instalar

```sh
curl -fsSL \
  -H "Authorization: Bearer $(gh auth token)" \
  -H 'Accept: application/vnd.github.raw+json' \
  'https://api.github.com/repos/rocker-code/m2t/contents/scripts/install.sh?ref=main' | sh
```

## Atualizar explicitamente

```sh
curl -fsSL \
  -H "Authorization: Bearer $(gh auth token)" \
  -H 'Accept: application/vnd.github.raw+json' \
  'https://api.github.com/repos/rocker-code/m2t/contents/scripts/update.sh?ref=main' | sh
```

Cada execução resolve `main` uma vez, verifica os blobs Git do instalador e de
todos os recursos da skill, baixa novamente a imagem `sha-<7 caracteres>` mesmo
se ela já existir e compara a label `org.opencontainers.image.revision` com o
commit completo. A imagem efetiva é fixada por digest GHCR imutável. O hash do
blob comprova consistência com a API HTTPS do GitHub, não uma assinatura externa.

A função shell completa evita executar uma definição truncada. Entretanto, sem
`pipefail` no shell chamador, uma falha do `curl` que entregue entrada vazia pode
retornar o status bem-sucedido do `sh`. Para conferir também o transporte no Bash,
execute `set -o pipefail` antes do comando. `curl -f` informa erros HTTP; recursos
negados, incompletos ou inválidos dentro do instalador fazem a instalação falhar.

## Arquivos e descoberta

| Destino | Conteúdo |
| --- | --- |
| `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/versions/` | Pacotes por commit e digest; versões antigas preservadas |
| `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/active` | Ponteiro atômico para a versão ativa |
| `$HOME/.local/bin/m2t` | Link estável para o CLI ativo |
| `${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills/m2t-integration-tests` | Skill global do OpenCode |
| `$HOME/.codex/skills/m2t-integration-tests` | Skill global do Codex |

Os diretórios XDG, quando definidos, devem ser absolutos. Se necessário, adicione
`export PATH="$HOME/.local/bin:$PATH"` ao ambiente do seu shell. O instalador
mostra o caminho absoluto utilizável e não altera arquivos de inicialização.
Abra uma sessão nova do OpenCode/Codex para descoberta da skill.

O instalador valida `m2t --help` antes da ativação, serializa instalações e só
troca `active` quando o pacote está completo. Uma execução já iniciada resolve
seus próprios recursos e continua usando a versão anterior. Projetos, hooks,
caches, registros de execução e skills de terceiros não são modificados.

`M2T_RUNNER_IMAGE` continua tendo prioridade em cada execução do CLI. Instalar
ou atualizar sempre valida a imagem padrão correspondente, sem salvar ou alterar
a variável do usuário. Um checkout de desenvolvimento continua construindo o
runner local a partir das fontes; o pacote instalado não contém `runner/`.

## Falhas, migração e recuperação

Se houver arquivo, diretório ou link de outra instalação em um destino, o processo
informa o caminho e para. Inspecione-o e mova/remova manualmente apenas a entrada
antiga desejada; execute o instalador novamente. Não remova diretórios inteiros
de skills. Falhas de download, publicação ou validação preservam `active`; links
criados durante uma ativação malsucedida são revertidos.

Atualizações não podam versões anteriores. Para retornar a uma versão existente,
identifique o diretório exato em `versions/` e, sem uma atualização concorrente,
substitua `active` por um link para `versions/<nome-exato>` usando um link
temporário seguido de `mv -T` no mesmo diretório. Retenha a versão atual para
processos em execução e não edite os arquivos de uma versão instalada. Repetir
a instalação valida o manifesto e os bytes antes de reutilizar um pacote.
Arquivos regulares regeneráveis `__pycache__/*.pyc` dentro dos diretórios oficiais
da skill são preservados e não impedem reutilização. Links simbólicos, alterações
em recursos oficiais e outros arquivos extras continuam sendo rejeitados.

## Evidências e limites

Os testes locais exercitam `sh`/`dash`, API e Docker simulados, HOME/XDG isolados,
concorrência, conflitos, falhas e `--help` do CLI real instalado. Não substituem
a instalação autenticada em uma máquina com Docker, o pull da imagem publicada
nem a descoberta em sessões reais dos agentes. Esses testes reais devem ser
registrados após publicação; não se presume sucesso a partir dos stubs.
