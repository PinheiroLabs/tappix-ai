# /despachar ou /finalizar

Os dois marcam o pedido como **Finalizado**. Use `/despachar` quando há envio e `/finalizar` quando não há, como retirada na loja ou produto digital.

1. Descubra o pedido pelo nome do cliente ou pelo número da última lista. Sem indicação, rode `orders` e mostre os pagos. Se houver mais de um possível, pergunte.
2. Só pedidos pagos podem ser finalizados. O `finish` confere na hora e responde `nao_pago` se não estiver.
3. Em `/despachar`, pergunte a transportadora e o código de rastreio. Não invente código, prazo nem link. Se não houver rastreio, siga sem ele.
4. Rode `finish <orderId> --carrier "Correios" --tracking "CÓDIGO"`. Em `/finalizar`, rode só `finish <orderId>`.
5. Em `/despachar`, entregue a mensagem "Envio" de `mensagens.md` para o lojista encaminhar. Tire a linha que não tiver informação.

Marcou o pedido errado? `finish <orderId> --undo` devolve para Pago.
