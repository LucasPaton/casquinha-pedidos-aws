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

---

# v2: o restaurante completo (28/12/2026)

A v1 (acima) entregou a API. A v2 transforma o projeto no sistema de um restaurante, apresentável
como se fosse entregue a um cliente real: site para o cliente pedir, painel da cozinha, painel do
gerente e as regras de negócio que um restaurante de verdade precisa. Continua serverless e com
custo zero como restrição dura.

## O restaurante

Casquinha, frutos do mar em Vitória (ES). Cardápio capixaba com 26 itens em 6 categorias
(entradas, moquecas, pratos, porções, sobremesas, bebidas), com marcações "serve 2", "picante" e
"sem glúten". A moqueca é a capixaba (urucum, coentro, panela de barro), sem dendê nem leite de
coco. Sem fotos de terceiros: ícones SVG próprios por categoria e o mascote caranguejo.

## O que entra

| Peça | Decisão |
|---|---|
| Site do cliente | Vite + React + TypeScript, sem biblioteca de UI nem de rotas: rotas por `#hash` (site estático não precisa de regra de reescrita) e estado local. Cardápio, carrinho, retirada/entrega, cupom, login e acompanhamento com polling de 4 s. |
| Painel da cozinha | Mesma aplicação, rota `#/cozinha`, grupo `cozinha`. Três colunas (recebido, em preparo, pronto), botões para avançar ou cancelar, polling de 5 s. |
| Painel do gerente | Rota `#/gerente`, grupo novo `gerente` (que também opera a cozinha). Estoque do dia por item e relatório do dia. |
| Hospedagem do site | S3 privado + CloudFront com OAC, `PriceClass_100`, política gerenciada de cabeçalhos de segurança. `config.json` (endereços da API e do Cognito) é gravado pelo Terraform no bucket, fora do build. |
| Login no site | Managed login do Cognito (pt-BR, marca da casa) com authorization code + PKCE, feito à mão em ~80 linhas (sem Amplify). O token vai no `Authorization` e o autorizador JWT do API Gateway valida. Local: escolha de perfil de demonstração. |
| Lambda "cozinha" | Deixa de simular o preparo (quem avança agora é a equipe no painel). Continua consumindo a fila: gera o comprovante HTML no S3 assim que o pedido entra. |

## Regras de negócio

| Regra | Como | Testes |
|---|---|---|
| Preço só no servidor | O corpo do pedido não tem preço; subtotal, desconto, taxa e total saem do cardápio no DynamoDB. Itens repetidos são somados. | `test_negocio.py` (preço ignorado, itens somados) |
| Horário de funcionamento | `regras.aberto()` no fuso `America/Sao_Paulo`; padrão 11:00–23:00, fechado às segundas; configurável por variável (`HORARIO`, `DIAS_FECHADOS`). Fora do horário: `409` com a mensagem do horário. Os testes fixam o relógio (`regras.agora`). | `test_regras.py`, `test_negocio.py` |
| Estoque do dia com baixa atômica | Registro `ESTOQUE#<dia>/ITEM#<id>`; sem registro = sem limite; 0 = esgotado. O pedido grava a si mesmo, baixa o estoque (`restante >= :q`) e usa o cupom numa só `TransactWriteItems`. Item sem limite entra como `ConditionCheck attribute_not_exists`, para não furar um limite criado no meio do caminho. Como a chave leva o dia, o limite zera sozinho à meia-noite. | `test_negocio.py` (corrida simulada, tudo ou nada), `scripts/carga.py` |
| Máquina de estados | Uma tabela de transições por tipo de pedido. Retirada: `RECEBIDO → EM_PREPARO → PRONTO → ENTREGUE`. Entrega: `... → PRONTO → SAIU_PARA_ENTREGA → ENTREGUE` (não dá para pular o motoboy, e quem saiu não se cancela). Cancelar só de `RECEBIDO` ou `EM_PREPARO`. A troca é condicional ao status lido (`#s = :atual`). | `test_regras.py`, `test_negocio.py` |
| Previsão de chegada | `PREVISAO_RETIRADA` (20-30) e `PREVISAO_ENTREGA` (40-55), em minutos, expostas em `GET /loja`. O site soma ao horário do pedido. Estimativa fixa de propósito: sem histórico real não há o que prever. | `test_regras.py`, `test_api.py` |
| Pagamento de demonstração | `pagamento` obrigatório no pedido, modelo com `extra="forbid"`: `forma` (`cartao`/`pix`/`dinheiro`), `bandeira` e `final` (4 dígitos) só no cartão, `troco_para_centavos` só no dinheiro e nunca abaixo do total. O site valida o cartão de teste (Luhn, validade futura) e não envia nem guarda número, validade ou CVV; um campo desses no corpo dá `422`. O Pix é um QR fictício desenhado no navegador com o botão "Simular pagamento confirmado". | `test_negocio.py`, `pagamento.test.ts` |
| Cancelamento | Cliente só cancela em `RECEBIDO`; a cozinha também em `EM_PREPARO`. Cancelar devolve o estoque (se o item ainda tem limite no dia) e o uso do cupom, na mesma transação da troca de status. | `test_negocio.py` |
| Cupom | `CUPOM#<código>` com percentual, limite de usos e validade. Validação amigável antes e garantia na transação (`usados < limite AND valido_ate >= :hoje`). Desconto só sobre os itens, nunca sobre a taxa. | `test_negocio.py` (limite, vencido, corrida pelo último uso) |
| Pedido mínimo e taxa | R$ 20,00 de subtotal só na entrega (retirada sem mínimo); entrega R$ 8,00; retirada sem taxa. Entrega exige endereço. | `test_negocio.py`, `test_regras.py`, `carrinho.test.ts` |
| Idempotência | Mantida da v1 (UUIDv5 de usuário + `Idempotency-Key`). O site gera uma chave por versão do pedido: clique duplo ou repetição após erro de rede caem no mesmo pedido. Repetir um pedido feito antes de fechar devolve o pedido mesmo depois do horário. | `test_api.py`, `test_negocio.py` |
| Limite de requisições | Stage do API Gateway: 10 req/s (rajada 20) em geral; `POST /pedidos` com 5 req/s (rajada 10). | `infra/api.tf` (`terraform validate`) |

