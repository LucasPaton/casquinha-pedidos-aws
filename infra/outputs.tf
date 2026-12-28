output "api_url" {
  description = "Endereço público da API (a documentação fica em /docs)."
  value       = aws_apigatewayv2_api.http.api_endpoint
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
