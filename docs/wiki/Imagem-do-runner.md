## Imagem do runner e pipeline

O workflow `runner-image` do GitHub Actions roda em pushes na `main`, tags `v*`,
pull requests e execuções manuais:

1. ShellCheck em todos os scripts;
2. suítes bats do runner e do CLI;
3. smoke test da imagem: PHP 8.4, extensões, ferramentas, usuário sem privilégios, limite de
   memória;
4. confere que o template das instâncias não publica portas.

Somente pushes de tags `v*` iniciam a preparação das imagens. O job `prepare`
verifica e cifra as imagens locais e o pacote com acesso de leitura ao GHCR.
O job `publish` exige os scans e a aprovação de composição do candidato exato
antes de enviar qualquer imagem. Pushes na `main`, pull requests e execuções
manuais não publicam imagens:

| Tag | Origem |
| --- | --- |
| `ghcr.io/rocker-code/m2t-runner:<versão>` e `:<maior>.<menor>` | tag `v<versão>` (ex.: `v1.2.0` gera `1.2.0` e `1.2`) |
| `ghcr.io/rocker-code/m2t-runner:sha-<sha curto>` | cada commit publicado |
| `ghcr.io/rocker-code/m2t-runner:latest` | última promoção permitida, inclusive pré-release |

O job de promoção recusa regressões de versão nos dois aliases. O canal global
usa **Latest** do GitHub Releases, reservado à versão estável aprovada,
independentemente de `latest` do runner. A validação pública permanece pendente.

O consumidor somente leitura instala o pacote por SHA-256 e confere o teste
Magento de busca com as duas imagens por digest. A promoção exige recibo,
scans e revisão de composição (`M2T_COMPOSITION_REVIEW`). O operador recebe
apenas `m2t-<versão>.tar.gz` e `m2t-release.json` no artefato `operator-handoff`.
A publicação da release exige autorização separada. Consulte o
[guia de entrega](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md#entrega-ao-operador-de-release).

No pacote global, prefira `--version` na instalação para manter o par de imagens
e a CLI da mesma release. Para substituir apenas o runner em tempo de execução,
use uma versão exata (exemplo):

```sh
export M2T_RUNNER_IMAGE=ghcr.io/rocker-code/m2t-runner:1.0.0
```

A chave do cache de vendor inclui o ID da imagem, então **cada imagem nova significa um novo
build de vendor** para as entradas selecionadas. Manifest, inputs locais e reset
explícito também podem selecionar outra revisão; lock igual não basta. Tags móveis como `:1.0` e `:latest` não são atualizadas sozinhas:
rode `docker pull` quando quiser a versão nova.
