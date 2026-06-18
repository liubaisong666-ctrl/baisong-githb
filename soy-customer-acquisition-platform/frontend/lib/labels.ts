export const statusLabels: Record<string, string> = {
  new: "新线索",
  contacted: "已联系",
  following: "跟进中",
  quoted: "已报价",
  sample_sent: "已寄样",
  deal: "已成交",
  closed: "已关闭",
  invalid: "无效"
};

export const sourceLabels: Record<string, string> = {
  manual: "手动录入",
  excel: "Excel导入",
  csv: "CSV导入",
  public_web: "公开网页",
  public_search: "精准发现"
};

export const scenarios = [
  "首次开发",
  "电话沟通",
  "报价跟进",
  "样品寄送",
  "二次跟进",
  "老客户维护",
  "加微信备注",
  "通过后首句",
  "电话要微信",
  "微信二次跟进"
];
