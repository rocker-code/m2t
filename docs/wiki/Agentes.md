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

## Espera e retomada de uma execução

- Mantenha no contexto da tarefa o ID da execução e o próximo evento esperado.
  Enquanto ela estiver sabidamente ativa, aguarde a notificação nativa de
  conclusão do executor ou avance em trabalho independente. Em retomadas
  automáticas, continue a mesma espera com o mesmo ID. Silêncio por si só não
  indica travamento. Não repita a investigação, não sonde o histórico, o
  status, processos ou systemd, não envie mensagens só com contadores e não
  relance os testes.
- Se o executor não puder notificar a conclusão, use uma única espera
  limitada que ele suporte, como uma espera em primeiro plano com timeout.
  Se não houver essa opção, informe a limitação e mantenha o resultado em
  aberto. Não use ciclos de `sleep` nem novas chamadas ao modelo só para
  consultar progresso.
- Faça uma consulta pontual pelo mesmo ID quando o usuário pedir status,
  uma retomada tiver resultado desconhecido, a execução falhar ou houver
  indício concreto de travamento. Se a execução ainda estiver ativa, volte
  a aguardar.
- Ao concluir, confirme o estado final, o código de saída original e a
  integridade aplicável àquele ID antes de relatar sucesso. Veja
  [Histórico de execuções](Historico-de-execucoes.md) para os comandos de
  integração individual, GraphQL e lotes de integração, além dos recibos de
  `unit` e `exec`.

## Encerramento assíncrono

Guarde a raiz original e os IDs dos resumos de `exec` descartável durante
a tarefa. Inclua o último `run-…` de integração individual com sucesso apenas
se houver pedido de parar a busca. Após a entrega confirmada, envie a seleção
fixa e as ações a um subagente de encerramento. Se a lista estiver vazia,
não o acione. A fila principal pode avançar sem esperar.

O subagente usa [gc selected](Comandos.md#limpeza-seletiva-depois-da-entrega)
com `--worktree`, `--dry-run --json` e depois `--yes --json` somente para
ações elegíveis e autorizadas. Registre no encerramento o código de saída,
`id`, `action`, `status` e `reason` por alvo, inclusive recusas da prévia.
Uma resposta ausente, falha ou preservação fica pendente, separada do resultado
da entrega. Após diagnóstico, repita os mesmos IDs. Nunca escolha um ID mais
novo, faça limpeza geral, manipule Docker ou remova o checkout.
