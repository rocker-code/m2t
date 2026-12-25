## Códigos de saída

| Código | Significado | O que fazer |
| --- | --- | --- |
| 0 | testes passaram (PHPUnit) | nada |
| 1 | testes falharam (PHPUnit) | ler a falha e corrigir |
| 2 | erro ou exceção do PHPUnit | ler a saída; geralmente é erro no teste ou no bootstrap |
| 64 | argumentos inválidos (inclusive caminho que não existe) | conferir os caminhos relativos a `magento_root` |
| 65 | não é uma worktree Magento | entrar na worktree ou usar `--worktree` |
| 69 | serviço não ficou saudável (ou Docker caiu durante readiness) | ler estado, healthcheck, logs redigidos, causa e ações tentadas; a recuperação conhecida do cookie AMQP já foi tentada uma vez |
| 70 | falha no build do vendor (inclusive falta de credenciais) | configurar credenciais ou inspecionar o log privado indicado, se disponível |
| 73 | instância ocupada (`--no-wait`) | esperar ou rodar sem `--no-wait` |
| 76 | o lock exige PHP ou extensão que o runner não tem | atualizar `runner/Dockerfile` |
| 78 | erro de configuração: Docker ou Compose ausente, daemon inacessível, imagem não baixa, variável inválida | ver a mensagem |
| 130 | interrompido (Ctrl-C) | nada; a próxima execução começa limpa |

Em `gc selected`, 64 rejeita todo o pedido antes da descoberta. 0 indica
que todos os alvos foram avaliados sem pendências, inclusive na prévia. 73
indica apenas ocupação (`busy` ou `active`); 78 tem precedência se algum alvo
falhou ou falta comprovação. Consulte cada `status` e `reason` antes de repetir.
