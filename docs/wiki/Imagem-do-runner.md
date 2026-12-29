## Imagem do runner e pipeline

O workflow `runner-image` do GitHub Actions roda em pushes na `main`, tags `v*`,
pull requests e execuções manuais:

1. ShellCheck em todos os scripts;
2. suítes bats do runner e do CLI;
3. smoke test da imagem: PHP 8.4, extensões, ferramentas, usuário sem privilégios, limite de
   memória;
4. confere que o template das instâncias não publica portas.

**Ativação pendente**: resolva com o proprietário, em privado, qualquer
acesso independente de publicação. Exija revisor obrigatório sem bypass,
prove a leitura das regras e conclua o ensaio hospedado. A proteção de tags não impede a criação de
Releases em tags existentes. Contribua por fork e PR somente leitura.

Com autorização combinada ativa, somente pushes de novas tags protegidas
`v*` por admins iniciam a preparação das imagens. `build` cifra e envia as
imagens locais e o pacote com acesso de leitura ao GHCR. `prepare` recupera
os artefatos para qualificação e pode repetir os scans após corrigir a
baseline sem reconstruir as imagens.
O admin confere `summary` e cola o código exato na única aprovação de
`release`. A automação reconfirma os privilégios do iniciador, solicitante
da tentativa e revisor e verifica as fontes anônimas antes de enviar
qualquer imagem. Pushes na `main`, pull requests e execuções
manuais não publicam imagens.

| Tag de `ghcr.io/rocker-code/m2t-runner` | Quando é publicada |
| --- | --- |
| `:<versão>` e `:sha-<sha curto>` | Tags imutáveis de cada versão, inclusive pré-releases como `:1.3.0-rc.1` |
| `:<maior>.<menor>` e `:latest` | Aliases atualizados somente na promoção de uma versão estável verificada |

Na promoção de uma pré-release, o job `promote` não consulta nem altera os
aliases. Para uma versão estável, confere ambos antes de qualquer alteração
e recusa regressões ou digests conflitantes para a mesma versão.

Nos dois casos, o consumidor somente leitura instala o pacote por SHA-256 e
confere o teste de busca do Magento com o runner e o OpenSearch Minimum
por digest. Somente após essa prova a automação conclui a Release com
`m2t-<versão>.tar.gz` e `m2t-release.json`, preservando notas do draft.
Um canal mais novo congela os dois aliases e Latest. Retome desde
`summary` com os mesmos artefatos válidos, novo código e nova prova.
Consulte o
[guia de entrega](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md#entrega-ao-operador-de-release).

O instalador global usa **Latest** do GitHub Releases, reservado à versão
estável aprovada e independente de `:latest` do runner. A validação pública
permanece pendente. Para instalar uma pré-release com a CLI e as duas imagens,
informe a versão exata (ex.: `--version 1.3.0-rc.1`). Para substituir apenas
o runner em tempo de execução, use uma versão exata (exemplo):

```sh
export M2T_RUNNER_IMAGE=ghcr.io/rocker-code/m2t-runner:1.0.0
```

A chave do cache de vendor inclui o ID da imagem, então **cada imagem nova significa um novo
build de vendor** para as entradas selecionadas. Manifest, inputs locais e reset
explícito também podem selecionar outra revisão; lock igual não basta. Tags móveis como `:1.0` e `:latest` não são atualizadas sozinhas:
rode `docker pull` quando quiser a versão nova.
