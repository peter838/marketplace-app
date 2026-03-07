# ============================================================================
# Terraform Configuration for SourceSage Marketplace
# ============================================================================
# 
# This configuration sets up the infrastructure for the Marketplace app:
# - Vercel project for hosting
# - Supabase project for database
# - Redis instance for caching
# - DNS configuration
# - SSL certificates
#
# Usage:
#   terraform init
#   terraform plan
#   terraform apply
#
# ============================================================================

terraform {
  required_version = ">= 1.0"
  
  required_providers {
    vercel = {
      source  = "vercel/vercel"
      version = "~> 0.15"
    }
    supabase = {
      source  = "supabase/supabase"
      version = "~> 1.0"
    }
    upstash = {
      source  = "upstash/upstash"
      version = "~> 1.0"
    }
  }
  
  # Backend for state storage (configure as needed)
  # backend "s3" {
  #   bucket = "marketplace-terraform-state"
  #   key    = "terraform.tfstate"
  #   region = "us-east-1"
  # }
}

# ============================================================================
# Variables
# ============================================================================

variable "project_name" {
  description = "Name of the project"
  type        = string
  default     = "marketplace-app"
}

variable "environment" {
  description = "Environment (development, staging, production)"
  type        = string
  default     = "production"
}

variable "vercel_team_id" {
  description = "Vercel team ID"
  type        = string
  default     = ""  # Set via TF_VAR_vercel_team_id
}

variable "supabase_access_token" {
  description = "Supabase access token"
  type        = string
  sensitive   = true
}

variable "domain" {
  description = "Custom domain for the application"
  type        = string
  default     = ""
}

# ============================================================================
# Local Values
# ============================================================================

locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

# ============================================================================
# Vercel Project
# ============================================================================

resource "vercel_project" "marketplace" {
  name      = var.project_name
  framework = "vite"
  
  git_repository = {
    type = "github"
    repo = "sourcesage/marketplace-app"  # Update with actual repo
  }
  
  build_command    = "cd frontend && npm run build"
  output_directory = "frontend/dist"
  install_command  = "cd frontend && npm install"
  
  environment = [
    {
      key    = "VITE_API_URL"
      value  = vercel_project.marketplace.frontend_url
      target = ["production", "preview", "development"]
    },
    {
      key    = "VITE_ENVIRONMENT"
      value  = var.environment
      target = ["production", "preview", "development"]
    },
  ]
  
  vercel_authentication = {
    protect_production = var.environment == "production"
  }
}

# Production deployment
resource "vercel_deployment" "production" {
  project_id = vercel_project.marketplace.id
  ref        = "main"
  production = true
  
  environment = {
    VITE_API_URL = vercel_project.marketplace.frontend_url
  }
}

# Custom domain (if configured)
resource "vercel_project_domain" "custom" {
  count      = var.domain != "" ? 1 : 0
  project_id = vercel_project.marketplace.id
  domain     = var.domain
}

# ============================================================================
# Supabase Project
# ============================================================================

# Note: Supabase provider is community-maintained
# You may need to use the Supabase CLI or web console instead

# resource "supabase_project" "marketplace" {
#   organization_id   = var.supabase_org_id
#   name              = "${var.project_name}-${var.environment}"
#   database_password = var.supabase_db_password
#   region            = "us-east-1"
# 
#   instance_size = var.environment == "production" ? "large" : "small"
# }

# ============================================================================
# Upstash Redis (for caching)
# ============================================================================

# resource "upstash_redis_database" "cache" {
#   database_name = "${var.project_name}-cache-${var.environment}"
#   region        = "us-east-1"
#   primary_size  = var.environment == "production" ? "2gb" : "250mb"
#   multizone     = var.environment == "production"
# }

# ============================================================================
# Outputs
# ============================================================================

output "vercel_project_url" {
  description = "Vercel project URL"
  value       = vercel_project.marketplace.frontend_url
}

output "vercel_project_id" {
  description = "Vercel project ID"
  value       = vercel_project.marketplace.id
}

# output "supabase_url" {
#   description = "Supabase project URL"
#   value       = supabase_project.marketplace.api_url
# }
# 
# output "redis_url" {
#   description = "Redis connection URL"
#   value       = upstash_redis_database.cache.endpoint
#   sensitive   = true
# }
