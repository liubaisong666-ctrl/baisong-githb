import {
  AlertOutlined,
  AuditOutlined,
  BarChartOutlined,
  DatabaseOutlined,
  DollarOutlined,
  HomeOutlined,
  LoginOutlined,
  MenuOutlined,
  ProfileOutlined,
  RetweetOutlined,
  ShopOutlined,
  TeamOutlined,
  ToolOutlined,
  TruckOutlined,
  WalletOutlined
} from "@ant-design/icons";
import { Button, Drawer, Form, Grid, Input, Layout, Menu, Space, Typography, message } from "antd";
import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { FieldConfig, EntityPage } from "./components/EntityPage";
import { Dashboard } from "./pages/Dashboard";
import { Inventory } from "./pages/Inventory";
import { ReceivablesPayables } from "./pages/ReceivablesPayables";
import { Reports } from "./pages/Reports";
import { AuditLogs } from "./pages/AuditLogs";
import { OilPressing } from "./pages/OilPressing";
import { BatchTrace } from "./pages/BatchTrace";
import { InventoryLedger } from "./pages/InventoryLedger";
import { api, money, tons } from "./api";

const { Sider, Content } = Layout;
const { Text } = Typography;

const statusOptions = [
  { label: "草稿", value: "Draft" },
  { label: "已确认", value: "Confirmed" },
  { label: "已审核", value: "Approved" },
  { label: "已作废", value: "Voided" }
];
const allocationOptions = ["按重量分摊", "按市场价值分摊", "手动分摊"];
const productOptions = ["五五瓣", "四六瓣", "三七瓣", "下料", "豆油", "豆饼"];
const customerTypes = ["食品厂", "批发商", "豆场", "其他"];
const expenseTypes = ["运费", "装卸费", "包装费", "人工费", "电费", "仓储费", "其他"];
const paymentStatuses = ["未收", "部分收", "已收"];
const purchasePaymentStatuses = ["未付", "部分已付", "已付"];
const freightPaymentMethods = ["我方支付", "客户到付", "第三方支付"];
const roleOptions = [
  { label: "Owner（老板）", value: "owner" },
  { label: "Admin（管理员）", value: "admin" },
  { label: "Operator（操作员）", value: "operator" }
];

const customerFields: FieldConfig[] = [
  { name: "name", label: "客户名称", required: true, width: 180 },
  { name: "contact", label: "联系人" },
  { name: "phone", label: "电话" },
  { name: "address", label: "地址", width: 220 },
  { name: "customer_type", label: "客户类型", type: "select", options: customerTypes },
  { name: "remark", label: "备注", type: "textarea", width: 220 }
];

const supplierFields: FieldConfig[] = [
  { name: "name", label: "供应商名称", required: true, width: 180 },
  { name: "contact", label: "联系人" },
  { name: "phone", label: "电话" },
  { name: "address", label: "地址", width: 220 },
  { name: "remark", label: "备注", type: "textarea", width: 220 }
];

const userFields: FieldConfig[] = [
  { name: "username", label: "登录账号", required: true, width: 160 },
  { name: "password", label: "初始密码/重置密码", width: 180 },
  { name: "display_name", label: "显示名称", width: 160 },
  { name: "role", label: "权限角色", type: "select", options: roleOptions, required: true },
  { name: "role_label", label: "当前角色", width: 160 },
  { name: "must_change_password", label: "需改密码", width: 110 }
];

