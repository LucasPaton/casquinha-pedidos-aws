terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.7"
    }
  }

  # Estado remoto no S3 (configuração parcial): veja infra/backend.hcl.example.
  # Para só validar, sem conta: terraform init -backend=false
  backend "s3" {}
}

provider "aws" {
  region = var.regiao

  default_tags {
    tags = {
      Projeto   = var.projeto
      Gerenciar = "terraform"
    }
  }
}

data "aws_caller_identity" "atual" {}
