variable "region" {
  type    = string
  default = "us-east-1"
}

variable "instance_type" {
  description = "t3.micro (1 GB RAM + swap) is enough for test traffic; t3.small if it gets slow"
  type        = string
  default     = "t3.micro"
}

variable "data_volume_gb" {
  description = "Disk for Docker images and volumes (database, uploads), kept if the server is replaced"
  type        = number
  default     = 10
}

variable "domain" {
  description = "The site's domain, used to send email through SES"
  type        = string
  default     = "gojobsy.com"
}

variable "github_repo" {
  description = "The GitHub repo whose main branch may deploy, as GitHub's token names it: owner@owner-id/name@repo-id"
  type        = string
  default     = "Paul3x@184129565/gojobsy@1506116055" # IDs stay fixed even if a name is reused
}

variable "alert_email" {
  description = "Where monitoring alerts are emailed. Set it in terraform.tfvars (git-ignored)."
  type        = string
}
