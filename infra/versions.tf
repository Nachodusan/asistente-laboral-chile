terraform {
  required_version = "~> 1.17"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.75"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.7"
    }
  }
}

provider "aws" {
  region  = "us-east-2"
  profile = "ruta-sur"

  default_tags {
    tags = {
      Proyecto = "ruta-sur"
    }
  }
}
