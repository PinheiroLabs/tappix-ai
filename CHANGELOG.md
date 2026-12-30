# Mudanças

## 0.2.2 (30/12/2026)

- Correção no cadastro: com CNPJ, a cobrança de clientes é liberada desde o início; com CPF, no plano PRO.

## 0.2.1 (24/12/2026)

- Quando a Tappix não responde ao criar uma cobrança, o Muse confere sozinho se ela existe: entrega o Pix ou avisa que não foi criada e pergunta se pode tentar de novo.
- Correção: uma tentativa que não virou cobrança não fica mais presa em Problemas.

## 0.2.0 (24/12/2026)

- `/comprar`: compra do próprio lojista, mesmo sem o modo comércio. A primeira compra ativa a carteira. Fica fora das vendas do relatório.
- Mensagens do cadastro com um próximo passo só, conforme a situação da conta.
- Conta não ativa não gera nem reenvia Pix. Cobrar clientes exige carteira validada.
- Aviso quando a cobrança de clientes é liberada ou suspensa, conferida antes de cada pedido.
- Convite para antecipar a liberação com verificação de cadastro, e suporte por WhatsApp e Telegram.
- Correção: CNPJ também começa no nível inicial.
- Correção: em uma instalação nova, a busca de pedidos antigos tenta períodos menores quando a API recusa 1 ano.

## 0.1.0 (24/12/2026)

Primeira versão da skill `tappix_pay`.

- Cobrança por Pix a partir de foto, texto ou preço, com aprovação do lojista: `/receber`, `/pagar`, `/cobrar`.
- Reenvio ou renovação da cobrança: `/reenviar`.
- Pedidos em três status, com aviso automático de pagamento: `/pedidos`, `/despachar`, `/finalizar`, `/editar`.
- Cliente, produto e despacho guardados na conta Tappix e recuperados em uma instalação nova.
- Relatório de vendas, limite, taxas e carteira: `/relatorio`, `/limite`, `/taxas`, `/carteira`.
- Tempo na lista, limpeza e exclusão com confirmação: `/configurar`, `/limpar`, `/apagar`.
- Sem saque, venda ou troca de carteira. Sem dependências externas.
