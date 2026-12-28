"""Quem está chamando a API.

Na AWS, o autorizador JWT do API Gateway valida o token do Cognito antes de a Lambda rodar e
repassa os claims no evento (requestContext.authorizer.jwt.claims). Aqui só lemos esses claims:
a Lambda nunca valida assinatura de token nem aceita identidade vinda de cabeçalho.

No modo local (AUTH_MODO=local), a identidade vem dos cabeçalhos X-Usuario e X-Grupos, para
testar sem Cognito. Esse modo nunca é ligado pelo Terraform.
"""

from dataclasses import dataclass

from fastapi import HTTPException, Request

from app import config

COZINHA = "cozinha"
GERENTE = "gerente"


@dataclass(frozen=True)
class Usuario:
    sub: str
    grupos: frozenset

    @property
    def gerente(self):
        return GERENTE in self.grupos

    @property
    def cozinha(self):
        """O gerente também opera a cozinha."""
        return COZINHA in self.grupos or self.gerente


def ler_grupos(valor):
    """Aceita lista, "[cliente cozinha]" (como a HTTP API repassa listas) ou "cliente,cozinha"."""
    if not valor:
        return frozenset()
    if isinstance(valor, list):
        return frozenset(valor)
    return frozenset(valor.strip("[]").replace(",", " ").split())


def usuario_atual(request: Request) -> Usuario:
    if config.AUTH_MODO == "local":
        sub = request.headers.get("x-usuario")
        grupos = ler_grupos(request.headers.get("x-grupos"))
    else:
        evento = request.scope.get("aws.event") or {}
        claims = evento.get("requestContext", {}).get("authorizer", {}).get("jwt", {})
        claims = claims.get("claims", {})
        sub = claims.get("sub")
        grupos = ler_grupos(claims.get("cognito:groups"))
    if not sub:
        raise HTTPException(401, "Faça login para continuar.")
    return Usuario(sub=sub, grupos=grupos)


def somente_cozinha(request: Request) -> Usuario:
    usuario = usuario_atual(request)
    if not usuario.cozinha:
        raise HTTPException(403, "Só a cozinha pode fazer isso.")
    return usuario


def somente_gerente(request: Request) -> Usuario:
    usuario = usuario_atual(request)
    if not usuario.gerente:
        raise HTTPException(403, "Só o gerente pode fazer isso.")
    return usuario
