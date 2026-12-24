# Como contribuir

1. Abra uma issue antes de mudanças grandes.
2. Crie uma branch a partir da `main` (de fora do time, em um fork):
   - `feat/nome-curto` para algo novo;
   - `fix/nome-curto` para correção.
3. Abra um PR para `main`. Ninguém envia direto para `main`.
4. Rode os testes e o `tools/check_repo.py`.
5. Todo PR passa por revisão de um mantenedor.

Aqui, **texto é código**: o que está em `skills/` é executado por agentes que movimentam dinheiro. Por isso não aceitamos comentários HTML em Markdown, caracteres invisíveis, dependências externas (pip, npm, actions sem hash fixo) nem domínios novos sem justificativa.

Ao contribuir, você licencia sua contribuição sob a Apache 2.0.
