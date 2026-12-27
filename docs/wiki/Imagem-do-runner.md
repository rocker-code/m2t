## Imagem do runner e pipeline

O workflow `runner-image` do GitHub Actions roda em pushes na `main`, tags `v*`,
pull requests e execuções manuais:

1. ShellCheck em todos os scripts;
2. suítes bats do runner e do CLI;
3. smoke test da imagem: PHP 8.4, extensões, ferramentas, usuário sem privilégios, limite de
   memória;
4. confere que o template das instâncias não publica portas;
5. em pull requests (inclusive de forks) e pushes na `main`, executa o Trivy.

### Segurança em pull requests e na main

Para proteção de branch, o nome do check é **`test`** no workflow `runner-image`.
O Trivy examina o checkout e reutiliza `m2t-runner:dev` e `m2t-opensearch:ci`
do próprio job. Vulnerabilidades e segredos nos três alvos e configurações
inseguras na infraestrutura do checkout (incluindo Dockerfiles) bloqueiam o
check. Isso inclui achados antigos, sem correção ou sem severidade, LOW e
UNKNOWN. Licenças geram avisos, mesmo quando há uma exceção correspondente.
Falhas de coleta, relatórios inválidos ou ausentes e política inválida bloqueiam.
Consulte o resumo do Actions para contagens, exemplos e vencimentos. Investigue
localmente em ambiente privado; não publique relatórios nem trechos de segredos.

Proponha exceções temporárias em PR somente no `.trivyignore.yaml` da raiz.
Cada `statement` deve explicar por que o risco específico é aceitável até
`expired_at` (formato `YYYY-MM-DD`, vence às 00:00 UTC desse dia). Revise a
justificativa e o prazo, corrija a causa e remova a entrada. Uma entrada
inválida ou vencida, inclusive de licença, invalida o arquivo inteiro.
Não use curingas, diretivas de supressão no código ou outros arquivos de ignore.
Exemplo fictício:

```yaml
vulnerabilities:
  - id: CVE-2000-1234
    target: checkout
    package: example/demo
    paths: [fixtures/composer.lock]
    statement: A dependência só integra uma fixture sem execução e será removida na próxima atualização.
    expired_at: 2027-01-15
```

O helper do M2T acrescenta `target` (`checkout`, `runner` ou `search`) e
`package` ao formato do Trivy. A comparação é literal, por categoria, ID e
alvo. Em `vulnerabilities`, informe o pacote e, quando aplicável, o `PkgPath`
ou caminho do arquivo de dependências. Em `secrets` e `misconfigurations`,
informe o arquivo em `paths` (um único caminho). Em `licenses`, use o nome
completo da licença e todos os campos presentes de pacote e arquivo.
Para executar `scripts/trivy_ci.py` localmente, use Python 3 com PyYAML,
Docker com as imagens locais já disponíveis e `GITHUB_STEP_SUMMARY` apontando
para um arquivo privado fora do checkout.

### Publicação por tag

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
