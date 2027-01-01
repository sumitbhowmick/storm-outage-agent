variable "image" {
  type        = string
  description = "The container image, with a fixed version and not :latest."
  validation {
    condition     = can(regex("(:[^:/]+|@sha256:[0-9a-f]{64})$", var.image)) && !endswith(var.image, ":latest")
    error_message = "Name a fixed version of the image, so that you know what runs."
  }
}

variable "allowed_addresses" {
  type        = list(string)
  description = "Who may open the page, for example [\"203.0.113.7/32\"]."
  validation {
    condition     = length(var.allowed_addresses) > 0 && alltrue([for a in var.allowed_addresses : can(cidrhost(a, 0)) && !endswith(a, "/0")])
    error_message = "List at least one address range, and never the whole internet: anyone who opens the page can approve a plan."
  }
}

variable "budget_email" {
  type        = string
  description = "Where to send a warning about cost."
}

variable "budget_start" {
  type        = string
  description = "First day of the current month, for example 2027-03-01T00:00:00Z."
}

variable "monthly_budget" {
  type        = number
  description = "In the currency of your Azure account."
  default     = 20
}

variable "location" {
  type    = string
  default = "centralindia"
}

variable "gemini_key" {
  type = object({
    secret_url  = string # https://<vault>.vault.azure.net/secrets/<name>
    resource_id = string # the long ID that starts with /subscriptions/
  })
  description = "A key already stored in Key Vault. Leave it out to run with simple rules instead of AI."
  default     = null
}
