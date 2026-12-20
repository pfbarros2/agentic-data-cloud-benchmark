CREATE TABLE Suppliers (
  sup_id STRING(64) NOT NULL,
  sup_name STRING(256) NOT NULL,
  country STRING(8) NOT NULL,
  tier STRING(32) NOT NULL
) PRIMARY KEY (sup_id);

CREATE TABLE Components (
  comp_id STRING(64) NOT NULL,
  comp_name STRING(256) NOT NULL,
  sup_id STRING(64) NOT NULL
) PRIMARY KEY (comp_id);

CREATE TABLE Products (
  prod_id STRING(64) NOT NULL,
  prod_name STRING(256) NOT NULL,
  category STRING(64) NOT NULL
) PRIMARY KEY (prod_id);

CREATE TABLE BomEdges (
  prod_id STRING(64) NOT NULL,
  comp_id STRING(64) NOT NULL,
  qty_per_unit INT64 NOT NULL
) PRIMARY KEY (prod_id, comp_id);

CREATE TABLE LiveOrders (
  ord_pk STRING(64) NOT NULL,
  prod_id STRING(64) NOT NULL,
  region_cd STRING(16) NOT NULL,
  live_status STRING(32) NOT NULL,
  order_value_usd FLOAT64 NOT NULL,
  cust_email STRING(256) NOT NULL,
  cust_phone STRING(64) NOT NULL,
  card_last4 STRING(8) NOT NULL
) PRIMARY KEY (ord_pk);

CREATE PROPERTY GRAPH SupplyChainGraph
  NODE TABLES (
    Suppliers,
    Components,
    Products,
    LiveOrders
  )
  EDGE TABLES (
    Components AS Supplies
      SOURCE KEY (sup_id) REFERENCES Suppliers (sup_id)
      DESTINATION KEY (comp_id) REFERENCES Components (comp_id)
      LABEL SUPPLIES,
    BomEdges AS UsedIn
      SOURCE KEY (comp_id) REFERENCES Components (comp_id)
      DESTINATION KEY (prod_id) REFERENCES Products (prod_id)
      LABEL USED_IN,
    LiveOrders AS OrderedIn
      SOURCE KEY (prod_id) REFERENCES Products (prod_id)
      DESTINATION KEY (ord_pk) REFERENCES LiveOrders (ord_pk)
      LABEL ORDERED_IN
  )
