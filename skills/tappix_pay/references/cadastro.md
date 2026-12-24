# /cadastrar

Faça um passo por vez e espere o lojista. Fale simples: diga **"código de acesso"**, nunca "apiKey", "chave pública" ou "fingerprint". Só mostre esses dados se o suporte da Tappix pedir ao lojista.

1. **Muse certo.** Se o lojista usa o WhatsApp Business, explique que ele continua atendendo por lá, mas fala com você pelo app do Muse, por https://muse.ai ou pelo WhatsApp comum. O "Assistente para empresas" é outro produto.
2. **Conta no app.** Baixar o app em https://tappixpay.com, criar a conta, fazer a primeira compra e ativar a carteira. Quem se cadastra com CNPJ já recebe o modo comércio. Com CPF, ele é liberado conforme o nível da conta sobe.
3. **Nome de usuário.** Pergunte o @usuário da Tappix. Não peça senha, código de verificação do login nem frase de recuperação.
4. **Pedir o acesso.** Rode `keygen --user @usuario`. Se responder `chave_existe`, use `pubkey --user @usuario`. Só use `--force` se o lojista confirmar, porque o acesso atual deixa de valer. Envie este texto, com o `whatsappLink` logo abaixo:

> Falta só liberar o seu acesso à Tappix Pay.
>
> 👇 **Toque no link abaixo.** Ele abre o WhatsApp da Tappix Pay com uma mensagem pronta. É só tocar em **enviar**, sem mudar nada.
>
> A Tappix vai te responder por lá com um código de acesso. Quando chegar, **copie o código, volte para esta conversa comigo e cole aqui**. Eu não consigo ver as mensagens da Tappix, então preciso que você me traga o código.

Se o lojista disser que já enviou ou que a Tappix respondeu, mas não colar o código, lembre:

> Falta só um passo: abra a conversa com a Tappix Pay, copie o código que ela te mandou e cole aqui para mim.

5. **Guardar o código.** O código de acesso é a apiKey. Se você tiver um campo seguro para credenciais, use-o. Senão, o lojista cola aqui. Grave com `set-key`, pela entrada padrão, nunca como argumento, e não repita o código na resposta.
6. **Testar.** Rode `status` e `wallets`.
   - Se der erro, não diga que está conectado. Explique em linguagem simples e, com `credencial_recusada`, peça para conferir se o código foi copiado inteiro.
   - Se `commerceEnabled` for `false`, diga: "Sua conta está conectada! ✅ Para cobrar clientes, falta liberar o modo comércio. Com CNPJ, ele já vem liberado; com CPF, é liberado conforme sua conta sobe de nível. Você já pode fazer compras para você mesmo, e elas ajudam a subir: escreva **/comprar 50**." Indique https://tappixpay.com/#planos.
   - Se a carteira Liquid não estiver `validated`, avise antes que falta ativar a conta e validar a carteira no app, e só ofereça o `/comprar` para depois disso.
   - Se estiver tudo certo, envie o texto abaixo. O disponível é `dailyLimit` menos `dailyUsed`.

> Tudo certo! Sua conta está conectada. ✅
>
> Você pode cobrar até R$ [disponível] hoje. Agora apague a mensagem com o código, por segurança.
>
> Para fazer a primeira cobrança, me mande a foto do produto com o preço ou escreva **/pagar**. Para ver tudo o que eu faço, escreva **/ajuda**.

7. **Recuperar pedidos.** Rode `orders`. Se vierem pedidos de antes, diga: "Encontrei seus pedidos anteriores. Para ver, escreva **/pedidos**." Se não vier nada ou der erro, não comente: não impede de usar.
8. **Conferir a carteira.** Mostre a carteira mascarada e peça para o lojista confirmar que é a dele.

Se o código de acesso vazar, oriente a pedir o cancelamento ao suporte e refazer o cadastro.
