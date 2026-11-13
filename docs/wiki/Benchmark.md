> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

## Benchmark na pipeline

O workflow **M2T benchmark** (`.github/workflows/benchmark.yml`) roda manualmente em
**Actions → M2T benchmark → Run workflow**. Nesta etapa ele registra tempos; não reprova por
lentidão. O orçamento de desempenho será tratado na [issue #1](https://github.com/rocker-code/m2t/issues/1).

Configure no repositório M2T os secrets:

- `M2T_BENCHMARK_TOKEN`: token com leitura de conteúdo no repositório privado do Rancho,
  usado somente no checkout da aplicação de teste, sem persistir credenciais.
- `COMPOSER_AUTH` (secret do GitHub): preparado privadamente em `$HOME/.composer/auth.json` no job; o CLI lê somente o arquivo.

O Rancho é usado apenas como aplicação de teste. Sua pipeline não é alterada. Escolha a ref
em `fixture_ref`; os SHAs do M2T e da aplicação são registrados para reproduzir a medição.
Para comparar mudanças, use o mesmo SHA da aplicação e considere a variação do runner hospedado.

### OPcache no CLI

O workflow oferece a opção `opcache_cli`: **`0`** para referência e **`1`** para o experimento
(padrão). A imagem e o uso local também têm OPcache ativo por padrão. Para desligar:

```sh
M2T_OPCACHE_CLI=0 m2t test app/code/Rancho/Club/Test/Integration
```

O OPcache usa 256 MB, preserva comentários e mantém a validação de timestamps com
`revalidate_freq=0`. Arquivos recém-modificados recebem a proteção padrão de 2 segundos.
Os arquivos mutáveis `/**/etc/env.php` e `/**/etc/config.php`, inclusive no sandbox, são excluídos
do OPcache: o instalador os regrava durante a instalação e precisa ler a configuração atual.
JIT permanece desligado. Nenhum cache de bytecode em arquivo é compartilhado entre processos:
não se presume que o OPcache de um comando CLI sobreviva até o próximo. Alterar o modo pode
recriar somente o container runner via Compose; não muda a política de cleanup do Magento.

O benchmark verifica o modo **no próprio processo do PHPUnit**, após o bootstrap, e falha se
o modo real não corresponder ao solicitado. Isso valida o experimento, sem impor tempo máximo.
O resumo mostra o modo usado e os metadados registram os parâmetros efetivos do PHP.

Para comparar com a [referência inicial](https://github.com/rocker-code/m2t/actions/runs/40447989793),
use `fixture_ref = dd557d509e3059b342bc74ec3ef4d8c69f638d5d` e `opcache_cli = 1`.
A referência sem OPcache teve bootstrap de 29,912 s / 31,728 s e PHPUnit de 32,486 s / 34,061 s
(primeira / repetição). O custo total inicial inclui build/vendor e não isola o efeito do OPcache.
Para uma comparação controlada, rode também `opcache_cli = 0` na mesma versão nova do M2T e
mesmo SHA da aplicação; compare principalmente bootstrap e PHPUnit, com mais amostras se necessário.
Esses números vêm do cenário fixo de dois testes, não da suíte de negócio completa.

O cenário versionado em `tests/benchmark/EnvironmentTest.php` contém **dois testes de leitura**:
consulta aos módulos instalados no banco e resolução da configuração da aplicação. É uma
baseline de inicialização e infraestrutura, não um benchmark da suíte completa de negócio.

São feitas duas execuções na mesma instância:

1. **Primeira:** build da imagem, cache de vendor, serviços, snapshot e PHPUnit.
2. **Repetição:** mesmos containers e vendor, com novo snapshot. O `TESTS_CLEANUP` da aplicação
   é preservado: no Rancho, `enabled` ainda implica reinstalação do sandbox.

O resumo do GitHub compara o tempo total do comando e cada fase. Um wrapper usado apenas
no benchmark mede o bootstrap original do PHPUnit, incluindo limpeza, instalação quando
necessária e inicialização. Não é uma medição isolada da instalação. A soma dos tempos dos
casos vem do JUnit. Bootstrap e casos são partes do PHPUnit total e não devem ser somados a ele.

Os artefatos (30 dias) incluem TSV por fase, JUnit, logs, JSON das execuções, metadados e o resumo.
Metadados incluem imagem do runner, PHP/OPcache, configuração tmpfs do banco, CPU, RAM e
fotografias de consumo dos containers após cada execução; estas **não representam pico de memória**.
O job falha se a execução falhar, houver testes pulados/faltantes ou relatórios obrigatórios
estiverem ausentes. O timeout operacional do job não é um orçamento de desempenho do cenário.

Também é possível registrar fases localmente, sem Python no host:

```sh
m2t test --timings /tmp/m2t-phases.tsv --junit /tmp/m2t-tests.xml app/code/Rancho/Club/Test/Integration
```

O relógio shell é **civil, não monotônico**. Host e runner leem nanossegundos
completos (`date %N`) e truncam explicitamente para milissegundos, preservando
zeros fracionários (inclusive com uutils 0.12). Uma mudança real para trás mantém
o sinal negativo no TSV; leitura indisponível/malformada gera `invalid` e warning
genérico, sem expor a saída bruta. Ambos são rejeitados pelo benchmark, nunca
corrigidos para zero. O progresso mostra `duration unavailable` sem mudar o
resultado funcional. Saltos positivos de relógio continuam possíveis; a correção
não certifica medições antigas nem cria uma baseline ou limite de desempenho.

UTC mantém `.mmmZ` e os schemas run/batch v1. Falha de relógio na telemetria de
um run apenas avisa e não publica valores fabricados; o status do comando segue
autoritativo. Queries falham com 1 quando não podem obter a observação exigida.
Um batch exige evidência: falha inicial não inicia filhos; falha de finalização
não publica nova conclusão passada e retorna 69 se não houver erro anterior,
preservando erro de filho e interrupção aplicável. Evidência anterior permanece
retida, não é promovida a uma conclusão nova verificada.

`--timings` grava TSV (`phase`, `seconds`, `exit_code`) com as fases concluídas. Em falhas de
preparação, o arquivo pode ser parcial. `runner_wall` engloba as fases internas do runner;
estas linhas se sobrepõem e não devem ser somadas. A opção não altera cleanup, isolamento,
argumentos de testes ou código de saída do PHPUnit. Fora do cenário de benchmark não há wrapper
de bootstrap: o TSV local mostra o tempo total do PHPUnit, sem separar sua inicialização.
