import { SearchOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Button, Collapse, Input, Space, Table, Tag, Timeline } from "antd";
import { useState } from "react";
import { api, money, tons } from "../api";
import { productColor } from "../display";

export function BatchTrace() {
  const [keyword, setKeyword] = useState("");
  const [queryText, setQueryText] = useState("");
  const query = useQuery({
    queryKey: ["batch-trace", queryText],
    queryFn: () => api.get<{ items: any[] }>(`/api/batch-trace${queryText ? `?keyword=${encodeURIComponent(queryText)}` : ""}`)
  });
  const rows = query.data?.items || [];

  return (
    <section className="page">
      <div className="pageHeader">
        <div>
          <h1>批次追踪</h1>
          <p>不记得加工号也没关系，输入批次、产品或客户线索，查看入库到销售的完整链路。</p>
        </div>
        <Space>
          <Input prefix={<SearchOutlined />} placeholder="批次/单号/产品" value={keyword} onChange={(e) => setKeyword(e.target.value)} />
          <Button type="primary" onClick={() => setQueryText(keyword)}>查询</Button>
        </Space>
      </div>
      <Collapse
        items={rows.map((row) => ({
          key: row.batch_no,
          label: `${row.batch_no}｜综合利润 ${money(row.summary?.batch_profit || 0)}｜库存估值 ${money(row.summary?.remaining_inventory_value || 0)}`,
          children: (
            <Space direction="vertical" style={{ width: "100%" }} size="large">
              <Table
                className="ledgerTable"
                size="small"
                pagination={false}
                rowKey={(item: any) => `${item.product_type}-${item.batch_no}`}
                dataSource={row.inventory || []}
                columns={[
                  { title: "产品", dataIndex: "product_type", width: 120, render: (value: string) => <Tag className="productTag" color={productColor(value)}>{value}</Tag> },
                  { title: "吨数", dataIndex: "current_tons", width: 130, align: "right", className: "numberCell", render: tons },
                  { title: "均价", dataIndex: "average_cost", width: 130, align: "right", className: "numberCell", render: money },
                  { title: "金额", dataIndex: "inventory_amount", width: 140, align: "right", className: "numberCell", render: money }
                ]}
              />
              <Timeline
                items={(row.timeline || []).map((item: any) => ({
                  children: `${item.happened_at}｜${item.source_no}｜${item.product_type}｜${tons(item.quantity)}｜${item.note}`
                }))}
              />
            </Space>
          )
        }))}
      />
    </section>
  );
}
