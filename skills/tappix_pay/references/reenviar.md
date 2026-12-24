# /reenviar, /retomar, /regerar ou /segundavia

Serve para quando o cliente perdeu a mensagem, não pagou a tempo ou pediu o Pix de novo.

1. **Descubra a cobrança** pelo nome do cliente ou pelo número da última lista. Rode `orders` se precisar do `orderId`. Olhe em `pendente` e `vencido`. Se houver mais de uma possível, mostre as opções e pergunte.
2. **Rode `resend <orderId>`.** Ele consulta a Tappix e decide sozinho. O pedido do lojista já é a aprovação, porque cliente, produto e valor são os mesmos. Se ele quiser mudar algo, é outra cobrança: use `/receber`.

| `action` | O que aconteceu | O que fazer |
|---|---|---|
| `reenviada` | Faltam mais de 5 minutos para vencer | Envie o `customerMessage` e o `pixMessage`, iguais aos originais |
| `nova_cobranca` | Venceu ou faltavam 5 minutos ou menos | Envie os novos `customerMessage` e `pixMessage` e avise o lojista: "O Pix anterior venceu ou estava vencendo, então gerei outro com o mesmo valor." |
| `ja_paga` | O cliente já pagou | Não envie nada ao cliente. Avise o lojista e lembre do `/despachar` |
| `em_processamento` | O pagamento está sendo confirmado | Peça para esperar. Não gere outra cobrança |
| `problema` | Bloqueada, falhou ou foi devolvida | Oriente a falar com o suporte |
| `nao_gerada` | Não deu para criar a nova | Siga a tabela de `decision` em `cobranca.md`. Com `precisa_documento`, peça o CPF/CNPJ de novo, porque ele não fica guardado, e repita com `--document-stdin` |

3. **Entregue** como em `cobranca.md`: as duas mensagens separadas, sem mudar nada, e depois uma terceira só para o lojista.
4. Se o cliente for "não informado", pergunte ao lojista de quem é o pedido, só para ele saber a quem encaminhar. A mensagem já sai sem nome.
5. **Acompanhe** com a verificação de `pedidos.md`.
