# One small Azure setup for a short demo. Nothing here has been created yet.
# Only the addresses in allowed_addresses can open the page, because it has no sign-in.

terraform {
  required_version = ">= 1.9"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.16"
    }
  }
}

provider "azurerm" {
  features {}
}

locals {
  app = "storm-outage-agent"
}

resource "azurerm_resource_group" "storm" {
  name     = "${local.app}-demo"
  location = var.location
}

# Warns by email. It does not stop the spending: only "terraform destroy" does.
resource "azurerm_consumption_budget_resource_group" "storm" {
  name              = "${local.app}-budget"
  resource_group_id = azurerm_resource_group.storm.id
  amount            = var.monthly_budget
  time_grain        = "Monthly"

  time_period {
    start_date = var.budget_start
  }

  dynamic "notification" {
    for_each = [50, 90]
    content {
      operator       = "GreaterThanOrEqualTo"
      threshold      = notification.value
      contact_emails = [var.budget_email]
    }
  }
}

resource "azurerm_log_analytics_workspace" "storm" {
  name                = "${local.app}-logs"
  location            = azurerm_resource_group.storm.location
  resource_group_name = azurerm_resource_group.storm.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
  daily_quota_gb      = 0.5
}

resource "azurerm_container_app_environment" "storm" {
  name                       = "${local.app}-env"
  location                   = azurerm_resource_group.storm.location
  resource_group_name        = azurerm_resource_group.storm.name
  logs_destination           = "log-analytics"
  log_analytics_workspace_id = azurerm_log_analytics_workspace.storm.id
}

# The app proves who it is with this identity, so no password is stored anywhere.
resource "azurerm_user_assigned_identity" "storm" {
  name                = "${local.app}-id"
  location            = azurerm_resource_group.storm.location
  resource_group_name = azurerm_resource_group.storm.name
}

# It may read this one secret and nothing else. The secret is put into the vault by hand, so Terraform never sees its value.
resource "azurerm_role_assignment" "read_key" {
  count                = var.gemini_key == null ? 0 : 1
  scope                = var.gemini_key.resource_id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.storm.principal_id
}

resource "azurerm_container_app" "storm" {
  name                         = local.app
  resource_group_name          = azurerm_resource_group.storm.name
  container_app_environment_id = azurerm_container_app_environment.storm.id
  revision_mode                = "Single"

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.storm.id]
  }

  dynamic "secret" {
    for_each = var.gemini_key == null ? [] : [var.gemini_key]
    content {
      name                = "gemini-key"
      identity            = azurerm_user_assigned_identity.storm.id
      key_vault_secret_id = secret.value.secret_url
    }
  }

  template {
    min_replicas = 0 # no visitors, no cost for computing
    max_replicas = 1 # the storm lives in memory, so two copies would show different storms

    container {
      name    = "app"
      image   = var.image
      cpu     = 1
      memory  = "2Gi"
      command = ["uv", "run", "--no-sync", "python", "-m", "storm.agents.live", "--host", "0.0.0.0"]
      args    = var.gemini_key == null ? ["--stand-in"] : []

      env {
        name  = "STORM_ALLOWED_HOSTS"
        value = "${local.app}.${azurerm_container_app_environment.storm.default_domain}"
      }

      dynamic "env" {
        for_each = var.gemini_key == null ? [] : [1]
        content {
          name        = "GEMINI_API_KEY"
          secret_name = "gemini-key"
        }
      }
    }
  }

  ingress {
    external_enabled           = true
    allow_insecure_connections = false
    target_port                = 8000

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }

    dynamic "ip_security_restriction" {
      for_each = var.allowed_addresses
      content {
        name             = "allowed-${ip_security_restriction.key}"
        action           = "Allow"
        ip_address_range = ip_security_restriction.value
      }
    }
  }

  depends_on = [azurerm_role_assignment.read_key]
}
