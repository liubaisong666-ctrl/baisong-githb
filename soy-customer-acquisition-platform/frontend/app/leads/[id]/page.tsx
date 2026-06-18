"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Edit3, MessageSquareText, Save, Sparkles } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { scenarios, statusLabels } from "@/lib/labels";
import { AiScript, FollowUp, Lead } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { PageHeader, Panel } from "@/components/ui/panel";

export default function LeadDetailPage() {
  const params = useParams<{ id: string }>();
  const leadId = Number(params.id);
  const [lead, setLead] = useState<Lead | null>(null);
  const [followUps, setFollowUps] = useState<FollowUp[]>([]);
  const [script, setScript] = useState<AiScript | null>(null);
  const [scenario, setScenario] = useState("首次开发");
  const [message, setMessage] = useState("");
  const [followForm, setFollowForm] = useState({ follow_up_type: "电话", content: "", result: "", next_action: "", next_follow_up_date: "", status: "following" });

  const load = async () => {
    try {
      const [leadRes, followRes] = await Promise.all([api.get(`/leads/${leadId}`), api.get(`/leads/${leadId}/follow-ups`)]);
      setLead(leadRes.data);
      setFollowUps(followRes.data);
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  useEffect(() => {
    load();
  }, [leadId]);

  const saveLead = async () => {
    if (!lead) return;
    setMessage("");
    try {
      await api.put(`/leads/${lead.id}`, lead);
      await load();
      setMessage("客户信息已保存");
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  const scoreLead = async () => {
    if (!lead) return;
    setMessage("AI评分中，请稍等");
    try {
      const res = await api.post(`/ai/score-lead/${lead.id}`);
      setLead(res.data);
      setMessage("AI评分已完成");
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  const generateScript = async () => {
    if (!lead) return;
    setMessage("AI话术生成中，请稍等");
    try {
      const res = await api.post(`/ai/generate-script/${lead.id}`, { scenario });
      setScript(res.data);
      setMessage("话术已生成");
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  const addFollowUp = async (event: React.FormEvent) => {
    event.preventDefault();
    setMessage("");
    try {
      await api.post(`/leads/${leadId}/follow-ups`, followForm);
      setFollowForm({ follow_up_type: "电话", content: "", result: "", next_action: "", next_follow_up_date: "", status: "following" });
      await load();
      setMessage("跟进记录已添加");
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  if (!lead) {
    return (
      <>
        <PageHeader title="客户详情" />
        <Panel>{message || "加载中"}</Panel>
      </>
    );
  }

  return (
    <>
      <PageHeader title={lead.company_name} desc="客户信息、AI评分、销售话术和跟进记录集中在这里。" />
      {message ? <p className="mb-3 rounded-md border border-border bg-white px-3 py-2 text-sm">{message}</p> : null}
      <div className="grid gap-5 xl:grid-cols-3">
        <Panel className="xl:col-span-2">
          <h2 className="mb-3 flex items-center gap-2 font-semibold"><Edit3 size={17} />基础信息</h2>
          <div className="grid gap-3 md:grid-cols-2">
            <Input value={lead.company_name} onChange={(e) => setLead({ ...lead, company_name: e.target.value })} />
            <Input placeholder="联系人" value={lead.contact_name || ""} onChange={(e) => setLead({ ...lead, contact_name: e.target.value })} />
            <Input placeholder="电话" value={lead.phone || ""} onChange={(e) => setLead({ ...lead, phone: e.target.value })} />
            <Input placeholder="微信" value={lead.wechat || ""} onChange={(e) => setLead({ ...lead, wechat: e.target.value })} />
            <Input placeholder="邮箱" value={lead.email || ""} onChange={(e) => setLead({ ...lead, email: e.target.value })} />
            <Input placeholder="省份" value={lead.province || ""} onChange={(e) => setLead({ ...lead, province: e.target.value })} />
            <Input placeholder="城市" value={lead.city || ""} onChange={(e) => setLead({ ...lead, city: e.target.value })} />
            <Select value={lead.status} onChange={(e) => setLead({ ...lead, status: e.target.value })}>
              {Object.entries(statusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </Select>
            <Textarea className="md:col-span-2" placeholder="地址" value={lead.address || ""} onChange={(e) => setLead({ ...lead, address: e.target.value })} />
            <Textarea className="md:col-span-2" placeholder="主营业务" value={lead.business_scope || ""} onChange={(e) => setLead({ ...lead, business_scope: e.target.value })} />
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button onClick={saveLead}><Save size={16} />保存修改</Button>
            <Button variant="secondary" onClick={scoreLead}><Sparkles size={16} />重新AI评分</Button>
          </div>
        </Panel>
        <Panel>
          <h2 className="mb-3 font-semibold">AI评分报告</h2>
          <div className="space-y-2 text-sm">
            <p>分数：<strong className="text-xl">{lead.score ?? "待评分"}</strong></p>
            <p>等级：<strong>{lead.tier || "-"}</strong></p>
            <p>行业匹配：{lead.industry_match ? "匹配" : "待判断"}</p>
            <p>采购可能性：{lead.purchase_probability || "-"}</p>
            <p>企业真实性：{lead.company_authenticity || "-"}</p>
            <p>联系方式完整度：{lead.contact_completeness || "-"}</p>
            <p className="pt-2 text-muted-foreground">{lead.ai_reason || "还没有AI评分原因。"}</p>
            <p className="rounded-md bg-muted p-3">{lead.recommended_next_action || "完成AI评分后会显示下一步建议。"}</p>
          </div>
        </Panel>
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-2">
        <Panel>
          <h2 className="mb-3 flex items-center gap-2 font-semibold"><MessageSquareText size={17} />销售话术</h2>
          <div className="mb-3 flex gap-2">
            <Select value={scenario} onChange={(e) => setScenario(e.target.value)}>
              {scenarios.map((item) => <option key={item}>{item}</option>)}
            </Select>
            <Button onClick={generateScript}>生成话术</Button>
          </div>
          {script ? (
            <div className="space-y-3 text-sm">
              <TextBlock title="微信" text={script.wechat_script} />
              <TextBlock title="电话" text={script.phone_script} />
              <TextBlock title="短信" text={script.sms_script} />
              <TextBlock title="邮件标题" text={script.email_subject} />
              <TextBlock title="邮件正文" text={script.email_body} />
              <TextBlock title="跟进话术" text={script.follow_up_script} />
            </div>
          ) : <p className="text-sm text-muted-foreground">选择场景后点击生成，老板可以直接复制使用。</p>}
        </Panel>

        <Panel>
          <h2 className="mb-3 font-semibold">新增跟进记录</h2>
          <form className="space-y-3" onSubmit={addFollowUp}>
            <div className="grid gap-3 md:grid-cols-2">
              <Select value={followForm.follow_up_type} onChange={(e) => setFollowForm({ ...followForm, follow_up_type: e.target.value })}>
                {["电话", "微信", "短信", "邮件", "拜访", "其他"].map((item) => <option key={item}>{item}</option>)}
              </Select>
              <Select value={followForm.status} onChange={(e) => setFollowForm({ ...followForm, status: e.target.value })}>
                {Object.entries(statusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </Select>
            </div>
            <Textarea required placeholder="跟进内容" value={followForm.content} onChange={(e) => setFollowForm({ ...followForm, content: e.target.value })} />
            <Textarea placeholder="客户反馈/结果" value={followForm.result} onChange={(e) => setFollowForm({ ...followForm, result: e.target.value })} />
            <Input type="date" value={followForm.next_follow_up_date} onChange={(e) => setFollowForm({ ...followForm, next_follow_up_date: e.target.value })} />
            <Button>添加跟进</Button>
          </form>
        </Panel>
      </div>

      <Panel className="mt-5">
        <h2 className="mb-3 font-semibold">跟进记录</h2>
        <div className="space-y-3">
          {followUps.map((item) => (
            <div key={item.id} className="rounded-md border border-border p-3 text-sm">
              <p className="font-medium">{item.follow_up_type} · {new Date(item.created_at).toLocaleString()}</p>
              <p className="mt-1">{item.content}</p>
              {item.result ? <p className="mt-1 text-muted-foreground">结果：{item.result}</p> : null}
            </div>
          ))}
          {!followUps.length ? <p className="text-sm text-muted-foreground">暂无跟进记录。</p> : null}
        </div>
      </Panel>
      <Link href="/leads" className="mt-4 inline-block text-sm text-primary">返回客户列表</Link>
    </>
  );
}

function TextBlock({ title, text }: { title: string; text?: string | null }) {
  return (
    <div className="rounded-md border border-border p-3">
      <p className="mb-1 font-medium">{title}</p>
      <p className="whitespace-pre-wrap text-muted-foreground">{text || "-"}</p>
    </div>
  );
}

