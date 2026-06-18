"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Plus, RefreshCcw, Search, Sparkles } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { Lead } from "@/lib/types";
import { sourceLabels, statusLabels } from "@/lib/labels";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { PageHeader, Panel } from "@/components/ui/panel";

const emptyForm = {
  company_name: "",
  contact_name: "",
  phone: "",
  wechat: "",
  email: "",
  province: "",
  city: "",
  address: "",
  business_scope: "",
  customer_type: "",
  status: "new"
};

export default function LeadsPage() {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [filters, setFilters] = useState({ tier: "", status: "", province: "", keyword: "" });
  const [form, setForm] = useState(emptyForm);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.get("/leads", { params: { ...filters, sort: "-score" } });
      setLeads(res.data);
    } catch (error) {
      setMessage(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const createLead = async (event: React.FormEvent) => {
    event.preventDefault();
    setMessage("");
    try {
      await api.post("/leads", { ...form, lead_source: "manual" });
      setForm(emptyForm);
      await load();
      setMessage("客户已新增");
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  const scoreLead = async (id: number) => {
    setMessage("AI评分中，请稍等");
    try {
      await api.post(`/ai/score-lead/${id}`);
      await load();
      setMessage("AI评分已完成");
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  const batchScore = async () => {
    setMessage("正在批量AI评分，请稍等。数量多时会慢一点。");
    try {
      const res = await api.post("/ai/score-leads/batch", { limit: 50 });
      await load();
      setMessage(`批量评分完成：${res.data.scored} 条`);
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  const updateStatus = async (lead: Lead, status: string) => {
    await api.put(`/leads/${lead.id}`, { status });
    await load();
  };

  return (
    <>
      <PageHeader title="客户管理" desc="管理线索、筛选高价值客户，一键评分和跟进。" />
      <Panel className="mb-5">
        <form className="grid gap-3 lg:grid-cols-[1fr_1fr_1fr_1fr_auto_auto]" onSubmit={(e) => { e.preventDefault(); load(); }}>
          <Select value={filters.tier} onChange={(e) => setFilters({ ...filters, tier: e.target.value })}>
            <option value="">全部等级</option>
            {["S", "A", "B", "C", "D"].map((tier) => <option key={tier} value={tier}>{tier}级</option>)}
          </Select>
          <Select value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })}>
            <option value="">全部状态</option>
            {Object.entries(statusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </Select>
          <Input placeholder="地区" value={filters.province} onChange={(e) => setFilters({ ...filters, province: e.target.value })} />
          <Input placeholder="行业关键词" value={filters.keyword} onChange={(e) => setFilters({ ...filters, keyword: e.target.value })} />
          <Button disabled={loading}>
            <Search size={16} />
            筛选
          </Button>
          <Button type="button" variant="secondary" onClick={batchScore}>
            <Sparkles size={16} />
            批量AI评分
          </Button>
        </form>
      </Panel>

      <Panel className="mb-5">
        <h2 className="mb-3 flex items-center gap-2 font-semibold">
          <Plus size={17} />
          手动新增客户
        </h2>
        <form className="grid gap-3 lg:grid-cols-4" onSubmit={createLead}>
          <Input placeholder="企业名称" value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} required />
          <Input placeholder="联系人" value={form.contact_name} onChange={(e) => setForm({ ...form, contact_name: e.target.value })} />
          <Input placeholder="电话" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          <Input placeholder="微信" value={form.wechat} onChange={(e) => setForm({ ...form, wechat: e.target.value })} />
          <Input placeholder="邮箱" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <Input placeholder="省份" value={form.province} onChange={(e) => setForm({ ...form, province: e.target.value })} />
          <Input placeholder="城市" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
          <Input placeholder="客户类型" value={form.customer_type} onChange={(e) => setForm({ ...form, customer_type: e.target.value })} />
          <Textarea className="lg:col-span-3" placeholder="主营业务/备注" value={form.business_scope} onChange={(e) => setForm({ ...form, business_scope: e.target.value })} />
          <Button>保存客户</Button>
        </form>
      </Panel>

      {message ? <p className="mb-3 rounded-md border border-border bg-white px-3 py-2 text-sm">{message}</p> : null}

      <Panel>
        <div className="table-scroll">
          <table className="min-w-[1100px] w-full border-collapse text-sm">
            <thead>
              <tr className="border-b border-border text-left text-muted-foreground">
                <th className="py-3 pr-3">企业名称</th>
                <th className="py-3 pr-3">联系人</th>
                <th className="py-3 pr-3">电话</th>
                <th className="py-3 pr-3">地区</th>
                <th className="py-3 pr-3">主营业务</th>
                <th className="py-3 pr-3">分数</th>
                <th className="py-3 pr-3">等级</th>
                <th className="py-3 pr-3">状态</th>
                <th className="py-3 pr-3">来源</th>
                <th className="py-3 pr-3">操作</th>
              </tr>
            </thead>
            <tbody>
              {leads.map((lead) => (
                <tr key={lead.id} className="border-b border-border align-top">
                  <td className="py-3 pr-3 font-medium"><Link href={`/leads/${lead.id}`}>{lead.company_name}</Link></td>
                  <td className="py-3 pr-3">{lead.contact_name || "-"}</td>
                  <td className="py-3 pr-3">{lead.phone || "-"}</td>
                  <td className="py-3 pr-3">{[lead.province, lead.city].filter(Boolean).join(" ") || "-"}</td>
                  <td className="max-w-xs py-3 pr-3">{lead.business_scope || "-"}</td>
                  <td className="py-3 pr-3">{lead.score ?? "待评分"}</td>
                  <td className="py-3 pr-3">{lead.tier || "-"}</td>
                  <td className="py-3 pr-3">
                    <Select value={lead.status} onChange={(e) => updateStatus(lead, e.target.value)}>
                      {Object.entries(statusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
                    </Select>
                  </td>
                  <td className="py-3 pr-3">{sourceLabels[lead.lead_source] || lead.lead_source}</td>
                  <td className="space-y-2 py-3 pr-3">
                    <Button size="sm" variant="secondary" onClick={() => scoreLead(lead.id)}><Sparkles size={15} />AI评分</Button>
                    <Link href={`/leads/${lead.id}`}><Button size="sm" variant="ghost"><RefreshCcw size={15} />详情</Button></Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </>
  );
}
