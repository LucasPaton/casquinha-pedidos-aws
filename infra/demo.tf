# Contas públicas de demonstração e o movimento que mantém a cozinha com pedidos.
#
# As senhas estão no README de propósito: as contas só mexem no restaurante fictício (pedido,
# status, estoque do dia), nunca na AWS. Os e-mails são @example.com (domínio reservado), então
# "esqueci a senha" não chega a ninguém, e o cliente do app não aceita login fora da tela do
# Cognito (api.tf), que é o que permitiria trocar a senha ou apagar a conta.

locals {
  contas_demo = {
    cliente = "cliente@example.com"
    cozinha = "cozinha@example.com"
    gerente = "gerente@example.com"
  }
}

resource "aws_cognito_user" "demo" {
  for_each       = local.contas_demo
  user_pool_id   = aws_cognito_user_pool.usuarios.id
  username       = each.value
  password       = var.senha_demo
  message_action = "SUPPRESS"
  attributes = {
    email          = each.value
    email_verified = "true"
  }
}

resource "aws_cognito_user_in_group" "demo" {
  for_each     = local.contas_demo
  user_pool_id = aws_cognito_user_pool.usuarios.id
  username     = aws_cognito_user.demo[each.key].sub
  group_name   = aws_cognito_user_group.grupo[each.key].name
}

# A cada 10 minutos a Lambda "demo" anda os pedidos fictícios de hoje e traz pedidos novos.
# Fora do horário ela sai sem fazer nada. ~4.300 execuções/mês, dentro do gratuito.
resource "aws_cloudwatch_event_rule" "movimento" {
  name                = "${var.projeto}-movimento-demo"
  schedule_expression = "rate(10 minutes)"
}

resource "aws_cloudwatch_event_target" "movimento" {
  rule = aws_cloudwatch_event_rule.movimento.name
  arn  = aws_lambda_function.funcao["demo"].arn
}

resource "aws_lambda_permission" "movimento" {
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.funcao["demo"].function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.movimento.arn
}
