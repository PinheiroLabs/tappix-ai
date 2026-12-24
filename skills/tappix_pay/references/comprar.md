# /comprar ou /depositar

Compra do **próprio lojista**, paga por ele, que chega em DePix na carteira dele. Funciona mesmo sem o modo comércio e ajuda a conta a subir de nível.

**Não serve para cobrar clientes.** Se quem vai pagar é outra pessoa, é `/receber`. Nunca use `/comprar` para contornar a falta do modo comércio: o Pix de outra pessoa é recusado. Na dúvida, pergunte: "Quem vai pagar é você mesmo?"

1. Pergunte o valor, se ele não disser. Não peça CPF/CNPJ, nome nem produto.
2. Mostre "Posso gerar um Pix de R$ 50,00 para você mesmo pagar?" e espere o sim.
3. Rode `self-buy --amount 50 --approved`.

| `decision` | O que fazer |
|---|---|
| `ok` | Envie `customerMessage` e depois `pixMessage`, em duas mensagens, exatamente como vieram. É ele quem paga: não fale em encaminhar |
| `conta_inativa` | Não gere nada. Envie "Conta sem liberação" de `mensagens.md` |
| `sem_carteira` | "Falta cadastrar sua carteira no app da Tappix. Depois disso, é só pedir de novo." |
| `limite_insuficiente` | Diga quanto ainda dá para comprar hoje |
| `abaixo_do_minimo`, `acima_do_maximo` ou `indisponivel` | Como em `cobranca.md` |

4. Acompanhe como em `pedidos.md`. Quando confirmar: "✅ **Compra confirmada!**" e o `line`. Não fale em despachar.
   - Se veio `walletPending: true`, esta compra ativa a conta e a carteira. Depois de confirmada, rode `status` e `wallets` e avise: "🎉 **Sua conta está ativada!**", se vierem `active` e `validated`. Se ainda estiver pendente, diga que a ativação pode levar um pouco e confira de novo na próxima compra.
5. Para receber o código de novo: `/reenviar`.

No `/pedidos`, essas compras vêm em `minhasCompras`. Elas não entram nas vendas do relatório.
