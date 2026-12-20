output "iceberg_warehouse_bucket" {
  description = "GCS bucket backing the Borderless Lakehouse Apache Iceberg warehouse."
  value       = google_storage_bucket.iceberg_warehouse.url
}

output "bigquery_dataset_id" {
  description = "BigQuery analytical dataset ID."
  value       = google_bigquery_dataset.analytics.dataset_id
}

output "spanner_database_id" {
  description = "Spanner instance/database for live orders and Spanner Graph."
  value       = "${google_spanner_instance.ops.name}/${google_spanner_database.supply_chain.name}"
}

output "alloydb_primary_ip" {
  description = "Private IP of the AlloyDB primary instance."
  value       = google_alloydb_instance.primary.ip_address
}

output "knowledge_catalog_lake" {
  description = "Dataplex / Knowledge Catalog lake resource name."
  value       = google_dataplex_lake.knowledge_lake.name
}
