output "cluster_id" {
  description = "DOKS cluster ID"
  value       = digitalocean_kubernetes_cluster.assetdb.id
}

output "cluster_endpoint" {
  description = "Kubernetes API server endpoint"
  value       = digitalocean_kubernetes_cluster.assetdb.endpoint
  sensitive   = true
}

output "registry_endpoint" {
  description = "DO Container Registry endpoint"
  value       = digitalocean_container_registry.assetdb.server_url
}

output "postgres_host" {
  description = "PostgreSQL private host (use within cluster)"
  value       = digitalocean_database_cluster.postgres.private_host
  sensitive   = true
}

output "postgres_port" {
  value = digitalocean_database_cluster.postgres.port
}

output "postgres_uri" {
  description = "Full asyncpg connection URI"
  value = format(
    "postgresql+asyncpg://%s:%s@%s:%s/%s?ssl=require",
    digitalocean_database_user.assetdb.name,
    digitalocean_database_user.assetdb.password,
    digitalocean_database_cluster.postgres.private_host,
    digitalocean_database_cluster.postgres.port,
    digitalocean_database_db.assetdb.name,
  )
  sensitive = true
}

output "redis_uri" {
  description = "Full Redis connection URI"
  value       = digitalocean_database_cluster.redis.uri
  sensitive   = true
}
