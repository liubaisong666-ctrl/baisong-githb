"use client";

import { useState } from "react";
import Link from "next/link";
import { FileSpreadsheet, Sparkles, Upload } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { Lead } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { PageHeader, Panel } from "@/components/ui/panel";

export default function ImportPage() {
  const [kind, setKind] = useState("excel");
  const [file, setFile] = useState<File | null>(null);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [message, setMessage] = useState("");

  const upload = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!file) return setMessage("请先选择文件");
    const form = new FormData();
    form.append("file", file);
    setMessage("正在导入客户");
    try {
      const res = await api.post(`/import/${kind}`, form, { headers: { "Content-Type": "multipart/form-data" } });
      setLeads(res.data.leads);
      setMessage(`导入成功：${res.data.imported} 条`);
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  const batchScore = async () => {
    if (!leads.length) return;
    setMessage("批量AI评分中，请稍等");
    try {
      const res = await api.post("/ai/score-leads/batch", { lead_ids: leads.map((lead) => lead.id) });
      setLeads(res.data.leads);
      setMessage(`评分完成：${res.data.scored} 条`);
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  return (
    <>
      <PageHeader title="导入客户" desc="支持 Excel 和 CSV，系统会自动识别企业名称、电话、微信、邮箱、地区、主营业务等字段。" />
      <Panel>
        <form className="grid gap-3 md:grid-cols-[180px_1fr_auto]" onSubmit={upload}>
          <Select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="excel">Excel文件</option>
            <option value="csv">CSV文件</option>
          </Select>
          <Input type="file" accept={kind === "excel" ? ".xlsx,.xls" : ".csv"} onChange={(e) => setFile(e.target.files?.[0] || null)} />
          <Button>
            <Upload size={16} />
            上传导入
          </Button>
        </form>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Button variant="secondary" disabled={!leads.length} onClick={batchScore}>
            <Sparkles size={16} />
            批量AI评分
          </Button>
          <p className="text-sm text-muted-foreground">导入后客户会进入待评分状态。</p>
        </div>
      </Panel>
      {message ? <p className="my-3 rounded-md border border-border bg-white px-3 py-2 text-sm">{message}</p> : null}
      <Panel className="mt-5">
        <h2 className="mb-3 flex items-center gap-2 font-semibold"><FileSpreadsheet size={17} />导入结果</h2>
        <div className="table-scroll">
          <table className="min-w-[760px] w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left text-muted-foreground">
                <th className="py-3">企业名称</th>
                <th>电话</th>
                <th>地区</th>
                <th>分数</th>
                <th>等级</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {leads.map((lead) => (
                <tr key={lead.id} className="border-b border-border">
                  <td className="py-3">{lead.company_name}</td>
                  <td>{lead.phone || "-"}</td>
                  <td>{[lead.province, lead.city].filter(Boolean).join(" ") || "-"}</td>
                  <td>{lead.score ?? "待评分"}</td>
                  <td>{lead.tier || "-"}</td>
                  <td><Link className="text-primary" href={`/leads/${lead.id}`}>查看</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!leads.length ? <p className="text-sm text-muted-foreground">还没有导入结果。</p> : null}
      </Panel>
    </>
  );
}

