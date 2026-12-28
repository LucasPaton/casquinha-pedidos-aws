"""Configuração lida das variáveis de ambiente e instrumentação (Powertools)."""

import os

from aws_lambda_powertools import Logger, Metrics, Tracer

TABELA = os.environ.get("TABELA", "casquinha")
FILA_URL = os.environ.get("FILA_URL", "")
BUCKET = os.environ.get("BUCKET", "")
URL_EXPIRA_SEGUNDOS = int(os.environ.get("URL_EXPIRA_SEGUNDOS", "300"))

# "jwt": identidade vem do autorizador JWT do API Gateway (padrão, usado na AWS).
# "local": identidade vem dos cabeçalhos X-Usuario e X-Grupos. Só para desenvolvimento.
AUTH_MODO = os.environ.get("AUTH_MODO", "jwt")

# Serviço e namespace vêm de POWERTOOLS_SERVICE_NAME e POWERTOOLS_METRICS_NAMESPACE.
logger = Logger()
tracer = Tracer()
metrics = Metrics()
