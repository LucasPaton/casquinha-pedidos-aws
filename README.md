<p align="center"><img src="docs/banner.svg" width="100%" alt="Casquinha · pedidos serverless na AWS, com o mascote: um caranguejo laranja de chapéu de chef"></p>

<p align="center">
  <a href="https://github.com/LucasPaton/casquinha-pedidos-aws/actions/workflows/ci.yml"><img src="https://github.com/LucasPaton/casquinha-pedidos-aws/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python_3.12-0A2231?style=flat-square&logo=python&logoColor=F97316" alt="Python 3.12">
  <img src="https://img.shields.io/badge/AWS_Lambda-0A2231?style=flat-square&logo=awslambda&logoColor=F97316" alt="AWS Lambda">
  <img src="https://img.shields.io/badge/DynamoDB-0A2231?style=flat-square&logo=amazondynamodb&logoColor=F97316" alt="DynamoDB">
  <img src="https://img.shields.io/badge/Amazon_SQS-0A2231?style=flat-square&logo=amazonsqs&logoColor=F97316" alt="Amazon SQS">
  <img src="https://img.shields.io/badge/Terraform-0A2231?style=flat-square&logo=terraform&logoColor=F97316" alt="Terraform">
  <img src="https://img.shields.io/badge/custo-~US$_0%2Fm%C3%AAs-0A2231?style=flat-square" alt="Custo perto de zero">
</p>

**A Casquinha é uma lanchonete de frutos do mar fictícia: o cliente faz o pedido, a API responde
`202` na hora e a cozinha trabalha a partir de uma fila. Tudo serverless, com infraestrutura como
código, deploy sem chave guardada e custo perto de zero.**

A API (FastAPI numa Lambda) grava o pedido no DynamoDB e publica no SQS. A Lambda da cozinha leva o
pedido de `RECEBIDO` a `PRONTO`, gera o comprovante no S3 e, se algo falhar 3 vezes, a mensagem cai
na DLQ e um alarme manda e-mail.

