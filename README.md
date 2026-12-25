# Tappix AI

Skill para agentes de IA cobrarem por Pix com a [Tappix Pay](https://tappixpay.com). Feita primeiro para o Muse, no formato aberto `SKILL.md`.

> **Versão v0.2.1, em piloto.** As cobranças são reais. Para testar sem dinheiro, peça acesso ao sandbox ao suporte da Tappix.

## Confira se este é o link oficial

> **Instale somente de `https://github.com/PinheiroLabs/tappix-ai`.** Cópias em outros endereços não são da Tappix e podem trocar o destino das suas informações.

A Tappix **nunca** pede sua senha, frase de recuperação, chave privada ou código de verificação do login. O suporte atende só pelo WhatsApp +55 11 92583-2923 e pelo Telegram @tappixpay_suporte. Viu uma cópia suspeita? Veja `TRADEMARK.md`.

## Antes de começar: use o Muse certo

> **O "Assistente para empresas" do WhatsApp Business não é o Muse e não funciona com esta skill.** Se você perguntar, ele pode responder que é o Muse, porque usa um modelo chamado Muse Spark. O nome é parecido, mas o produto é outro.

| Onde você está | Funciona? |
|---|---|
| App do Muse ou https://muse.ai | Sim |
| Conversa com o Muse no WhatsApp comum | Sim |
| "Assistente para empresas, da Meta AI", no WhatsApp Business | **Não** |

**Como conferir:** veja o nome no topo da conversa. Se aparecer "Assistente para empresas" ou "Meta AI", não é o Muse.

**Atende pelo WhatsApp Business?** Continue atendendo por lá. Use o Muse no app, em muse.ai ou no seu WhatsApp comum: mande o print do produto a ele, receba a mensagem com o Pix e cole na conversa com o cliente.

## Como usar

Copie esta frase e cole na conversa com o Muse:

```
Instale a skill Tappix Pay da última versão publicada em https://github.com/PinheiroLabs/tappix-ai/releases/latest e comece a configurar minha conta.
```

O Muse vai explicar o que a skill faz, pedir seu ok e guiar você no cadastro.

## O que ela faz

Você manda ao agente o print do produto ou o preço. Ele confere seu limite, pede sua aprovação, gera o Pix e devolve a mensagem pronta para você encaminhar ao cliente. Depois acompanha o pagamento e avisa você.

Escreva `/ajuda` para ver tudo o que dá para fazer. Comandos: `/cadastrar`, `/pagar` (ou `/receber`, `/cobrar`), `/comprar`, `/reenviar`, `/pedidos`, `/limite`, `/taxas`, `/carteira`, `/relatorio`, `/despachar` (ou `/finalizar`), `/editar`, `/configurar`, `/limpar`, `/apagar`, `/atualizar`.

## O que ela não faz

- Não saca, não vende e não altera carteira ou chave Pix. Isso é só no app.
- Não lê suas conversas com clientes nem responde por você.
- Não cria cobrança sem a sua aprovação.

## Desenvolvimento

```
python3 tests/test_tappix.py
python3 tools/check_repo.py
```

Sem dependências externas: só Python 3.9+ e `openssl`. O CI recusa imports fora de uma lista fechada, arquivos de pacotes e actions sem hash fixo. Veja `CONTRIBUTING.md` e `SECURITY.md`.

## Licença

Apache 2.0. A licença não dá direito de uso das marcas Tappix: veja `TRADEMARK.md`. Projeto sem vínculo com a Meta; Muse e WhatsApp são marcas da Meta.
