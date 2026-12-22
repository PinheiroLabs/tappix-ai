# /cadastrar

Faça um passo por vez e espere o lojista confirmar.

0. **Muse certo.** Se o lojista usa o WhatsApp Business, explique que ele continua atendendo por lá, mas fala com você pelo app do Muse, por https://muse.ai ou pelo WhatsApp comum. O "Assistente para empresas" é outro produto.
1. **Conta no app.** Baixar o app em https://tappixpay.com, criar a conta, fazer a primeira compra e ativar a carteira. Quem se cadastra com CNPJ já recebe o modo comércio. Com CPF, ele é liberado conforme o nível da conta sobe.
2. **Nome de usuário.** Pergunte o @usuário da Tappix. Não peça senha, código de verificação nem frase de recuperação.
3. **Chaves.** Rode `keygen --user @usuario`. Se responder `chave_existe`, use `pubkey --user @usuario`. Só troque a chave com `--force` se o lojista confirmar, porque o cadastro atual deixa de valer.
4. **Pedido da apiKey.** Entregue o `whatsappLink`. O lojista toca, confere a mensagem e envia para a Tappix pelo próprio WhatsApp. A mensagem leva só o @usuário e a chave pública.
5. **Confirmação.** A Tappix confirma com o dono da conta antes de liberar. Informe o `fingerprint` ao lojista para ele comparar, se for pedido.
6. **Guardar a apiKey.** Se você tiver um campo seguro para credenciais, use-o. Senão, o lojista cola a chave aqui. Grave com `set-key`, passando a chave pela entrada padrão, nunca como argumento. Depois, oriente a apagar a mensagem com a chave.
7. **Teste.** Rode `status` e `wallets`. Mostre se o modo comércio está ativo, o limite do dia e a carteira mascarada, e peça para o lojista conferir se a carteira é dele.

Se `commerceEnabled` for `false`, ainda não é possível cobrar terceiros. Explique as duas formas de liberar e indique https://tappixpay.com/#planos e https://tappixpay.com/#limites.

Se a apiKey ou a chave privada vazar, oriente a pedir o cancelamento ao suporte e refazer o cadastro.
