import { Button, Col, Row, Select, Space, Statistic, Table } from "antd";
import { DownloadOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { api, money, tons } from "../api";
import { displayValue } from "../display";

const reportOptions = [
  { label: "单笔销售利润", value: "sales-profit", endpoint: "/api/reports/sales-profit" },
  { label: "单批次利润", value: "batch-profit", endpoint: "/api/reports/batch-profit" },
  { label: "每月利润", value: "monthly-profit", endpoint: "/api/reports/monthly-profit" },
  { label: "每个客户利润", value: "customer-profit", endpoint: "/api/reports/customer-profit" },
  { label: "每个产品规格利润", value: "product-profit", endpoint: "/api/reports/product-profit" },
  { label: "全链路利润", value: "full-chain-profit", endpoint: "/api/reports/full-chain-profit" },
  { label: "榨油利润", value: "oil-profit", endpoint: "/api/reports/oil-profit" },
  { label: "长期库存", value: "aging-inventory", endpoint: "/api/reports/aging-inventory" },
  { label: "当前库存估值", value: "inventory", endpoint: "/api/inventory" }
];

export function Reports() {
  const [report, setReport] = useState(reportOptions[0]);
  const query = useQuery({
    queryKey: ["report", report.value],
    queryFn: () => api.get<{ items: any[]; summary?: any }>(report.endpoint)
  });
  const profitSummaryQuery = useQuery({
    queryKey: ["profit-summary"],
    queryFn: async () => {
      try {
        return await api.get<any>("/api/reports/profit-summary");
      } catch {
        return {};
      }
    }
  });
  const rows = query.data?.items || [];
  const profitSummary = profitSummaryQuery.data || {};

  const summaryItems = useMemo(() => buildSummary(report.value, rows, profitSummary), [report.value, rows, profitSummary]);

  const columns = useMemo(() => {
    if (!rows.length) return [];
    return Object.keys(rows[0]).map((key) => ({
      title: labelFor(key),
      dataIndex: key,
      width: widthFor(key),
      className: classFor(key),
      align: alignFor(key),
      render: (value: any) =>
        key.includes("amount") || key.includes("cost") || key.includes("profit") || key.includes("income") || key.includes("value")
          ? money(value)
          : key.includes("tons")
            ? tons(value)
            : displayValue(value)
    }));
  }, [rows]);

  return (
    <section className="page">
      <div className="pageHeader">
        <div>
          <h1>利润报表</h1>
          <p>按销售、批次、月份、客户和产品规格查看利润。</p>
        </div>
        <Space>
          <Select
            style={{ width: 180 }}
            value={report.value}
            options={reportOptions}
            onChange={(value) => setReport(reportOptions.find((item) => item.value === value)!)}
          />
          <Button icon={<DownloadOutlined />} onClick={() => window.open(api.exportUrl(report.value), "_blank")}>
            导出
          </Button>
        </Space>
      </div>

      <Row gutter={[12, 12]} className="reportSummary">
        {summaryItems.map((item) => (
          <Col xs={24} sm={12} lg={6} key={item.label}>
            <div className="metric">
              <Statistic title={item.label} value={item.value} valueStyle={item.emphasis ? { color: item.negative ? "#b42318" : "#1d5f49" } : undefined} />
            </div>
          </Col>
        ))}
      </Row>

      <Table
        className="ledgerTable"
        bordered
        size="small"
        rowKey={(_, index) => String(index)}
        loading={query.isLoading}
        dataSource={rows}
        columns={columns}
        scroll={{ x: Math.max(1000, columns.reduce((total, column: any) => total + Number(column.width || 120), 0)) }}
      />
    </section>
  );
}

function buildSummary(reportValue: string, rows: any[], profitSummary: any = {}) {
  const sum = (key: string) => rows.reduce((total, row) => total + Number(row[key] || 0), 0);

  if (reportValue === "inventory") {
    return [
      { label: "库存总金额", value: money(sum("inventory_amount")), emphasis: true, negative: false },
      { label: "库存总吨数", value: tons(sum("current_tons")) },
      { label: "批次数量", value: new Set(rows.map((row) => row.batch_no)).size },
      { label: "库存品类", value: new Set(rows.map((row) => row.product_type)).size }
    ];
  }

  if (reportValue === "batch-profit") {
    const totalProfit = sum("batch_profit");
    return [
      { label: "总利润", value: money(totalProfit), emphasis: true, negative: totalProfit < 0 },
      { label: "已销售收入", value: money(sum("sold_income")) },
      { label: "剩余库存估值", value: money(sum("remaining_inventory_value")) },
      { label: "批次总成本", value: money(sum("batch_cost")) }
    ];
  }

  if (reportValue === "full-chain-profit") {
    const totalProfit = sum("batch_profit");
    return [
      { label: "综合预计利润", value: money(totalProfit), emphasis: true, negative: totalProfit < 0 },
      { label: "已销售收入", value: money(sum("sold_income")) },
      { label: "剩余库存估值", value: money(sum("remaining_inventory_value")) },
      { label: "批次总成本", value: money(sum("batch_cost")) }
    ];
  }

  if (reportValue === "oil-profit") {
    const totalProfit = sum("oil_profit");
    return [
      { label: "榨油已实现利润", value: money(totalProfit), emphasis: true, negative: totalProfit < 0 },
      { label: "豆油产出", value: tons(sum("oil_output_tons")) },
      { label: "豆饼产出", value: tons(sum("cake_output_tons")) },
      { label: "已销售收入", value: money(sum("sold_income")) }
    ];
  }

  if (reportValue === "aging-inventory") {
    return [
      { label: "长期库存金额", value: money(sum("inventory_amount")), emphasis: true, negative: false },
      { label: "长期库存吨数", value: tons(sum("current_tons")) },
      { label: "涉及批次", value: new Set(rows.map((row) => row.batch_no)).size },
      { label: "记录数", value: rows.length }
    ];
  }

  const totalProfit = reportValue === "sales-profit" && profitSummary.realized_profit !== undefined
    ? Number(profitSummary.realized_profit || 0)
    : sum("profit");
  const totalCost = sum("product_cost");
  const salesFees = sum("freight_fee") + sum("other_fee");
  const managementFees = Number(profitSummary.expense_amount || 0);
  const totalFees = reportValue === "sales-profit" ? salesFees + managementFees : salesFees;
  return [
    { label: "总利润", value: money(totalProfit), emphasis: true, negative: totalProfit < 0 },
    { label: "销售总额", value: money(sum("sales_amount")) },
    { label: "产品成本", value: money(totalCost) },
    { label: reportValue === "sales-profit" ? "销售费用+费用管理" : "销售费用", value: money(totalFees) }
  ];
}

function labelFor(key: string) {
  const map: Record<string, string> = {
    sales_no: "销售单号",
    sale_date: "销售日期",
    customer_name: "客户",
    batch_no: "批次",
    processing_no: "加工/榨油单号",
    product_spec: "产品规格",
    tons: "吨数",
    sales_amount: "销售金额",
    base_sales_amount: "原始销售金额",
    product_cost: "产品成本",
    freight_fee: "运费",
    freight_recorded_amount: "记录运费金额",
    freight_payment_method: "运费支付方式",
    freight_payment_date: "运费付款日期",
    carrier_name: "承运人/物流公司",
    freight_remark: "运费备注",
    source_type: "来源类型",
    source_no: "来源单号",
    direction: "方向",
    other_fee: "其他费用",
    profit: "利润",
    supplier_name: "供应商",
    batch_cost: "批次总成本",
    expense_amount: "费用金额",
    sold_income: "已销售收入",
    remaining_inventory_value: "剩余库存估值",
    batch_profit: "批次利润",
    is_loss: "是否亏损",
    month: "月份",
    current_tons: "当前吨数",
    average_cost: "平均成本",
    inventory_amount: "库存金额",
    product_type: "库存类型",
    realized_profit: "已实现利润",
    inventory_valuation_profit: "库存估值利润",
    expected_total_profit: "综合预计利润",
    unreceived_amount: "未回款金额",
    received_cash: "实际现金回款",
    oil_no: "榨油单号",
    oil_date: "榨油日期",
    factory_name: "炼油厂",
    source_batches: "来源批次",
    input_tons: "投入吨数",
    oil_output_tons: "豆油产出",
    cake_output_tons: "豆饼产出",
    oil_yield_rate: "出油率",
    cake_yield_rate: "豆饼率",
    allocated_output_cost: "产出成本",
    sold_cost: "已售成本",
    oil_profit: "榨油利润",
    age_days: "库龄天数",
    inbound_date: "入库日期"
  };
  return map[key] || key;
}

function widthFor(key: string) {
  if (key.includes("date") || key === "month") return 118;
  if (key.includes("no") || key.includes("batch")) return 170;
  if (key.includes("amount") || key.includes("cost") || key.includes("profit") || key.includes("income") || key.includes("value") || key.includes("tons")) return 136;
  if (key.includes("remark") || key.includes("batches")) return 240;
  if (key.includes("name")) return 170;
  return 128;
}

function classFor(key: string) {
  if (key.includes("no") || key.includes("batch")) return "codeColumn";
  if (key.includes("amount") || key.includes("cost") || key.includes("profit") || key.includes("income") || key.includes("value") || key.includes("tons")) return "numberCell";
  return "";
}

function alignFor(key: string) {
  if (key.includes("amount") || key.includes("cost") || key.includes("profit") || key.includes("income") || key.includes("value") || key.includes("tons")) return "right" as const;
  return undefined;
}
