> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

## Primeiro uso, passo a passo

Entre em qualquer pasta dentro da worktree e rode um teste focado. Os caminhos são **relativos ao
`src/` da worktree**, não à pasta atual:

```sh
cd ~/worktrees/minha-feature/src/app/code/Rancho/Club
m2t test app/code/Rancho/MenuSampleData/Test/Integration
```

Na primeira vez você verá algo assim (saída real, encurtada):

```text
m2t: pulling runner image ghcr.io/rocker-code/m2t-runner:main         # ou "building", na opção B
m2t: building vendor cache 53a705eec7f887e6 (composer install; this takes a few minutes)
  ... saída do Composer ...
m2t: vendor cache 53a705eec7f887e6 is ready
m2t: instance m2t-minha-feature-1a2b3c4d for /home/voce/worktrees/minha-feature
m2t: sandbox: none in this instance; PHPUnit performs a fresh sandbox installation
m2t: running PHPUnit with phpunit-rancho.xml.dist
PHPUnit 10.5.63 by Sebastian Bergmann and contributors.

..                                                                  2 / 2 (100%)

OK (2 tests, 6 assertions)
```

O que aconteceu, e quanto custa:

1. **Imagem do runner:** baixada ou construída uma única vez.
2. **Cache de vendor:** `composer install` num container temporário, cerca de 3 minutos. Só
   acontece uma vez por `composer.lock`. Outras worktrees com o mesmo lock reaproveitam o cache.
3. **Instância:** os quatro containers sobem e ficam saudáveis em menos de 1 minuto. Eles
   continuam rodando para as próximas execuções.
4. **Sandbox:** o Magento instala o sandbox de testes, em 1 a 2 minutos.
5. **Testes.**

**A segunda execução** na mesma worktree pula os passos 1 a 3: reaproveita os containers,
atualiza a cópia da worktree (menos de 1 segundo) e vai direto para o sandbox e os testes. No
teste acima, ela levou cerca de 1 min 45 s.

Quando terminar de trabalhar nessa worktree:

```sh
m2t down
```

