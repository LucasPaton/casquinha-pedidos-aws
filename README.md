<p align="center"><img src="docs/banner.svg" width="100%" alt="Casquinha · pedidos serverless na AWS, com o mascote: um caranguejo laranja de chapéu de chef"></p>

<p align="center">
  <a href="https://github.com/LucasPaton/casquinha-pedidos-aws/actions/workflows/ci.yml"><img src="https://github.com/LucasPaton/casquinha-pedidos-aws/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python_3.12-0A2231?style=flat-square&logo=python&logoColor=F97316" alt="Python 3.12">
  <img src="https://img.shields.io/badge/AWS_Lambda-0A2231?style=flat-square&logo=awslambda&logoColor=F97316" alt="AWS Lambda">
  <img src="https://img.shields.io/badge/DynamoDB-0A2231?style=flat-square&logo=amazondynamodb&logoColor=F97316" alt="DynamoDB">
  <img src="https://img.shields.io/badge/Amazon_SQS-0A2231?style=flat-square&logo=amazonsqs&logoColor=F97316" alt="Amazon SQS">
  <img src="https://img.shields.io/badge/CloudFront-0A2231?style=flat-square&logo=amazonwebservices&logoColor=F97316" alt="CloudFront">
  <img src="https://img.shields.io/badge/React_+_TypeScript-0A2231?style=flat-square&logo=react&logoColor=F97316" alt="React e TypeScript">
  <img src="https://img.shields.io/badge/Terraform-0A2231?style=flat-square&logo=terraform&logoColor=F97316" alt="Terraform">
  <img src="https://img.shields.io/badge/custo-~US$_0%2Fm%C3%AAs-0A2231?style=flat-square" alt="Custo perto de zero">
</p>

**A Casquinha é um restaurante de frutos do mar (fictício) em Vitória (ES). O cliente pede pelo
site, a cozinha trabalha num painel que se atualiza sozinho e a gerente controla o estoque do dia e
vê o fechamento. Tudo serverless na AWS, com infraestrutura como código, deploy sem chave guardada
e custo perto de zero.**

Por trás do site há regras de restaurante de verdade: preço calculado só no servidor, horário de
funcionamento, estoque do dia que **nunca vende a mesma última unidade duas vezes** (transação no
DynamoDB), cupom com limite de usos, pedido mínimo, taxa de entrega e uma máquina de estados que
devolve o estoque quando o pedido é cancelado.

