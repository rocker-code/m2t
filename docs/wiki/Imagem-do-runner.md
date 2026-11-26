## Imagem do runner e pipeline

O workflow `runner-image` do GitHub Actions roda em pushes na `main`, tags `v*`,
pull requests e execuções manuais:

1. ShellCheck em todos os scripts;
2. suítes bats do runner e do CLI;
3. smoke test da imagem: PHP 8.4, extensões, ferramentas, usuário sem privilégios, limite de
   memória;
4. confere que o template das instâncias não publica portas.

Somente pushes de tags `v*`, depois dos testes aprovados, **publicam a imagem no
GitHub Packages** do repositório. Pushes na `main`, pull requests e execuções
manuais não publicam imagens:

| Tag | Origem |
| --- | --- |
| `ghcr.io/rocker-code/m2t-runner:<versão>` e `:<maior>.<menor>` | tag `v<versão>` (ex.: `v1.2.0` gera `1.2.0` e `1.2`) |
| `ghcr.io/rocker-code/m2t-runner:sha-<sha curto>` | cada commit publicado |
| `ghcr.io/rocker-code/m2t-runner:latest` | última publicação bem-sucedida por tag, inclusive pré-release |

`latest` acompanha a publicação mais recente, não uma comparação de versões.
Publicar uma tag antiga ou uma pré-release também move esse alias. Imagens
anteriores com `:main` não são removidas, mas deixam de ser atualizadas.

O instalador global baixa `latest`, seleciona CLI e skill pelo commit declarado
na imagem e salva seu digest imutável. Assim, atualizar o pacote não depende de
uma imagem para commits ainda não lançados da `main`.

Para fixar uma versão (recomendado em equipe, para todos compartilharem o mesmo cache de
vendor):

```sh
export M2T_RUNNER_IMAGE=ghcr.io/rocker-code/m2t-runner:1.0
```

A chave do cache de vendor inclui o ID da imagem, então **cada imagem nova significa um novo
build de vendor** para as entradas selecionadas. Manifest, inputs locais e reset
explícito também podem selecionar outra revisão; lock igual não basta. Tags móveis como `:latest` não são atualizadas sozinhas:
rode `docker pull` quando quiser a versão nova.

Para publicar uma versão: `git tag v1.0.0 && git push origin v1.0.0`.