**Por que transação e não "ler e depois gravar":** dois clientes que leem "resta 1" ao mesmo tempo
passariam os dois. Com a condição dentro da transação, o DynamoDB aplica uma de cada vez e a
segunda falha com `ConditionalCheckFailed`. O teste `test_dois_pedidos_pela_ultima_unidade_so_um_leva`
força exatamente essa ordem (os dois leem antes de qualquer um gravar).

## Tabela única (v2)

| Entidade | PK | SK | GSI1PK | GSI1SK |
|---|---|---|---|---|
| Item do cardápio | `CARDAPIO` | `ITEM#<id>` | | |
| Estoque do dia | `ESTOQUE#<dia>` | `ITEM#<id>` | | |
| Cupom | `CUPOM#<código>` | `CUPOM` | | |
| Pedido | `PEDIDO#<id>` | `PEDIDO` | `DIA#<dia>` | `criado_em` |

O índice `GSI1` lista os pedidos do dia para o painel da cozinha e o relatório. Volume de um
restaurante cabe numa partição por dia; o relatório agrega na Lambda.

## Rotas novas

`GET /loja` (público), `POST /pedidos/{id}/cancelar` (dono), `GET /cozinha/pedidos` (cozinha),
`PUT`/`DELETE /gerente/estoque/{item_id}` e `GET /gerente/relatorio?dia=` (gerente).

## Decisões e limites conhecidos

- **Pagamento sem gateway.** É vitrine: nada é cobrado e o aviso está na tela. Um gateway real
  (Pix com webhook de confirmação, cartão tokenizado no navegador) entraria como mais um status
  `AGUARDANDO_PAGAMENTO` antes de `RECEBIDO`; o desenho atual já não deixa dado de cartão chegar à API.
- **Ícones em SVG no código.** Um desenho por prato (`web/src/Icones.tsx`), com o ícone da categoria
  como reserva para prato novo. Zero requisição extra e nada de imagem de terceiros.

- **Cupons pelo Terraform com `ignore_changes`.** O contador de usos muda em produção; o Terraform
  cria o cupom e não mexe mais. Criar cupom pela tela fica para depois.
- **Estoque e cardápio separados.** O gerente nunca escreve no item do cardápio (que é do
  Terraform), então um `apply` não desfaz o "esgotado" do dia.
- **Teste de carga local com o moto em série.** O moto não aplica transações de forma atômica entre
  threads; `scripts/local.py aws` sobe o servidor atendendo uma requisição por vez, como uma
  partição do DynamoDB. A disputa continua real na aplicação (as threads leem o estoque ao mesmo
  tempo). Na AWS, o mesmo script roda contra o DynamoDB de verdade.
- **Managed login do Cognito** (o pool já está no plano Essentials, gratuito até 10 mil usuários
  ativos/mês): tela em português (`lang=pt-BR`) e com a marca da casa (fundo do mar, logo,
  laranja do site e favicon), tudo em `infra/login/` pelo Terraform. Partiu das configurações
  padrão exportadas do Cognito, só com cores, logo, fundo e seletor de idioma trocados.
- **Sem WebSocket.** Polling de 4–5 s basta para o volume e custa zero; WebSocket no API Gateway
  seria a evolução.
