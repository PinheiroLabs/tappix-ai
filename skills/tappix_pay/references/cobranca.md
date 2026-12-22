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
5. **Entregar.** Use a mensagem "Cobrança", com `pixCode`, `idShort`, `ref`, valor e `expiresAtBrasilia`. Envie o código Pix sozinho em outra mensagem, para facilitar a cópia. Se vier `qrFile`, envie a imagem também. Não use sites de terceiros para gerar QR Code.
6. **Acompanhar.** Rode `wait <orderId>`. Com `final: false`, continue consultando em segundo plano até o vencimento.
   - `confirmed`: avise o lojista que foi pago e lembre do `/despachar`.
   - `pending`, `pending_pix2fa` ou `processing`: ainda não está pago. Continue esperando.
   - `blocked`, `failed` ou `refunded`: não libere a mercadoria nem gere outra cobrança. Oriente o lojista a falar com o suporte. Pagamento por conta de outra pessoa pode suspender temporariamente a conta do lojista.
   - `expired` ou vencido: avise o lojista e ofereça gerar outra.

Se o cliente disser que pagou e a ordem não estiver `confirmed`, diga ao lojista para esperar e, depois do vencimento, falar com o suporte. Não libere a mercadoria.
