# /editar ou /corrigir

Corrige os dados de um pedido que já existe: nome, telefone, produto, transportadora ou rastreio.

1. Descubra o pedido pelo nome ou pelo número da última lista. Se houver mais de um possível, pergunte.
2. Mostre a mudança e espere o sim: "Trocar o telefone do Marcos de 1234 para 4321?" Se o lojista já disse exatamente o que mudar e em qual pedido, faça direto.
3. Rode `edit <orderId>` só com o que muda: `--name`, `--phone`, `--description`, `--carrier`, `--tracking`.
4. Confirme com "Pronto, atualizei:" e o `line`.

- **Valor não muda.** Para cobrar outro valor, use `/receber`.
- `--phone` aceita o número inteiro ou só os 4 últimos dígitos.
- Rastreio e transportadora só depois do `/despachar`. A data do envio continua a original.
- Dá para trocar um dado, mas não apagar.
- Se a cobrança ainda está pendente e mudou o nome ou o produto, ofereça o `/reenviar`, porque a mensagem antiga saiu com o dado anterior.
- Se vier `savedOnlyHere`, está certo por aqui e será enviado à Tappix depois.
