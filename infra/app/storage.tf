# Where documents and results are kept.

# --- Documents ---------------------------------------------------------------------------------

resource "aws_s3_bucket" "documents" {
  bucket_prefix = "${local.name}-documents-" # AWS adds a unique ending. The roles allow this beginning
  force_destroy = true                       # terraform destroy also removes documents that are still in it
}

resource "aws_s3_bucket_public_access_block" "documents" {
  bucket                  = aws_s3_bucket.documents.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# There is no versioning here on purpose: a deleted document would survive as an old version.

resource "aws_s3_bucket_lifecycle_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id

  rule {
    id     = "delete-after-a-day"
    status = "Enabled"
    filter {}

    expiration {
      days = 1
    }

    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}

# --- Runs, findings and decisions ----------------------------------------------------------------

# The layout is explained at the top of backend/src/docqa/review/aws_stores.py.
# There are no backups on purpose: they would keep deleted text.
resource "aws_dynamodb_table" "runs" {
  name         = local.name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "run_id"
  range_key    = "part"

  attribute {
    name = "run_id"
    type = "S"
  }

  attribute {
    name = "part"
    type = "S"
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
}
