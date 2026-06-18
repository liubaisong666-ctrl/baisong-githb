# 数据库表结构

数据库文件默认位于：

```text
data/soy_inventory.db
```

## customers

客户资料。

- `id`
- `name`：客户名称
- `contact`：联系人
- `phone`：电话
- `address`：地址
- `customer_type`：食品厂/批发商/豆场/其他
- `remark`
- `created_at`
- `updated_at`
- `is_deleted`

## suppliers

供应商资料。

- `id`
- `name`
- `contact`
- `phone`
- `address`
- `remark`
- `created_at`
- `updated_at`
- `is_deleted`

## inbound_orders

采购入库单。

- `batch_no`：自动生成，如 `RK20260605001`
- `inbound_date`
- `supplier_name`
- `material_name`
- `origin`
- `protein`
- `moisture`
- `gross_weight`
- `tare_weight`
- `net_weight`
- `unit_price`
- `material_amount`：自动计算
- `freight_fee`
- `loading_fee`
- `other_fee`
- `paid_amount`
- `weighbridge_image`
- `remark`

## processing_orders

加工单。

- `processing_no`：自动生成，如 `JG20260606001`
- `inbound_batch_no`
- `processing_date`
- `input_tons`
- `fee_per_ton`
- `total_processing_fee`：自动计算
- `output_55`
- `output_46`
- `output_37`
- `output_waste`
- `loss_tons`：自动计算
- `loss_rate`：自动计算
- `remark`

## sales_orders

销售单。

- `sales_no`：自动生成，如 `XS20260607001`
- `sale_date`
- `customer_name`
- `product_spec`
- `batch_no`
- `tons`
- `unit_price`
- `sales_amount`：自动计算
- `freight_fee`
- `other_fee`
- `payment_status`
- `received_amount`
- `unreceived_amount`：自动计算
- `outbound_image`
- `remark`

## expenses

费用记录。

- `expense_date`
- `expense_type`
- `amount`
- `related_batch_no`
- `remark`

## inventory_transactions

库存流水。库存页面由此表自动汇总。

- `source_type`：`inbound` / `processing` / `sale`
- `source_id`
- `happened_at`
- `batch_no`
- `product_type`
- `direction`：`IN` / `OUT`
- `quantity`
- `unit_cost`
- `total_cost`
- `note`

## payments

收付款记录。

- `payment_date`
- `party_type`
- `party_name`
- `direction`
- `amount`
- `related_order_type`
- `related_order_no`
- `remark`

## uploaded_files

上传文件记录。

- `original_name`
- `stored_name`
- `file_path`
- `content_type`
- `module`

## ocr_tasks

OCR 预留任务。

- `file_id`
- `status`
- `extracted_json`
- `confirmed`
- `remark`

## audit_logs

修改记录。

- `table_name`
- `record_id`
- `action`
- `before_json`
- `after_json`
- `created_at`

