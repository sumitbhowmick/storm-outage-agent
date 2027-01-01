output "address" {
  value = "https://${azurerm_container_app.storm.ingress[0].fqdn}"
}
