# Tappix AI

Skill para agentes de IA cobrarem por Pix com a [Tappix Pay](https://tappixpay.com). Feita primeiro para o Muse, no formato aberto `SKILL.md`.

> **Situação: v0.1.0, em piloto.** O padrão é o ambiente de testes (sandbox).

## Como usar

Cole no seu Muse:

```
Leia a skill skills/tappix_pay da versão v0.1.0 de https://github.com/PinheiroLabs/tappix-ai. Me explique em poucas linhas o que ela faz e, depois do meu ok, instale e comece pelo /cadastrar.
```

## O que ela faz

Você manda ao agente o print do produto ou o preço. Ele confere seu limite, pede sua aprovação, gera o Pix e devolve a mensagem pronta para você encaminhar ao cliente. Depois acompanha o pagamento e avisa você.

Comandos: `/cadastrar`, `/pagar`, `/pedidos`, `/limite`, `/taxas`, `/carteira`, `/relatorio`, `/despachar`, `/atualizar`.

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

Apache 2.0. A licença não dá direito de uso das marcas Tappix. Projeto sem vínculo com a Meta; Muse e WhatsApp são marcas da Meta.
