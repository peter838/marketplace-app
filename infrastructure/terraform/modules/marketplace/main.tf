# ============================================================================
# Marketplace Module - Reusable infrastructure component
# ============================================================================

terraform {
  required_providers {
    vercel = {
      source  = "vercel/vercel"
      version = "~> 0.15"
    }
  }
}

# Vercel Project
resource "vercel_project" "this" {
  name      = var.project_name
  framework = "vite"
  
  dynamic "git_repository" {
    for_each = var.github_repo != "" ? [var.github_repo] : []
    content {
      type = "github"
      repo = git_repository.value
    }
  }
  
  build_command    = "cd frontend && npm run build"
  output_directory = "frontend/dist"
  install_command  = "cd frontend && npm install"
  
  vercel_authentication = {
    protect_production = var.enable_production_protection
  }
}

# Environment Variables
resource "vercel_project_environment_variable" "api_url" {
  project_id = vercel_project.this.id
  key        = "VITE_API_URL"
  value      = var.api_url != "" ? var.api_url : "https://${vercel_project.this.frontend_url}"
  target     = ["production", "preview", "development"]
}

resource "vercel_project_environment_variable" "environment" {
  project_id = vercel_project.this.id
  key        = "VITE_ENVIRONMENT"
  value      = var.environment
  target     = ["production", "preview", "development"]
}

# Custom Domain
resource "vercel_project_domain" "this" {
  count      = var.domain != "" ? 1 : 0
  project_id = vercel_project.this.id
  domain     = var.domain
}
