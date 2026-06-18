const valueMap: Record<string, string> = {
  Draft: "草稿",
  Confirmed: "已确认",
  Approved: "已审核",
  Voided: "已作废",
  IN: "入库",
  OUT: "出库",
  ADJUST: "调整",
  inbound: "采购入库",
  processing: "一次加工",
  oil: "榨油压饼",
  sale: "销售出库",
  sales_return: "客户退货",
  freight_record: "运费记录",
  expense: "费用记录",
  payment: "收付款",
  true: "是",
  false: "否"
};

export function displayValue(value: unknown) {
  if (value === null || value === undefined || value === "") return "";
  if (typeof value === "boolean") return value ? "是" : "否";
  const text = String(value);
  return valueMap[text] || text;
}

export function statusColor(value: unknown) {
  const text = String(value || "");
  if (text === "Approved" || text === "已审核") return "green";
  if (text === "Voided" || text === "已作废") return "red";
  if (text === "Confirmed" || text === "已确认") return "blue";
  return "default";
}

export function paymentStatusColor(value: unknown) {
  if (value === "已收" || value === "已付") return "green";
  if (value === "部分收" || value === "部分已付") return "gold";
  if (value === "未收" || value === "未付") return "red";
  return "red";
}

export function productColor(value: unknown) {
  const text = String(value || "");
  const colors: Record<string, string> = {
    原料: "blue",
    五五瓣: "green",
    四六瓣: "cyan",
    三七瓣: "gold",
    下料: "orange",
    豆油: "geekblue",
    豆饼: "purple"
  };
  return colors[text] || "default";
}
