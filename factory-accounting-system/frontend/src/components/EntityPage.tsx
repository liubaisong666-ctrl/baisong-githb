import { DeleteOutlined, DownloadOutlined, EditOutlined, PlusOutlined, QuestionCircleOutlined, SearchOutlined, UploadOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, Button, Card, DatePicker, Drawer, Dropdown, Form, Grid, Input, InputNumber, Popconfirm, Select, Space, Table, Tag, Tooltip, Typography, Upload, message } from "antd";
import type { FormInstance } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { UploadRequestOption } from "rc-upload/lib/interface";
import dayjs from "dayjs";
import type { ReactNode } from "react";
import { useMemo, useState } from "react";
import { AnyRecord, api, money } from "../api";
import { displayValue, paymentStatusColor, statusColor } from "../display";

export type FieldConfig = {
  name: string;
  label: string;
  type?: "text" | "number" | "date" | "select" | "remote-select" | "textarea" | "upload";
  options?: Array<string | { label: string; value: string }>;
  optionSource?: {
    endpoint: string;
    valueField?: string;
    labelField?: string;
    labelFields?: string[];
    fillFields?: Record<string, string>;
  };
  required?: boolean;
  positive?: boolean;
  formOnly?: boolean;
  submit?: boolean;
  width?: number;
  render?: (value: any, row: AnyRecord) => ReactNode;
};

type EntityPageProps = {
  title: string;
  endpoint: string;
  exportModule: string;
  fields: FieldConfig[];
  duplicateFields?: string[];
  computed?: (values: AnyRecord) => { label: string; value: React.ReactNode }[];
};

const dateFields = new Set(["inbound_date", "shipment_date", "processing_date", "sale_date", "return_date", "expense_date", "payment_date", "freight_date", "freight_payment_date"]);
const codeFields = new Set(["batch_no", "shipment_no", "sales_no", "return_no", "processing_no", "oil_no", "original_sales_no", "related_order_no", "inbound_batch_no"]);
const amountWords = ["amount", "fee", "price", "cost", "profit", "income", "value", "deduction", "adjustment"];

function normalizeForForm(row: AnyRecord, fields: FieldConfig[]) {
  const next = { ...row };
  fields.forEach((field) => {
    if (field.type === "date" && next[field.name]) next[field.name] = dayjs(next[field.name]);
  });
  return next;
}

function normalizeForSubmit(values: AnyRecord, fields: FieldConfig[]) {
  const next = { ...values };
  fields.forEach((field) => {
    if (field.type === "date" && next[field.name]) next[field.name] = next[field.name].format("YYYY-MM-DD");
    if (field.submit === false) delete next[field.name];
  });
  if (fields.some((field) => field.name === "status") && !next.status) next.status = "Confirmed";
  if (fields.some((field) => field.name === "allocation_method") && !next.allocation_method) next.allocation_method = "按重量分摊";
  return next;
}

function defaultsForNewRecord(fields: FieldConfig[], businessDate?: string) {
  const defaults: AnyRecord = {};
  if (fields.some((field) => field.name === "status")) defaults.status = "Confirmed";
  const defaultDate = dayjs(businessDate);
  fields.forEach((field) => {
    if (field.required && (field.type === "date" || dateFields.has(field.name))) {
      defaults[field.name] = defaultDate;
    }
  });
  if (fields.some((field) => field.name === "allocation_method")) defaults.allocation_method = "按重量分摊";
  return defaults;
}

