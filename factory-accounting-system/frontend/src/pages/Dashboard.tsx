import { Alert, Button, Col, Row, Space, Statistic, Table, Tag, Typography } from "antd";
import { ReloadOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { api, money, tons } from "../api";
import { productColor } from "../display";

const { Title, Text } = Typography;

export function Dashboard() {
  const query = useQuery({
    queryKey: ["dashboard"],
    queryFn: async () => {
      try {
        return await api.get<any>("/api/dashboard");
      } catch {
        return { failed: true };
      }
    }
  });

  const data = query.data || {};
  const expenseTotal = Number(data.profit_summary?.expense_amount || 0);
  const monthExpenseTotal = Number(data.month_expenses || 0);
  const cumulativeProfit = Number(data.profit_summary?.realized_profit || 0);
  const monthNetProfit = Number(data.month_profit || 0);
  const todaySales = Number(data.today_sales || 0);
  const monthSales = Number(data.month_sales || 0);
  const inventoryOverview = data.inventory_overview || [];
  const inventoryValue = Number(data.inventory_value || 0);
  const receivablesTotal = Number(data.receivables_total || 0);
  const payablesTotal = Number(data.payables_total || 0);
  const metrics: Array<{ label: string; value: number; emphasis?: boolean }> = [
    { label: "累计总利润", value: cumulativeProfit, emphasis: true },
    { label: "累计费用", value: expenseTotal },
    { label: "今日销售额", value: todaySales },
    { label: "本月销售额", value: monthSales },
    { label: "本月净利润", value: monthNetProfit },
    { label: "本月费用", value: monthExpenseTotal },
    { label: "当前库存总金额", value: inventoryValue },
    { label: "应收款总额", value: receivablesTotal },
    { label: "应付款总额", value: payablesTotal }
  ];

  return (
    <section className="page">
      <div className="pageHeader">
        <div>
          <h1>首页仪表盘</h1>
          <p>快速查看销售、毛利、库存估值和应收应付风险。</p>
        </div>
        <Button icon={<ReloadOutlined />} loading={query.isFetching} onClick={() => query.refetch()}>
          刷新
        </Button>
      </div>

      {query.isError && <Alert showIcon type="error" message={(query.error as Error).message || "数据加载失败"} style={{ marginBottom: 16 }} />}

      <Row gutter={[12, 12]}>
        {metrics.map(({ label, value, emphasis }) => (
          <Col xs={24} sm={12} lg={8} xl={4} key={label}>
            <div className="metric">
              <Statistic
                title={label}
                value={money(value)}
                valueStyle={emphasis ? { color: Number(value || 0) < 0 ? "#b42318" : "#1d5f49" } : undefined}
              />
            </div>
          </Col>
        ))}
      </Row>

      <div className="panel" style={{ marginTop: 16 }}>
        <Space direction="vertical" size={2} style={{ marginBottom: 10 }}>
          <Title level={4}>当前库存总览</Title>
          <Text type="secondary">由库存流水汇总计算</Text>
        </Space>
        <Row gutter={[12, 12]}>
          {inventoryOverview.map((row: any) => (
            <Col xs={12} md={8} xl={6} key={row.product_type}>
              <div className={`metric ${row.is_negative ? "danger" : ""}`} onClick={() => window.dispatchEvent(new CustomEvent("soy:navigate", { detail: "inventory" }))}>
                <Statistic
                  title={<Tag className="productTag" color={productColor(row.product_type)}>{row.product_type}</Tag>}
                  value={tons(row.current_tons)}
                  valueStyle={row.is_negative ? { color: "#b42318" } : undefined}
                />
                {row.inventory_amount !== undefined && <Text type="secondary">{money(row.inventory_amount)}</Text>}
              </div>
            </Col>
          ))}
        </Row>
      </div>

      {data.loss_batches?.length > 0 && (
        <Alert
          type="warning"
          showIcon
          message={`亏损批次提醒：${data.loss_batches.map((row: any) => `${row.batch_no}(${money(row.batch_profit)})`).join("、")}`}
          style={{ marginTop: 16 }}
        />
      )}

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={12}>
          <div className="panel">
            <Space direction="vertical" size={2} style={{ marginBottom: 10 }}>
              <Title level={4}>最近入库记录</Title>
              <Text type="secondary">最近 5 笔采购入库</Text>
            </Space>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={data.recent_inbounds || []}
              columns={[
                { title: "批次号", dataIndex: "batch_no" },
                { title: "供应商", dataIndex: "supplier_name" },
                { title: "吨数", dataIndex: "net_weight" },
                { title: "金额", dataIndex: "material_amount", render: money }
              ]}
            />
          </div>
        </Col>
        <Col xs={24} lg={12}>
          <div className="panel">
            <Space direction="vertical" size={2} style={{ marginBottom: 10 }}>
              <Title level={4}>最近销售记录</Title>
              <Text type="secondary">最近 5 笔销售出库</Text>
            </Space>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={data.recent_sales || []}
              columns={[
                { title: "销售单号", dataIndex: "sales_no" },
                { title: "客户", dataIndex: "customer_name" },
                { title: "规格", dataIndex: "product_spec" },
                { title: "金额", dataIndex: "sales_amount", render: money }
              ]}
            />
          </div>
        </Col>
      </Row>
    </section>
  );
}