const inboundFields: FieldConfig[] = [
  { name: "batch_no", label: "入库批次号", width: 150 },
  { name: "status", label: "状态", type: "select", options: statusOptions },
  { name: "allocation_method", label: "成本分摊方式", type: "select", options: allocationOptions },
  { name: "raw_shipment_no", label: "关联原粮发货单", type: "remote-select", optionSource: { endpoint: "/api/raw-grain-shipments", valueField: "shipment_no", labelFields: ["shipment_no", "supplier_name", "vehicle_no"], fillFields: { supplier_name: "supplier_name", material_name: "material_name", origin: "origin", remark: "shipment_summary" } }, width: 170 },
  { name: "inbound_date", label: "入库日期", type: "date", required: true },
  { name: "supplier_name", label: "供应商名称", required: true, width: 160 },
  { name: "material_name", label: "原料名称", required: true },
  { name: "origin", label: "产地" },
  { name: "protein", label: "蛋白", type: "number" },
  { name: "moisture", label: "水分", type: "number" },
  { name: "gross_weight", label: "毛重", type: "number", render: tons },
  { name: "tare_weight", label: "皮重", type: "number", render: tons },
  { name: "net_weight", label: "净重/吨数", type: "number", render: tons, required: true, positive: true },
  { name: "unit_price", label: "原料单价", type: "number", render: money, required: true, positive: true },
  { name: "material_amount", label: "原料金额", type: "number", render: money },
  { name: "freight_fee", label: "运费", type: "number", render: money },
  { name: "freight_payment_method", label: "运费支付方式", type: "select", options: freightPaymentMethods },
  { name: "freight_payment_date", label: "运费付款日期", type: "date" },
  { name: "carrier_name", label: "承运人/物流公司" },
  { name: "freight_remark", label: "运费备注", type: "textarea" },
  { name: "loading_fee", label: "装卸费", type: "number", render: money },
  { name: "other_fee", label: "其他费用", type: "number", render: money },
  { name: "payment_status", label: "付款状态", type: "select", options: purchasePaymentStatuses, required: true },
  { name: "paid_amount", label: "已付金额", type: "number", render: money, required: true },
  { name: "weighbridge_image", label: "磅单图片", type: "upload", width: 140 },
  { name: "remark", label: "备注", type: "textarea", width: 220 }
];

const rawShipmentFields: FieldConfig[] = [
  { name: "shipment_no", label: "发货单号", width: 150 },
  { name: "status", label: "状态", type: "select", options: statusOptions },
  { name: "shipment_date", label: "发货日期", type: "date", required: true },
  { name: "supplier_name", label: "供应商/货源", required: true, width: 160 },
  { name: "material_name", label: "原料名称", required: true },
  { name: "origin", label: "货源地/产地" },
  { name: "vehicle_no", label: "车号", width: 130 },
  { name: "driver_name", label: "司机" },
  { name: "driver_phone", label: "司机电话", width: 140 },
  { name: "gross_weight", label: "装车毛重", type: "number", render: tons },
  { name: "tare_weight", label: "装车皮重", type: "number", render: tons },
  { name: "net_weight", label: "装车净重", type: "number", render: tons, required: true, positive: true },
  { name: "inbound_batch_no", label: "关联入库批次", type: "remote-select", optionSource: { endpoint: "/api/inbounds", valueField: "batch_no", labelFields: ["batch_no", "supplier_name"] }, width: 170 },
  { name: "inbound_net_weight", label: "到厂净重", type: "number", render: tons },
  { name: "weight_difference", label: "途中差异", type: "number", render: tons },
  { name: "weighbridge_image", label: "发货磅单图片", type: "upload", width: 140 },
  { name: "remark", label: "备注", type: "textarea", width: 220 }
];

const processingFields: FieldConfig[] = [
  { name: "processing_no", label: "加工单号", width: 150 },
  { name: "status", label: "状态", type: "select", options: statusOptions },
  { name: "allocation_method", label: "成本分摊方式", type: "select", options: allocationOptions },
  { name: "inbound_batch_no", label: "关联入库批次号", type: "remote-select", optionSource: { endpoint: "/api/options/inbound-batches", valueField: "batch_no", labelField: "label" }, required: true, width: 170 },
  { name: "processing_date", label: "加工日期", type: "date", required: true },
  { name: "input_tons", label: "原料投入吨数", type: "number", render: tons, required: true },
  { name: "fee_per_ton", label: "每吨加工费", type: "number", render: money },
  { name: "total_processing_fee", label: "总加工费", type: "number", render: money },
  { name: "output_55", label: "五五瓣产出", type: "number", render: tons },
  { name: "output_46", label: "四六瓣产出", type: "number", render: tons },
  { name: "output_37", label: "三七瓣产出", type: "number", render: tons },
  { name: "output_waste", label: "下料产出", type: "number", render: tons },
  { name: "loss_tons", label: "损耗吨数", type: "number", render: tons },
  { name: "loss_rate", label: "损耗率", type: "number", render: (value) => `${(Number(value || 0) * 100).toFixed(2)}%` },
  { name: "remark", label: "备注", type: "textarea", width: 220 }
];

