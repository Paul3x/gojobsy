# Weekly snapshots of the data disk (database, certificates, AI log), the last 5 kept (about a month).
# Data changes slowly, so a week between copies loses little, and 30 days is a long window to notice a problem.
# A snapshot is a point-in-time copy of the whole disk that AWS stores in S3 (other data centers
# included). To restore: create a volume from a snapshot and attach it in place of the old one.

resource "aws_iam_role" "dlm" {
  name = "gojobsy-snapshots"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "dlm.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "dlm" {
  role       = aws_iam_role.dlm.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSDataLifecycleManagerServiceRole"
}

resource "aws_dlm_lifecycle_policy" "data_disk" {
  description        = "gojobsy data disk weekly snapshots keep 5"
  execution_role_arn = aws_iam_role.dlm.arn
  state              = "ENABLED"

  policy_details {
    resource_types = ["VOLUME"]
    target_tags    = { Snapshot = "weekly" }

    schedule {
      name = "weekly"
      create_rule {
        cron_expression = "cron(0 8 ? * SUN *)" # Sundays 08:00 UTC: 3-4am US Eastern, when the site is quiet
      }
      retain_rule {
        count = 5 # 5 weekly copies: 4-5 weeks back (AWS can't switch an existing policy to keep-by-age)
      }
      copy_tags = true
    }
  }
}
