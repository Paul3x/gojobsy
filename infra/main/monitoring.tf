# Monitoring: container logs in CloudWatch, and email alerts when the site is down, the app
# logs an error, or the server fails its health checks.

# --- Logs: Docker sends each container's output here (infra/deploy/docker-compose.override.yml) ---

resource "aws_cloudwatch_log_group" "app" {
  name              = "/gojobsy/app"
  retention_in_days = 30
}

resource "aws_iam_role_policy" "logs" {
  name = "write-logs"
  role = aws_iam_role.server.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
      Resource = "${aws_cloudwatch_log_group.app.arn}:*"
    }]
  })
}

# --- Where alerts go: an email address, kept out of git in terraform.tfvars ---

resource "aws_sns_topic" "alerts" {
  name = "gojobsy-alerts"
}

resource "aws_sns_topic_subscription" "alerts_email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email" # AWS emails a link that must be clicked once to confirm
  endpoint  = var.alert_email
}

# --- Site down: Route 53 requests https://gojobsy.com/ every 30 seconds from several regions ---

resource "aws_route53_health_check" "site" {
  fqdn              = var.domain
  type              = "HTTPS"
  port              = 443
  resource_path     = "/"
  request_interval  = 30
  failure_threshold = 3
  tags              = { Name = "gojobsy-site" }
}

resource "aws_cloudwatch_metric_alarm" "site_down" {
  alarm_name          = "gojobsy-site-down"
  alarm_description   = "https://${var.domain}/ is not responding"
  namespace           = "AWS/Route53"
  metric_name         = "HealthCheckStatus"
  dimensions          = { HealthCheckId = aws_route53_health_check.site.id }
  statistic           = "Minimum"
  period              = 60
  evaluation_periods  = 2
  comparison_operator = "LessThanThreshold"
  threshold           = 1
  treat_missing_data  = "breaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn] # also say when it's back
}

# --- App errors: any Python traceback in the logs ---

resource "aws_cloudwatch_log_metric_filter" "errors" {
  name           = "app-errors"
  log_group_name = aws_cloudwatch_log_group.app.name
  pattern        = "Traceback"
  metric_transformation {
    name          = "AppErrors"
    namespace     = "GoJobsy"
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_metric_alarm" "app_errors" {
  alarm_name          = "gojobsy-app-errors"
  alarm_description   = "The app logged an error; see log group /gojobsy/app"
  namespace           = "GoJobsy"
  metric_name         = "AppErrors"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = 1
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

# --- Server health: AWS's own checks of the instance and the hardware under it ---

resource "aws_cloudwatch_metric_alarm" "server_status" {
  alarm_name          = "gojobsy-server-status-check"
  alarm_description   = "The EC2 instance is failing its status checks"
  namespace           = "AWS/EC2"
  metric_name         = "StatusCheckFailed"
  dimensions          = { InstanceId = aws_instance.server.id }
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 3
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = 1
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

# --- Disk space: the CloudWatch agent on the server reports how full / and /data are ---
# (installed and configured by deploy.sh from infra/deploy/cloudwatch-agent.json)

resource "aws_iam_role_policy_attachment" "cloudwatch_agent" {
  role       = aws_iam_role.server.name
  policy_arn = "arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy"
}

resource "aws_cloudwatch_metric_alarm" "disk_full" {
  for_each            = { root = "/", data = "/data" }
  alarm_name          = "gojobsy-disk-full-${each.key}"
  alarm_description   = "Disk ${each.value} on the server is over 80% full"
  namespace           = "GoJobsy"
  metric_name         = "disk_used_percent"
  dimensions          = { path = each.value }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 2
  comparison_operator = "GreaterThanThreshold"
  threshold           = 80
  treat_missing_data  = "breaching" # no data means the agent stopped: worth an email too
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
}
