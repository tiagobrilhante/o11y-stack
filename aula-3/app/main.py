"""API da Loja. O agente do OpenTelemetry a instrumenta: métricas no Prometheus, logs no Loki e traces no Tempo."""
import asyncio, logging, math, random, traceback
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from opentelemetry import metrics, trace

app = FastAPI(title="Loja API")

# O agente envia estes logs ao Loki
log = logging.getLogger("loja")
log.setLevel(logging.INFO)

# O que o agente não conhece: etapas e métrica de negócio da Loja
tracer = trace.get_tracer("loja.api")
pedidos = metrics.get_meter("loja.api").create_counter(
    "loja.pedidos", unit="{pedido}", description="Pedidos finalizados")

PRODUTOS = {1: "Camiseta", 2: "Caneca", 3: "Mochila", 4: "Boné"}

# O gateway de pagamento aceita só 10 conexões ao mesmo tempo
gateway = asyncio.Semaphore(10)


@app.exception_handler(Exception)
async def erro_interno(request, exc):
    origem = traceback.extract_tb(exc.__traceback__)[-1]  # onde o erro aconteceu
    log.error('evento=erro_interno rota=%s funcao=%s linha=%s erro="%s: %s"',
              request.url.path, origem.name, origem.lineno, type(exc).__name__, exc)
    return JSONResponse({"detail": "erro interno"}, 500)


@app.get("/produtos")
async def listar(por_pagina: int = 10):
    if por_pagina <= 0:
        raise HTTPException(422, "por_pagina deve ser maior que zero")
    with tracer.start_as_current_span("consultar banco"):
        await asyncio.sleep(random.uniform(0.01, 0.05))
    paginas = math.ceil(len(PRODUTOS) / por_pagina)
    return {"paginas": paginas, "produtos": PRODUTOS}


@app.get("/produtos/{pid}")
async def detalhar(pid: int):
    with tracer.start_as_current_span("consultar banco"):
        await asyncio.sleep(random.uniform(0.01, 0.08))
    if pid not in PRODUTOS:
        log.warning("evento=produto_nao_encontrado id=%s", pid)
        raise HTTPException(404, "produto não encontrado")
    return {"id": pid, "nome": PRODUTOS[pid]}


@app.post("/checkout")
async def checkout(parcelas: int = 1):
    if parcelas <= 0:
        raise HTTPException(422, "parcelas deve ser maior que zero")
    valor_parcela = 100 / parcelas
    try:
        with tracer.start_as_current_span("fila do gateway"):
            await asyncio.wait_for(gateway.acquire(), timeout=5)
    except asyncio.TimeoutError:
        log.error("evento=gateway_sobrecarregado espera=5s")
        raise HTTPException(503, "gateway de pagamento sobrecarregado")
    try:
        with tracer.start_as_current_span("processar pagamento"):
            await asyncio.sleep(random.uniform(0.1, 0.6))
    finally:
        gateway.release()
    pagamento = random.choice(["pix", "cartao"])
    pedidos.add(1, {"pagamento": pagamento})
    log.info("evento=pedido_aprovado pagamento=%s parcelas=%s", pagamento, parcelas)
    return {"status": "aprovado", "valor_parcela": valor_parcela}


@app.get("/relatorio")
def relatorio():
    total = sum(i * i for i in range(2_000_000))
    return {"linhas": total % 1000}


@app.get("/health")
async def health():
    return {"status": "ok"}
