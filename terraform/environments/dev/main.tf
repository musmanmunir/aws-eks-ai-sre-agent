
data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  name = "${var.project_name}-${var.environment}"

  azs = slice(
    data.aws_availability_zones.available.names,
    0,
    2
  )

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# --------------------------------------------------
# VPC
# --------------------------------------------------

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "6.9.0"

  name = "${local.name}-vpc"
  cidr = "10.0.0.0/16"

  azs = local.azs

  private_subnets = [
    "10.0.1.0/24",
    "10.0.2.0/24"
  ]

  public_subnets = [
    "10.0.101.0/24",
    "10.0.102.0/24"
  ]

  enable_nat_gateway     = var.nat_gateway_mode != "disabled"
  single_nat_gateway     = var.nat_gateway_mode == "single"
  one_nat_gateway_per_az = var.nat_gateway_mode == "per_az"

  enable_dns_hostnames = true
  enable_dns_support   = true

  public_subnet_tags = {
    "kubernetes.io/role/elb" = "1"
  }

  private_subnet_tags = {
    "kubernetes.io/role/internal-elb" = "1"
    "karpenter.sh/discovery"          = local.name
  }

  tags = local.common_tags
}

# --------------------------------------------------
# EKS
# --------------------------------------------------

module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "21.31.0"

  name               = local.name
  kubernetes_version = var.cluster_version

  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnets

  control_plane_subnet_ids = module.vpc.private_subnets

  enable_irsa = true

  enable_cluster_creator_admin_permissions = true
  authentication_mode                      = "API"

  endpoint_private_access = true
  endpoint_public_access  = true

  access_entries = {
    terraform_admin = {
      principal_arn = data.aws_iam_user.terraform_admin.arn

      policy_associations = {
        cluster_admin = {
          policy_arn = "arn:aws:eks::aws:cluster-access-policy/AmazonEKSClusterAdminPolicy"

          access_scope = {
            type = "cluster"
          }
        }
      }
    }
  }

  endpoint_public_access_cidrs = [
    var.admin_cidr
  ]

  enabled_log_types = [
    "api",
    "audit",
    "authenticator",
    "controllerManager",
    "scheduler"
  ]

  cloudwatch_log_group_retention_in_days = 14

  addons = {
    coredns = {
      most_recent = true
    }

    kube-proxy = {
      most_recent = true
    }

    vpc-cni = {
      most_recent    = true
      before_compute = true
    }

    eks-pod-identity-agent = {
      most_recent = true
    }
  }

  eks_managed_node_groups = {
    general = {
      name           = "${local.name}-general"
      instance_types = var.node_instance_types

      min_size     = var.node_min_size
      desired_size = var.node_desired_size
      max_size     = var.node_max_size

      capacity_type = "ON_DEMAND"

      iam_role_name            = "${local.name}-workers"
      iam_role_use_name_prefix = false

      labels = {
        role                      = "general"
        "karpenter.sh/controller" = "true"
      }
    }
  }

  # Allow Karpenter to discover the worker security group.
  node_security_group_tags = {
    "karpenter.sh/discovery" = local.name
  }

  tags = local.common_tags
}

# --------------------------------------------------
# KARPENTER IAM AND AWS INTEGRATION
# --------------------------------------------------

module "karpenter" {
  source  = "terraform-aws-modules/eks/aws//modules/karpenter"
  version = "21.31.0"

  cluster_name = module.eks.cluster_name

  enable_inline_policy = true

  # This name must match the role configured in EC2NodeClass.
  node_iam_role_use_name_prefix = false
  node_iam_role_name            = "${local.name}-karpenter"

  # Give the Karpenter controller AWS permissions through EKS Pod Identity.
  create_pod_identity_association = true

  # Additional permissions for Karpenter-managed nodes.
  node_iam_role_additional_policies = {
    AmazonSSMManagedInstanceCore = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
  }

  tags = local.common_tags
}

# --------------------------------------------------
# ECR
# --------------------------------------------------

resource "aws_ecr_repository" "agent" {
  name         = "${local.name}-agent"
  force_delete = true

  image_tag_mutability = "IMMUTABLE_WITH_EXCLUSION"

  image_tag_mutability_exclusion_filter {
    filter      = "latest"
    filter_type = "WILDCARD"
  }

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "AES256"
  }

  tags = local.common_tags
}

resource "aws_ecr_lifecycle_policy" "agent" {
  repository = aws_ecr_repository.agent.name

  policy = jsonencode({
    rules = [
      {
        rulePriority = 1

        description = "Keep the latest 10 images"

        selection = {
          tagStatus   = "any"
          countType   = "imageCountMoreThan"
          countNumber = 10
        }

        action = {
          type = "expire"
        }
      }
    ]
  })
}


data "aws_iam_user" "terraform_admin" {
  user_name = "terraform-admin"
}


data "aws_caller_identity" "current" {}

resource "aws_iam_role" "ai_sre_agent" {
  name = "${local.name}-ai-sre-agent"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "pods.eks.amazonaws.com"
      }
      Action = [
        "sts:AssumeRole",
        "sts:TagSession"
      ]
      Condition = {
        StringEquals = {
          "aws:SourceAccount" = data.aws_caller_identity.current.account_id
        }
        ArnEquals = {
          "aws:SourceArn" = module.eks.cluster_arn
        }
      }
    }]
  })

  tags = local.common_tags
}

resource "aws_iam_policy" "ai_sre_agent_readonly" {
  name = "${local.name}-ai-sre-agent-readonly"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ec2:DescribeInstances",
          "ec2:DescribeInstanceStatus"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "logs:DescribeLogGroups",
          "logs:DescribeLogStreams",
          "logs:FilterLogEvents"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "ai_sre_agent_readonly" {
  role       = aws_iam_role.ai_sre_agent.name
  policy_arn = aws_iam_policy.ai_sre_agent_readonly.arn
}

resource "aws_eks_pod_identity_association" "ai_sre_agent" {
  cluster_name    = module.eks.cluster_name
  namespace       = "ai-sre-agent"
  service_account = "ai-sre-agent"
  role_arn        = aws_iam_role.ai_sre_agent.arn
}
