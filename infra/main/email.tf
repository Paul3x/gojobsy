# Email: the site sends through SES as gojobsy.com, using the server's role (no SMTP password)

resource "aws_sesv2_email_identity" "site" {
  email_identity = var.domain # DKIM signing keys are created by SES ("Easy DKIM")
}

resource "aws_iam_role_policy" "send_email" {
  name = "send-email"
  role = aws_iam_role.server.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["ses:SendEmail", "ses:SendRawEmail"]
        Resource = aws_sesv2_email_identity.site.arn
      },
      {
        Effect   = "Allow"
        Action   = "ses:GetSendQuota" # django-ses checks the sending rate before each send
        Resource = "*"                # this action can't be limited to one identity
      },
    ]
  })
}

# Bounces and spam complaints: SES adds the address to the account's suppression list and stops sending to it.
# (On by default for new accounts; kept here so it can't be switched off unnoticed.)
resource "aws_sesv2_account_suppression_attributes" "this" {
  suppressed_reasons = ["BOUNCE", "COMPLAINT"]
}
