> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

## Códigos de saída

| Código | Significado | O que fazer |
| --- | --- | --- |
| 0 | testes passaram (PHPUnit) | nada |
| 1 | testes falharam (PHPUnit) | ler a falha e corrigir |
| 2 | erro ou exceção do PHPUnit | ler a saída; geralmente é erro no teste ou no bootstrap |
| 64 | argumentos inválidos (inclusive caminho que não existe) | conferir se os caminhos são relativos a `src/` |
| 65 | não é uma worktree Magento | entrar na worktree ou usar `--worktree` |
| 69 | serviço não ficou saudável (ou Docker caiu durante readiness) | ler estado, healthcheck, logs redigidos, causa e ações tentadas; a recuperação conhecida do cookie AMQP já foi tentada uma vez |
| 70 | falha no build do vendor (inclusive falta de credenciais) | configurar credenciais ou ler a saída do Composer |
| 73 | instância ocupada (`--no-wait`) | esperar ou rodar sem `--no-wait` |
| 76 | o lock exige PHP ou extensão que o runner não tem | atualizar `runner/Dockerfile` |
| 78 | erro de configuração: Docker ou Compose ausente, daemon inacessível, imagem não baixa, variável inválida | ver a mensagem |
| 130 | interrompido (Ctrl-C) | nada; a próxima execução começa limpa |

