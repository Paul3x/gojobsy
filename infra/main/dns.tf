# DNS for the domain, hosted in Route 53. Takes effect once the registrar's name servers point at
# the zone's name servers (output: name_servers). Microsoft 365 records were left behind on purpose:
# the domain receives no email.

resource "aws_route53_zone" "site" {
  name = var.domain
}

resource "aws_route53_record" "apex" {
  zone_id = aws_route53_zone.site.zone_id
  name    = var.domain
  type    = "A"
  ttl     = 300
  records = [aws_eip.server.public_ip]
}

resource "aws_route53_record" "www" {
  zone_id = aws_route53_zone.site.zone_id
  name    = "www.${var.domain}"
  type    = "CNAME"
  ttl     = 300
  records = [var.domain]
}

# SES signing keys (DKIM): lets receiving servers check that site email really comes from the domain
resource "aws_route53_record" "ses_dkim" {
  count   = 3
  zone_id = aws_route53_zone.site.zone_id
  name    = "${aws_sesv2_email_identity.site.dkim_signing_attributes[0].tokens[count.index]}._domainkey.${var.domain}"
  type    = "CNAME"
  ttl     = 1800
  records = ["${aws_sesv2_email_identity.site.dkim_signing_attributes[0].tokens[count.index]}.dkim.amazonses.com"]
}

# Nothing sends mail with this domain as the envelope sender (SES uses amazonses.com), so SPF allows
# nobody, and a "null MX" says the domain accepts no mail. Both make the domain harder to spoof.
resource "aws_route53_record" "spf" {
  zone_id = aws_route53_zone.site.zone_id
  name    = var.domain
  type    = "TXT"
  ttl     = 3600
  records = ["v=spf1 -all"]
}

resource "aws_route53_record" "null_mx" {
  zone_id = aws_route53_zone.site.zone_id
  name    = var.domain
  type    = "MX"
  ttl     = 3600
  records = ["0 ."]
}

# DMARC: report-only policy (p=none). The old record sent reports to admin@, which will stop receiving mail.
resource "aws_route53_record" "dmarc" {
  zone_id = aws_route53_zone.site.zone_id
  name    = "_dmarc.${var.domain}"
  type    = "TXT"
  ttl     = 3600
  records = ["v=DMARC1; p=none; adkim=r; aspf=r"]
}
