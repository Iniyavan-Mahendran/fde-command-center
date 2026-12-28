# ARCHITECTURAL BLUEPRINT ONLY — NOT LIVE-DEPLOYED (Zero AWS Cost)
# Provision with an active AWS account to migrate from $0 free-tier hosting to AWS App Runner + Bedrock.

terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}

variable "aws_region" {
  type    = string
  default = "ap-south-1"
}

variable "app_name" {
  type    = string
  default = "fde-command-center"
}

variable "monthly_budget_usd" {
  type    = string
  default = "25"
}

provider "aws" {
  region = var.aws_region
}

resource "aws_ecr_repository" "app" {
  name                 = var.app_name
  image_tag_mutability = "MUTABLE"
  image_scanning_configuration { scan_on_push = true }
}

resource "aws_iam_role" "apprunner_instance" {
  name = "${var.app_name}-instance-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "tasks.apprunner.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "bedrock_least_privilege" {
  name = "${var.app_name}-bedrock-policy"
  role = aws_iam_role.apprunner_instance.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
      Resource = "arn:aws:bedrock:${var.aws_region}::foundation-model/anthropic.claude-3-5-sonnet-*"
    }]
  })
}

resource "aws_cloudwatch_log_group" "app" {
  name              = "/aws/apprunner/${var.app_name}"
  retention_in_days = 14
}

resource "aws_budgets_budget" "monthly_guardrail" {
  name         = "${var.app_name}-monthly-cap"
  budget_type  = "COST"
  limit_amount = var.monthly_budget_usd
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
}
