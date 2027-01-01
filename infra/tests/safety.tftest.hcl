# Checks the plan against a pretend Azure. It needs no account and creates nothing.
mock_provider "azurerm" {
  mock_resource "azurerm_container_app_environment" {
    defaults = {
      id             = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.App/managedEnvironments/env"
      default_domain = "example.azurecontainerapps.io"
    }
  }
  mock_resource "azurerm_resource_group" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg" }
  }
  mock_resource "azurerm_log_analytics_workspace" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.OperationalInsights/workspaces/logs" }
  }
  mock_resource "azurerm_user_assigned_identity" {
    defaults = {
      id           = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id"
      principal_id = "00000000-0000-0000-0000-000000000001"
    }
  }
}

variables {
  image             = "ghcr.io/example/storm:1.0"
  allowed_addresses = ["203.0.113.7/32"]
  budget_email      = "someone@example.com"
  budget_start      = "2027-03-01T00:00:00Z"
}

run "safe_by_default" {
  assert {
    condition     = length(azurerm_container_app.storm.ingress[0].ip_security_restriction) == 1 && azurerm_container_app.storm.ingress[0].ip_security_restriction[0].action == "Allow"
    error_message = "The page must be closed to everyone who isn't listed."
  }
  assert {
    condition     = azurerm_container_app.storm.template[0].min_replicas == 0 && azurerm_container_app.storm.template[0].max_replicas == 1
    error_message = "It must cost nothing for computing when idle, and never run twice."
  }
  assert {
    condition     = length(azurerm_container_app.storm.secret) == 0 && length(azurerm_role_assignment.read_key) == 0
    error_message = "Without an AI key there must be no secret and no permission."
  }
}

run "key_comes_from_the_vault" {
  variables {
    gemini_key = {
      secret_url  = "https://example.vault.azure.net/secrets/gemini"
      resource_id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.KeyVault/vaults/example/secrets/gemini"
    }
  }
  assert {
    condition     = azurerm_role_assignment.read_key[0].scope == var.gemini_key.resource_id && azurerm_role_assignment.read_key[0].role_definition_name == "Key Vault Secrets User"
    error_message = "The app may read one secret and nothing else."
  }
}

run "refuses_the_whole_internet" {
  command = plan
  variables {
    allowed_addresses = ["0.0.0.0/0"]
  }
  expect_failures = [var.allowed_addresses]
}

run "refuses_an_open_list" {
  command = plan
  variables {
    allowed_addresses = []
  }
  expect_failures = [var.allowed_addresses]
}

run "refuses_latest" {
  command = plan
  variables {
    image = "ghcr.io/example/storm:latest"
  }
  expect_failures = [var.image]
}
