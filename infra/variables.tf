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
