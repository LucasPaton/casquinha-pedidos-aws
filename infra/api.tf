# Cognito (login e grupos) e API Gateway HTTP API com autorizador JWT.

resource "aws_cognito_user_pool" "usuarios" {
  name                     = var.projeto
  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]
  deletion_protection      = "INACTIVE"

  password_policy {
    minimum_length    = 10
    require_lowercase = true
    require_uppercase = true
    require_numbers   = true
    require_symbols   = false
  }

  account_recovery_setting {
    recovery_mechanism {
      name     = "verified_email"
      priority = 1
    }
  }
}

resource "aws_cognito_user_pool_client" "app" {
  name         = "${var.projeto}-app"
  user_pool_id = aws_cognito_user_pool.usuarios.id

  generate_secret               = false
  prevent_user_existence_errors = "ENABLED"
  explicit_auth_flows           = ["ALLOW_USER_SRP_AUTH", "ALLOW_USER_PASSWORD_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"]
  access_token_validity         = 60
  id_token_validity             = 60
  token_validity_units {
    access_token = "minutes"
    id_token     = "minutes"
  }
}

# Qualquer usuário logado pode pedir; o grupo "cozinha" libera a troca de status.
resource "aws_cognito_user_group" "grupo" {
  for_each     = toset(["cliente", "cozinha"])
  name         = each.key
  user_pool_id = aws_cognito_user_pool.usuarios.id
}

resource "aws_apigatewayv2_api" "http" {
  name          = var.projeto
  protocol_type = "HTTP"

  cors_configuration {
    allow_origins = ["*"]
    allow_methods = ["GET", "POST", "PATCH", "OPTIONS"]
    allow_headers = ["authorization", "content-type", "idempotency-key"]
    max_age       = 3600
  }
}

resource "aws_apigatewayv2_authorizer" "cognito" {
  api_id           = aws_apigatewayv2_api.http.id
  name             = "cognito"
  authorizer_type  = "JWT"
  identity_sources = ["$request.header.Authorization"]

  jwt_configuration {
    audience = [aws_cognito_user_pool_client.app.id]
    issuer   = "https://${aws_cognito_user_pool.usuarios.endpoint}"
  }
}

resource "aws_apigatewayv2_integration" "api" {
  api_id                 = aws_apigatewayv2_api.http.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.funcao["api"].invoke_arn
  payload_format_version = "2.0"
}

locals {
  # rota => exige login?
  rotas = {
    "GET /cardapio"                 = false
    "GET /docs"                     = false
    "GET /openapi.json"             = false
    "POST /pedidos"                 = true
    "GET /pedidos/{id}"             = true
    "GET /pedidos/{id}/comprovante" = true
    "PATCH /pedidos/{id}/status"    = true
  }
}

resource "aws_apigatewayv2_route" "rota" {
  for_each = local.rotas

  api_id             = aws_apigatewayv2_api.http.id
  route_key          = each.key
  target             = "integrations/${aws_apigatewayv2_integration.api.id}"
  authorization_type = each.value ? "JWT" : "NONE"
  authorizer_id      = each.value ? aws_apigatewayv2_authorizer.cognito.id : null
}

resource "aws_cloudwatch_log_group" "api_acesso" {
  name              = "/aws/apigateway/${var.projeto}"
  retention_in_days = 7
}

resource "aws_apigatewayv2_stage" "padrao" {
  api_id      = aws_apigatewayv2_api.http.id
  name        = "$default"
  auto_deploy = true

  # Limite de requisições: protege a conta (e o orçamento) de abuso na demo pública.
  default_route_settings {
    throttling_burst_limit = 20
    throttling_rate_limit  = 10
  }

  access_log_settings {
    destination_arn = aws_cloudwatch_log_group.api_acesso.arn
    format          = jsonencode({
      requestId = "$context.requestId"
      ip        = "$context.identity.sourceIp"
      rota      = "$context.routeKey"
      status    = "$context.status"
      latencia  = "$context.responseLatency"
      erroAuth  = "$context.authorizer.error"
    })
  }
}

resource "aws_lambda_permission" "api_gateway" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.funcao["api"].function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.http.execution_arn}/*/*"
}