const salesFields: FieldConfig[] = [
  { name: "sales_no", label: "销售单号", width: 150 },
  { name: "status", label: "状态", type: "select", options: statusOptions },
  { name: "sale_date", label: "销售日期", type: "date", required: true },
  { name: "customer_name", label: "客户名称", required: true, width: 160 },
  { name: "sales_source", label: "选择库存来源", type: "remote-select", formOnly: true, submit: false, optionSource: { endpoint: "/api/options/sales-sources", valueField: "value", labelField: "label", fillFields: { processing_no: "processing_no", batch_no: "batch_no", product_spec: "product_spec" } } },
  { name: "processing_no", label: "加工/榨油单号", width: 150 },
  { name: "product_spec", label: "产品规格", type: "select", options: productOptions, required: true },
  { name: "batch_no", label: "对应入库批次号", required: true, width: 170 },
  { name: "tons", label: "销售吨数", type: "number", render: tons, required: true, positive: true },
  { name: "unit_price", label: "销售单价", type: "number", render: money, required: true, positive: true },
  { name: "sales_amount", label: "销售金额", type: "number", render: money },
  { name: "quality_deduction", label: "质量扣款", type: "number", render: money },
  { name: "moisture_deduction", label: "水分扣款", type: "number", render: money },
  { name: "short_weight_adjustment", label: "少吨补差", type: "number", render: money },
  { name: "price_adjustment", label: "价格补差", type: "number", render: money },
  { name: "discount_amount", label: "折价", type: "number", render: money },
  { name: "rounding_amount", label: "抹零", type: "number", render: money },
  { name: "other_adjustment", label: "其他调整", type: "number", render: money },
  { name: "settlement_amount", label: "结算金额", type: "number", render: money },
  { name: "freight_fee", label: "运费", type: "number", render: money },
  { name: "freight_payment_method", label: "运费支付方式", type: "select", options: freightPaymentMethods },
  { name: "freight_payment_date", label: "运费付款日期", type: "date" },
  { name: "carrier_name", label: "承运人/物流公司" },
  { name: "freight_remark", label: "运费备注", type: "textarea" },
  { name: "other_fee", label: "其他费用", type: "number", render: money },
  { name: "payment_status", label: "收款状态", type: "select", options: paymentStatuses, required: true },
  { name: "received_amount", label: "已收金额", type: "number", render: money, required: true },
  { name: "unreceived_amount", label: "未收金额", type: "number", render: money },
  { name: "outbound_image", label: "出库磅单图片", type: "upload", width: 140 },
  { name: "remark", label: "备注", type: "textarea", width: 220 }
];

const returnFields: FieldConfig[] = [
  { name: "return_no", label: "退货单号", width: 150 },
  { name: "status", label: "状态", type: "select", options: statusOptions },
  { name: "return_date", label: "退货日期", type: "date", required: true },
  { name: "original_sales_no", label: "原销售单号", required: true },
  { name: "customer_name", label: "客户名称", required: true },
  { name: "product_spec", label: "产品规格", type: "select", options: productOptions, required: true },
  { name: "batch_no", label: "来源批次", required: true },
  { name: "tons", label: "退货吨数", type: "number", render: tons, required: true },
  { name: "settlement_amount", label: "冲回应收金额", type: "number", render: money },
  { name: "reason", label: "退货原因", type: "textarea" },
  { name: "remark", label: "备注", type: "textarea" }
];

