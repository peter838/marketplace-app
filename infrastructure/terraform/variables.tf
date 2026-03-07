# ============================================================================
# Terraform Variables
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
  
  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "Environment must be development, staging, or production."
  }
}

variable "vercel_team_id" {
  description = "Vercel team ID (optional)"
  type        = string
  default     = ""
}

variable "vercel_api_token" {
  description = "Vercel API token"
  type        = string
  sensitive   = true
}

variable "supabase_access_token" {
  description = "Supabase access token"
  type        = string
  sensitive   = true
  default     = ""
}

variable "supabase_project_id" {
  description = "Existing Supabase project ID (if not creating new)"
  type        = string
  default     = ""
}

variable "upstash_email" {
  description = "Upstash account email"
  type        = string
  default     = ""
}

variable "upstash_api_key" {
  description = "Upstash API key"
  type        = string
  sensitive   = true
  default     = ""
}

variable "domain" {
  description = "Custom domain for the application"
  type        = string
  default     = ""
}

variable "enable_production_protection" {
  description = "Enable Vercel authentication for production"
  type        = bool
  default     = true
}

variable "github_repo" {
  description = "GitHub repository (format: owner/repo)"
  type        = string
  default     = ""
}

variable "alert_email" {
  description = "Email for infrastructure alerts"
  type        = string
  default     = ""
}
