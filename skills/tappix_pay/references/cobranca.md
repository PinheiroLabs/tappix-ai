# /pagar, /receber ou /cobrar

O lojista encaminha para você o print do produto, ou informa o preço ou uma cobrança vencida.

1. **Entender a venda.**
   - Print: extraia produto e preço. Com mais de um preço (parcelado, "de/por", frete, variações), pergunte qual vale. Nunca adivinhe.
   - Cobrança vencida: consulte a ordem. Se estiver `expired`, crie uma nova com o mesmo valor, seguindo os passos abaixo. Se estiver `confirmed`, avise que já foi paga.
   - Pergunte qual é o cliente. Use sempre a mesma identificação para a mesma pessoa, como `Ana 4821` (nome e final do telefone).
2. **Verificar.** O CPF/CNPJ é exigido **acima** do limite sem documento (`documentRequiredAbove`): se for R$ 100, uma venda de R$ 100,00 não precisa e uma de R$ 100,01 precisa. As vendas do mesmo cliente no mesmo dia são somadas. Quem decide é o `check`; não calcule por conta própria.
   Comando: `check --amount 129.90 --customer "Ana 4821"`

| `decision` | O que fazer |
|---|---|
| `ok` | Siga |
| `precisa_documento` | Entregue a mensagem "Pedir CPF/CNPJ". Com o número em mãos, siga usando `--document-stdin` |
| `limite_insuficiente` | Entregue ao lojista a mensagem neutra para o cliente. Diga ao lojista quanto falta e que ele pode pedir aumento de limite no app |
| `abaixo_do_minimo` | Informe o mínimo (`minimum`) |
| `acima_do_maximo` | O valor passa do máximo por pagador. Oriente a falar com o suporte |
| `sem_modo_comercio` | Não cobre. Explique como liberar (veja `cadastro.md`) |
| `indisponivel` | Oriente o lojista a falar com o suporte |

3. **Aprovar.** Mostre: "Cobrar R$ 129,90 de Ana 4821 por Tênis X?" e espere o sim.
4. **Criar.** `buy --amount 129.90 --customer "Ana 4821" --description "Tênis X" --approved`. O CPF/CNPJ vai pela entrada padrão, com `--document-stdin`. Se o lojista informar o nome completo do pagador, inclua `--payer-name`.
5. **Entregar em uma única mensagem.** Envie o `customerMessage` **exatamente como veio**, sozinho, em uma mensagem só, para o lojista encaminhar com um toque.
   - Não escreva nada antes nem depois dele na mesma mensagem e não divida.
   - Não reescreva o código Pix e mantenha-o no bloco de código, com a marcação `pix` na abertura (ela é o título do bloco, não faz parte do código). Fora do bloco, o WhatsApp apaga os `***` e o banco recusa o código.
   - Se vier `qrFile`, envie a imagem em seguida. Não use outros sites para gerar QR Code.
   - Só depois, em **outra** mensagem, fale com o lojista: "Pronto! Encaminhe a mensagem acima para [cliente]." Se vier `qrUrl`, inclua aqui o link "Ver QR Code", para quem vai pagar por outro aparelho. Avisos de teste também vão aqui, nunca na mensagem do cliente.
   - Para reenviar uma cobrança aberta, rode `order <orderId>` e use o `customerMessage`.
6. **Acompanhar.** Ligue a verificação em segundo plano descrita em `pedidos.md`. Diga ao lojista: "Vou acompanhar e te aviso quando [cliente] pagar." Só prometa isso se a verificação estiver mesmo ligada.

Se o cliente disser que pagou e a ordem não estiver `confirmed`, diga ao lojista para esperar e, depois do vencimento, falar com o suporte. Não libere a mercadoria.
