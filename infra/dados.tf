# DynamoDB (tabela única), fila SQS com DLQ e bucket S3 dos comprovantes.

locals {
  conta    = data.aws_caller_identity.atual.account_id
  cardapio = jsondecode(file("${path.module}/../app/cardapio.json"))
}

resource "aws_dynamodb_table" "principal" {
  name         = var.projeto
  billing_mode = "PAY_PER_REQUEST" # on-demand: sem custo parado
  hash_key     = "PK"
  range_key    = "SK"

  attribute {
    name = "PK"
    type = "S"
  }

  attribute {
    name = "SK"
    type = "S"
  }
}

# O cardápio nasce com a infraestrutura, a partir do mesmo JSON usado nos testes.
resource "aws_dynamodb_table_item" "cardapio" {
  for_each = { for item in local.cardapio : item.id => item }

  table_name = aws_dynamodb_table.principal.name
  hash_key   = aws_dynamodb_table.principal.hash_key
  range_key  = aws_dynamodb_table.principal.range_key

  item = jsonencode({
    PK             = { S = "CARDAPIO" }
    SK             = { S = "ITEM#${each.key}" }
    id             = { S = each.value.id }
    nome           = { S = each.value.nome }
    descricao      = { S = each.value.descricao }
    preco_centavos = { N = tostring(each.value.preco_centavos) }
  })
}

resource "aws_sqs_queue" "dlq" {
  name                      = "${var.projeto}-pedidos-dlq"
  message_retention_seconds = 1209600 # 14 dias para investigar
  sqs_managed_sse_enabled   = true
}

resource "aws_sqs_queue" "pedidos" {
  name                       = "${var.projeto}-pedidos"
  visibility_timeout_seconds = 180 # 6x o timeout da Lambda da cozinha, como a AWS recomenda
  message_retention_seconds  = 345600
  sqs_managed_sse_enabled    = true

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq.arn
    maxReceiveCount     = 3
  })
}

resource "aws_sqs_queue_redrive_allow_policy" "dlq" {
  queue_url = aws_sqs_queue.dlq.id

  redrive_allow_policy = jsonencode({
    redrivePermission = "byQueue"
    sourceQueueArns   = [aws_sqs_queue.pedidos.arn]
  })
}

resource "aws_s3_bucket" "comprovantes" {
  bucket        = "${var.projeto}-comprovantes-${local.conta}"
  force_destroy = true # só comprovantes de demonstração, que expiram em 7 dias
}

resource "aws_s3_bucket_public_access_block" "comprovantes" {
  bucket                  = aws_s3_bucket.comprovantes.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "comprovantes" {
  bucket = aws_s3_bucket.comprovantes.id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "comprovantes" {
  bucket = aws_s3_bucket.comprovantes.id

  rule {
    id     = "expira-em-7-dias"
    status = "Enabled"

    filter {
      prefix = "comprovantes/"
    }

    expiration {
      days = 7
    }

    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}

# Recusa qualquer acesso sem HTTPS.
resource "aws_s3_bucket_policy" "comprovantes" {
  bucket     = aws_s3_bucket.comprovantes.id
  depends_on = [aws_s3_bucket_public_access_block.comprovantes]

  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{
      Sid       = "SomenteHTTPS"
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:*"
      Resource  = [aws_s3_bucket.comprovantes.arn, "${aws_s3_bucket.comprovantes.arn}/*"]
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
}
