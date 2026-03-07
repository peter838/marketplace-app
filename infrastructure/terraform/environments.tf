# ============================================================================
# Environment-Specific Configurations
# ============================================================================

# Production Environment
module "production" {
  source = "./modules/marketplace"
  
  count = var.environment == "production" ? 1 : 0
  
  project_name                 = var.project_name
  environment                  = "production"
  vercel_team_id               = var.vercel_team_id
  vercel_api_token             = var.vercel_api_token
  domain                       = var.domain
  enable_production_protection = true
  github_repo                  = var.github_repo
  
  # Production-specific settings
  redis_size       = "2gb"
  redis_multizone  = true
  supabase_region  = "us-east-1"
}

# Staging Environment
module "staging" {
  source = "./modules/marketplace"
  
  count = var.environment == "staging" ? 1 : 0
  
  project_name                 = "${var.project_name}-staging"
  environment                  = "staging"
  vercel_team_id               = var.vercel_team_id
  vercel_api_token             = var.vercel_api_token
  domain                       = var.domain != "" ? "staging.${var.domain}" : ""
  enable_production_protection = false
  github_repo                  = var.github_repo
  
  # Staging-specific settings
  redis_size       = "500mb"
  redis_multizone  = false
  supabase_region  = "us-east-1"
}

# Development Environment
module "development" {
  source = "./modules/marketplace"
  
  count = var.environment == "development" ? 1 : 0
  
  project_name                 = "${var.project_name}-dev"
  environment                  = "development"
  vercel_team_id               = var.vercel_team_id
  vercel_api_token             = var.vercel_api_token
  domain                       = ""
  enable_production_protection = false
  github_repo                  = var.github_repo
  
  # Development-specific settings
  redis_size       = "250mb"
  redis_multizone  = false
  supabase_region  = "us-east-1"
}
