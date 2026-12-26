# Daily snapshots of the data disk (database, certificates, AI log), kept 7 days.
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
  description        = "gojobsy data disk daily snapshots keep 7"
  execution_role_arn = aws_iam_role.dlm.arn
  state              = "ENABLED"

  policy_details {
    resource_types = ["VOLUME"]
    target_tags    = { Snapshot = "daily" }

    schedule {
      name = "daily"
      create_rule {
        interval      = 24
        interval_unit = "HOURS"
        times         = ["08:00"] # UTC: 3-4am US Eastern, when the site is quiet
      }
      retain_rule {
        count = 7
      }
      copy_tags = true
    }
  }
}
