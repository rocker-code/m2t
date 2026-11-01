# Instruções para agentes

Este repositório desenvolve o `m2t`, ferramenta de testes de integração Magento 2; não é a aplicação Magento testada. Preserve as skills existentes do OpenSpec e a skill `skills/m2t-integration-tests/` ao alterar as integrações de agentes.

## Fluxo de desenvolvimento com IA

Para trabalho orientado por issues, use as skills do AI Engineering Workflow instaladas em `.agents/skills/`. Antes de executar esse fluxo, leia `.ai-workflow/protocol/AI_WORKFLOW.md`, `.ai-workflow/protocol/GITHUB_CONVENTIONS.md`, `.ai-workflow/protocol/REVIEW_POLICY.md` e `.ai-workflow/protocol/TEST_STRATEGY.md`. Para mudanças em CI ou desempenho de testes, leia também `.ai-workflow/protocol/CI_PERFORMANCE.md`.

Use `.ai-workflow/templates/` para os formatos compartilhados. Atualize as evidências do GitHub com `.ai-workflow/scripts/issue-context`, `.ai-workflow/scripts/pr-context` e `.ai-workflow/scripts/workflow-status` quando aplicável. Preserve as restrições do projeto, o escopo solicitado e o modo de merge escolhido pelo usuário. A instalação do workflow não inicia execução de issues nem autoriza merge, release ou deploy por si só.