**[Experimente](#experimente) · [Telas](#telas) · [O que demonstra](#o-que-o-projeto-demonstra) · [Regras de negócio](#regras-de-negócio) · [Arquitetura](#arquitetura) · [Testar em 1 minuto](#testar-em-1-minuto) · [Custo](#custo) · [Deploy](#deploy-na-aws)**

## Experimente

**[Abrir o site](https://d388yo78c0c7yd.cloudfront.net)** e entrar com uma das contas de demonstração
(senha de todas: `Casquinha2026`):

| Perfil | E-mail | O que dá para ver |
|---|---|---|
| Cliente | `cliente@example.com` | Fazer pedido (cartão de teste 4242, Pix ou dinheiro) e acompanhar |
| Cozinha | `cozinha@example.com` | Fila do dia e avançar os pedidos |
| Gerente | `gerente@example.com` | Fechamento por dia, semana, mês ou ano, mais vendidos, estoque do dia e a cozinha |

Também dá para criar a sua conta com o seu e-mail (com verificação); ela entra como cliente.
No horário de funcionamento, pedidos fictícios chegam e andam na cozinha a cada 10 minutos, então
a fila sempre tem pedidos em vários status. Cada dia abre com estoque padrão por categoria, e no
fechamento nenhum pedido fica pela metade: o que estava pronto ou na rua é entregue, o resto é
cancelado e devolve o estoque. Nada é cobrado: o restaurante é fictício.

**Para não estragar a vitrine de ninguém:** as contas só mexem no restaurante (pedidos, status e
estoque do dia, que volta sozinho à meia-noite), nunca na AWS nem no código. Os e-mails são do
domínio reservado `example.com`, então "esqueci a senha" não chega a ninguém, e o login só existe pela
tela do Cognito, cujos tokens não têm permissão para trocar a senha ou apagar a conta.

## Telas

Capturas do sistema rodando localmente (`AUTH_MODO=local`, AWS simulada com o moto). A gerência é a do
site no ar, num sábado da semana de demonstração (151 pedidos fictícios em 6 dias, `scripts/demo.py`).

| Cardápio | Pedido e carrinho |
|---|---|
| ![Página inicial do site: capa com o mascote, horário de funcionamento e cardápio por categoria](docs/telas/cardapio.png) | ![Moquecas com marcações serve 2, sem glúten e últimas unidades, e o carrinho com retirada ou entrega](docs/telas/moquecas-e-pedido.png) |
| **Acompanhamento do pedido** (atualiza sozinho) | **Painel da cozinha** |
| ![Pedido de entrega que saiu com o motoboy, com linha do tempo em cinco etapas, previsão de chegada e forma de pagamento](docs/telas/acompanhar.png) | ![Fila da cozinha em quatro colunas: recebido, em preparo, pronto e saiu para entrega, com a forma de pagamento em cada comanda](docs/telas/cozinha.png) |
| **Pagamento de demonstração: cartão de teste** | **Pagamento de demonstração: Pix fictício** |
| ![Etapa de pagamento com o aviso de demonstração e o cartão de teste 4242 já preenchido](docs/telas/pagamento-cartao.png) | ![Pix com QR Code fictício gerado no navegador e o botão de simular pagamento confirmado](docs/telas/pagamento-pix.png) |
| **Gerência: fechamento do dia (no ar)** | **Gerência: estoque do dia** |
| ![Faturamento, ticket médio, pedidos por status e mais vendidos](docs/telas/gerente.png) | ![Tabela de estoque com itens sem limite, esgotados e com unidades restantes](docs/telas/estoque.png) |

<p align="center"><img src="docs/telas/celular.png" width="260" alt="Site no celular, com a barra do carrinho fixa no rodapé"></p>

**Ícones próprios** (SVG desenhado à mão, sem imagem de terceiros): um por prato, um por categoria e um por perfil.
Vitrine em `web/icones.html` no modo de desenvolvimento.

![Grade com os ícones das seis categorias, dos três perfis e dos 26 pratos do cardápio](docs/telas/icones.png)

## O que o projeto demonstra

| O que as vagas pedem | Onde está aqui |
|---|---|
| **Lambda e API serverless** | FastAPI + Mangum atrás do API Gateway HTTP API (`app/api.py`) |
| **NoSQL com consistência** | DynamoDB em tabela única com `TransactWriteItems`: pedido + baixa de estoque + uso do cupom, tudo ou nada; escrita condicional na máquina de estados; GSI para os pedidos do dia (`app/dados.py`) |
| **Filas e processamento assíncrono** | SQS com DLQ e redrive; falha parcial em lote com `batchItemFailures` (`app/cozinha.py`) |
| **Front-end hospedado na AWS** | React + TypeScript num S3 privado servido pelo CloudFront com OAC (`infra/site.tf`) |
| **Segurança e IAM** | Cognito (managed login em português, com a marca da casa, e PKCE) + autorizador JWT; grupos `cliente`, `cozinha` e `gerente`; um papel de permissão mínima por Lambda; CORS só para o site; throttling no API Gateway |
| **IaC** | Tudo em Terraform (`infra/`): API, Lambdas, banco, filas, site, login, alarmes, orçamento e o cardápio |
| **CI/CD** | GitHub Actions: ruff, pytest, Vitest, build do front e `terraform validate` a cada push; deploy por OIDC, sem chave da AWS no GitHub |
| **Observabilidade** | Powertools (logs JSON, métricas EMF, X-Ray), painel e alarmes no CloudWatch com e-mail pelo SNS |
| **Testes** | 94 testes em Python com `moto` (regras, corridas simuladas, handlers reais das Lambdas) + 16 do front com Vitest + teste de carga |

## Regras de negócio

| Regra | Como funciona | Onde está testada |
|---|---|---|
| **Preço só no servidor** | O pedido não tem campo de preço. Subtotal, desconto, taxa e total saem do cardápio no banco | `tests/test_negocio.py` |
| **Horário de funcionamento** | 11:00–23:00, fechado às segundas, no fuso de Vitória. Fora do horário: `409` com a mensagem. Configurável no Terraform | `tests/test_regras.py`, `tests/test_negocio.py` (relógio fixo) |
| **Estoque do dia** | Cada dia abre com o estoque padrão por categoria e a gerente ajusta por item (ou "esgotado"). A baixa é atômica: dois pedidos simultâneos pela última unidade, só um leva | `tests/test_negocio.py`, `scripts/carga.py` |
| **Máquina de estados** | Retirada: `RECEBIDO → EM_PREPARO → PRONTO → ENTREGUE`. Entrega: `... → PRONTO → SAIU_PARA_ENTREGA → ENTREGUE`. Pular etapa, voltar ou cancelar comida pronta dá `409` | `tests/test_regras.py`, `tests/test_negocio.py` |
| **Previsão** | Retirada em 20–30 min e entrega em 40–55 min a partir do pedido, configuráveis no Terraform; a página de acompanhamento mostra a janela de horário | `tests/test_regras.py`, `tests/test_api.py` |
| **Pagamento de demonstração** | Cartão de crédito, Pix ou dinheiro (com troco). **Nada é cobrado.** O cartão de teste é validado só no navegador (Luhn e validade); a API recebe apenas a forma, a bandeira e o final `4242`, e recusa com `422` qualquer campo a mais, como número ou CVV. Troco menor que o total dá `422` | `tests/test_negocio.py`, `web/src/pagamento.test.ts` |
| **Cancelamento** | O cliente cancela só antes do preparo; a cozinha, até o preparo. Cancelar devolve estoque e uso do cupom na mesma transação | `tests/test_negocio.py` |
| **Cupom** | Percentual, limite de usos e validade, com uso atômico. Desconto só sobre os itens, nunca sobre a entrega. Para testar: `BEMVINDO10` | `tests/test_negocio.py` |
| **Pedido mínimo e entrega** | Mínimo de R$ 20,00 só na entrega (retirada sem mínimo); entrega R$ 8,00 com endereço obrigatório; retirada sem taxa | `tests/test_negocio.py`, `web/src/carrinho.test.ts` |
| **Idempotência** | Mesma `Idempotency-Key` devolve o mesmo pedido; o site gera uma chave por versão do pedido, então clique duplo não cria dois | `tests/test_api.py` |
| **Limite de requisições** | API Gateway: 10 req/s no geral, 5 req/s para criar pedido | `infra/api.tf` |

### A última moqueca

O teste `test_dois_pedidos_pela_ultima_unidade_so_um_leva` força a pior ordem possível: os dois
pedidos leem "resta 1" antes de qualquer um gravar. A condição `restante >= :q` dentro da
transação barra o segundo. O teste de carga faz o mesmo com 50 pedidos de verdade:

```text
$ python scripts/carga.py --n 50
50 pedidos simultâneos por 1 unidade de moqueca-peixe
  HTTP 202: 1  (pedido aceito)
  HTTP 409: 49  Moqueca capixaba de badejo esgotou.
  estoque restante: 0
OK: só um pedido levou a última unidade
```

## Arquitetura

![Arquitetura: navegador, CloudFront com S3, API Gateway com Cognito, Lambda api, DynamoDB, fila SQS, Lambda cozinha, S3, DLQ, CloudWatch e SNS](docs/arquitetura.svg)

```mermaid
flowchart LR
    B["Navegador<br/>site, cozinha, gerência"] -- HTTPS --> CF["CloudFront<br/>S3 privado (OAC)"]
    B -- "login (PKCE)" --> COG["Cognito managed login<br/>cliente, cozinha, gerente"]
    B -- "HTTPS + JWT" --> GW["API Gateway<br/>HTTP API + throttling"]
    GW -. valida token .-> COG
    GW --> API["Lambda api<br/>FastAPI + Mangum"]
    API -- "transação: pedido +<br/>estoque + cupom" --> DB[("DynamoDB<br/>tabela única + GSI")]
    API -- publica --> Q["SQS pedidos"]
    Q --> K["Lambda cozinha"]
    K -- comprovante HTML --> S3["S3<br/>expira em 7 dias"]
    K -- anexa comprovante --> DB
    Q -. "3 falhas" .-> DLQ["SQS DLQ"]
    DLQ --> CW["Alarme CloudWatch"] --> SNS["SNS e-mail"]
```

| Peça | Arquivo | Papel |
|---|---|---|
| Regras | `app/regras.py` | Horário, valores, máquina de estados e relatório, sem AWS (testável puro) |
| API | `app/api.py` | Rotas, validação com Pydantic, permissão por grupo, `202` e fila |
| Dados | `app/dados.py` | DynamoDB (transações, condições, GSI), SQS e S3 |
| Cozinha | `app/cozinha.py` | Consome a fila, gera o comprovante, devolve só as falhas |
| Site | `web/src/` | Cardápio e carrinho, acompanhamento, painéis da cozinha e da gerência, login PKCE |
| Infra | `infra/*.tf` | API Gateway, Cognito, Lambdas, DynamoDB, SQS, S3, CloudFront, alarmes, OIDC, orçamento |
| Testes | `tests/`, `web/src/*.test.ts`, `scripts/carga.py` | moto, Vitest e teste de carga |

**Tabela única no DynamoDB**

| Entidade | PK | SK | GSI1 |
|---|---|---|---|
| Item do cardápio | `CARDAPIO` | `ITEM#<id>` | |
| Estoque do dia | `ESTOQUE#<dia>` | `ITEM#<id>` | |
| Cupom | `CUPOM#<código>` | `CUPOM` | |
| Pedido | `PEDIDO#<id>` | `PEDIDO` | `DIA#<dia>` / `criado_em` |

### Rotas da API

| Método | Rota | Quem | Descrição |
|---|---|---|---|
| GET | `/loja` | público | Aberto agora?, horário, pedido mínimo e taxa |
| GET | `/cardapio` | público | Itens com categoria, marcações e estoque do dia (`restante`) |
| POST | `/pedidos` | logado | Cria o pedido (exige `Idempotency-Key`); responde `202` |
| GET | `/pedidos/{id}` | dono, cozinha | Consulta (para os outros, `404`) |
| POST | `/pedidos/{id}/cancelar` | dono | Cancela antes do preparo e devolve o estoque |
| GET | `/pedidos/{id}/comprovante` | dono, cozinha | Link temporário (5 min) do comprovante no S3 |
| PATCH | `/pedidos/{id}/status` | cozinha | Avança o status pela máquina de estados |
| GET | `/cozinha/pedidos` | cozinha | Pedidos do dia |
| PUT / DELETE | `/gerente/estoque/{item_id}` | gerente | Define o estoque do dia (0 = esgotado) / tira o limite |
| GET | `/gerente/relatorio?dia=` | gerente | Faturamento, ticket médio, pedidos por status, mais vendidos |
| GET | `/docs` | público | Documentação OpenAPI interativa |

```json
POST /pedidos
Idempotency-Key: 9b1d4c2e-pedido-marina-01

{"itens": [{"item_id": "moqueca-mista", "quantidade": 1}, {"item_id": "suco-caju", "quantidade": 2}],
 "tipo": "entrega", "nome": "Marina", "endereco": "Rua da Lama, 100, Jardim da Penha", "cupom": "BEMVINDO10"}
```

## Testar em 1 minuto

Requisitos: Python 3.12 e Node 22. Não precisa de conta na AWS nem de Docker.

```bash
git clone https://github.com/LucasPaton/casquinha-pedidos-aws.git && cd casquinha-pedidos-aws
python -m venv .venv && . .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest                                                # 94 testes, AWS simulada com moto
(cd web && npm ci && npm test)                        # 16 testes do front
```

### Subir o sistema inteiro local

O moto faz o papel da AWS e a autenticação fica no **modo local** (`AUTH_MODO=local`): o site
oferece três perfis de demonstração (cliente, cozinha e gerente) e a API lê a identidade dos
cabeçalhos `X-Usuario`/`X-Grupos`. Na AWS esse modo nunca é ligado: o Terraform fixa
`AUTH_MODO=jwt` e a identidade só vem do autorizador do API Gateway.

```bash
set -a; . ./.env.example; set +a       # variáveis do ambiente local (nenhum segredo)
python scripts/local.py aws & sleep 2  # "AWS" local na porta 5000
python scripts/local.py preparar       # tabela, fila, DLQ e bucket; cardápio e cupons
uvicorn app.api:app &                  # API em http://localhost:8000/docs
python scripts/local.py cozinha &      # a Lambda da cozinha consumindo a fila
(cd web && npm run dev)                # site em http://localhost:5173
python scripts/carga.py --n 50         # em outro terminal: a disputa pela última unidade
```

No `.env.example` a loja fica aberta 24 h para dar para testar a qualquer hora.

## Custo

Pensado para a conta no plano gratuito: **~US$ 0 por mês**, podendo ficar no ar o tempo todo.

| Peça | Por que fica perto de zero |
|---|---|
| Lambda (ARM, 256 MB) | 1 milhão de requisições/mês no nível gratuito; Graviton custa menos por ms |
| API Gateway HTTP API | mais barata que a REST API; throttling protege de abuso |
| DynamoDB on-demand | cobra por requisição, nada parado; 25 GB sempre grátis |
| CloudFront (`PriceClass_100`) | 1 TB e 10 milhões de requisições/mês sempre grátis |
| S3 | site de ~260 KB; comprovantes expiram em 7 dias |
| SQS, SNS, Cognito | volumes de demonstração ficam no nível gratuito (Cognito: 10 mil usuários ativos/mês) |
| CloudWatch | logs com retenção de 7 dias, 4 alarmes e 1 painel dentro do gratuito |
| EventBridge + Lambda `demo` | movimento a cada 10 min: ~4.300 execuções e ~20 mil gravações no DynamoDB por mês, centavos no pior caso |

**O que foi evitado de propósito:** NAT Gateway, ALB, RDS/Aurora, Lambdas dentro de VPC, WAF,
EKS e Fargate. Um orçamento no Terraform (`include_credit = false`) avisa por e-mail no primeiro
centavo de gasto real, e a cozinha consome a fila com no máximo 2 execuções em paralelo.

## Deploy na AWS

> **Site no ar:** [https://d388yo78c0c7yd.cloudfront.net](https://d388yo78c0c7yd.cloudfront.net) · **API:** [/docs](https://x9h9vm0r82.execute-api.us-east-1.amazonaws.com/docs).
> Restaurante fictício: o pagamento é de demonstração e nenhum pedido é cobrado ou entregue.

1. Criar um usuário IAM (não usar o root) e, uma vez, o bucket do estado do Terraform.
2. `./scripts/empacotar.sh` monta o pacote das Lambdas para arm64.
3. Em `infra/`: copiar `backend.hcl.example` e `terraform.tfvars.example`, depois
   `terraform init -backend-config=backend.hcl` e `terraform apply`. O primeiro apply é local e cria
   o papel `github-deploy-casquinha`, que o GitHub assume via OIDC. **Mudou a política desse papel
   (como na v2, que acrescentou CloudFront)? Rode esse apply local de novo**, porque o papel ainda
   não tem as permissões novas quando o Actions começa.
4. No GitHub: segredos `AWS_DEPLOY_ROLE_ARN` (saída `papel_deploy_arn`) e `EMAIL_ALERTAS`;
   variáveis `AWS_REGION` e `TF_BUCKET_ESTADO`. A partir daí, o workflow `Deploy` aplica o
   Terraform e publica o front no S3. O e-mail fica em segredo e a variável do Terraform é
   `sensitive`, então ele não aparece nos logs públicos.
5. Confirmar a inscrição do SNS no e-mail e, pelo console do Cognito, colocar os usuários da equipe
   nos grupos `cozinha` e `gerente`. O cliente se cadastra sozinho pela tela de login.
6. As contas de demonstração e o movimento a cada 10 minutos vêm do `infra/demo.tf`. Opcional: uma semana de pedidos fictícios para a gerência ter o que mostrar (o fechamento tem
   seletor de dia). Usa as mesmas regras da API e pode rodar de novo sem duplicar:
   `PYTHONPATH=build/pacote:. TABELA=casquinha python scripts/demo.py --dias 6`.

## Decisões técnicas

- **Uma transação por pedido.** Gravar o pedido, baixar o estoque e usar o cupom é uma
  `TransactWriteItems` só. Se qualquer condição falha, nada acontece; o índice da condição que
  falhou (`CancellationReasons`) diz se foi o estoque, o cupom ou o próprio pedido (repetição).
- **Estoque separado do cardápio.** O cardápio é do Terraform; o estoque do dia mora em outro item,
  com o dia na chave. Um `apply` nunca desfaz o "esgotado", e o limite some sozinho à meia-noite.
- **Regras puras.** Horário, valores, transições e relatório ficam em `app/regras.py`, sem AWS. O
  relógio é uma função que os testes trocam, então horário se testa sem esperar a hora certa.
- **Idempotência sem tabela extra.** O id do pedido é um UUIDv5 de (usuário, `Idempotency-Key`).
- **A Lambda não valida token.** Quem valida é o autorizador JWT do API Gateway; a Lambda só lê os
  claims e confere o grupo.
- **Site sem segredo e sem build por ambiente.** PKCE dispensa segredo no navegador; endereços da
  API e do Cognito vêm de um `config.json` que o Terraform grava no bucket.
- **Deploy sem chave.** O GitHub Actions troca o token OIDC por credenciais temporárias de um papel
  que só a branch `main` assume e que não consegue aumentar as próprias permissões.

O desenho completo, com as alternativas consideradas, está em [`docs/design.md`](docs/design.md).

## Próximos passos

- Teste de ponta a ponta automatizado contra a AWS (hoje feito à mão: cliente, cozinha e gerência).
- Criar e pausar cupons pelo painel da gerência.
- Atualização em tempo real por WebSocket (API Gateway) no lugar do polling.

## Autor

Lucas Paton · [LinkedIn](https://www.linkedin.com/in/lucas-paton-120620268) · [GitHub](https://github.com/LucasPaton)
