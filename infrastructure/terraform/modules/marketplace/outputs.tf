output "project_url" {
  description = "Project URL"
  value       = vercel_project.this.frontend_url
}

output "project_id" {
  description = "Project ID"
  value       = vercel_project.this.id
}
