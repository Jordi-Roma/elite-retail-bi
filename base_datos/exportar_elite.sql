-- SOLO LECTURA. Ejecutar en el DW Elite del ingeniero y exportar a CSV UTF-8 con encabezados.
-- El día 01 representa el mes: dim_tiempo no contiene el día original de compra.
SELECT f.sale_detail_id, f.sale_id,
  CONCAT(t.[año], '-', RIGHT('0' + CAST(t.mes AS VARCHAR(2)), 2), '-01') AS [date],
  c.customer_id, p.product_name, p.category_name, s.region, s.store_name,
  f.quantity, f.unit_price, f.unit_cost, m.payment_method_name
FROM dbo.fact_ventas AS f
JOIN dbo.dim_tiempo AS t ON f.tiempo_key = t.tiempo_key
JOIN dbo.dim_cliente AS c ON f.cliente_key = c.cliente_key
JOIN dbo.dim_producto AS p ON f.producto_key = p.producto_key
JOIN dbo.dim_tienda AS s ON f.tienda_key = s.tienda_key
JOIN dbo.dim_metodo_pago AS m ON f.metodo_pago_key = m.metodo_pago_key;
