# Evidências da Aula 2

Laboratório feito em 07/12/2026 no GitHub Codespaces (máquina de 4 cores), no repositório tiagobrilhante/o11y-stack. As saídas abaixo foram copiadas do terminal e do Grafana durante os exercícios.

## Exercício 2.1: repositório, Codespaces e a stack

O comando `find . -type f | sort` listou os 12 arquivos da pasta aula-2 (10 criados no lab e 2 do import).

Saída do `docker compose ps -a`:

```
SERVICE      STATE     STATUS
app          running   Up 15 seconds
grafana      running   Up 15 seconds
loki         running   Up 16 seconds
prometheus   running   Up 15 seconds
tempo        running   Up 15 seconds
```

Teste dos três data sources do Grafana:

```
prometheus: Successfully queried the Prometheus API. (OK)
loki: Data source successfully connected. (OK)
tempo: Data source is working (OK)
```

Requisições do k6 chegando na API (`docker compose logs --tail 5 app`):

```
app-1  | INFO:     172.18.0.7:35888 - "GET /produtos HTTP/1.1" 200 OK
```

## Exercício 2.2: métricas expostas pela aplicação

Chamadas na API:

```
{"paginas":1,"produtos":{"1":"Camiseta","2":"Caneca","3":"Mochila","4":"Boné"}}
{"detail":"produto não encontrado"}
{"status":"aprovado","valor_parcela":100.0}
```

No `/metrics`, a série `http_server_request_duration_seconds_count` apareceu com os labels `http_request_method`, `http_response_status_code` e `http_route`, e a `loja_pedidos_total` apareceu separada por pagamento (6 e 12 pedidos naquele momento).

Buckets do histograma do `/checkout` com status 200:

```
le="0.1" 0   le="0.25" 6   le="0.5" 13   le="0.75" 18   le="+Inf" 18
```

## Exercício 2.3: investigando um erro com o Loki

Antes do k6, a contagem por severidade nos últimos 5 minutos tinha só INFO (31) e WARN (22), sem nenhum ERROR.

Com o cenário `erros` rodando, a consulta `{service_name="loja-api"} | severity_text="ERROR"` trouxe:

```
 79 evento=erro_interno rota=/checkout funcao=checkout linha=48 erro="ZeroDivisionError: division by zero"
321 evento=erro_interno rota=/produtos funcao=listar linha=34 erro="ZeroDivisionError: division by zero"
```

Contagem por severidade em 1 minuto durante o teste: ERROR 492, INFO 169, WARN 18.

Desafio (pedidos por minuto por forma de pagamento, só com logs):

```
sum by (pagamento) (count_over_time({service_name="loja-api"} |= "pedido_aprovado" | logfmt [1m]))
cartao 77
pix 92
```

## Exercício 2.4: seguindo uma requisição lenta com o Tempo

| Situação | POST /checkout | fila do gateway | processar pagamento |
|---|---|---|---|
| Sem carga | 354 ms | 0 ms | 353 ms |
| Com o cenário latencia | 3405 ms | 3095 ms | 309 ms |

O problema está na fila do gateway, não no pagamento.

Do trace ao log: o trace lento 3010474e46324e208c3651acaf13b60d levou ao log `evento=pedido_aprovado pagamento=pix parcelas=1`.

Do log ao trace: o `trace_id` f25da8d3993774dee5f3c44f2b8680ac de um log de pedido aprovado abriu um trace de 3626 ms, com 3203 ms na fila do gateway.

Desafio: o trace com `status=error` 2ac58d58e71aa60008a9a764d4955d60 levou ao log `rota=/produtos funcao=listar linha=34 erro="ZeroDivisionError: division by zero"`.

## Exercício 2.5: os 4 golden signals em PromQL

Em Target health, os alvos `loja-api` e `prometheus` estavam UP.

| Sinal | Resultado |
|---|---|
| Latência p95 geral | 0,465 s |
| Latência p95 do /checkout | 0,7 s |
| Latência p95 do /produtos | 0,049 s |
| Latência p95 do /produtos/{pid} | 0,074 s |
| Tráfego total | 3,8 req/s |
| Erros 5xx | 0 |
| CPU do processo | 0,016 |
| Requisições em andamento | 1 |
| Pedidos por minuto | cartão 14,2 e pix 20,7 |

Desafio: o SLI de disponibilidade da última hora ficou em 88,9%, por causa dos testes de erro. Isso equivale a cerca de 22 vezes o error budget de um SLO de 99,5%.

```
1 - sum(rate(http_server_request_duration_seconds_count{http_response_status_code=~"5.."}[1h])) / sum(rate(http_server_request_duration_seconds_count[1h]))
```

## Exercício 2.6: dashboard dos 4 golden signals

O dashboard Loja API - 4 Golden Signals apareceu na pasta Observability, com os blocos Geral, GET e POST. Filtrando a variável Rota por /checkout, o p95 ficou em 709 ms.

Consulta do painel de latência p90:

```
histogram_quantile(0.90, sum by (le) (rate(http_server_request_duration_seconds_bucket{http_route=~"$rota", http_route!~"/health"}[$__rate_interval])))
```

## Exercício 2.7: game day

| Rodada | Cenário | O que o dashboard mostrou |
|---|---|---|
| 1 | latencia | p95 do POST em 4,88 s e p95 do GET em 70 ms |
| 2 | erros | taxa de erro 5xx em 34,4%, disponibilidade em 65,6% e painéis em laranja |
| 3 | saturacao | container da API em 105% de CPU no `docker stats` |
| 4 | recuperação | disponibilidade em 100%, 5xx em 0 e p95 geral em 441 ms |

Observação da rodada 3: com a API saturada, o Prometheus não conseguiu coletar o `/metrics` e o alvo `loja-api` ficou DOWN durante o teste, então o painel de CPU não chegou perto de 100%. Depois do teste, a média de 3 minutos mostrou CPU em 0,74 e o p95 das outras rotas entre 0,8 e 1,6 s.

No fim, o k6 e a stack foram parados com `docker stop k6-normal` e `docker compose down`, e o laboratório foi enviado no commit 7c5aa20.
