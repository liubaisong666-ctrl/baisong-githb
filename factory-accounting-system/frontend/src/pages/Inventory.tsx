import { Button, Col, Input, Row, Space, Statistic, Table, Tag } from "antd";
import { DownloadOutlined, SearchOutlined } from "@ant-design/icons";
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, money, tons } from "../api";
import { productColor } from "../display";

type InventoryRow = {
  batch_no: string;
  product_type: string;
  current_tons: number;
  average_cost: number;
  inventory_amount: number;
};

export function Inventory() {
  const [search, setSearch] = useState("");
  const query = useQuery({ queryKey: ["inventory"], queryFn: () => api.get<{ items: InventoryRow[] }>("/api/inventory") });

  const allRows = query.data?.items || [];
  const showCost = allRows.some((row) => row.inventory_amount !== undefined || row.average_cost !== undefined);
  const rows = useMemo(() => {
    if (!search) return allRows;
    return allRows.filter((row) => `${row.batch_no}${row.product_type}`.includes(search));
  }, [allRows, search]);

  const summary = useMemo(() => {
    const totalAmount = rows.reduce((total, row) => total + Number(row.inventory_amount || 0), 0);
    const totalTons = rows.reduce((total, row) => total + Number(row.current_tons || 0), 0);
    const rawTons = rows.filter((row) => row.product_type === "原料").reduce((total, row) => total + Number(row.current_tons || 0), 0);
    const productTons = totalTons - rawTons;
    return { totalAmount, totalTons, rawTons, productTons };
  }, [rows]);

  return (
    <section className="page">
      <div className="pageHeader">
        <div>
          <h1>库存管理</h1>
          <p>按批次看清楚还剩多少吨、每吨成本和库存金额。</p>
        </div>
        <Space>
          <Input
            prefix={<SearchOutlined />}
            allowClear
            placeholder="搜索批次或产品"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            style={{ width: 180 }}
          />
          <Button icon={<DownloadOutlined />} onClick={() => window.open(api.exportUrl("inventory"), "_blank")}>
            导出
          </Button>
        </Space>
      </div>

      <Row gutter={[12, 12]} className="inventoryOverview">
        {showCost && (
          <Col xs={12} lg={6}>
            <div className="metric compactMetric">
              <Statistic title="库存总金额" value={money(summary.totalAmount)} />
            </div>
          </Col>
        )}
        <Col xs={12} lg={6}>
          <div className="metric compactMetric">
            <Statistic title="总吨数" value={tons(summary.totalTons)} />
          </div>
        </Col>
        <Col xs={12} lg={6}>
          <div className="metric compactMetric">
            <Statistic title="原料库存" value={tons(summary.rawTons)} />
          </div>
        </Col>
        <Col xs={12} lg={6}>
          <div className="metric compactMetric">
            <Statistic title="成品库存" value={tons(summary.productTons)} />
          </div>
        </Col>
      </Row>

      <Table
        className="inventoryTable"
        bordered
        size="small"
        rowKey={(row) => `${row.batch_no}-${row.product_type}`}
        loading={query.isLoading}
        dataSource={rows}
        scroll={{ x: 620 }}
        pagination={{ pageSize: 10, showSizeChanger: false }}
        columns={([
          {
            title: "批次",
            dataIndex: "batch_no",
            width: 160,
            render: (value: string) => <span className="inventoryBatch">{value}</span>
          },
          {
            title: "品类",
            dataIndex: "product_type",
            width: 90,
            render: (value: string) => (
              <Tag className="productTag" color={productColor(value)}>
                {value}
              </Tag>
            )
          },
          {
            title: "吨数",
            dataIndex: "current_tons",
            width: 110,
            align: "right",
            className: "numberCell",
            render: tons
          },
          ...(showCost ? [{
            title: "均价/吨",
            dataIndex: "average_cost",
            width: 125,
            align: "right",
            className: "numberCell",
            render: money
          },
          {
            title: "库存金额",
            dataIndex: "inventory_amount",
            width: 135,
            align: "right",
            className: "numberCell",
            render: money
          }] : [])
        ] as any)}
      />
    </section>
  );
}
