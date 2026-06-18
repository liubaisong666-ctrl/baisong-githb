import { Select, Table } from "antd";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";

export function AuditLogs() {
  const [tableName, setTableName] = useState<string | undefined>();
  const query = useQuery({
    queryKey: ["audit-logs", tableName],
    queryFn: () => api.get<{ items: any[] }>(`/api/audit-logs${tableName ? `?table_name=${tableName}` : ""}`)
  });
  return (
    <section className="page">
      <div className="pageHeader">
        <div>
          <h1>修改记录</h1>
          <p>新增、修改、删除都会保留修改前后的 JSON 记录。</p>
        </div>
        <Select
          allowClear
          placeholder="筛选表"
          style={{ width: 220 }}
          value={tableName}
          onChange={setTableName}
          options={[
            "customers",
            "suppliers",
            "inbound_orders",
            "processing_orders",
            "sales_orders",
            "expenses",
            "payments"
          ].map((value) => ({ value, label: value }))}
        />
      </div>
      <Table
        bordered
        size="small"
        rowKey="id"
        loading={query.isLoading}
        dataSource={query.data?.items || []}
        columns={[
          { title: "时间", dataIndex: "created_at", width: 170 },
          { title: "用户", dataIndex: "username", width: 100 },
          { title: "操作类型", dataIndex: "operation_type", width: 110 },
          { title: "关联单据", dataIndex: "document_no", width: 140 },
          { title: "表名", dataIndex: "table_name", width: 140 },
          { title: "记录ID", dataIndex: "record_id", width: 80 },
          { title: "动作", dataIndex: "action", width: 90 },
          { title: "修改前", dataIndex: "before_json", ellipsis: true },
          { title: "修改后", dataIndex: "after_json", ellipsis: true }
        ]}
      />
    </section>
  );
}
