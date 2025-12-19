variable "eia_api_key" {
  description = "API Key for the Energy Information Administration"
  type        = string
  sensitive   = true  # This hides it from logs
}