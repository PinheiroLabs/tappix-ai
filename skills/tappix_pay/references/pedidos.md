# /pedidos e acompanhamento

## Os três status

| Status | Significa | Próximo passo |
|---|---|---|
| ⏳ Pendente | Cobrança gerada, ainda não paga | Esperar o cliente |
| ✅ Pago | Pagamento confirmado, falta entregar | `/despachar` |
| 📦 Finalizado | Mercadoria enviada ou entregue | Nada |

Vencidos e problemas aparecem à parte.

## /pedidos

Rode `orders`. Finalizados ficam 7 dias e vencidos 2, ou o que o lojista escolheu em `/configurar`; pendentes, pagos sem envio e problemas aparecem sempre. Use `--days N` só se ele pedir outro período. Mostre primeiro o que pede ação e pule os grupos vazios. Em cada pedido, use o campo `line` **exatamente como veio**:

> ✅ **Pagos, falta despachar (1)**
> 1. Cliente: Ana, Produto: Bolsa, R$ 100,00, pedido 01a2a380-1B2C3D, pago 23/12 às 18:12
>
> ⏳ **Pendentes (1)**
> 2. Cliente: Marcos, Telefone: 1234, Produto: Camiseta, R$ 20,00, pedido 01a2a371-89CDC5, vence 24/12 às 12:07
>
> 📦 **Finalizados (1)**
> 3. Cliente: Tiago, Produto: Boné, R$ 60,00, pedido 01a2a390-4E5F6A, pago 23/12 às 10:02, finalizado 23/12 às 15:30, Correios AA123456789BR
>
> ⏰ **Vencidos (1)**
> 4. Cliente: Mateus, Produto: Boné, R$ 45,00, pedido 01a2a3a1-7C8D9E, venceu sem pagamento
>
> Para mandar outro Pix, escreva **/reenviar 4** ou **/reenviar Mateus**.
> Para marcar um envio, escreva **/despachar 1** ou **/despachar Ana**.

**Lista toda vazia:** não cite os grupos. Se a conta já cobra clientes: "Você ainda não tem pedidos. Para começar, mande a foto do produto ou escreva **/receber 50 Ana camiseta**." Se ainda não cobra: "Você ainda não tem pedidos. Para começar, escreva **/comprar 10**."

Aceite filtros: `/pedidos pendentes`, `/pedidos pagos`, `/pedidos finalizados` ou `/pedidos Ana`. O comando é o mesmo; mostre só a parte pedida.

- `minhasCompras`: "🛒 **Minhas compras**", por último, com o `line`. São compras do próprio lojista e não têm despacho.
- `overdue: true`: diga "venceu, aguardando confirmação".
- `vencido`: liste com o `line`, como os outros grupos. Se houver mais de 5, mostre os 5 mais recentes e diga quantos faltam.
- **Numere em sequência**, sem recomeçar em cada grupo, e aceite o número no lugar do nome: `/reenviar 4`, `/despachar 1`. O número vale para a última lista enviada; na dúvida, confirme o pedido antes de agir.
- Nunca peça um nome que não está na lista. Para "Cliente: não informado", ofereça só o número.
- `stillPayable`: o cliente pagou um código, mas o outro da mesma venda ainda está aberto. Diga ao lojista: "[cliente] já pagou. Avise para não pagar o outro código."
- `doublePaidWith`: os dois códigos da mesma venda foram pagos. Avise com destaque que o cliente pagou em dobro e que o lojista precisa combinar a devolução.
- `problema`: mostre sempre, no topo, e oriente a falar com o suporte. Não libere a mercadoria. A exceção é "sem confirmação da Tappix": diga que você ainda está conferindo e siga "Tappix sem resposta" de `cobranca.md`.
- `found` e `notCreated`: resposta de uma tentativa que estava em dúvida. Siga a mesma parte de `cobranca.md`.
- "Cliente: não informado" é uma cobrança da conta que não está no registro local. Pergunte de quem é, se importar.

## Verificação em segundo plano

Use **uma só** tarefa agendada para todas as cobranças, não uma por cliente.

1. Ao criar uma cobrança, se a tarefa não existir, crie: rodar `sync` a cada 1 minuto ou no menor intervalo que você permitir.
2. A cada rodada, avise o lojista só do que voltou. Se nada voltou, fique em silêncio.
   - `paid`: "✅ **Pagamento recebido!**", o `line` na linha de baixo e "Quando enviar, escreva **/despachar Marcos**."
   - `expired`: "⏰ **Pix vencido sem pagamento**", o `line` e "Para mandar outro, escreva **/reenviar Mateus**."
   - `problems`: mostre o `line`, avise que houve um problema e oriente a falar com o suporte.
   - `found` ou `notCreated`: siga "Tappix sem resposta" de `cobranca.md`.
3. Junte vários avisos da mesma rodada em uma mensagem.
4. Siga o `nextCheckMinutes`, que também vem no `orders` e no `resend`: 1 minuto se houver pagamento em processamento ou código enviado há menos de meia hora; 5 nos outros casos. Quando ele mudar, ajuste a tarefa **na hora**. Se não der para mudar o intervalo, deixe em 1 minuto.
   - Ao dizer "te aviso", confirme antes que a tarefa existe e está ativa. Se não estiver, crie de novo.
5. Com `openCount: 0`, encerre a tarefa. A próxima cobrança cria outra.
6. Se der erro, tente na rodada seguinte. Depois de 3 erros seguidos, avise o lojista.

Se você não consegue agendar tarefas ou o intervalo é longo, diga a verdade: "Não consigo avisar na hora. Escreva **/pedidos** para ver quem pagou."
