variable "project_name" {
  description = "Name of the project"
  type        = string
}

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "vercel_team_id" {
  description = "Vercel team ID"
  type        = string
  default     = ""
}

variable "vercel_api_token" {
  description = "Vercel API token"
  type        = string
  sensitive   = true
}

variable "domain" {
  description = "Custom domain"
  type        = string
  default     = ""
}

variable "enable_production_protection" {
  description = "Enable production protection"
  type        = bool
  default     = false
}

variable "github_repo" {
  description = "GitHub repository"
  type        = string
  default     = ""
}

variable "api_url" {
  description = "API URL"
  type        = string
  default     = ""
}

variable "redis_size" {
  description = "Redis instance size"
  type        = string
  default     = "250mb"
}

variable "redis_multizone" {
  description = "Enable Redis multizone"
  type        = bool
  default     = false
}

variable "supabase_region" {
  description = "Supabase region"
  type        = string
  default     = "us-east-1"
}