const expenseFields: FieldConfig[] = [
  { name: "status", label: "状态", type: "select", options: statusOptions },
  { name: "expense_date", label: "日期", type: "date", required: true },
  { name: "expense_type", label: "费用类型", type: "select", options: expenseTypes, required: true },
  { name: "amount", label: "金额", type: "number", render: money, required: true, positive: true },
  { name: "related_batch_no", label: "关联批次", type: "remote-select", optionSource: { endpoint: "/api/inbounds", valueField: "batch_no", labelFields: ["batch_no", "supplier_name"] } },
  { name: "remark", label: "备注", type: "textarea", width: 240 }
];

const paymentFields: FieldConfig[] = [
  { name: "status", label: "状态", type: "select", options: statusOptions },
  { name: "payment_date", label: "日期", type: "date", required: true },
  { name: "party_type", label: "对象类型", type: "select", options: ["客户", "供应商"], required: true },
  { name: "party_name", label: "对象名称", required: true },
  { name: "direction", label: "方向", type: "select", options: ["收款", "付款"], required: true },
  { name: "amount", label: "金额", type: "number", render: money, required: true },
  { name: "related_order_type", label: "关联单据类型" },
  { name: "related_order_no", label: "关联单据号" },
  { name: "remark", label: "备注", type: "textarea", width: 240 }
];

const freightFields: FieldConfig[] = [
  { name: "freight_date", label: "运费日期", type: "date", required: true },
  { name: "sales_no", label: "关联单据" },
  { name: "customer_name", label: "客户/供应商" },
  { name: "payment_method", label: "运费支付方式", type: "select", options: freightPaymentMethods },
  { name: "amount", label: "运费金额", type: "number", render: money, required: true },
  { name: "payment_date", label: "付款日期", type: "date" },
  { name: "carrier_name", label: "承运人/物流公司" },
  { name: "profit_effect", label: "计入成本金额", type: "number", render: money },
  { name: "source", label: "来源" },
  { name: "remark", label: "备注", type: "textarea", width: 240 }
];

const pages: Record<string, { label: string; icon: ReactNode; group: string; element: ReactNode; roles?: string[] }> = {
  dashboard: { group: "经营看板", label: "首页仪表盘", icon: <HomeOutlined />, element: <Dashboard /> },
  alerts: { group: "经营看板", label: "异常提醒", icon: <AlertOutlined />, element: <AlertsPage /> },
  rawShipments: { group: "采购入库", label: "原粮发货", icon: <TruckOutlined />, element: <EntityPage title="原粮发货" endpoint="/api/raw-grain-shipments" exportModule="raw-grain-shipments" fields={rawShipmentFields} /> },
  inbounds: { group: "采购入库", label: "入库管理", icon: <TruckOutlined />, element: <EntityPage title="入库管理" endpoint="/api/inbounds" exportModule="inbounds" fields={inboundFields} /> },
  processings: { group: "加工生产", label: "一次加工", icon: <ToolOutlined />, element: <EntityPage title="一次加工" endpoint="/api/processings" exportModule="processings" fields={processingFields} /> },
  oil: { group: "加工生产", label: "榨油/压饼", icon: <RetweetOutlined />, element: <OilPressing /> },
  inventory: { group: "库存销售", label: "库存管理", icon: <DatabaseOutlined />, element: <Inventory /> },
  ledger: { group: "库存销售", label: "库存流水", icon: <AuditOutlined />, element: <InventoryLedger /> },
  sales: { group: "库存销售", label: "销售管理", icon: <ShopOutlined />, element: <EntityPage title="销售管理" endpoint="/api/sales" exportModule="sales" fields={salesFields} /> },
  returns: { group: "库存销售", label: "客户退货", icon: <RetweetOutlined />, element: <EntityPage title="客户退货" endpoint="/api/sales-returns" exportModule="sales-returns" fields={returnFields} /> },
  freights: { group: "库存销售", label: "运费明细", icon: <TruckOutlined />, element: <EntityPage title="运费明细" endpoint="/api/freights" exportModule="freights" fields={freightFields} /> },
  customers: { group: "客户账款", label: "客户管理", icon: <TeamOutlined />, element: <EntityPage title="客户管理" endpoint="/api/customers" exportModule="customers" fields={customerFields} duplicateFields={["name", "phone"]} />, roles: ["owner"] },
  suppliers: { group: "客户账款", label: "供应商管理", icon: <ProfileOutlined />, element: <EntityPage title="供应商管理" endpoint="/api/suppliers" exportModule="suppliers" fields={supplierFields} duplicateFields={["name", "phone"]} />, roles: ["owner"] },
  receivables: { group: "客户账款", label: "应收应付", icon: <WalletOutlined />, element: <ReceivablesPayables />, roles: ["owner", "admin"] },
  payments: { group: "客户账款", label: "收付款记录", icon: <WalletOutlined />, element: <EntityPage title="收付款记录" endpoint="/api/payments" exportModule="payments" fields={paymentFields} /> },
  expenses: { group: "客户账款", label: "费用管理", icon: <DollarOutlined />, element: <EntityPage title="费用管理" endpoint="/api/expenses" exportModule="expenses" fields={expenseFields} />, roles: ["owner", "admin"] },
  reports: { group: "利润追踪", label: "利润报表", icon: <BarChartOutlined />, element: <Reports />, roles: ["owner", "admin"] },
  trace: { group: "利润追踪", label: "批次追踪", icon: <AuditOutlined />, element: <BatchTrace />, roles: ["owner", "admin"] },
  users: { group: "系统设置", label: "用户管理", icon: <TeamOutlined />, element: <EntityPage title="用户管理" endpoint="/api/users" exportModule="users" fields={userFields} />, roles: ["owner"] },
  audit: { group: "系统设置", label: "操作日志", icon: <AuditOutlined />, element: <AuditLogs />, roles: ["owner"] }
};

