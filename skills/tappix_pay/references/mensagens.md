# Mensagens para o lojista encaminhar

Ajuste ao tom da loja. Mantenha valor, prazo, titularidade e aviso sobre o recebedor.

**Pedir CPF/CNPJ**
> Oi, [nome]! Para gerar o Pix de R$ [valor], preciso do CPF ou CNPJ de quem vai pagar. Ele é usado só para identificar o pagador nesta compra.

**Cobrança**
Vem pronta do script, nos campos `customerMessage` e `pixMessage`. Envie como estão; veja `cobranca.md`.

**Limite insuficiente** (não cite o limite ao cliente)
> Oi, [nome]! Não consegui gerar o seu Pix agora. Estou resolvendo e já te retorno por aqui. Obrigado pela paciência!

**Pagamento confirmado**
> Pagamento recebido, [nome]! Pedido [idShort]-[ref] confirmado. Te aviso assim que for enviado.

**Cobrança vencida**
> Oi, [nome]! O Pix do pedido [idShort]-[ref] venceu. Não pague esse código. Quer que eu gere outro?

**Envio**
> Seu pedido [idShort]-[ref] foi enviado, [nome]!
> Transportadora: [transportadora]
> Rastreio: [código]
