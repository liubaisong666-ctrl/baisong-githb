"use client";

import { useState } from "react";
import Link from "next/link";
import { Globe2, Sparkles } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { Lead } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { PageHeader, Panel } from "@/components/ui/panel";

export default function ScrapePage() {
  const [url, setUrl] = useState("");
  const [lead, setLead] = useState<Lead | null>(null);
  const [message, setMessage] = useState("");

  const scrape = async (event: React.FormEvent) => {
    event.preventDefault();
    setMessage("正在读取公开网页");
    setLead(null);
    try {
      const res = await api.post("/scrape/public-url", { url });
      setLead(res.data);
      setMessage("已提取并保存为客户线索");
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  const score = async () => {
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

  return (
    <>
      <PageHeader title="公开网页采集" desc="只支持用户手动输入公开网页URL，不做批量爬虫，不绕过登录、验证码或访问限制。" />
      <Panel>
        <form className="grid gap-3 md:grid-cols-[1fr_auto]" onSubmit={scrape}>
          <Input type="url" placeholder="请输入公开网页URL，例如企业官网介绍页" value={url} onChange={(e) => setUrl(e.target.value)} required />
          <Button>
            <Globe2 size={16} />
            提取线索
          </Button>
        </form>
      </Panel>
      {message ? <p className="my-3 rounded-md border border-border bg-white px-3 py-2 text-sm">{message}</p> : null}
      {lead ? (
        <Panel className="mt-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-lg font-semibold">{lead.company_name}</h2>
              <p className="text-sm text-muted-foreground">{lead.source_url}</p>
            </div>
            <div className="flex gap-2">
              <Button variant="secondary" onClick={score}><Sparkles size={16} />AI评分</Button>
              <Link href={`/leads/${lead.id}`}><Button>查看客户</Button></Link>
            </div>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <Input readOnly value={lead.phone || "未提取到电话"} />
            <Input readOnly value={lead.email || "未提取到邮箱"} />
            <Input readOnly value={lead.address || "未提取到地址"} />
            <Input readOnly value={`评分：${lead.score ?? "待评分"} 等级：${lead.tier || "-"}`} />
            <Textarea className="md:col-span-2" readOnly value={lead.business_scope || ""} />
            <Textarea className="md:col-span-2 min-h-44" readOnly value={lead.raw_text || ""} />
          </div>
        </Panel>
      ) : null}
    </>
  );
}

