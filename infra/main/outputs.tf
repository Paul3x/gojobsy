output "public_ip" {
  description = "Point the domain's A record here"
  value       = aws_eip.server.public_ip
}

output "instance_id" {
  description = "For: aws ssm start-session --target <id>"
  value       = aws_instance.server.id
}

output "media_bucket" {
  description = "AWS_STORAGE_BUCKET_NAME in the server's .env"
  value       = aws_s3_bucket.media.bucket
}

output "ecr_repository_url" {
  value = aws_ecr_repository.app.repository_url
}

output "deploy_bucket" {
  value = aws_s3_bucket.deploy.bucket
}

output "ses_dkim_records" {
  description = "Add these CNAME records at the DNS host so SES can send as the domain"
  value = [for t in aws_sesv2_email_identity.site.dkim_signing_attributes[0].tokens :
  "${t}._domainkey.${var.domain} CNAME ${t}.dkim.amazonses.com"]
}

output "github_deploy_role_arn" {
  description = "role-to-assume in .github/workflows/ci.yml"
  value       = aws_iam_role.github_deploy.arn
}

output "name_servers" {
  description = "Set these as the domain's name servers at the registrar"
  value       = aws_route53_zone.site.name_servers
}
