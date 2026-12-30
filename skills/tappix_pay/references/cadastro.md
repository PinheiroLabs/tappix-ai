# /cadastrar

Faça um passo por vez e espere o lojista. Fale simples: diga **"código de acesso"**, nunca "apiKey", "chave pública" ou "fingerprint". Só mostre esses dados se o suporte da Tappix pedir ao lojista.

1. **Muse certo.** Se o lojista usa o WhatsApp Business, explique que ele continua atendendo por lá, mas fala com você pelo app do Muse, por https://muse.ai ou pelo WhatsApp comum. O "Assistente para empresas" é outro produto.
2. **Conta no app.** Baixar o app em https://tappixpay.com, criar a conta e cadastrar a carteira. A primeira compra, que ativa a carteira, pode ser feita no app ou aqui, com `/comprar`. Com CNPJ, a cobrança de clientes já vem liberada, depois que a carteira for validada. Com CPF, ela é liberada no plano PRO; até lá, o lojista só gera Pix para ele mesmo pagar. Quem decide é o `status`: se vier `commerceEnabled: false`, não prometa a cobrança.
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
   - Envie **uma só** das mensagens abaixo, a primeira que servir, sem juntar outros assuntos.

**`accountStatus` presente e diferente de `active` e de `pending`:** envie "Conta sem liberação" de `mensagens.md` e pare.

**Sem carteira Liquid, ou com ela cancelada:**

> Sua conta está conectada! ✅
>
> Falta **cadastrar sua carteira no app da Tappix**. É nela que você vai receber.
>
> Quando terminar, me escreva **pronto** e eu confiro. Enquanto isso, apague a mensagem com o código, por segurança.

   Quando ele escrever "pronto", rode `status` e `wallets` de novo.

**Carteira ou conta pendente (`pending`):**

> Sua conta está conectada! ✅
>
> Falta só **ativar sua conta**, e você faz isso aqui mesmo: gere um Pix para **você mesmo pagar**. O valor, menos as taxas, cai na sua carteira.
>
> Para começar, escreva **/comprar 10** ou o valor que preferir. Eu te aviso quando estiver tudo ativado.
>
> Agora apague a mensagem com o código, por segurança.

**Carteira validada e `commerceEnabled: false`:**

> Sua conta está conectada! ✅
>
> Por enquanto, você pode gerar Pix **para você mesmo pagar**, e o valor cai na sua carteira. Cada compra ajuda sua conta a chegar ao plano **PRO**, que libera a cobrança de clientes.
>
> Quer começar? Escreva **/comprar 50** ou o valor que preferir. A cada compra eu confiro sua conta e te aviso quando a cobrança for liberada.
>
> ⚡ **Já vende e quer liberar mais rápido?** Fale com a gente. Analisamos seu cadastro e podemos antecipar:
> WhatsApp: https://wa.me/5511925832923
> Telegram: https://t.me/tappixpay_suporte
>
> 📖 Saiba mais: https://tappixpay.com/#planos e https://tappixpay.com/#limites
>
> Agora apague a mensagem com o código, por segurança.

**Carteira validada e `commerceEnabled: true`:** O disponível é `dailyLimit` menos `dailyUsed`.

> Tudo certo! Sua conta está conectada. ✅
>
> Você pode cobrar até R$ [disponível] hoje. Agora apague a mensagem com o código, por segurança.
>
> Para fazer a primeira cobrança, me mande a foto do produto com o preço ou escreva **/pagar**. Para ver tudo o que eu faço, escreva **/ajuda**.

7. **Recuperar pedidos.** Rode `orders`. Se vierem pedidos de antes, diga: "Encontrei seus pedidos anteriores. Para ver, escreva **/pedidos**." Se não vier nada ou der erro, não comente: não impede de usar.
8. **Conferir a carteira.** Só se ela já estiver validada. Mostre a carteira mascarada e peça para o lojista confirmar que é a dele.

Se o código de acesso vazar, oriente a pedir o cancelamento ao suporte e refazer o cadastro.
