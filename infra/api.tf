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

  # Cliente público (SPA): sem segredo; o navegador usa authorization code + PKCE.
  generate_secret               = false
  prevent_user_existence_errors = "ENABLED"
  # Login só pela tela do Cognito. Sem USER_PASSWORD/SRP, ninguém troca a senha nem apaga as
  # contas públicas de demonstração por fora: os tokens da tela não têm o escopo
  # aws.cognito.signin.user.admin, que essas operações exigem.
  explicit_auth_flows   = ["ALLOW_REFRESH_TOKEN_AUTH"]
  access_token_validity = 60
  id_token_validity     = 60
  token_validity_units {
    access_token = "minutes"
    id_token     = "minutes"
  }

  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]
  allowed_oauth_scopes                 = ["openid", "email", "profile"]
  supported_identity_providers         = ["COGNITO"]
  callback_urls                        = ["${local.site_url}/", "http://localhost:5173/"]
  logout_urls                          = ["${local.site_url}/", "http://localhost:5173/"]
}

# Página de login hospedada pelo Cognito (Hosted UI clássica). O prefixo precisa ser único na
# região; o hash da conta evita colisão sem expor o número da conta no endereço.
resource "aws_cognito_user_pool_domain" "login" {
  domain       = "${var.projeto}-${substr(sha1(local.conta), 0, 8)}"
  user_pool_id = aws_cognito_user_pool.usuarios.id
  # Versão 2 (Managed Login): a tela aceita ?lang=pt-BR; a clássica só tem inglês.
  managed_login_version = 2
}

resource "aws_cognito_managed_login_branding" "login" {
  user_pool_id = aws_cognito_user_pool.usuarios.id
  client_id    = aws_cognito_user_pool_client.app.id
  # Tela de login no visual da Casquinha: fundo do mar, caranguejo, laranja do site e
  # seletor de idioma. estilo.json partiu das configurações padrão do Cognito.
  settings = file("${path.module}/login/estilo.json")

  asset {
    category   = "PAGE_BACKGROUND"
    color_mode = "LIGHT"
    extension  = "SVG"
    bytes      = filebase64("${path.module}/login/fundo-mar.svg")
  }
  asset {
    category   = "FORM_LOGO"
    color_mode = "LIGHT"
    extension  = "SVG"
    bytes      = filebase64("${path.module}/login/logo.svg")
  }
  asset {
    category   = "FAVICON_SVG"
    color_mode = "LIGHT"
    extension  = "SVG"
    bytes      = filebase64("${path.module}/../web/public/favicon.svg")
  }
  asset {
    category   = "FAVICON_ICO"
    color_mode = "LIGHT"
    extension  = "ICO"
    bytes      = filebase64("${path.module}/../web/public/favicon.ico")
  }
}

# Qualquer usuário logado pode pedir; "cozinha" avança o status; "gerente" faz tudo isso e
# ainda mexe no estoque do dia e vê o relatório.
resource "aws_cognito_user_group" "grupo" {
  for_each     = toset(["cliente", "cozinha", "gerente"])
  name         = each.key
  user_pool_id = aws_cognito_user_pool.usuarios.id
}

resource "aws_apigatewayv2_api" "http" {
  name          = var.projeto
  protocol_type = "HTTP"

  # Só o site (CloudFront) e o Vite local chamam a API pelo navegador.
  cors_configuration {
    allow_origins = [local.site_url, "http://localhost:5173"]
    allow_methods = ["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"]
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
  # A permissão por grupo (cozinha, gerente) é conferida na Lambda, a partir dos claims.
  rotas = {
    "GET /loja"                         = false
    "GET /cardapio"                     = false
    "GET /docs"                         = false
    "GET /openapi.json"                 = false
    "POST /pedidos"                     = true
    "GET /pedidos/{id}"                 = true
    "POST /pedidos/{id}/cancelar"       = true
    "GET /pedidos/{id}/comprovante"     = true
    "PATCH /pedidos/{id}/status"        = true
    "GET /cozinha/pedidos"              = true
    "PUT /gerente/estoque/{item_id}"    = true
    "DELETE /gerente/estoque/{item_id}" = true
    "GET /gerente/relatorio"            = true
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
  depends_on  = [aws_apigatewayv2_route.rota] # route_settings exige a rota criada

  # Limite de requisições: protege a conta (e o orçamento) de abuso na demo pública.
  default_route_settings {
    throttling_burst_limit = 20
    throttling_rate_limit  = 10
  }

  # Criar pedido escreve no banco e na fila: limite mais apertado que o resto.
  route_settings {
    route_key              = "POST /pedidos"
    throttling_burst_limit = 10
    throttling_rate_limit  = 5
  }

  access_log_settings {
    destination_arn = aws_cloudwatch_log_group.api_acesso.arn
    format = jsonencode({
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
