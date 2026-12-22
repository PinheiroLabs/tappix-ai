# /relatorio

1. Converta o período em dias: 7 dias = 7, 1 mês = 30, 1 ano = 365.
2. Rode `report --days N`.
3. Monte o resumo com:
   - total recebido, número de vendas, ticket médio e valor líquido;
   - variação contra o período anterior (`grossChangePct`). Se vier `null`, diga que não há base de comparação;
   - barras por dia (até 31 dias), semana (até 120) ou mês (acima disso), e por trimestre em relatórios de 1 ano;
   - pizza por produto, com no máximo 6 fatias. Some o resto em "Outros".

`sales` traz as cobranças criadas pela API. Produto "Sem descrição" indica cobrança que não está no registro local. `unidentifiedBuys` são compras feitas por fora, como as do próprio lojista no app: mostre à parte e não some às vendas.

O relatório é gerencial. Não serve como documento fiscal nem substitui a nota.
