import logging
import time
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolEsgotado
from sqlalchemy.orm import Session

import database
import models  # registra as tabelas antes de criá-las
from database import criar_tabelas, get_db
from routes.dicas import router as dicas_router
from routes.pagina import router as pagina_router
from routes.perfil import router as perfil_router
from routes.refeicoes import router as refeicoes_router
from routes.resumo import router as resumo_router
from routes.usuarios import router as usuarios_router

BASE_DIR = Path(__file__).resolve().parent

# Cria as tabelas do banco (e colunas novas, se o banco for de uma versão antiga)
criar_tabelas()

app = FastAPI(
    title="DailyFit API",
    description="API para controle de usuários, perfil e refeições",
    version="1.0.0",
)



# Só deixa o navegador carregar o que as páginas usam de verdade (bloqueia script injetado)
CSP = (
    "default-src 'self'; script-src 'self'; "
    "style-src 'self' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
    "font-src https://fonts.gstatic.com; img-src 'self' data: https://images.unsplash.com; "
    "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)


# Os maiores pedidos do site (formulário) têm poucos KB; um pedido gigante esgotaria a memória do Render
TAMANHO_MAXIMO = 64 * 1024


@app.middleware("http")
async def limitar_tamanho(request: Request, call_next):
    # shortcut: confia no Content-Length (o proxy do Render manda); envio "chunked" sem ele passa
    tamanho = request.headers.get("content-length", "0")
    if not tamanho.isdigit() or int(tamanho) > TAMANHO_MAXIMO:
        return JSONResponse(status_code=413, content={"detail": "Pedido grande demais."})
    return await call_next(request)


@app.middleware("http")
async def cabecalhos_de_seguranca(request: Request, call_next):
    """Proteções básicas do navegador em todas as respostas."""
    resposta = await call_next(request)
    resposta.headers.setdefault("X-Content-Type-Options", "nosniff")
    resposta.headers.setdefault("X-Frame-Options", "DENY")
    resposta.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resposta.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    resposta.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    # /docs e /redoc carregam scripts de CDN: ficam sem CSP
    if request.url.path not in ("/docs", "/redoc"):
        resposta.headers.setdefault("Content-Security-Policy", CSP)
    # Sem isto o navegador reusa JS/CSS antigos por horas depois de um deploy (o ETag deixa a conferência barata)
    resposta.headers.setdefault("Cache-Control", "no-cache")
    return resposta


BANCO_FORA_DO_AR = "O banco de dados está fora do ar no momento. Tente de novo em alguns minutos."


@app.exception_handler(OperationalError)
@app.exception_handler(InterfaceError)
@app.exception_handler(PoolEsgotado)
async def banco_fora_do_ar(request: Request, erro: Exception):
    """Banco inacessível (Supabase pausado, conexão caída ou pool cheio): responde 503 com uma
    mensagem clara, em vez de um 500 em texto puro que a tela mostrava como "Algo deu errado"."""
    logging.getLogger(__name__).error("Banco indisponível em %s: %s", request.url.path, erro.__class__.__name__)
    return JSONResponse(status_code=503, content={"detail": BANCO_FORA_DO_AR})


@app.exception_handler(RequestValidationError)
async def dados_invalidos(request: Request, erro: RequestValidationError):
    """422 igual ao do FastAPI, sem repetir o valor enviado ("input"): ecoar um NaN quebrava a
    resposta (500) e ecoar senha/texto livre não serve para nada."""
    erros = [{chave: valor for chave, valor in e.items() if chave != "input"} for e in erro.errors()]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(erros)})


# Resposta de /saude guardada por 30 s: uma rajada de visitas não consome as poucas conexões do banco
SAUDE_CACHE_SEGUNDOS = 30
_saude_ok_em = 0.0


@app.api_route("/saude", methods=["GET", "HEAD"], include_in_schema=False)
def saude(db: Session = Depends(get_db)):
    """Confere se o banco responde. O despertador (GitHub Actions/UptimeRobot) visita esta rota:
    assim o Supabase grátis não pausa por falta de uso (ele pausa após ~7 dias sem acesso ao banco,
    mesmo com o site acordado) e, se o banco cair, a visita falha e o GitHub avisa por e-mail."""
    # Lê uma tabela de verdade (não só "SELECT 1"): conta como uso do banco para o Supabase
    global _saude_ok_em
    if time.monotonic() - _saude_ok_em < SAUDE_CACHE_SEGUNDOS:
        return {"status": "ok", "banco": "ok"}
    if not database.tabelas_conferidas:
        criar_tabelas()  # o app subiu com o banco fora do ar: confere tabelas/colunas agora
    db.execute(text("SELECT id FROM usuarios LIMIT 1"))
    _saude_ok_em = time.monotonic()
    return {"status": "ok", "banco": "ok"}


app.add_middleware(GZipMiddleware, minimum_size=1000)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

app.include_router(pagina_router)
app.include_router(usuarios_router)
app.include_router(perfil_router)
app.include_router(refeicoes_router)
app.include_router(resumo_router)
app.include_router(dicas_router)
