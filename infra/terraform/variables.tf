variable "project_id" {
  description = "Google Cloud project ID for the Agentic Data Cloud deployment."
  type        = string
}

variable "region" {
  description = "Primary GCP region (e.g. europe-west2 or us-central1)."
  type        = string
  default     = "europe-west2"
}

variable "environment" {
  description = "Deployment environment label (dev, staging, prod)."
  type        = string
  default     = "dev"
}

variable "network_name" {
  description = "VPC network name for AlloyDB private service access."
  type        = string
  default     = "default"
}

variable "alloydb_initial_password" {
  description = "Initial password for AlloyDB postgres user (pass via TF_VAR or Secret Manager)."
  type        = string
  sensitive   = true
}
