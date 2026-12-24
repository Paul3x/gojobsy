# Continuous deployment: GitHub Actions signs in to AWS with a short-lived token (OIDC), no stored keys.
# Only pushes to main in the GitHub repo can use the role, and it can only push images, upload deploy files
# and run the deploy on this server.

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

resource "aws_iam_role" "github_deploy" {
  name = "gojobsy-github-deploy"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "repo:${var.github_repo}:ref:refs/heads/main"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "github_deploy" {
  name = "deploy"
  role = aws_iam_role.github_deploy.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "ecr:GetAuthorizationToken" # docker login; can't be limited to one repository
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = ["ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
        Resource = aws_ecr_repository.app.arn
      },
      {
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = "${aws_s3_bucket.deploy.arn}/app/*"
      },
      {
        Effect = "Allow"
        Action = "ssm:SendCommand"
        Resource = [aws_instance.server.arn,
        "arn:aws:ssm:${var.region}::document/AWS-RunShellScript"]
      },
      {
        Effect   = "Allow"
        Action   = "ssm:GetCommandInvocation" # read the deploy's result; can't be limited by resource
        Resource = "*"
      },
    ]
  })
}
