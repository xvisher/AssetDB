variable "do_token" {
  description = "DigitalOcean API token (set via TF_VAR_do_token env var)"
  type        = string
  sensitive   = true
}

variable "region" {
  description = "DigitalOcean region slug"
  type        = string
  default     = "nyc3"    # New York 3 — good default; use sfo3 for US West, lon1 for EU
}

variable "cluster_name" {
  description = "Base name for all resources"
  type        = string
  default     = "assetdb-cluster"
}

variable "registry_name" {
  description = "DO Container Registry name (must be globally unique)"
  type        = string
  default     = "assetdb"
}

# -----------------------------------------------------------------------
# Startup tier defaults (~$90–130/mo total)
# -----------------------------------------------------------------------

variable "node_size" {
  description = "DOKS node Droplet size"
  type        = string
  default     = "s-2vcpu-4gb"    # $24/mo per node
}

variable "node_count" {
  description = "Initial number of worker nodes"
  type        = number
  default     = 2                # $48/mo — 2 ensures rolling deploy works
}

variable "node_max_count" {
  description = "Maximum nodes for autoscaling"
  type        = number
  default     = 6                # burst capacity for growth
}

variable "pg_size" {
  description = "Managed PostgreSQL Droplet size"
  type        = string
  default     = "db-s-1vcpu-1gb"    # $15/mo — upgrade to db-s-2vcpu-4gb for production
}

variable "redis_size" {
  description = "Managed Redis Droplet size"
  type        = string
  default     = "db-s-1vcpu-1gb"    # $15/mo
}
