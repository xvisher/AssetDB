terraform {
  required_version = ">= 1.7"

  required_providers {
    digitalocean = {
      source  = "digitalocean/digitalocean"
      version = "~> 2.36"
    }
  }

  # Store state remotely — use DO Spaces (S3-compatible) or Terraform Cloud
  # Uncomment and configure before running in production:
  # backend "s3" {
  #   endpoint                    = "https://nyc3.digitaloceanspaces.com"
  #   bucket                      = "assetdb-tfstate"
  #   key                         = "assetdb/terraform.tfstate"
  #   region                      = "us-east-1"   # required by AWS provider, ignored by DO
  #   skip_credentials_validation = true
  #   skip_metadata_api_check     = true
  # }
}

provider "digitalocean" {
  token = var.do_token
}

# ---------------------------------------------------------------------------
# Data sources
# ---------------------------------------------------------------------------

data "digitalocean_kubernetes_versions" "current" {
  version_prefix = "1.29."    # pin to a tested minor version
}

# ---------------------------------------------------------------------------
# Container Registry
# ---------------------------------------------------------------------------

resource "digitalocean_container_registry" "assetdb" {
  name                   = var.registry_name
  subscription_tier_slug = "basic"    # $5/mo — 1 repo, 500MB. Upgrade to standard ($18) when needed.
  region                 = var.region
}

resource "digitalocean_container_registry_docker_credentials" "assetdb" {
  registry_name = digitalocean_container_registry.assetdb.name
  write         = true
}

# ---------------------------------------------------------------------------
# DOKS Cluster (Kubernetes)
# ---------------------------------------------------------------------------

resource "digitalocean_kubernetes_cluster" "assetdb" {
  name    = var.cluster_name
  region  = var.region
  version = data.digitalocean_kubernetes_versions.current.latest_version

  # Control plane is FREE on DOKS — you only pay for worker nodes
  node_pool {
    name       = "app-pool"
    size       = var.node_size          # s-2vcpu-4gb = $24/mo/node
    node_count = var.node_count         # 2 nodes = $48/mo for startup

    auto_scale = true
    min_nodes  = var.node_count
    max_nodes  = var.node_max_count     # scale up to 6 nodes under load

    labels = {
      role = "app"
    }
  }

  maintenance_policy {
    day        = "sunday"
    start_time = "04:00"    # auto-upgrades during low-traffic window
  }
}

# ---------------------------------------------------------------------------
# Managed PostgreSQL
# ---------------------------------------------------------------------------

resource "digitalocean_database_cluster" "postgres" {
  name       = "${var.cluster_name}-pg"
  engine     = "pg"
  version    = "16"
  size       = var.pg_size            # db-s-1vcpu-1gb = $15/mo (startup)
  region     = var.region
  node_count = 1                      # Upgrade to 2 for HA when ready

  maintenance_window {
    day  = "sunday"
    hour = "03:00:00"
  }
}

resource "digitalocean_database_db" "assetdb" {
  cluster_id = digitalocean_database_cluster.postgres.id
  name       = "assetdb"
}

resource "digitalocean_database_user" "assetdb" {
  cluster_id = digitalocean_database_cluster.postgres.id
  name       = "assetdb"
}

# Restrict DB access to the K8s cluster only
resource "digitalocean_database_firewall" "postgres" {
  cluster_id = digitalocean_database_cluster.postgres.id

  rule {
    type  = "k8s"
    value = digitalocean_kubernetes_cluster.assetdb.id
  }
}

# ---------------------------------------------------------------------------
# Managed Redis
# ---------------------------------------------------------------------------

resource "digitalocean_database_cluster" "redis" {
  name       = "${var.cluster_name}-redis"
  engine     = "redis"
  version    = "7"
  size       = var.redis_size         # db-s-1vcpu-1gb = $15/mo
  region     = var.region
  node_count = 1
}

resource "digitalocean_database_firewall" "redis" {
  cluster_id = digitalocean_database_cluster.redis.id

  rule {
    type  = "k8s"
    value = digitalocean_kubernetes_cluster.assetdb.id
  }
}
