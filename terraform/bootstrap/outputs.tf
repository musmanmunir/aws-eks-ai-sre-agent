output "terraform_state_bucket" {
  description = "S3 bucket used for Terraform remote state"
  value       = aws_s3_bucket.terraform_state.bucket
}

output "github_actions_terraform_role_arn" {
  description = "GitHub Actions Terraform deployment role"
  value       = aws_iam_role.github_actions_terraform.arn
}

output "github_actions_ecr_role_arn" {
  description = "GitHub Actions ECR publishing role"
  value       = aws_iam_role.github_actions_ecr.arn
}
