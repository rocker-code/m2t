# Instruções para agentes

Este repositório desenvolve o `m2t`, ferramenta de testes de integração Magento 2; não é a aplicação Magento testada. Preserve as skills existentes do OpenSpec e a skill `skills/m2t-integration-tests/` ao alterar as integrações de agentes.

Arquivos ignorados pelo Git ainda podem ser acessíveis a agentes. Evite abrir ou incluir em contexto arquivos locais de credenciais, segredos e chaves, como `.env`, `auth.json` e chaves privadas; use exemplos com valores fictícios quando necessário. Evite também coletar caches e resultados gerados sem necessidade.

## Fluxo de desenvolvimento com IA

Para trabalho orientado por issues, use o AI Engineering Workflow instalado globalmente, conforme as instruções globais do OpenCode. Use as skills, protocolos, templates e scripts dessa instalação; não mantenha uma cópia do pacote neste repositório. Preserve as restrições do projeto, o escopo solicitado e o modo de merge escolhido pelo usuário. A instalação global não inicia execução de issues nem autoriza merge, release ou deploy por si só.

## Session Progress

For multi-step development tasks:
- Use the native task tracking tool.
- Update progress after each completed task.
- Report meaningful milestones and blockers.
- Keep progress updates concise.
- Never invent completion percentages or ETAs.
- Continue execution without waiting for confirmation.
