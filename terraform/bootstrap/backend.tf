terraform {
  backend "s3" {
    bucket       = "aws-eks-ai-sre-agent-tfstate-e47d6450"
    key          = "ai-sre-agent/bootstrap/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}
