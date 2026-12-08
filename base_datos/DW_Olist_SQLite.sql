CREATE TABLE "dim_cliente_olist" (
"customer_id" TEXT,
  "customer_unique_id" TEXT,
  "customer_state" TEXT,
  "customer_city" TEXT
);

CREATE TABLE "dim_fecha_olist" (
"date" TEXT,
  "year" INTEGER,
  "month" INTEGER,
  "quarter" INTEGER,
  "day" INTEGER,
  "weekday" INTEGER
);

CREATE TABLE "dim_producto_olist" (
"product_id" TEXT,
  "category" TEXT,
  "product_weight_g" REAL,
  "product_length_cm" REAL,
  "product_height_cm" REAL,
  "product_width_cm" REAL
);

CREATE TABLE "dim_vendedor_olist" (
"seller_id" TEXT,
  "seller_state" TEXT,
  "seller_city" TEXT
);

CREATE TABLE "etl_carga_olist" (
"source_sha256" TEXT,
  "orders" INTEGER,
  "delivered_items" INTEGER,
  "built_at" TEXT
);

CREATE TABLE "fact_item_olist" (
"order_id" TEXT,
  "order_item_id" INTEGER,
  "product_id" TEXT,
  "seller_id" TEXT,
  "shipping_limit_date" TEXT,
  "price" REAL,
  "freight_value" REAL
);

CREATE TABLE "fact_pago_olist" (
"order_id" TEXT,
  "payment_sequential" INTEGER,
  "payment_type" TEXT,
  "payment_installments" INTEGER,
  "payment_value" REAL
);

CREATE TABLE "fact_pedido_olist" (
"order_id" TEXT,
  "customer_id" TEXT,
  "order_status" TEXT,
  "order_purchase_timestamp" TIMESTAMP,
  "order_approved_at" TEXT,
  "order_delivered_carrier_date" TIMESTAMP,
  "order_delivered_customer_date" TIMESTAMP,
  "order_estimated_delivery_date" TIMESTAMP,
  "customer_unique_id" TEXT,
  "customer_city" TEXT,
  "customer_state" TEXT,
  "item_value" REAL,
  "freight" REAL,
  "units" REAL,
  "seller_count" REAL,
  "weight_g" REAL,
  "category" TEXT,
  "seller_state" TEXT,
  "payment_value" REAL,
  "payment_rows" REAL,
  "installments" REAL,
  "payment_types" TEXT,
  "review_score" REAL,
  "date" TEXT,
  "month" TEXT,
  "delivery_days" REAL,
  "promise_days" INTEGER,
  "late_days" REAL,
  "late" REAL,
  "bad_review" REAL,
  "freight_share" REAL
);

CREATE TABLE "fact_resena_olist" (
"order_id" TEXT,
  "review_score" INTEGER,
  "review_creation_date" TIMESTAMP,
  "review_answer_timestamp" TIMESTAMP
);

CREATE INDEX ix_fact_item_olist_order_id ON fact_item_olist(order_id);

CREATE INDEX ix_fact_item_olist_product_id ON fact_item_olist(product_id);

CREATE INDEX ix_fact_pago_olist_order_id ON fact_pago_olist(order_id);

CREATE INDEX ix_fact_pedido_olist_order_id ON fact_pedido_olist(order_id);

CREATE INDEX ix_fact_resena_olist_order_id ON fact_resena_olist(order_id);

CREATE UNIQUE INDEX ux_dim_cliente_olist ON dim_cliente_olist(customer_id);

CREATE UNIQUE INDEX ux_dim_fecha_olist ON dim_fecha_olist(date);

CREATE UNIQUE INDEX ux_dim_producto_olist ON dim_producto_olist(product_id);

CREATE UNIQUE INDEX ux_dim_vendedor_olist ON dim_vendedor_olist(seller_id);

CREATE UNIQUE INDEX ux_fact_item_olist ON fact_item_olist(order_id,order_item_id);

CREATE UNIQUE INDEX ux_fact_pago_olist ON fact_pago_olist(order_id,payment_sequential);

CREATE UNIQUE INDEX ux_fact_pedido_olist ON fact_pedido_olist(order_id);

CREATE UNIQUE INDEX ux_fact_resena_olist ON fact_resena_olist(order_id);