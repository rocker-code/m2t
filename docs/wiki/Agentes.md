## Uso com agentes

**Use primeiro o resumo.** Só um pedido explícito do usuário para o agente
acompanhar a execução autoriza `-f` ou `--follow`. Rodar testes ou implementar
o recurso não autoriza acompanhamento. Nunca preencha a espera com `tail -f`,
leituras repetidas, polling ou subprocessos de streaming. Não abra logs
completos após sucesso. O conteúdo pode conter segredos.

- **Diagnóstico pelo agente após falha:** `m2t logs <id> --tail 30`. Amplie
  o trecho só por necessidade concreta de diagnóstico. Preserve o código original.
- **Operador em outro terminal:** `m2t logs -f`. Ctrl+C encerra só o leitor.

Com a skill instalada (opção A), o agente sabe:

- quando usar o m2t em vez de `bin/test/integration` ou de uma stack compartilhada;
- como rodar testes focados e interpretar cada código de saída. Em especial, os códigos 64 a 78
  exigem verificar a etapa antes de concluir se o PHPUnit rodou;
- quando usar `m2t reset` (depois de interrupções ou de um sandbox quebrado);
- as regras: não criar `install-config-mysql.php` nem `vendor/` na worktree, não alterar o lock
  ou os testes para contornar o ambiente, e nunca manipular credenciais ou tokens.

Basta pedir naturalmente, por exemplo: *"rode os testes de integração do módulo de exemplo"* ou
*"rode o ExampleTest"*. Vários agentes, cada um na sua worktree, podem fazer isso ao mesmo
tempo.
