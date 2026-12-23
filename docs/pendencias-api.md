# Pendências da API

O contrato (`contract.json`) segue o OpenAPI 1.0: assinatura ECDSA P-256 em Base64, cabeçalhos `X-Api-Key`, `X-Signature`, `X-Timestamp` e `X-Nonce`, e escopos `read` + `buy`.

## Validar em sandbox

1. `status`: confirma assinatura e apiKey.
2. `report --days 7`: confirma assinatura com query string.
3. `buy` abaixo e acima do limite sem documento: confirma `flagCommerce`, `cpfCnpj` com pontuação e `pixQrCode`.
4. Venda ou saque com a apiKey do agente: deve responder 403.

## Alinhar no OpenAPI

- Faltam nos schemas, mas aparecem nas respostas de exemplo: `maintenanceMode`, `commerceEnabled`, `kycLimitNoKyc` e `kycLimitWithKyc`.
- `X-Timestamp`: o documento diz ISO 8601, mas o sign-server usado no Postman envia segundos Unix. Definir se os dois valem.
- `pixQrCode`: o documento diz base64, mas a API devolve um link.
- `POST /orders/buy`: o documento exige `toAsset` e `toNetwork`, mas a API aceitou `asset` e `network`.
- Validade da cobrança: 20 minutos nas ordens antigas, 24 horas na de 23/12.
- Valores estão como texto no schema e como número nos exemplos. O cliente aceita os dois.

## Melhorias

1. Idempotência em `POST /orders/buy`, para uma queda de rede não gerar duas cobranças.
2. Emissão da apiKey: conferir que o pedido veio do telefone ou e-mail cadastrado. Quando `/cadastrar` for automático, trocar por confirmação no app.
3. Webhook de pagamento e cancelamento de ordem pendente.
4. Listagem: devolver o UUID completo em `id` e manter `payoutBrl`, usado no valor líquido do relatório.
5. `PATCH /fulfillments` repetido não deveria mudar `fulfilledAt`.
