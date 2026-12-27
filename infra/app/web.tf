# From the visitor to the container: CloudFront, then a private link, then a load balancer without a public address.

locals {
  # The longest answer, for example a corrected copy of a long document. CloudFront allows no more than this without a
  # request to AWS.
  longest_answer = 120 # seconds
}

# --- Load balancer -----------------------------------------------------------------------------

resource "aws_lb" "main" {
  name                       = local.name
  internal                   = true
  load_balancer_type         = "application"
  subnets                    = aws_subnet.private[*].id
  security_groups            = [aws_security_group.load_balancer.id]
  idle_timeout               = local.longest_answer + 10 # so that CloudFront gives up first
  drop_invalid_header_fields = true
}

resource "aws_lb_target_group" "container" {
  name                 = local.name
  vpc_id               = aws_vpc.main.id
  target_type          = "ip"
  protocol             = "HTTP"
  port                 = local.port
  deregistration_delay = local.longest_answer # an answer under way may finish. Without one, AWS does not wait

  # Not strict: a check of a long document can keep the small processor busy for some seconds.
  health_check {
    path                = "/health"
    matcher             = "200"
    interval            = 15
    timeout             = 10
    healthy_threshold   = 2
    unhealthy_threshold = 4
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.main.arn
  protocol          = "HTTP" # AWS gives no certificate for this address (docs/architecture/02-ecs-fargate.md)
  port              = 80

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.container.arn
  }
}

# --- CloudFront --------------------------------------------------------------------------------

resource "aws_cloudfront_vpc_origin" "load_balancer" {
  vpc_origin_endpoint_config {
    name                   = local.name
    arn                    = aws_lb.main.arn
    http_port              = 80
    https_port             = 443
    origin_protocol_policy = "http-only"

    origin_ssl_protocols { # not used with HTTP, but AWS asks for it
      items    = ["TLSv1.2"]
      quantity = 1
    }
  }

  # The link needs the internet gateway in the network, and a load balancer that already listens.
  depends_on = [aws_internet_gateway.main, aws_lb_listener.http]
}

data "aws_cloudfront_cache_policy" "none" {
  name = "Managed-CachingDisabled"
}

data "aws_cloudfront_cache_policy" "files" {
  name = "Managed-CachingOptimized"
}

data "aws_cloudfront_origin_request_policy" "everything" {
  name = "Managed-AllViewerAndCloudFrontHeaders-2022-06" # cookies, and the visitor's address (decision 0010)
}

# No access logs: the addresses in them have run IDs.
resource "aws_cloudfront_distribution" "main" {
  comment         = local.name
  enabled         = true
  is_ipv6_enabled = true
  price_class     = "PriceClass_100" # Europe and North America

  origin {
    origin_id   = "load-balancer"
    domain_name = aws_lb.main.dns_name

    vpc_origin_config {
      vpc_origin_id       = aws_cloudfront_vpc_origin.load_balancer.id
      origin_read_timeout = local.longest_answer
    }
  }

  # Documents and results must never be stored by CloudFront.
  default_cache_behavior {
    target_origin_id         = "load-balancer"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT"]
    cached_methods           = ["GET", "HEAD"]
    cache_policy_id          = data.aws_cloudfront_cache_policy.none.id
    origin_request_policy_id = data.aws_cloudfront_origin_request_policy.everything.id
    compress                 = true
  }

  # The scripts, styles and fonts of the page. Their names change with their content, and they need no access code.
  ordered_cache_behavior {
    path_pattern           = "/assets/*"
    target_origin_id       = "load-balancer"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    cache_policy_id        = data.aws_cloudfront_cache_policy.files.id
    compress               = true
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }
}
