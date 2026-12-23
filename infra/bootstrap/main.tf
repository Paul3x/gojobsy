# Run once: creates the S3 bucket that stores Terraform state for the rest of infra/.
# This config's own state stays local (terraform.tfstate here, git-ignored).

terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = "us-east-1"
  default_tags {
    tags = { Project = "gojobsy", ManagedBy = "terraform" }
  }
}

data "aws_caller_identity" "current" {}

# Bucket names are global across all AWS accounts, so include the account ID
resource "aws_s3_bucket" "tfstate" {
  bucket = "gojobsy-tfstate-${data.aws_caller_identity.current.account_id}"

  lifecycle {
    prevent_destroy = true # losing state means Terraform forgets what it created
  }
}

# Keep every old version of the state file, so a bad change can be rolled back
resource "aws_s3_bucket_versioning" "tfstate" {
  bucket = aws_s3_bucket.tfstate.id
  versioning_configuration {
    status = "Enabled"
  }
}

# State can contain secrets: never public
resource "aws_s3_bucket_public_access_block" "tfstate" {
  bucket                  = aws_s3_bucket.tfstate.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

output "state_bucket" {
  value = aws_s3_bucket.tfstate.bucket
}
