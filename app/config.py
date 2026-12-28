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

# Regras da loja. Horário no fuso de Vitória; DIAS_FECHADOS usa 0 = segunda ... 6 = domingo.
FUSO = os.environ.get("FUSO", "America/Sao_Paulo")
HORARIO = os.environ.get("HORARIO", "11:00-23:00")
DIAS_FECHADOS = {int(d) for d in os.environ.get("DIAS_FECHADOS", "0").split(",") if d.strip()}
PEDIDO_MINIMO_CENTAVOS = int(os.environ.get("PEDIDO_MINIMO_CENTAVOS", "3000"))
TAXA_ENTREGA_CENTAVOS = int(os.environ.get("TAXA_ENTREGA_CENTAVOS", "800"))
# Previsão mostrada ao cliente, em minutos desde o pedido ("mínimo-máximo").
PREVISAO_RETIRADA = os.environ.get("PREVISAO_RETIRADA", "20-30")
PREVISAO_ENTREGA = os.environ.get("PREVISAO_ENTREGA", "40-55")

# Serviço e namespace vêm de POWERTOOLS_SERVICE_NAME e POWERTOOLS_METRICS_NAMESPACE.
logger = Logger()
tracer = Tracer()
metrics = Metrics()
