output "api_url" {
  description = "Endereço público da API (a documentação fica em /docs)."
  value       = aws_apigatewayv2_api.http.api_endpoint
}

output "site_url" {
  description = "Endereço do site do restaurante (CloudFront)."
  value       = local.site_url
}

output "site_bucket" {
  description = "Bucket privado do site; o deploy envia o build do front para cá."
  value       = aws_s3_bucket.site.bucket
}

output "cognito_login_url" {
  value = "https://${aws_cognito_user_pool_domain.login.domain}.auth.${var.regiao}.amazoncognito.com"
}

output "cognito_user_pool_id" {
  value = aws_cognito_user_pool.usuarios.id
}

output "cognito_client_id" {
  value = aws_cognito_user_pool_client.app.id
}

output "bucket_comprovantes" {
  value = aws_s3_bucket.comprovantes.bucket
}

output "fila_url" {
  value = aws_sqs_queue.pedidos.url
}

output "dlq_url" {
  value = aws_sqs_queue.dlq.url
}

output "papel_deploy_arn" {
  description = "Vai no segredo AWS_DEPLOY_ROLE_ARN do repositório no GitHub."
  value       = aws_iam_role.deploy.arn
}
