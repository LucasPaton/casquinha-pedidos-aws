# Deploy pelo GitHub Actions sem chave guardada: o workflow troca o token OIDC do GitHub por
# credenciais temporárias deste papel, e só a branch main do repositório pode assumi-lo.
#
# O papel não tem o prefixo do projeto de propósito: as permissões de IAM abaixo valem só para
# papéis "casquinha-*", então o deploy não consegue aumentar as próprias permissões.

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

resource "aws_iam_role" "deploy" {
  name = "github-deploy-${var.projeto}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "repo:${var.github_repo}:ref:refs/heads/main"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "deploy" {
  name = "terraform-${var.projeto}"
  role = aws_iam_role.deploy.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "EstadoDoTerraform"
        Effect = "Allow"
        Action = ["s3:ListBucket", "s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
        Resource = [
          "arn:aws:s3:::${var.bucket_estado}",
          "arn:aws:s3:::${var.bucket_estado}/*",
        ]
      },
      {
        Sid    = "RecursosDoProjeto"
        Effect = "Allow"
        Action = ["lambda:*", "dynamodb:*", "sqs:*", "s3:*", "sns:*", "logs:*"]
        Resource = [
          "arn:aws:lambda:${var.regiao}:${local.conta}:function:${var.projeto}-*",
          "arn:aws:dynamodb:${var.regiao}:${local.conta}:table/${var.projeto}",
          "arn:aws:sqs:${var.regiao}:${local.conta}:${var.projeto}-*",
          "arn:aws:s3:::${var.projeto}-comprovantes-*",
          "arn:aws:s3:::${var.projeto}-site-*",
          "arn:aws:sns:${var.regiao}:${local.conta}:${var.projeto}-*",
          "arn:aws:logs:${var.regiao}:${local.conta}:log-group:/aws/lambda/${var.projeto}-*",
          "arn:aws:logs:${var.regiao}:${local.conta}:log-group:/aws/apigateway/${var.projeto}*",
        ]
      },
      {
        # Serviços cujos ARNs só existem depois de criados (ou que não aceitam ARN na ação).
        Sid    = "ServicosSemArnPrevisivel"
        Effect = "Allow"
        Action = [
          "apigateway:*",
          "cognito-idp:*",
          "cloudfront:*", # distribuição, OAC e políticas gerenciadas (ARN só existe depois de criar)
          "cloudwatch:*",
          "budgets:*",
          "events:*", # regra que agenda o movimento de demonstração
          "lambda:CreateEventSourceMapping",
          "lambda:GetEventSourceMapping",
          "lambda:UpdateEventSourceMapping",
          "lambda:DeleteEventSourceMapping",
          "lambda:ListEventSourceMappings",
          "logs:DescribeLogGroups",
          "logs:ListTagsForResource",
          "sts:GetCallerIdentity",
        ]
        Resource = "*"
      },
      {
        Sid    = "PapeisDasLambdas"
        Effect = "Allow"
        Action = [
          "iam:CreateRole", "iam:DeleteRole", "iam:GetRole", "iam:UpdateRole", "iam:TagRole",
          "iam:UntagRole", "iam:UpdateAssumeRolePolicy", "iam:PutRolePolicy", "iam:GetRolePolicy",
          "iam:DeleteRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies",
          "iam:ListInstanceProfilesForRole", "iam:PassRole",
        ]
        Resource = "arn:aws:iam::${local.conta}:role/${var.projeto}-*"
      },
      {
        Sid    = "LerOProprioPapelEOProvedor"
        Effect = "Allow"
        Action = [
          "iam:GetRole", "iam:GetRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies",
          "iam:GetOpenIDConnectProvider",
        ]
        Resource = [
          aws_iam_openid_connect_provider.github.arn,
          "arn:aws:iam::${local.conta}:role/github-deploy-${var.projeto}",
        ]
      },
    ]
  })
}
