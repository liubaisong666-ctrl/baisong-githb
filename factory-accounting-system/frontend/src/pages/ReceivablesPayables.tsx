import { Button, Col, Row, Table, Typography } from "antd";
import { ReloadOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { api, money } from "../api";

const { Title } = Typography;

export function ReceivablesPayables() {
  const query = useQuery({ queryKey: ["receivables-payables"], queryFn: () => api.get<any>("/api/receivables-payables") });
  const data = query.data || { receivables: [], payables: [] };

  return (
    <section className="page">
      <div className="pageHeader">
        <div>
          <h1>应收应付管理</h1>
          <p>应收来自销售，供应商应付来自采购入库金额和相关费用。</p>
        </div>
        <Button icon={<ReloadOutlined />} onClick={() => query.refetch()}>刷新</Button>
      </div>
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}>
          <div className="panel">
            <Title level={4}>客户应收款</Title>
            <Table
              size="small"
              rowKey="customer_name"
              dataSource={data.receivables}
              columns={[
                { title: "客户", dataIndex: "customer_name" },
                { title: "销售金额", dataIndex: "sales_amount", render: money },
                { title: "已收金额", dataIndex: "received_amount", render: money },
                { title: "未收金额", dataIndex: "unreceived_amount", render: money }
              ]}
            />
          </div>
        </Col>
        <Col xs={24} lg={12}>
          <div className="panel">
            <Title level={4}>供应商应付款</Title>
            <Table
              size="small"
              rowKey="supplier_name"
              dataSource={data.payables}
              columns={[
                { title: "供应商", dataIndex: "supplier_name" },
                { title: "应付金额", dataIndex: "payable_amount", render: money },
                { title: "已付金额", dataIndex: "paid_amount", render: money },
                { title: "未付金额", dataIndex: "unpaid_amount", render: money }
              ]}
            />
          </div>
        </Col>
      </Row>
    </section>
  );
}