export function EntityPage({ title, endpoint, exportModule, fields, duplicateFields = [], computed }: EntityPageProps) {
  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState<AnyRecord | null>(null);
  const [open, setOpen] = useState(false);
  const [form] = Form.useForm();
  const values = Form.useWatch([], form) || {};
  const queryClient = useQueryClient();
  const screens = Grid.useBreakpoint();
  const isMobile = !screens.md;

  const query = useQuery({
    queryKey: [endpoint, search],
    queryFn: () => api.list(endpoint, search)
  });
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

  const rows = query.data?.items || [];
  const duplicateHints = useMemo(() => {
    if (!open || !duplicateFields.length) return [];
    return rows.filter((row) => {
      if (editing && row.id === editing.id) return false;
      return duplicateFields.some((field) => values[field] && row[field] && String(row[field]).trim() === String(values[field]).trim());
    });
  }, [duplicateFields, editing, open, rows, values]);

  const saveMutation = useMutation({
    mutationFn: (payload: AnyRecord) => (editing ? api.update(endpoint, editing.id, payload) : api.create(endpoint, payload)),
    onSuccess: () => {
      message.success("保存成功");
      setOpen(false);
      setEditing(null);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: [endpoint] });
      queryClient.invalidateQueries();
    },
    onError: (error: Error) => message.error(error.message)
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.remove(endpoint, id),
    onSuccess: () => {
      message.success("已删除");
      queryClient.invalidateQueries();
    },
    onError: (error: Error) => message.error(error.message)
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) => api.setStatus(endpoint, id, status),
    onSuccess: () => {
      message.success("状态已更新");
      queryClient.invalidateQueries();
    },
    onError: (error: Error) => message.error(error.message)
  });

  const displayFields = fields.filter((field) => !field.formOnly);
  const mobileFields = displayFields
    .filter((field) => field.type !== "upload" && field.type !== "textarea" && !field.name.includes("remark"))
    .slice(0, 10);
  const drawerWidth = isMobile ? "100%" : 600;
  const beginEdit = (row: AnyRecord) => {
    setEditing(row);
    form.setFieldsValue(normalizeForForm(row, fields));
    setOpen(true);
  };
  const hasStatus = fields.some((field) => field.name === "status");
  const actionButtons = (row: AnyRecord) => (
    <Space>
      <Button size="small" icon={<EditOutlined />} onClick={() => beginEdit(row)} />
      {hasStatus && (
        <Dropdown
          menu={{
            items: statusActions(row).map((item) => ({ key: item.status, label: item.label })),
            onClick: ({ key }) => statusMutation.mutate({ id: row.id, status: String(key) })
          }}
        >
          <Button size="small">状态</Button>
        </Dropdown>
      )}
      <Popconfirm title="确认删除这条记录？" onConfirm={() => deleteMutation.mutate(row.id)}>
        <Button size="small" danger icon={<DeleteOutlined />} />
      </Popconfirm>
    </Space>
  );

  const columns: ColumnsType<AnyRecord> = [
    ...displayFields.map((field) => ({
      title: field.label,
      dataIndex: field.name,
      width: getColumnWidth(field),
      ellipsis: true,
      className: getColumnClass(field),
      render: (value: any, row: AnyRecord) => field.render ? field.render(value, row) : renderCell(field, value)
    })),
    {
      title: "操作",
      key: "actions",
      fixed: "right",
      width: hasStatus ? 170 : 110,
      render: (_, row) => (
        actionButtons(row)
      )
    }
  ];

  return (
    <section className="page">
      <div className="pageHeader">
        <div>
          <h1>{title}</h1>
          <Typography.Text type="secondary">
            系统自动保留全量修改审计日志，支持检索、追溯与数据联动核算。
          </Typography.Text>
        </div>
        <Space size="middle" wrap className="pageToolbar">
          <Input
            allowClear
            prefix={<SearchOutlined />}
            placeholder="搜索名称、批次、备注..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            style={{ width: 260 }}
          />
          <Button icon={<DownloadOutlined />} onClick={() => window.open(api.exportUrl(exportModule), "_blank")}>
            导出 Excel
          </Button>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => {
              setEditing(null);
              form.resetFields();
              form.setFieldsValue(defaultsForNewRecord(fields, timeQuery.data?.date));
              setOpen(true);
            }}
          >
            新增记录
          </Button>
        </Space>
      </div>

      {query.isError && (
        <Alert
          showIcon
          type="error"
          message={(query.error as Error).message || "数据加载失败"}
        />
      )}

      {isMobile ? (
        <div className="mobileRecordList">
          {query.isLoading && <Card className="mobileRecordCard" loading />}
          {!query.isLoading && rows.length === 0 && (
            <Card className="mobileRecordCard">
              <Typography.Text type="secondary">暂无明细</Typography.Text>
            </Card>
          )}
          {!query.isLoading && rows.map((row) => (
            <Card
              key={row.id}
              className="mobileRecordCard"
              title={<span className="mobileRecordTitle">{mobileRecordTitle(row, displayFields)}</span>}
              extra={actionButtons(row)}
            >
              <div className="mobileRecordGrid">
                {mobileFields.map((field) => (
                  <div className="mobileRecordItem" key={field.name}>
                    <span>{field.label}</span>
                    <strong>{field.render ? field.render(row[field.name], row) : renderCell(field, row[field.name])}</strong>
                  </div>
                ))}
              </div>
            </Card>
          ))}
        </div>
      ) : (
        <Card className="panel entityTablePanel" styles={{ body: { padding: 0 } }} bordered={false}>
          <Table
            rowKey="id"
            size="small"
            loading={query.isLoading}
            columns={columns}
            dataSource={rows}
            scroll={{ x: displayFields.reduce((total, field) => total + getColumnWidth(field), 140) }}
            pagination={{
              defaultPageSize: 15,
              showSizeChanger: true,
              showTotal: (total) => `共 ${total} 条明细`
            }}
          />
        </Card>
      )}

      <Drawer
        title={
          <Space>
            <span>{editing ? `修改${title}` : `录入新${title}`}</span>
            <Tooltip title="所有录入数据均会留痕，并即时关联成本利润看板。">
              <QuestionCircleOutlined style={{ color: "#8c8c8c", fontSize: 13 }} />
            </Tooltip>
          </Space>
        }
        open={open}
        width={drawerWidth}
        onClose={() => {
          setOpen(false);
          setEditing(null);
          form.resetFields();
        }}
        destroyOnClose
        extra={
          <Space>
            <Button onClick={() => setOpen(false)}>取消</Button>
            <Button type="primary" loading={saveMutation.isPending} onClick={() => form.submit()}>
              确认提交
            </Button>
          </Space>
        }
      >
        {duplicateHints.length > 0 && (
          <Alert
            showIcon
            type="warning"
            message={`发现可能重复：${duplicateHints.map((item) => item.name || item.customer_name || item.supplier_name || item.phone).join("、")}`}
            style={{ marginBottom: 16 }}
          />
        )}
        {computed && (
          <div className="computedStrip">
            {computed(values).map((item) => (
              <div key={item.label}>
                <span>{item.label}</span>
                <strong>{item.value}</strong>
              </div>
            ))}
          </div>
        )}
        <Form
          form={form}
          layout="vertical"
          requiredMark="optional"
          onFinish={(data) => saveMutation.mutate(normalizeForSubmit(data, fields))}
        >
          {fields.map((field) => (
            <Form.Item
              key={field.name}
              name={field.name}
              label={<span className="formLabel">{field.label}</span>}
              rules={rulesFor(field)}
            >
              {renderInput(field, exportModule, form)}
            </Form.Item>
          ))}
        </Form>
      </Drawer>
    </section>
  );
}