**[O que demonstra](#o-que-o-projeto-demonstra) · [Arquitetura](#arquitetura) · [Rotas](#rotas-da-api) · [Rodar local](#como-rodar-e-testar-local) · [Custo](#custo) · [Deploy](#deploy-na-aws)**

![Arquitetura: cliente, API Gateway com Cognito, Lambda api, DynamoDB, fila SQS, Lambda cozinha, S3, DLQ, CloudWatch e SNS](docs/arquitetura.svg)

## O que o projeto demonstra

| O que as vagas pedem | Onde está aqui |
|---|---|
| **Lambda e API serverless** | FastAPI + Mangum atrás do API Gateway HTTP API (`app/api.py`) |
| **Filas e processamento assíncrono** | SQS com DLQ e redrive; falha parcial em lote com `batchItemFailures` (`app/cozinha.py`) |
| **NoSQL** | DynamoDB on-demand em tabela única, escrita condicional para idempotência e troca de status (`app/dados.py`) |
| **S3** | Comprovante HTML com expiração em 7 dias, bloqueio público, só HTTPS e URL pré-assinada |
| **Segurança e IAM** | Cognito + autorizador JWT, grupos `cliente`/`cozinha`, um papel de permissão mínima por Lambda |
| **IaC** | Tudo em Terraform (`infra/`), inclusive o cardápio inicial e o orçamento |
| **CI/CD** | GitHub Actions: ruff, pytest e `terraform validate` a cada push; deploy por OIDC, sem chave da AWS no GitHub |
| **Observabilidade** | Powertools (logs JSON, métricas EMF, X-Ray), painel e alarmes no CloudWatch com e-mail pelo SNS |
| **Testes** | 25 testes com `moto` (AWS simulada): idempotência, permissão por grupo, falha parcial e DLQ |

## Arquitetura

```mermaid
flowchart LR
    C["Cliente / painel da cozinha"] -- HTTPS --> GW["API Gateway<br/>HTTP API + JWT"]
    GW -. valida token .-> COG["Cognito<br/>grupos cliente e cozinha"]
    GW --> API["Lambda api<br/>FastAPI + Mangum"]
    API -- "grava RECEBIDO<br/>(Idempotency-Key)" --> DB[("DynamoDB<br/>tabela única")]
    API -- publica --> Q["SQS pedidos"]
    Q --> K["Lambda cozinha"]
    K -- "EM_PREPARO → PRONTO" --> DB
    K -- comprovante HTML --> S3["S3<br/>expira em 7 dias"]
    Q -. "3 falhas" .-> DLQ["SQS DLQ"]
    DLQ --> CW["Alarme CloudWatch"] --> SNS["SNS e-mail"]
```

| Peça | Arquivo | Papel |
|---|---|---|
| API | `app/api.py` | Rotas, validação com Pydantic, `202` e publicação na fila |
| Autenticação | `app/auth.py` | Lê os claims do autorizador JWT (`sub`, `cognito:groups`); modo local para desenvolvimento |
| Dados | `app/dados.py` | DynamoDB (tabela única), SQS e S3 |
| Cozinha | `app/cozinha.py` | Consome a fila, troca o status, gera o comprovante, devolve só as falhas |
| Infra | `infra/*.tf` | API Gateway, Cognito, Lambdas, DynamoDB, SQS, S3, alarmes, OIDC, orçamento |
| Testes | `tests/` | Unidade e integração com `moto`, passando pelos handlers reais das Lambdas |

**Tabela única no DynamoDB**

| Entidade | PK | SK |
|---|---|---|
| Item do cardápio | `CARDAPIO` | `ITEM#<item_id>` |
| Pedido | `PEDIDO#<id>` | `PEDIDO` |

**Status do pedido:** `RECEBIDO` → `EM_PREPARO` → `PRONTO` (automático, pela cozinha) → `ENTREGUE`
ou `CANCELADO` (pela cozinha, via `PATCH`).

## Rotas da API

| Método | Rota | Quem | Descrição |
|---|---|---|---|
| GET | `/cardapio` | público | Itens e preços (em centavos) |
| POST | `/pedidos` | logado | Cria o pedido; exige o cabeçalho `Idempotency-Key`; responde `202` |
| GET | `/pedidos/{id}` | dono ou cozinha | Consulta o pedido (para os outros, `404`) |
| GET | `/pedidos/{id}/comprovante` | dono ou cozinha | Link temporário (5 min) do comprovante no S3; `409` antes de `PRONTO` |
| PATCH | `/pedidos/{id}/status` | grupo `cozinha` | Muda o status; `409` se já estiver encerrado |
| GET | `/docs` | público | Documentação OpenAPI interativa |

O preço sempre vem do cardápio, nunca do cliente. Repetir o `POST` com a mesma `Idempotency-Key`
devolve o mesmo pedido; a mesma chave com outro corpo dá `422`.

```json
POST /pedidos
Idempotency-Key: 9b1d4c2e-pedido-ana-01

{"itens": [{"item_id": "casquinha-siri", "quantidade": 2}, {"item_id": "suco-caju", "quantidade": 1}]}
```

## Como rodar e testar local

Requisito: Python 3.12. Não precisa de conta na AWS nem de Docker.

```bash
git clone https://github.com/LucasPaton/casquinha-pedidos-aws.git
cd casquinha-pedidos-aws
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

ruff check . && ruff format --check .
pytest                                          # 25 testes, AWS simulada com moto
```

### Subir a API local

O servidor do `moto` faz o papel da AWS. A autenticação fica no **modo local** (`AUTH_MODO=local`):
a identidade vem dos cabeçalhos `X-Usuario` e `X-Grupos`, sem Cognito. Na AWS esse modo nunca é
ligado: o Terraform fixa `AUTH_MODO=jwt` e a identidade só vem do autorizador do API Gateway.

```bash
set -a; . ./.env.example; set +a        # variáveis do ambiente local (nenhum segredo)
moto_server -p 5000 &                   # "AWS" local
python scripts/local.py preparar        # cria tabela, fila, DLQ e bucket; semeia o cardápio
uvicorn app.api:app --reload &          # API em http://localhost:8000/docs
python scripts/local.py cozinha         # a cozinha consumindo a fila
```

Em outro terminal:

```bash
curl localhost:8000/cardapio
curl -X POST localhost:8000/pedidos -H 'Content-Type: application/json' \
  -H 'X-Usuario: ana' -H 'Idempotency-Key: pedido-ana-0001' \
  -d '{"itens":[{"item_id":"casquinha-siri","quantidade":2}]}'
curl localhost:8000/pedidos/<id> -H 'X-Usuario: ana'                  # RECEBIDO → PRONTO
curl localhost:8000/pedidos/<id>/comprovante -H 'X-Usuario: ana'      # URL pré-assinada
curl -X PATCH localhost:8000/pedidos/<id>/status -H 'X-Usuario: chef' -H 'X-Grupos: cozinha' \
  -H 'Content-Type: application/json' -d '{"status":"ENTREGUE"}'
```

## Custo

Pensado para a conta no plano gratuito: **~US$ 0 por mês**, podendo ficar no ar o tempo todo.

| Peça | Por que fica perto de zero |
|---|---|
| Lambda (ARM, 256 MB) | 1 milhão de requisições/mês no nível gratuito; Graviton custa menos por ms |
| API Gateway HTTP API | mais barata que a REST API; limite de 10 req/s protege de abuso |
| DynamoDB on-demand | cobra por requisição, nada parado; 25 GB sempre grátis |
| SQS, SNS, Cognito | volumes de demonstração ficam no nível gratuito |
| S3 | comprovantes expiram em 7 dias |
| CloudWatch | logs com retenção de 7 dias, 4 alarmes e 1 painel dentro do gratuito |

**O que foi evitado de propósito:** NAT Gateway, ALB, RDS/Aurora, Lambdas dentro de VPC, EKS e
Fargate. Um orçamento no Terraform (`include_credit = false`) avisa por e-mail no primeiro centavo
de gasto real, e a cozinha consome a fila com no máximo 2 execuções em paralelo.

## Deploy na AWS

> **No ar:** [https://x9h9vm0r82.execute-api.us-east-1.amazonaws.com/docs](https://x9h9vm0r82.execute-api.us-east-1.amazonaws.com/docs) (OpenAPI) · [https://x9h9vm0r82.execute-api.us-east-1.amazonaws.com/cardapio](https://x9h9vm0r82.execute-api.us-east-1.amazonaws.com/cardapio) (rota pública).
> O primeiro apply rodou pelo AWS CloudShell; os próximos vão pelo workflow `Deploy` (OIDC).

1. Criar um usuário IAM (não usar o root) e, uma vez, o bucket do estado do Terraform.
2. `./scripts/empacotar.sh` monta o pacote das Lambdas para arm64.
3. Em `infra/`: copiar `backend.hcl.example` e `terraform.tfvars.example`, depois
   `terraform init -backend-config=backend.hcl` e `terraform apply`. O primeiro apply é local e cria
   o papel `github-deploy-casquinha`, que o GitHub assume via OIDC.
4. No GitHub: segredo `AWS_DEPLOY_ROLE_ARN` (saída `papel_deploy_arn`) e variáveis `AWS_REGION`,
   `TF_BUCKET_ESTADO` e `EMAIL_ALERTAS`. A partir daí, `Deploy` roda pelo Actions.
5. Confirmar a inscrição do SNS no e-mail e colocar um usuário no grupo `cozinha` pelo Cognito.

## Decisões técnicas

- **Idempotência sem tabela extra.** O id do pedido é um UUIDv5 de (usuário, `Idempotency-Key`), então
  a mesma chave cai sempre no mesmo item e um único `PutItem` condicional resolve. Uma repetição
  com o pedido ainda `RECEBIDO` publica de novo na fila, o que cobre a publicação que falhou; a
  cozinha ignora a entrega repetida.
- **Troca de status condicional.** Toda mudança usa `ConditionExpression` sobre o status atual. Duas
  entregas da mesma mensagem não preparam o pedido duas vezes, e a cozinha não ressuscita um pedido
  cancelado.
- **Falha parcial em lote.** A cozinha devolve só os `messageId` que falharam; o resto do lote é
  apagado. Depois de 3 entregas o redrive do SQS manda para a DLQ, sem código extra.
- **A Lambda não valida token.** Quem valida é o autorizador JWT do API Gateway; a Lambda só lê os
  claims do evento e nunca aceita identidade vinda de cabeçalho em produção.
- **Deploy sem chave.** O GitHub Actions troca o token OIDC por credenciais temporárias de um papel
  que só a branch `main` assume. As permissões de IAM desse papel valem só para papéis
  `casquinha-*`, então ele não consegue aumentar as próprias permissões.

## Próximos passos

- Teste de ponta a ponta contra o ambiente na AWS, com usuário de teste no Cognito.
- Ligar o workflow de deploy no push da `main` e `terraform plan` comentado nos PRs.
- Página estática simples com o cardápio.
- Listagem dos pedidos do cliente (índice secundário no DynamoDB).

## Autor

Lucas Paton · [LinkedIn](https://www.linkedin.com/in/lucas-paton-120620268) · [GitHub](https://github.com/LucasPaton)
