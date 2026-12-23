terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }

  # State lives in the bucket made by infra/bootstrap; use_lockfile stops two applies running at once
  backend "s3" {
    bucket       = "gojobsy-tfstate-888638371390"
    key          = "main/terraform.tfstate"
    region       = "us-east-1"
    use_lockfile = true
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = { Project = "gojobsy", ManagedBy = "terraform" }
  }
}

data "aws_caller_identity" "current" {}