function renderCell(field: FieldConfig, value: any) {
  if (field.type === "number" && field.name.includes("amount")) return money(value);
  if (field.type === "upload" && value) return <a href={value} target="_blank" rel="noreferrer">查看图片</a>;
  if (field.name === "status") {
    return <Tag className="statusTag" color={statusColor(value)}>{displayValue(value)}</Tag>;
  }
  if (field.name === "payment_status") {
    return <Tag className="statusTag" color={paymentStatusColor(value)}>{displayValue(value)}</Tag>;
  }
  if (codeFields.has(field.name)) return <span className="codeCell">{displayValue(value)}</span>;
  return displayValue(value);
}

function mobileRecordTitle(row: AnyRecord, fields: FieldConfig[]) {
  const preferred = ["batch_no", "shipment_no", "sales_no", "processing_no", "return_no", "name", "customer_name", "supplier_name"];
  const field = preferred.map((name) => fields.find((item) => item.name === name && row[name])).find(Boolean);
  if (field) return displayValue(row[field.name]);
  const fallback = fields.find((item) => row[item.name]);
  return fallback ? displayValue(row[fallback.name]) : `#${row.id}`;
}

function statusActions(row: AnyRecord) {
  const status = String(row.status || "Draft");
  if (status === "Approved") {
    return [
      { label: "反审核", status: "Confirmed" },
      { label: "作废", status: "Voided" }
    ];
  }
  if (status === "Voided") {
    return [{ label: "恢复确认", status: "Confirmed" }];
  }
  return [
    { label: "确认", status: "Confirmed" },
    { label: "审核", status: "Approved" },
    { label: "作废", status: "Voided" }
  ];
}

