resource "random_id" "suffix" {
  byte_length = 4
}

resource "aws_s3_bucket" "terraform_state" {
  bucket = "aws-eks-ai-sre-agent-tfstate-${random_id.suffix.hex}"

  tags = {
    Project   = "aws-eks-ai-sre-agent"
    Purpose   = "Terraform remote state"
    ManagedBy = "Terraform"
  }
}

resource "aws_s3_bucket_versioning" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# --------------------------------------------------
# GITHUB ACTIONS OIDC
# --------------------------------------------------

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}
data "aws_region" "current" {}

locals {
  project_name = "aws-eks-ai-sre-agent"

  common_tags = {
    Project   = local.project_name
    ManagedBy = "Terraform"
    Purpose   = "GitHub Actions"
  }

  github_terraform_assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect = "Allow"

      Principal = {
        Federated = aws_iam_openid_connect_provider.github.arn
      }

      Action = "sts:AssumeRoleWithWebIdentity"

      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = [
            "repo:musmanmunir@97797099/aws-eks-ai-sre-agent@1515347073:ref:refs/heads/main",
            "repo:musmanmunir@97797099/aws-eks-ai-sre-agent@1515347073:environment:dev"
          ]
        }
      }
    }]
  })

  github_ecr_assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect = "Allow"

      Principal = {
        Federated = aws_iam_openid_connect_provider.github.arn
      }

      Action = "sts:AssumeRoleWithWebIdentity"

      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "repo:musmanmunir@97797099/aws-eks-ai-sre-agent@1515347073:ref:refs/heads/main"
        }
      }
    }]
  })

  ecr_repository_name = "aws-eks-ai-sre-agent-dev-agent"

  ecr_repository_arn = "arn:${data.aws_partition.current.partition}:ecr:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:repository/${local.ecr_repository_name}"
}

resource "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"

  client_id_list = [
    "sts.amazonaws.com"
  ]

  tags = local.common_tags
}

# --------------------------------------------------
# TERRAFORM DEPLOYMENT ROLE
# --------------------------------------------------

resource "aws_iam_role" "github_actions_terraform" {
  name                 = "${local.project_name}-github-terraform"
  description          = "GitHub Actions role for Terraform infrastructure management"
  max_session_duration = 3600

  assume_role_policy = local.github_terraform_assume_role_policy

  tags = local.common_tags
}

resource "aws_iam_role_policy_attachment" "github_actions_terraform_admin" {
  role       = aws_iam_role.github_actions_terraform.name
  policy_arn = "arn:aws:iam::aws:policy/AdministratorAccess"
}

# --------------------------------------------------
# ECR IMAGE PUBLISHING ROLE
# --------------------------------------------------

resource "aws_iam_role" "github_actions_ecr" {
  name                 = "${local.project_name}-github-ecr"
  description          = "GitHub Actions role for publishing application images to ECR"
  max_session_duration = 3600

  assume_role_policy = local.github_ecr_assume_role_policy

  tags = local.common_tags
}

resource "aws_iam_policy" "github_actions_ecr" {
  name        = "${local.project_name}-github-ecr-push"
  description = "Allow GitHub Actions to publish images to the project ECR repository"

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid    = "ECRAuthentication"
        Effect = "Allow"

        Action = [
          "ecr:GetAuthorizationToken"
        ]

        Resource = "*"
      },
      {
        Sid    = "PushProjectImages"
        Effect = "Allow"

        Action = [
          "ecr:BatchCheckLayerAvailability",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload",
          "ecr:PutImage"
        ]

        Resource = local.ecr_repository_arn
      }
    ]
  })

  tags = local.common_tags
}

resource "aws_iam_role_policy_attachment" "github_actions_ecr" {
  role       = aws_iam_role.github_actions_ecr.name
  policy_arn = aws_iam_policy.github_actions_ecr.arn
}
