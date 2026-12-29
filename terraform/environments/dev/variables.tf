variable "aws_region" {
  description = "AWS deployment region"
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Project name"
  type        = string
  default     = "aws-eks-ai-sre-agent"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}

variable "cluster_version" {
  description = "Kubernetes version"
  type        = string
  default     = "1.34"
}

variable "admin_cidr" {
  description = "Public IPv4 CIDR allowed to access the EKS API"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.admin_cidr))
    error_message = "Provide a valid IPv4 CIDR, preferably your public IP with /32."
  }
}

variable "nat_gateway_mode" {
  description = "NAT configuration: disabled, single, or per_az"
  type        = string
  default     = "disabled"

  validation {
    condition = contains(
      ["disabled", "single", "per_az"],
      var.nat_gateway_mode
    )
    error_message = "Choose disabled, single, or per_az."
  }
}

variable "node_instance_types" {
  description = "EC2 instance types for EKS workers"
  type        = list(string)
  default     = ["t3.medium"]
}

variable "node_min_size" {
  type    = number
  default = 1
}

variable "node_desired_size" {
  type    = number
  default = 1
}

variable "node_max_size" {
  type    = number
  default = 3
}
