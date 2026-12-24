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