export default function App() {
  const [selected, setSelected] = useState("dashboard");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const screens = Grid.useBreakpoint();
  const isMobile = !screens.md;
  const [user, setUser] = useState(() => {
    const raw = localStorage.getItem("soy_user");
    return raw ? JSON.parse(raw) : null;
  });

  useEffect(() => {
    const handler = (event: Event) => setSelected((event as CustomEvent<string>).detail);
    window.addEventListener("soy:navigate", handler);
    return () => window.removeEventListener("soy:navigate", handler);
  }, []);

  useEffect(() => {
    const handler = () => {
      localStorage.removeItem("soy_token");
      localStorage.removeItem("soy_user");
      setUser(null);
    };
    window.addEventListener("soy:auth-expired", handler);
    return () => window.removeEventListener("soy:auth-expired", handler);
  }, []);

  if (!user) return <LoginPage onLogin={setUser} />;
  if (user.must_change_password) return <ChangePasswordPage user={user} onChanged={setUser} />;

  const visiblePages = Object.fromEntries(
    Object.entries(pages).filter(([, page]) => !page.roles || page.roles.includes(user.role))
  );
  const selectedKey = visiblePages[selected] ? selected : Object.keys(visiblePages)[0];

  const groupedItems = Object.entries(
    Object.entries(visiblePages).reduce<Record<string, any[]>>((acc, [key, page]) => {
      acc[page.group] ||= [];
      acc[page.group].push({ key, icon: page.icon, label: page.label });
      return acc;
    }, {})
  ).map(([label, children]) => ({ key: label, label, children }));

  const defaultOpenKeys = groupedItems.map((item) => String(item.key));
  const logout = () => {
    localStorage.removeItem("soy_token");
    localStorage.removeItem("soy_user");
    setUser(null);
  };
  const navigationMenu = (
    <Menu
      mode="inline"
      selectedKeys={[selectedKey]}
      defaultOpenKeys={defaultOpenKeys}
      onClick={({ key }) => {
        setSelected(String(key));
        setMobileMenuOpen(false);
      }}
      items={groupedItems}
    />
  );

  return (
    <Layout className="appShell">
      {isMobile ? (
        <div className="mobileNav">
          <Button aria-label="打开菜单" icon={<MenuOutlined />} onClick={() => setMobileMenuOpen(true)} />
          <div className="mobileTitle">
            <strong>大豆进销存</strong>
            <Text type="secondary">{visiblePages[selectedKey].label}</Text>
          </div>
        </div>
      ) : (
        <Sider width={236} theme="light" className="sidebar">
          <div className="brand">
            <strong>大豆进销存</strong>
            <Text type="secondary">V2.0 云端账务版</Text>
          </div>
          {navigationMenu}
        </Sider>
      )}
      <Drawer
        className="mobileMenuDrawer"
        width="84vw"
        placement="left"
        title="大豆进销存"
        open={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
      >
        {navigationMenu}
      </Drawer>
      <Layout>
        <div className="topbar">
          <Text>{user.display_name || user.username}｜{user.role_label || user.role}</Text>
          <Button size="small" icon={<LoginOutlined />} onClick={logout}>
            退出
          </Button>
        </div>
        <Content className="content">{visiblePages[selectedKey].element}</Content>
      </Layout>
    </Layout>
  );
}

function LoginPage({ onLogin }: { onLogin: (user: any) => void }) {
  const [loading, setLoading] = useState(false);
  return (
    <div className="loginPage">
      <div className="loginBox">
        <h1>大豆进销存</h1>
        <p>云端账务版登录</p>
        <Form
          layout="vertical"
          initialValues={{ username: "admin" }}
          onFinish={async (values) => {
            try {
              setLoading(true);
              const result = await api.login(values.username, values.password);
              localStorage.setItem("soy_token", result.token);
              localStorage.setItem("soy_user", JSON.stringify(result.user));
              onLogin(result.user);
            } catch (error) {
              message.error((error as Error).message);
            } finally {
              setLoading(false);
            }
          }}
        >
          <Form.Item name="username" label="账号" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="password" label="密码" rules={[{ required: true }]}>
            <Input.Password />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={loading} block>登录</Button>
        </Form>
      </div>
    </div>
  );
}

function ChangePasswordPage({ user, onChanged }: { user: any; onChanged: (user: any) => void }) {
  const [loading, setLoading] = useState(false);
  return (
    <div className="loginPage">
      <div className="loginBox">
        <h1>修改默认密码</h1>
        <p>{user.display_name || user.username} 首次登录需要设置新密码</p>
        <Form
          layout="vertical"
          onFinish={async (values) => {
            try {
              setLoading(true);
              const result = await api.changePassword(values.old_password, values.new_password);
              localStorage.setItem("soy_user", JSON.stringify(result.user));
              onChanged(result.user);
              message.success("密码已修改");
            } catch (error) {
              message.error((error as Error).message);
            } finally {
              setLoading(false);
            }
          }}
        >
          <Form.Item name="old_password" label="旧密码" rules={[{ required: true }]}>
            <Input.Password />
          </Form.Item>
          <Form.Item name="new_password" label="新密码" rules={[{ required: true, min: 8 }]}>
            <Input.Password />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={loading} block>
            保存新密码
          </Button>
        </Form>
      </div>
    </div>
  );
}

function AlertsPage() {
  const query = useQuery({ queryKey: ["alerts"], queryFn: () => api.get<{ items: any[] }>("/api/alerts") });
  return (
    <section className="page">
      <div className="pageHeader">
        <div>
          <h1>异常提醒</h1>
          <p>库存、亏损、回款、损耗率和出油率异常会集中显示在这里。</p>
        </div>
      </div>
      <Space direction="vertical" style={{ width: "100%" }}>
        {(query.data?.items || []).map((item: any, index: number) => (
          <div className={`alertRow ${item.level}`} key={`${item.type}-${index}`}>
            <strong>{item.type}</strong>
            <span>{item.message}</span>
          </div>
        ))}
      </Space>
    </section>
  );
}
