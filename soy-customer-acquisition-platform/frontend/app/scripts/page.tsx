"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { MessageSquareText } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { scenarios } from "@/lib/labels";
import { AiScript, Lead } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";
import { PageHeader, Panel } from "@/components/ui/panel";

export default function ScriptsPage() {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [leadId, setLeadId] = useState("");
  const [scenario, setScenario] = useState("首次开发");
  const [script, setScript] = useState<AiScript | null>(null);
  const [message, setMessage] = useState("");
  const currentLead = useMemo(() => leads.find((lead) => String(lead.id) === leadId), [leads, leadId]);

  useEffect(() => {
    api.get("/leads", { params: { limit: 200, sort: "-score" } }).then((res) => {
      setLeads(res.data);
      if (res.data[0]) setLeadId(String(res.data[0].id));
    }).catch((err) => setMessage(getErrorMessage(err)));
  }, []);

  const generate = async () => {
    if (!leadId) return setMessage("请先选择客户");
    setMessage("AI话术生成中，请稍等");
    try {
      const res = await api.post(`/ai/generate-script/${leadId}`, { scenario });
      setScript(res.data);
      setMessage("话术已生成");
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  return (
    <>
      <PageHeader title="AI话术" desc="按客户等级、主营业务和跟进场景生成微信、电话、短信、邮件话术。" />
      <Panel>
        <div className="grid gap-3 md:grid-cols-[1fr_180px_auto]">
          <Select value={leadId} onChange={(e) => setLeadId(e.target.value)}>
            <option value="">选择客户</option>
            {leads.map((lead) => <option key={lead.id} value={lead.id}>{lead.company_name} · {lead.tier || "未评分"}</option>)}
          </Select>
          <Select value={scenario} onChange={(e) => setScenario(e.target.value)}>
            {scenarios.map((item) => <option key={item}>{item}</option>)}
          </Select>
          <Button onClick={generate}><MessageSquareText size={16} />生成话术</Button>
        </div>
        {currentLead ? <p className="mt-3 text-sm text-muted-foreground">当前客户：{currentLead.company_name}，{currentLead.ai_reason || "建议先完成AI评分。"}</p> : null}
      </Panel>
      {message ? <p className="my-3 rounded-md border border-border bg-white px-3 py-2 text-sm">{message}</p> : null}
      {script ? (
        <Panel className="mt-5">
          <div className="mb-3 flex items-center justify-between gap-2">
            <h2 className="font-semibold">生成结果</h2>
            <Link className="text-sm text-primary" href={`/leads/${script.lead_id}`}>进入客户详情</Link>
          </div>
          <div className="grid gap-3 lg:grid-cols-2">
            <TextBlock title="微信首次沟通" text={script.wechat_script} />
            <TextBlock title="电话开场白" text={script.phone_script} />
            <TextBlock title="短信内容" text={script.sms_script} />
            <TextBlock title="邮件标题" text={script.email_subject} />
            <TextBlock title="邮件正文" text={script.email_body} />
            <TextBlock title="后续跟进" text={script.follow_up_script} />
          </div>
        </Panel>
      ) : null}
    </>
  );
}

function TextBlock({ title, text }: { title: string; text?: string | null }) {
  return (
    <div className="rounded-md border border-border p-3">
      <p className="mb-2 font-medium">{title}</p>
      <p className="whitespace-pre-wrap text-sm text-muted-foreground">{text || "-"}</p>
    </div>
  );
}

