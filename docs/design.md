# Casquinha: pedidos de uma lanchonete de frutos do mar, serverless na AWS

Desenho para aprovação, 28/12/2026. Nada foi construído ainda.

## Por quê

Projeto de portfólio para vagas júnior remotas de backend, DevOps e dados. Ele substitui a vitrine do
`gestao-pedidos-aws`, que continua como está, como protótipo. O objetivo é mostrar **AWS de verdade**
(deploy real, com link) cobrindo o que as vagas pedem: CI/CD, observabilidade, IaC, segurança/IAM,
filas, Lambda, S3 e NoSQL.

**Restrição principal:** custo zero. A conta está no plano Free (6 meses, até US$ 200 em créditos,
fecha sozinha no fim) e já tem orçamento de gasto zero com alerta por e-mail.

## Identidade

- **Nome:** Casquinha, de casquinha de siri. Lanchonete de frutos do mar fictícia.
- **Mascote:** um caranguejo laranja de chapéu de chef. Arte própria, sem referência a desenhos existentes.
- **Repositório:** `casquinha-pedidos-aws`, público, com banner e prévia social no padrão dos outros projetos.

## Abordagens consideradas

| | Serverless (escolhida) | EC2 com Docker |
|---|---|---|
| Custo | ~US$ 0/mês, pode ficar online sempre | ~US$ 18/mês, gasta os créditos em uns 5 meses |
| Vagas | Lambda, S3, API Gateway, NoSQL | Linux, servidor, SQL na AWS |
| Manutenção | nada a ligar/desligar | patch, disco, máquina ligada |

Escolhida pelo usuário: **serverless**. SQL relacional já aparece em outros projetos do portfólio.

## Arquitetura

```
Cliente / painel da cozinha
   │  HTTPS
API Gateway (HTTP API) + autorizador JWT do Cognito
   │
Lambda "api" (FastAPI + Mangum)
   ├─ grava o pedido no DynamoDB (status RECEBIDO), com chave de idempotência
   └─ publica no SQS "pedidos"
            │
       Lambda "cozinha" (consome a fila)
            ├─ RECEBIDO → EM_PREPARO → PRONTO (simulado)
            ├─ gera o comprovante (HTML/PDF) e salva no S3
            └─ falhou 3x → DLQ → alarme no CloudWatch → e-mail (SNS)
```

**Rotas**
- `GET /cardapio`: público.
- `POST /pedidos`: cliente logado; cabeçalho `Idempotency-Key` evita pedido duplicado; responde `202`.
- `GET /pedidos/{id}`: o dono do pedido ou a cozinha.
- `GET /pedidos/{id}/comprovante`: link temporário (URL pré-assinada) do S3.
- `PATCH /pedidos/{id}/status`: só o grupo `cozinha`.
- `GET /docs`: documentação OpenAPI.

## Peças da AWS e custo

| Peça | Para quê | Custo esperado |
|---|---|---|
| API Gateway HTTP API | HTTPS e roteamento | 0 (nível gratuito) |
| Lambda (2 funções, Python 3.12, ARM) | API e cozinha | 0 |
| DynamoDB (on-demand, 1 tabela) | pedidos e cardápio | 0 (25 GB sempre grátis) |
| SQS + DLQ | fila da cozinha | 0 |
| S3 | comprovantes, com expiração automática em 7 dias | ~0 |
| Cognito | login, grupos `cliente` e `cozinha` | 0 |
| CloudWatch + SNS | logs JSON, rastreamento X-Ray, painel, 2–3 alarmes | 0 dentro do nível grátis |
| IAM + OIDC do GitHub | deploy sem chave salva; papéis com permissão mínima | 0 |

**Evitar:** NAT Gateway, ALB, RDS/Aurora, VPC para as Lambdas, EKS e Fargate.

## Qualidade e entrega

- **Testes:** pytest com `moto` (AWS simulada) para unidade e integração; teste de ponta a ponta contra o ambiente real depois do deploy.
- **CI/CD (GitHub Actions):** lint (ruff), testes e `terraform plan` em PR; `terraform apply` na `main` via OIDC.
- **Observabilidade:** AWS Lambda Powertools (logs estruturados, métricas, tracing), painel no CloudWatch, alarmes (DLQ com mensagem, erros da Lambda, latência da API).
- **Segurança:** cada Lambda com papel próprio e permissão mínima, nada de credencial no repositório, usuário IAM separado do root.
- **README:** diagrama, link da demo, como testar em 1 minuto, decisões e custo.

## Não-objetivos

- Pagamento real, app mobile e frontend elaborado. No máximo, uma página estática simples com o cardápio.
- Multi-região, Kubernetes.

## Decisões deixadas para quem constrói

- Formato do comprovante (HTML simples ou PDF).
- Estrutura de pastas e nomes internos.
- Se a página estática do cardápio entra agora ou numa segunda etapa.
