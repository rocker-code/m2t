## Imagem do runner e pipeline

O workflow `runner-image` do GitHub Actions roda em todo push e pull request:

1. ShellCheck em todos os scripts;
2. suítes bats do runner e do CLI;
3. smoke test da imagem: PHP 8.4, extensões, ferramentas, usuário sem privilégios, limite de
   memória;
4. confere que o template das instâncias não publica portas.

Em pushes na `main` e em tags `v*`, ele também **publica a imagem no GitHub Packages** do
repositório:

| Tag | Origem |
| --- | --- |
| `ghcr.io/rocker-code/m2t-runner:main` | último commit da `main` |
| `ghcr.io/rocker-code/m2t-runner:<versão>` e `:<maior>.<menor>` | tag `v<versão>` (ex.: `v1.2.0` gera `1.2.0` e `1.2`) |
| `ghcr.io/rocker-code/m2t-runner:sha-<sha curto>` | cada commit publicado |

Para fixar uma versão (recomendado em equipe, para todos compartilharem o mesmo cache de
vendor):

```sh
export M2T_RUNNER_IMAGE=ghcr.io/rocker-code/m2t-runner:1.0
```

A chave do cache de vendor inclui o ID da imagem, então **cada imagem nova significa um novo
build de vendor** para as entradas selecionadas. Manifest, inputs locais e reset
explícito também podem selecionar outra revisão; lock igual não basta. Tags móveis como `:main` não são atualizadas sozinhas:
rode `docker pull` quando quiser a versão nova.

Para publicar uma versão: `git tag v1.0.0 && git push origin v1.0.0`.
