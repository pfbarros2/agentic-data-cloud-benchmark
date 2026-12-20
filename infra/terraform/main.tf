terraform {
  required_version = ">= 1.7.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 6.10.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

locals {
  prefix = "aldervale-adc-${var.environment}"
  labels = {
    app        = "agentic-data-cloud-benchmark"
    env        = var.environment
    managed_by = "terraform"
  }
}

# ---------------------------------------------------------------------------
# 1 & 2. Borderless Lakehouse (Apache Iceberg on GCS) + BigLake Connection
# ---------------------------------------------------------------------------
resource "google_storage_bucket" "iceberg_warehouse" {
  name                        = "${var.project_id}-${local.prefix}-iceberg"
  location                    = var.region
  uniform_bucket_level_access = true
  force_destroy               = var.environment != "prod"
  labels                      = local.labels

  versioning {
    enabled = true
  }
}

resource "google_bigquery_connection" "biglake_iceberg" {
  connection_id = "${replace(local.prefix, "-", "_")}_biglake_iceberg"
  location      = var.region
  friendly_name = "Borderless Lakehouse Apache Iceberg Connection"
  cloud_resource {}
}

resource "google_storage_bucket_iam_member" "biglake_gcs_reader" {
  bucket = google_storage_bucket.iceberg_warehouse.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_bigquery_connection.biglake_iceberg.cloud_resource[0].service_account_id}"
}

# ---------------------------------------------------------------------------
# 1. Managed Service for Apache Spark (Serverless Dataproc Batch Template)
# ---------------------------------------------------------------------------
resource "google_dataproc_batch" "spark_iceberg_ingest" {
  batch_id = "${local.prefix}-spark-ingest"
  location = var.region
  labels   = local.labels

  pyspark_batch {
    main_python_file_uri = "gs://${google_storage_bucket.iceberg_warehouse.name}/jobs/ingest_shipments_iceberg.py"
    args = [
      "--warehouse=gs://${google_storage_bucket.iceberg_warehouse.name}/warehouse",
      "--catalog=borderless_lakehouse"
    ]
  }

  runtime_config {
    version = "2.2"
    properties = {
      "spark.sql.extensions"                             = "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions"
      "spark.sql.catalog.borderless_lakehouse"           = "org.apache.iceberg.spark.SparkCatalog"
      "spark.sql.catalog.borderless_lakehouse.warehouse" = "gs://${google_storage_bucket.iceberg_warehouse.name}/warehouse"
      "spark.dataproc.lineage.enabled"                   = "true"
    }
  }
}

# ---------------------------------------------------------------------------
# 3. BigQuery Analytical Dataset (Zero-Copy over Iceberg + Governed Measures)
# ---------------------------------------------------------------------------
resource "google_bigquery_dataset" "analytics" {
  dataset_id                 = "aldervale_analytics_${var.environment}"
  friendly_name              = "Aldervale Agentic Data Cloud Analytics"
  location                   = var.region
  delete_contents_on_destroy = var.environment != "prod"
  labels                     = local.labels
}

# ---------------------------------------------------------------------------
# 4. Spanner (Globally Consistent Live Orders + Spanner Graph)
# ---------------------------------------------------------------------------
resource "google_spanner_instance" "ops" {
  name             = "${local.prefix}-spanner"
  config           = "regional-${var.region}"
  display_name     = "Aldervale Supply Chain Spanner"
  processing_units = 100
  labels           = local.labels
}

resource "google_spanner_database" "supply_chain" {
  instance            = google_spanner_instance.ops.name
  name                = "supply_chain"
  deletion_protection = var.environment == "prod"
  ddl                 = split(";\n\n", trimspace(file("${path.module}/spanner_graph.sql")))
}

# ---------------------------------------------------------------------------
# 5. AlloyDB for PostgreSQL (Operational Tickets + pgvector / ScaNN)
# ---------------------------------------------------------------------------
data "google_compute_network" "vpc" {
  name = var.network_name
}

resource "google_alloydb_cluster" "ops_tickets" {
  cluster_id = "${local.prefix}-alloydb"
  location   = var.region
  labels     = local.labels

  network_config {
    network = data.google_compute_network.vpc.id
  }

  initial_user {
    user     = "postgres"
    password = var.alloydb_initial_password
  }
}

resource "google_alloydb_instance" "primary" {
  cluster       = google_alloydb_cluster.ops_tickets.name
  instance_id   = "${local.prefix}-alloydb-primary"
  instance_type = "PRIMARY"
  labels        = local.labels

  machine_config {
    cpu_count = 2
  }

  database_flags = {
    "alloydb_scann.enable_preview_features" = "on"
  }
}

# ---------------------------------------------------------------------------
# 6. Knowledge Catalog (formerly Dataplex Universal Catalog)
# ---------------------------------------------------------------------------
resource "google_dataplex_lake" "knowledge_lake" {
  name         = "${local.prefix}-knowledge-lake"
  location     = var.region
  display_name = "Aldervale Knowledge Catalog Lake"
  labels       = local.labels
}

resource "google_dataplex_zone" "curated_zone" {
  name         = "curated-iceberg-zone"
  location     = var.region
  lake         = google_dataplex_lake.knowledge_lake.name
  type         = "CURATED"
  display_name = "Curated Borderless Lakehouse Zone"
  labels       = local.labels

  discovery_spec {
    enabled = true
  }

  resource_spec {
    location_type = "SINGLE_REGION"
  }
}

resource "google_dataplex_aspect_type" "governance_policy" {
  aspect_type_id = "aldervale-governance-policy"
  location       = var.region
  display_name   = "Aldervale Governance & Sensitivity Policy"
  description    = "Captures trusted/deprecated table status, governed metric bindings, and RBAC sensitivity tags."

  metadata_template = jsonencode({
    name = "GovernancePolicy"
    type = "record"
    recordFields = [
      { name = "table_status", type = "string", index = 1 },
      { name = "policy_tag", type = "string", index = 2 },
      { name = "steward_team", type = "string", index = 3 }
    ]
  })
}

resource "google_dataplex_glossary" "retail_glossary" {
  glossary_id  = "aldervale-retail-glossary"
  location     = var.region
  display_name = "Aldervale Retail & Supply-Chain Glossary"
  description  = "Governed definitions for Net Merchandise Value (NMV), Active OTDR, and customer tier codes."
}
