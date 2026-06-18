import { DeleteOutlined, DownloadOutlined, EditOutlined, PlusOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, DatePicker, Drawer, Form, Input, InputNumber, Popconfirm, Select, Space, Table, Tag, message } from "antd";
import dayjs from "dayjs";
import { useState } from "react";
import { AnyRecord, api, money, tons } from "../api";
import { displayValue, statusColor } from "../display";

const inputProducts = ["三七瓣", "下料"];
const statusOptions = [
  { label: "草稿", value: "Draft" },
  { label: "已确认", value: "Confirmed" },
  { label: "已审核", value: "Approved" },
  { label: "已作废", value: "Voided" }
];
const allocationOptions = ["按重量分摊", "按市场价值分摊", "手动分摊"];

export function OilPressing() {
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<AnyRecord | null>(null);
  const [form] = Form.useForm();
  const inputValues = Form.useWatch("inputs", form) || [];
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["oil-pressings"], queryFn: () => api.list("/api/oil-pressings") });
  const timeQuery = useQuery({
    queryKey: ["server-time"],
    queryFn: async () => {
      try {
        return await api.get<{ date: string }>("/api/time");
      } catch {
        return { date: dayjs().format("YYYY-MM-DD") };
      }
    },
    staleTime: 60_000
  });
  const inventoryOptions = useQuery({ queryKey: ["inventory-batch-options"], queryFn: loadInventoryBatchOptions });
  const inventoryTransactions = useQuery({
    queryKey: ["inventory-transactions"],
    queryFn: async () => {
      try {
        return await api.get<{ items: AnyRecord[] }>("/api/inventory-transactions");
      } catch {
        return { items: [] };
      }
    }
  });
  const rows = query.data?.items || [];
  const sourceByStock = new Map(
    (inventoryTransactions.data?.items || [])
      .filter((item) => item.direction === "IN")
      .map((item) => [`${item.batch_no}|${item.product_type}`, item.source_no])
  );

  const save = useMutation({
    mutationFn: (payload: AnyRecord) => (editing ? api.update("/api/oil-pressings", editing.id, payload) : api.create("/api/oil-pressings", payload)),
    onSuccess: () => {
      message.success("榨油单已保存");
      setOpen(false);
      setEditing(null);
      form.resetFields();
      queryClient.invalidateQueries();
    },
    onError: (error: Error) => message.error(error.message)
  });

  const remove = useMutation({
    mutationFn: (id: number) => api.remove("/api/oil-pressings", id),
    onSuccess: () => {
      message.success("已删除");
      queryClient.invalidateQueries();
    },
    onError: (error: Error) => message.error(error.message)
  });

  return (
    <section className="page">
      <div className="pageHeader">
        <div>
          <h1>榨油/压饼管理</h1>
          <p>三七瓣和下料投入炼油厂，产出豆油和豆饼，成本按分摊方式进入库存。</p>
        </div>
        <Space>
          <Button icon={<DownloadOutlined />} onClick={() => window.open(api.exportUrl("oil-pressings"), "_blank")}>导出</Button>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => {
              setEditing(null);
              form.resetFields();
              form.setFieldValue("oil_date", dayjs(timeQuery.data?.date));
              form.setFieldsValue({ status: "Confirmed", allocation_method: "按重量分摊", inputs: [{ product_type: "三七瓣" }] });
              setOpen(true);
            }}
          >
            新增
          </Button>
        </Space>
      </div>
      <Table
        className="ledgerTable"
        bordered
        size="small"
        rowKey="id"
        dataSource={rows}
        loading={query.isLoading}
        scroll={{ x: 1100 }}
        columns={[
          { title: "榨油单号", dataIndex: "oil_no", width: 170, className: "codeColumn", render: (value) => <span className="codeCell">{value}</span> },
          { title: "状态", dataIndex: "status", width: 96, render: (value) => <Tag className="statusTag" color={statusColor(value)}>{displayValue(value)}</Tag> },
          { title: "日期", dataIndex: "oil_date", width: 118, className: "dateCell" },
          { title: "炼油厂", dataIndex: "factory_name", width: 168 },
          { title: "投入", dataIndex: "total_input_tons", width: 120, align: "right", className: "numberCell", render: tons },
          { title: "豆油", dataIndex: "oil_output_tons", width: 120, align: "right", className: "numberCell", render: tons },
          { title: "豆饼", dataIndex: "cake_output_tons", width: 120, align: "right", className: "numberCell", render: tons },
          { title: "出油率", dataIndex: "oil_yield_rate", width: 108, align: "right", className: "numberCell", render: (v) => `${(Number(v || 0) * 100).toFixed(2)}%` },
          { title: "加工费", dataIndex: "total_processing_fee", width: 132, align: "right", className: "numberCell", render: money },
          {
            title: "操作",
            fixed: "right",
            width: 105,
            render: (_, row) => (
              <Space>
                <Button
                  size="small"
                  icon={<EditOutlined />}
                  onClick={() => {
                    setEditing(row);
                    form.setFieldsValue({
                      ...row,
                      oil_date: dayjs(row.oil_date),
                      inputs: row.inputs?.length ? row.inputs : [{ product_type: "三七瓣" }]
                    });
                    setOpen(true);
                  }}
                />
                <Popconfirm title="确认删除？" onConfirm={() => remove.mutate(row.id)}>
                  <Button size="small" danger icon={<DeleteOutlined />} />
                </Popconfirm>
              </Space>
            )
          }
        ]}
      />
      <Drawer
        title={editing ? "编辑榨油单" : "新增榨油单"}
        width={620}
        open={open}
        onClose={() => setOpen(false)}
        extra={<Button type="primary" loading={save.isPending} onClick={() => form.submit()}>保存</Button>}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={(values) =>
            save.mutate({
              ...values,
              oil_date: values.oil_date.format("YYYY-MM-DD")
            })
          }
        >
          <Form.Item name="status" label="状态" rules={[{ required: true }]}>
            <Select options={statusOptions} />
          </Form.Item>
          <Form.Item name="allocation_method" label="成本分摊方式" rules={[{ required: true }]}>
            <Select options={allocationOptions.map((value) => ({ label: value, value }))} />
          </Form.Item>
          <Form.Item name="oil_date" label="榨油日期" rules={[{ required: true }]}>
            <DatePicker style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="factory_name" label="加工厂/炼油厂">
            <Input />
          </Form.Item>
          <Form.Item name="fee_per_ton" label="每吨加工费">
            <InputNumber min={0} precision={2} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="other_fee" label="其他费用">
            <InputNumber min={0} precision={2} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="oil_output_tons" label="豆油产出吨数" rules={[{ required: true }]}>
            <InputNumber min={0} precision={4} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="cake_output_tons" label="豆饼产出吨数" rules={[{ required: true }]}>
            <InputNumber min={0} precision={4} style={{ width: "100%" }} />
          </Form.Item>
          <Form.List name="inputs">
            {(fields, { add, remove: removeInput }) => (
              <Space direction="vertical" style={{ width: "100%" }}>
                <strong>投入明细</strong>
                {fields.map((field) => (
                  <Space key={field.key} align="baseline" className="formRow">
                    <Form.Item {...field} name={[field.name, "batch_no"]} rules={[{ required: true, message: "批次必填" }]}>
                      <Select
                        showSearch
                        optionFilterProp="label"
                        placeholder="入库批次号/来源单号"
                        loading={inventoryOptions.isLoading}
                        style={{ width: 320 }}
                        options={(inventoryOptions.data?.items || [])
                          .filter((item) => item.product_type === (inputValues[field.name]?.product_type || "三七瓣"))
                          .map((item) => {
                            const sourceNo = (item as AnyRecord).source_no || sourceByStock.get(`${item.batch_no}|${item.product_type}`) || "";
                            const prefix = sourceNo && sourceNo !== item.batch_no ? `${sourceNo}｜` : "";
                            return {
                              label: `${prefix}入库批次号 ${item.batch_no}｜${item.product_type}｜可用 ${item.current_tons} 吨`,
                              value: item.batch_no
                            };
                          })}
                      />
                    </Form.Item>
                    <Form.Item {...field} name={[field.name, "product_type"]} rules={[{ required: true }]}>
                      <Select style={{ width: 110 }} options={inputProducts.map((value) => ({ label: value, value }))} />
                    </Form.Item>
                    <Form.Item {...field} name={[field.name, "input_tons"]} rules={[{ required: true, message: "吨数必填" }]}>
                      <InputNumber min={0} precision={4} placeholder="吨数" />
                    </Form.Item>
                    <Button danger onClick={() => removeInput(field.name)}>删除</Button>
                  </Space>
                ))}
                <Button onClick={() => add({ product_type: "三七瓣" })}>增加投入</Button>
              </Space>
            )}
          </Form.List>
          <Form.Item name="remark" label="备注" style={{ marginTop: 16 }}>
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Drawer>
    </section>
  );
}

async function loadInventoryBatchOptions(): Promise<{ items: AnyRecord[]; total?: number }> {
  try {
    const result = await api.get<{ items: AnyRecord[] }>("/api/options/inventory-batches");
    if (result.items?.length) return result;
  } catch {
    // Keep the local frontend usable when the cloud backend has not been updated yet.
  }
  let result: { items: AnyRecord[] };
  try {
    result = await api.get<{ items: AnyRecord[] }>("/api/inventory");
  } catch {
    return { items: [], total: 0 };
  }
  const items: AnyRecord[] = (result.items || [])
    .filter((row) => row.product_type !== "原料" && Number(row.current_tons || 0) > 0)
    .map((row) => ({
      label: `入库批次号 ${row.batch_no}｜${row.product_type}｜可用 ${row.current_tons} 吨`,
      value: row.batch_no,
      batch_no: row.batch_no,
      product_type: row.product_type,
      current_tons: row.current_tons
    }));
  return { items, total: items.length };
}
