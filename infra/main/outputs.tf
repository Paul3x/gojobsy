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
