import { Button, Table, Tag } from "antd";
import { DownloadOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { api, money, tons } from "../api";
import { displayValue, productColor } from "../display";

export function InventoryLedger() {
  const query = useQuery({ queryKey: ["inventory-transactions"], queryFn: () => api.get<{ items: any[] }>("/api/inventory-transactions") });
  const rows = query.data?.items || [];
  const showCost = rows.some((row) => row.unit_cost !== undefined || row.total_cost !== undefined);
  return (
    <section className="page">
      <div className="pageHeader">
        <div>
          <h1>库存流水</h1>
          <p>所有入库、加工、榨油、销售、退货都会进入流水，当前库存由流水汇总。</p>
        </div>
        <Button icon={<DownloadOutlined />} onClick={() => window.open(api.exportUrl("inventory-transactions"), "_blank")}>导出</Button>
      </div>
      <Table
        className="ledgerTable"
        bordered
        size="small"
        rowKey="id"
        loading={query.isLoading}
        dataSource={rows}
        scroll={{ x: 1100 }}
        columns={([
          { title: "日期", dataIndex: "happened_at", width: 110 },
          { title: "来源", dataIndex: "source_type", width: 130, render: displayValue },
          { title: "批次", dataIndex: "batch_no", width: 170, className: "codeColumn", render: (value: string) => <span className="codeCell">{value}</span> },
          { title: "产品", dataIndex: "product_type", width: 90, render: (value: string) => <Tag className="productTag" color={productColor(value)}>{value}</Tag> },
          { title: "方向", dataIndex: "direction", width: 86, render: displayValue },
          { title: "吨数", dataIndex: "quantity", width: 120, align: "right", className: "numberCell", render: tons },
          ...(showCost
            ? [
                { title: "单位成本", dataIndex: "unit_cost", width: 130, align: "right", className: "numberCell", render: money },
                { title: "成本金额", dataIndex: "total_cost", width: 140, align: "right", className: "numberCell", render: money }
              ]
            : []),
          { title: "说明", dataIndex: "note", width: 260 }
        ] as any)}
      />
    </section>
  );
}