function getColumnWidth(field: FieldConfig) {
  if (codeFields.has(field.name)) return Math.max(field.width || 0, 170);
  if (field.width) return field.width;
  if (field.type === "date" || dateFields.has(field.name)) return 118;
  if (field.name === "status" || field.name === "payment_status") return 96;
  if (field.type === "number" || amountWords.some((word) => field.name.includes(word))) return 132;
  if (field.type === "select") return 128;
  if (field.type === "textarea" || field.name.includes("remark") || field.name.includes("address")) return 220;
  if (field.name.includes("name")) return 168;
  return 140;
}

function getColumnClass(field: FieldConfig) {
  const names = ["ledgerCell"];
  if (codeFields.has(field.name)) names.push("codeColumn");
  if (field.type === "number" || amountWords.some((word) => field.name.includes(word))) names.push("numberCell");
  if (field.type === "date" || dateFields.has(field.name)) names.push("dateCell");
  return names.join(" ");
}

function rulesFor(field: FieldConfig) {
  const rules: any[] = [];
  if (field.required) rules.push({ required: true, message: `请输入${field.label}` });
  if (field.positive) {
    rules.push({
      validator: (_: unknown, value: number | string | null | undefined) => {
        if (value === undefined || value === null || value === "") return Promise.resolve();
        return Number(value) > 0 ? Promise.resolve() : Promise.reject(new Error(`${field.label}必须大于 0`));
      }
    });
  }
  return rules;
}

function renderInput(field: FieldConfig, module: string, form: FormInstance) {
  if (field.type === "date" || dateFields.has(field.name)) return <DatePicker style={{ width: "100%" }} />;
  if (field.type === "number") return <InputNumber min={0} precision={4} style={{ width: "100%" }} />;
  if (field.type === "remote-select" || field.optionSource) return <RemoteSelectInput field={field} form={form} />;
  if (field.type === "select") {
    return (
      <Select
        showSearch
        optionFilterProp="label"
        options={(field.options || []).map((option) =>
          typeof option === "string" ? { label: option, value: option } : option
        )}
      />
    );
  }
  if (field.type === "textarea") return <Input.TextArea rows={3} />;
  if (field.type === "upload") {
    return <ImageUploadInput module={module} />;
  }
  return <Input />;
}

function RemoteSelectInput({ field, form, value, onChange }: { field: FieldConfig; form: FormInstance; value?: string; onChange?: (value: string) => void }) {
  const source = field.optionSource!;
  const query = useQuery({
    queryKey: ["field-options", field.name, source.endpoint],
    queryFn: () => loadRemoteOptions(field),
    staleTime: 10_000
  });
  const options = (query.data?.items || []).map((item) => {
    const optionValue = String(item[source.valueField || "value"] ?? "");
    const rawLabel = source.labelField
      ? item[source.labelField]
      : source.labelFields?.map((key) => item[key]).filter(Boolean).join("｜") || item.label || optionValue;
    const label = formatRemoteOptionLabel(field, item, String(rawLabel || optionValue));
    return { label, value: optionValue, raw: item };
  });

  return (
    <Select
      allowClear
      showSearch
      optionFilterProp="label"
      loading={query.isLoading}
      value={value}
      options={options}
      onChange={(nextValue, option) => {
        onChange?.(nextValue);
        const raw = (option as any)?.raw;
        if (raw && source.fillFields) {
          const fillValues = Object.fromEntries(
            Object.entries(source.fillFields).map(([target, sourceKey]) => [target, raw[sourceKey] ?? ""])
          );
          form.setFieldsValue(fillValues);
        }
      }}
    />
  );
}

