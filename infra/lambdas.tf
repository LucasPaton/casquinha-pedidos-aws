# As duas Lambdas (ARM, Python 3.12), cada uma com o seu papel de permissão mínima.
# O pacote é montado por scripts/empacotar.sh em build/pacote (dependências para arm64 + app/).

data "archive_file" "pacote" {
  type        = "zip"
  source_dir  = "${path.module}/../build/pacote"
  output_path = "${path.module}/../build/pacote.zip"
}

locals {
  funcoes = {
    api = {
      handler = "app.api.handler"
      timeout = 10
    }
    cozinha = {
      handler = "app.cozinha.handler"
      timeout = 30
    }
    demo = {
      handler = "app.demo.handler"
      timeout = 30
    }
  }

  ambiente_comum = {
    TABELA                       = aws_dynamodb_table.principal.name
    FILA_URL                     = aws_sqs_queue.pedidos.url
    BUCKET                       = aws_s3_bucket.comprovantes.bucket
    AUTH_MODO                    = "jwt"
    POWERTOOLS_SERVICE_NAME      = var.projeto
    POWERTOOLS_METRICS_NAMESPACE = "Casquinha"
    POWERTOOLS_LOG_LEVEL         = "INFO"
    HORARIO                      = var.horario
    DIAS_FECHADOS                = join(",", var.dias_fechados)
    PEDIDO_MINIMO_CENTAVOS       = tostring(var.pedido_minimo_centavos)
    TAXA_ENTREGA_CENTAVOS        = tostring(var.taxa_entrega_centavos)
    PREVISAO_RETIRADA            = var.previsao_retirada
    PREVISAO_ENTREGA             = var.previsao_entrega
  }

  # Permissões de cada função, além de logs e X-Ray (comuns às duas).
  permissoes = {
    api = [
      {
        # TransactWriteItems não é uma ação de IAM: a transação exige as ações de cada operação
        # (Put, Update, ConditionCheck).
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:DeleteItem",
          "dynamodb:ConditionCheckItem", "dynamodb:Query",
        ]
        Resource = [aws_dynamodb_table.principal.arn, "${aws_dynamodb_table.principal.arn}/index/GSI1"]
      },
      {
        Effect   = "Allow"
        Action   = "sqs:SendMessage"
        Resource = aws_sqs_queue.pedidos.arn
      },
      {
        # Necessário para assinar a URL pré-assinada do comprovante.
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "${aws_s3_bucket.comprovantes.arn}/comprovantes/*"
      },
    ]
    # Movimento de demonstração (app/demo.py): só a tabela, sem fila e sem bucket.
    demo = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem",
          "dynamodb:ConditionCheckItem", "dynamodb:Query",
        ]
        Resource = [aws_dynamodb_table.principal.arn, "${aws_dynamodb_table.principal.arn}/index/GSI1"]
      },
    ]
    cozinha = [
      {
        Effect   = "Allow"
        Action   = ["dynamodb:GetItem", "dynamodb:UpdateItem"]
        Resource = aws_dynamodb_table.principal.arn
      },
      {
        Effect   = "Allow"
        Action   = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"]
        Resource = aws_sqs_queue.pedidos.arn
      },
      {
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = "${aws_s3_bucket.comprovantes.arn}/comprovantes/*"
      },
    ]
  }
}

resource "aws_cloudwatch_log_group" "funcao" {
  for_each          = local.funcoes
  name              = "/aws/lambda/${var.projeto}-${each.key}"
  retention_in_days = 7 # log guardado para sempre custa; 7 dias bastam para a demo
}

resource "aws_iam_role" "funcao" {
  for_each = local.funcoes
  name     = "${var.projeto}-${each.key}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "funcao" {
  for_each = local.funcoes
  name     = "permissao-minima"
  role     = aws_iam_role.funcao[each.key].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat(local.permissoes[each.key], [
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.funcao[each.key].arn}:*"
      },
      {
        Effect   = "Allow"
        Action   = ["xray:PutTraceSegments", "xray:PutTelemetryRecords"]
        Resource = "*" # o X-Ray não aceita recurso específico
      },
    ])
  })
}

resource "aws_lambda_function" "funcao" {
  for_each = local.funcoes

  function_name    = "${var.projeto}-${each.key}"
  role             = aws_iam_role.funcao[each.key].arn
  handler          = each.value.handler
  runtime          = "python3.12"
  architectures    = ["arm64"] # Graviton: mais barato por ms que x86
  memory_size      = 256
  timeout          = each.value.timeout
  filename         = data.archive_file.pacote.output_path
  source_code_hash = data.archive_file.pacote.output_base64sha256

  environment {
    variables = local.ambiente_comum
  }

  tracing_config {
    mode = "Active"
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.funcao[each.key].name
  }

  depends_on = [aws_iam_role_policy.funcao]
}

# A cozinha consome a fila e devolve só as mensagens que falharam (falha parcial em lote).
resource "aws_lambda_event_source_mapping" "cozinha" {
  event_source_arn        = aws_sqs_queue.pedidos.arn
  function_name           = aws_lambda_function.funcao["cozinha"].arn
  batch_size              = 10
  function_response_types = ["ReportBatchItemFailures"]

  scaling_config {
    maximum_concurrency = 2 # mínimo permitido; segura o custo e a conta nova
  }
}
