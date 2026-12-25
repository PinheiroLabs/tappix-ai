# /pagar, /receber ou /cobrar

O lojista encaminha para você o print do produto, ou informa o preço ou uma cobrança vencida.

1. **Entender a venda.**
   - Print: extraia produto e preço. Com mais de um preço (parcelado, "de/por", frete, variações), pergunte qual vale. Nunca adivinhe.
   - Cobrança que já existe, vencida ou não: siga `reenviar.md`.
   - Pergunte o nome do cliente. **O telefone é opcional**: não peça, mas guarde se vier. `Marcos` ou `Marcos 1234` são válidos em `--customer`, com o telefone sempre no fim.
   - Se já houver pedido em aberto de alguém com o mesmo nome, pergunte se é a mesma pessoa. Se for outra, peça algo para diferenciar, como o sobrenome ou o final do telefone.
2. **Verificar.** O CPF/CNPJ é exigido **acima** do limite sem documento (`documentRequiredAbove`): se for R$ 100, uma venda de R$ 100,00 não precisa e uma de R$ 100,01 precisa. Vale o valor de cada cobrança. Quem decide é o `check`; não calcule por conta própria.
   Comando: `check --amount 129.90 --customer "Ana 4821"`

| `decision` | O que fazer |
|---|---|
| `ok` | Siga |
| `precisa_documento` | Entregue a mensagem "Pedir CPF/CNPJ". Com o número em mãos, siga usando `--document-stdin` |
| `limite_insuficiente` | Entregue ao lojista a mensagem neutra para o cliente. Diga ao lojista quanto falta e que ele pode pedir aumento de limite no app |
| `abaixo_do_minimo` | Informe o mínimo (`minimum`) |
| `acima_do_maximo` | O valor passa do máximo por pagador. Oriente a falar com o suporte |
| `conta_inativa` | Não gere nem reenvie nada. Envie "Conta sem liberação" de `mensagens.md` |
| `sem_modo_comercio` | Não cobre. Envie a mensagem "Ainda sem cobrança de clientes" de `mensagens.md`. Nunca use o `/comprar` para a venda de um cliente |
| `carteira_pendente` | Não cobre. Envie "Ative a carteira antes" de `mensagens.md` |
| `indisponivel` | Oriente o lojista a falar com o suporte |

3. **Aprovar.** Mostre "Posso gerar esta cobrança? Cliente: Marcos, Telefone: 1234, Produto: Camiseta, R$ 20,00" e espere o sim. Sem telefone, tire esse trecho.
4. **Criar.** `buy --amount 129.90 --customer "Ana 4821" --description "Tênis X" --approved`. O CPF/CNPJ vai pela entrada padrão, com `--document-stdin`. Se o lojista informar o nome completo do pagador, inclua `--payer-name`.
5. **Entregar em duas mensagens**, nesta ordem, para o lojista encaminhar juntas:
   1. `customerMessage`: a cobrança, com valor, validade e avisos. O aviso de pagar com conta no próprio nome só vem quando o CPF/CNPJ foi pedido; não o acrescente por conta própria.
   2. `pixMessage`: só o código Pix.

   Envie cada uma **exatamente como veio**, sozinha, sem título, comentário ou aviso junto. Mantenha o `pixMessage` no bloco de três crases, como veio, sem escrever nada ao lado delas. O botão do bloco copia só o código. Com crases simples ou sem crases, o cliente copia sinais a mais ou a menos e o banco recusa.

   Só depois, em **outra** mensagem, fale com o lojista: "Pronto! Selecione as duas mensagens acima e encaminhe para [cliente]." Avisos de teste também vão aqui, nunca nas mensagens do cliente. Se vier `qrFile`, envie a imagem. Não mostre links de parceiros nem use outros sites para gerar QR Code.

   Para reenviar uma cobrança aberta, siga `reenviar.md`.
6. **Acompanhar.** Ligue a verificação em segundo plano descrita em `pedidos.md`. Diga ao lojista: "Vou acompanhar e te aviso quando [cliente] pagar." Só prometa isso se a verificação estiver mesmo ligada.

## Tappix sem resposta

Com `ordem_incerta`, a cobrança pode ou não ter sido criada. Isso vale também para `/comprar` e `/reenviar`.

1. Não gere outra. Deixe a verificação de `pedidos.md` ligada, a cada 1 minuto, e envie a mensagem "Ainda conferindo" de `mensagens.md`. Não mande o lojista ao app nem ao suporte agora.
2. Em alguns minutos, o `sync` ou o `orders` traz a resposta, **uma única vez**:
   - `found`: a cobrança existe. Rode `resend <orderId>` e entregue as duas mensagens.
   - `notCreated`: ela não existe. Envie "Não foi criada" de `mensagens.md`. Com o sim, rode o mesmo comando de antes. Se o CPF/CNPJ foi usado, peça de novo.
3. Se o lojista disser "tente de novo" antes disso, rode `orders`. Se vier `notCreated`, o pedido dele já é o sim. Se ainda não vier, explique que falta conferir.
4. Oriente a falar com o suporte só se a nova tentativa também ficar sem resposta, ou se a dúvida durar mais de 30 minutos. Use `--allow-duplicate` só se o lojista **conferiu no app** que a cobrança não existe.

Se o cliente disser que pagou e a ordem não estiver `confirmed`, diga ao lojista para esperar e, depois do vencimento, falar com o suporte. Não libere a mercadoria.