async function loadRemoteOptions(field: FieldConfig): Promise<{ items: AnyRecord[]; total?: number }> {
  const source = field.optionSource!;
  try {
    const result = await api.get<{ items: AnyRecord[] }>(source.endpoint);
    if (result.items?.length || field.name === "related_batch_no") return result;
  } catch {
    // Older cloud backends may not have the /api/options/* endpoints yet.
  }

  if (field.name === "inbound_batch_no") {
    return rawInboundOptions();
  }
  if (field.name === "sales_source") {
    return salesSourceFallbackOptions();
  }
  return { items: [] };
}

async function rawInboundOptions() {
  const [inventoryResult, inboundResult] = await Promise.allSettled([
    api.get<{ items: AnyRecord[] }>("/api/inventory"),
    api.list("/api/inbounds")
  ]);
  const inventoryRows = inventoryResult.status === "fulfilled" ? inventoryResult.value.items || [] : [];
  const inboundRows = inboundResult.status === "fulfilled" ? inboundResult.value.items || [] : [];
  const inboundByBatch = new Map(inboundRows.map((row) => [String(row.batch_no || ""), row]));
  const rawRows = inventoryRows.filter((row) => row.product_type === "原料" && Number(row.current_tons || 0) > 0);

  const sourceRows = rawRows.length
    ? rawRows
    : inboundRows.filter((row) => !["Voided", "已作废"].includes(String(row.status || "")));

  const items: AnyRecord[] = sourceRows.map((row) => {
    const inbound = inboundByBatch.get(String(row.batch_no || "")) || row;
    const tonsValue = row.current_tons ?? row.net_weight ?? 0;
    return {
      label: `入库批次号 ${row.batch_no}｜原粮库存 ${tonsValue} 吨｜${inbound.supplier_name || ""}`,
      value: row.batch_no,
      batch_no: row.batch_no,
      product_type: "原料",
      current_tons: tonsValue
    };
  });
  return {
    items,
    total: items.length
  };
}

async function salesSourceFallbackOptions() {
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
      value: `|${row.batch_no}|${row.product_type}`,
      processing_no: "",
      batch_no: row.batch_no,
      product_spec: row.product_type,
      current_tons: row.current_tons
    }));
  return { items, total: items.length };
}

function formatRemoteOptionLabel(field: FieldConfig, item: AnyRecord, label: string) {
  if (!item.batch_no || label.includes("入库批次号")) return label;
  if (field.name === "inbound_batch_no" || field.name === "sales_source" || field.name === "related_batch_no") {
    const batchNo = String(item.batch_no);
    if (label.includes(batchNo)) return label.replace(batchNo, `入库批次号 ${batchNo}`);
    return `入库批次号 ${batchNo}｜${label}`;
  }
  return label;
}

function ImageUploadInput({ value, onChange, module }: { value?: string; onChange?: (value: string) => void; module: string }) {
  return (
    <Space direction="vertical" style={{ width: "100%" }}>
      <Input value={value} onChange={(event) => onChange?.(event.target.value)} placeholder="图片地址会在上传后自动填入" />
      <Upload
        showUploadList={false}
        customRequest={async (options: UploadRequestOption) => {
          try {
            const result = await api.upload(options.file as File, module);
            onChange?.(result.file_path);
            options.onSuccess?.(result);
            message.success("图片上传成功");
          } catch (error) {
            options.onError?.(error as Error);
            message.error("图片上传失败");
          }
        }}
      >
        <Button icon={<UploadOutlined />}>上传图片</Button>
      </Upload>
    </Space>
  );
}
