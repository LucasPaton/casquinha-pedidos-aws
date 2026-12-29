variable "regiao" {
  description = "Região da AWS."
  type        = string
  default     = "us-east-1"
}

variable "projeto" {
  description = "Prefixo de todos os recursos."
  type        = string
  default     = "casquinha"
}

variable "email_alertas" {
  description = "E-mail que recebe os alarmes (SNS) e o aviso do orçamento. Confirme a inscrição no e-mail."
  type        = string
  sensitive   = true # não aparece no plan nem nos logs do GitHub Actions
}

variable "github_repo" {
  description = "Repositório (dono/nome) autorizado a assumir o papel de deploy via OIDC."
  type        = string
  default     = "LucasPaton/casquinha-pedidos-aws"
}

variable "bucket_estado" {
  description = "Bucket do estado do Terraform, que o papel de deploy precisa ler e gravar."
  type        = string
}

variable "limite_orcamento_usd" {
  description = "Teto mensal do orçamento do projeto, sem contar créditos."
  type        = number
  default     = 1
}

variable "horario" {
  description = "Horário de funcionamento (HH:MM-HH:MM), no fuso America/Sao_Paulo."
  type        = string
  default     = "11:00-23:00"
}

variable "dias_fechados" {
  description = "Dias sem atendimento: 0 = segunda ... 6 = domingo."
  type        = list(string)
  default     = ["0"]
}

variable "pedido_minimo_centavos" {
  description = "Subtotal mínimo só para entrega; retirada não tem mínimo"
  type        = number
  default     = 2000
}

variable "taxa_entrega_centavos" {
  type    = number
  default = 800
}

variable "previsao_retirada" {
  description = "Previsão mostrada ao cliente na retirada, em minutos (mínimo-máximo)."
  type        = string
  default     = "20-30"
}

variable "previsao_entrega" {
  description = "Previsão mostrada ao cliente na entrega, em minutos (mínimo-máximo)."
  type        = string
  default     = "40-55"
}

variable "senha_demo" {
  description = "Senha das contas públicas de demonstração (vai no README; não é segredo)"
  type        = string
  default     = "Casquinha2026"
}
