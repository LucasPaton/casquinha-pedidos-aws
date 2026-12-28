# Alarmes no CloudWatch com aviso por e-mail (SNS), painel e orçamento do projeto.

resource "aws_sns_topic" "alertas" {
  name = "${var.projeto}-alertas"
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alertas.arn
  protocol  = "email"
  endpoint  = var.email_alertas
}

resource "aws_cloudwatch_metric_alarm" "dlq_com_mensagem" {
  alarm_name          = "${var.projeto}-dlq-com-mensagem"
  alarm_description   = "Algum pedido falhou 3 vezes na cozinha e foi para a DLQ."
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  dimensions          = { QueueName = aws_sqs_queue.dlq.name }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alertas.arn]
  ok_actions          = [aws_sns_topic.alertas.arn]
}

resource "aws_cloudwatch_metric_alarm" "erros_lambda" {
  for_each = local.funcoes

  alarm_name          = "${var.projeto}-${each.key}-erros"
  alarm_description   = "A Lambda ${each.key} terminou com erro."
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = { FunctionName = aws_lambda_function.funcao[each.key].function_name }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alertas.arn]
}

resource "aws_cloudwatch_metric_alarm" "latencia_api" {
  alarm_name          = "${var.projeto}-api-latencia"
  alarm_description   = "p90 da latência da API acima de 2 s por 15 minutos."
  namespace           = "AWS/ApiGateway"
  metric_name         = "Latency"
  dimensions          = { ApiId = aws_apigatewayv2_api.http.id, Stage = "$default" }
  extended_statistic  = "p90"
  period              = 300
  evaluation_periods  = 3
  threshold           = 2000
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alertas.arn]
}

resource "aws_cloudwatch_dashboard" "painel" {
  dashboard_name = var.projeto

  dashboard_body = jsonencode({
    widgets = [
      {
        type       = "metric"
        x          = 0
        y          = 0
        width      = 12
        height     = 6
        properties = {
          title   = "Pedidos criados e prontos"
          region  = var.regiao
          stat    = "Sum"
          period  = 300
          metrics = [
            ["Casquinha", "PedidosCriados", "service", var.projeto],
            ["Casquinha", "PedidosProntos", "service", var.projeto],
            ["Casquinha", "FalhasCozinha", "service", var.projeto],
          ]
        }
      },
      {
        type       = "metric"
        x          = 12
        y          = 0
        width      = 12
        height     = 6
        properties = {
          title   = "Fila e DLQ"
          region  = var.regiao
          stat    = "Maximum"
          period  = 300
          metrics = [
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.pedidos.name],
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.dlq.name],
          ]
        }
      },
      {
        type       = "metric"
        x          = 0
        y          = 6
        width      = 12
        height     = 6
        properties = {
          title   = "Latência da API (p50 e p90, ms)"
          region  = var.regiao
          period  = 300
          metrics = [
            ["AWS/ApiGateway", "Latency", "ApiId", aws_apigatewayv2_api.http.id, "Stage", "$default", { stat = "p50" }],
            ["AWS/ApiGateway", "Latency", "ApiId", aws_apigatewayv2_api.http.id, "Stage", "$default", { stat = "p90" }],
          ]
        }
      },
      {
        type       = "metric"
        x          = 12
        y          = 6
        width      = 12
        height     = 6
        properties = {
          title   = "Erros das Lambdas"
          region  = var.regiao
          stat    = "Sum"
          period  = 300
          metrics = [
            for nome, _ in local.funcoes :
            ["AWS/Lambda", "Errors", "FunctionName", aws_lambda_function.funcao[nome].function_name]
          ]
        }
      },
    ]
  })
}

# Orçamento mensal da conta, sem contar créditos: avisa no primeiro centavo de gasto real.
resource "aws_budgets_budget" "projeto" {
  name         = "${var.projeto}-mensal"
  budget_type  = "COST"
  limit_amount = tostring(var.limite_orcamento_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  cost_types {
    include_credit = false
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 1
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.email_alertas]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.email_alertas]
  }
}
