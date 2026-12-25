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

# Mensagens para o próprio lojista

**Ainda sem cobrança de clientes**
> Você ainda não pode cobrar clientes, mas já pode gerar Pix **para você mesmo pagar**, com **/comprar**.
>
> Essas compras levam sua conta ao plano **PRO**, que libera a cobrança de clientes. A cada compra eu confiro e te aviso.
>
> ⚡ **Já vende e quer liberar mais rápido?** Fale com a gente. Analisamos seu cadastro e podemos antecipar:
> WhatsApp: https://wa.me/5511925832923
> Telegram: https://t.me/tappixpay_suporte
>
> 📖 Saiba mais: https://tappixpay.com/#planos e https://tappixpay.com/#limites

**Cobrança liberada** (`commerceChanged: liberado`)
> 🎉 **Boa notícia: sua conta já pode cobrar clientes!** Mande a foto do produto ou escreva **/receber 50 Ana camiseta**.

**Cobrança suspensa** (`commerceChanged: suspenso`, no lugar da primeira mensagem)
> A cobrança de clientes está suspensa na sua conta no momento. Fale com a Tappix para entender, pelo WhatsApp https://wa.me/5511925832923 ou pelo Telegram https://t.me/tappixpay_suporte . As cobranças que você já enviou continuam em **/pedidos**.

**Ative a carteira antes**
> Para cobrar clientes, falta só **ativar sua conta**. É uma compra para **você mesmo pagar**, e o valor cai na sua carteira.
>
> Escreva **/comprar 10** ou o valor que preferir. Depois disso, é só cobrar.

**Ainda conferindo** (`ordem_incerta`)
> A Tappix demorou para responder, e ainda não sei se a cobrança de [cliente] foi criada. Vou conferir e te aviso em alguns minutos. **Não precisa fazer nada agora.**

**Não foi criada** (`notCreated`)
> Conferi: a cobrança de [cliente] **não foi criada**. Quer que eu tente de novo?

No `/comprar`, troque "a cobrança de [cliente]" por "a sua compra".

**Conta sem liberação** (`conta_inativa`)
> Não consegui gerar o Pix: sua conta não está liberada para novas operações no momento. Fale com a Tappix para resolver:
> WhatsApp: https://wa.me/5511925832923
> Telegram: https://t.me/tappixpay_suporte

Não tente adivinhar o motivo da suspensão. Sobre antecipar a liberação, não prometa aprovação, prazo, valor nem documentos: quem analisa é a Tappix. Não diga "modo comércio" ao lojista: diga "cobrar clientes".
