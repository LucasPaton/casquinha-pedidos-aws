# Site do restaurante: bucket S3 privado servido pelo CloudFront com OAC (Origin Access Control).
# Ninguém acessa o bucket direto; só esta distribuição do CloudFront, assinando cada pedido.

locals {
  site_url = "https://${aws_cloudfront_distribution.site.domain_name}"
}

resource "aws_s3_bucket" "site" {
  bucket        = "${var.projeto}-site-${local.conta}"
  force_destroy = true # só o build do front, que o deploy recria
}

resource "aws_s3_bucket_public_access_block" "site" {
  bucket                  = aws_s3_bucket.site.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "site" {
  bucket = aws_s3_bucket.site.id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_cloudfront_origin_access_control" "site" {
  name                              = "${var.projeto}-site"
  description                       = "CloudFront lendo o bucket privado do site"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

data "aws_cloudfront_cache_policy" "otimizado" {
  name = "Managed-CachingOptimized"
}

data "aws_cloudfront_response_headers_policy" "seguranca" {
  name = "Managed-SecurityHeadersPolicy" # HSTS, nosniff, X-Frame-Options, Referrer-Policy
}

resource "aws_cloudfront_distribution" "site" {
  enabled             = true
  comment             = "${var.projeto}: site do restaurante"
  default_root_object = "index.html"
  price_class         = "PriceClass_100" # só América do Norte e Europa: o mais barato
  http_version        = "http2and3"

  origin {
    origin_id                = "s3-site"
    domain_name              = aws_s3_bucket.site.bucket_regional_domain_name
    origin_access_control_id = aws_cloudfront_origin_access_control.site.id
  }

  # Os arquivos com hash no nome ficam em cache; index.html e config.json vão com
  # Cache-Control: no-cache, então um deploy novo aparece sem precisar de invalidação.
  default_cache_behavior {
    target_origin_id           = "s3-site"
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = ["GET", "HEAD"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = data.aws_cloudfront_cache_policy.otimizado.id
    response_headers_policy_id = data.aws_cloudfront_response_headers_policy.seguranca.id
  }

  # Sem s3:ListBucket, arquivo inexistente volta 403; entrega o app (rotas são por #hash).
  custom_error_response {
    error_code            = 403
    response_code         = 200
    response_page_path    = "/index.html"
    error_caching_min_ttl = 60
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }
}

resource "aws_s3_bucket_policy" "site" {
  bucket     = aws_s3_bucket.site.id
  depends_on = [aws_s3_bucket_public_access_block.site]

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "SoOCloudFrontDesteSite"
        Effect    = "Allow"
        Principal = { Service = "cloudfront.amazonaws.com" }
        Action    = "s3:GetObject"
        Resource  = "${aws_s3_bucket.site.arn}/*"
        Condition = { StringEquals = { "AWS:SourceArn" = aws_cloudfront_distribution.site.arn } }
      },
      {
        Sid       = "SomenteHTTPS"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource  = [aws_s3_bucket.site.arn, "${aws_s3_bucket.site.arn}/*"]
        Condition = { Bool = { "aws:SecureTransport" = "false" } }
      },
    ]
  })
}

# Configuração lida pelo front na inicialização. Fica fora do build: o mesmo pacote serve
# para qualquer ambiente, e o deploy do front nunca sobrescreve este arquivo.
resource "aws_s3_object" "config" {
  bucket        = aws_s3_bucket.site.id
  key           = "config.json"
  content_type  = "application/json"
  cache_control = "no-cache"

  content = jsonencode({
    api            = aws_apigatewayv2_api.http.api_endpoint
    auth           = "cognito"
    cognitoDominio = "https://${aws_cognito_user_pool_domain.login.domain}.auth.${var.regiao}.amazoncognito.com"
    clientId       = aws_cognito_user_pool_client.app.id
  })
}
