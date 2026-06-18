"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Copy, MessageCircle, PhoneCall, RefreshCcw, ThumbsUp, XCircle } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { Lead } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { PageHeader, Panel } from "@/components/ui/panel";

type WorkbenchItem = {
  lead: Lead;
  priority_score: number;
  contact_hint: string;
  reason: string;
};

type WechatScript = {
  add_friend_note: string;
  first_message: string;
  phone_to_wechat_script: string;
  second_follow_up: string;
  intent_question: string;
  compliance_note: string;
};

const actionMap: Record<string, { type: string; content: string; status: string; next?: string }> = {
  sent: { type: "微信加好友", content: "已发起微信添加", status: "contacted", next: "等待客户通过微信，24小时后可二次跟进。" },
  passed: { type: "微信加好友", content: "客户已通过微信", status: "following", next: "发送通过后首句，确认月用量、蛋白要求和到货地区。" },
  rejected: { type: "微信加好友", content: "微信暂未通过或被拒绝", status: "contacted", next: "不要频繁重复添加，可换电话确认采购负责人。" },
  chatted: { type: "微信沟通", content: "已完成微信沟通", status: "following", next: "整理客户需求，判断是否报价或寄样。" },
  intent: { type: "微信沟通", content: "客户有采购意向", status: "following", next: "尽快确认规格、数量、收货地，准备报价或样品。" },
  no_need: { type: "微信沟通", content: "客户当前暂无需求", status: "closed", next: "后续低频维护，不要继续高频打扰。" }
};

export default function WechatPage() {
  const [items, setItems] = useState<WorkbenchItem[]>([]);
  const [scripts, setScripts] = useState<Record<number, WechatScript>>({});
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [workingId, setWorkingId] = useState<number | null>(null);

  const load = async () => {
    setLoading(true);
    setMessage("");
    try {
      const res = await api.get("/wechat/workbench", { params: { limit: 80 } });
      setItems(res.data.items || []);
      setMessage(res.data.message || "");
    } catch (error) {
      setMessage(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const prepare = async (leadId: number) => {
    setWorkingId(leadId);
    setMessage("正在生成微信沟通内容...");
    try {
      const res = await api.post(`/wechat/prepare/${leadId}`);
      setScripts((current) => ({ ...current, [leadId]: res.data }));
      setMessage("微信话术已生成，可以直接复制使用。");
    } catch (error) {
      setMessage(getErrorMessage(error));
    } finally {
      setWorkingId(null);
    }
  };

  const copyText = async (text: string, label: string) => {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setMessage(`${label}已复制，可以粘贴到微信。`);
    } catch {
      setMessage("浏览器暂不允许自动复制，请手动选中文字复制。");
    }
  };

  const recordAction = async (lead: Lead, action: keyof typeof actionMap) => {
    const item = actionMap[action];
    setWorkingId(lead.id);
    try {
      await api.post(`/leads/${lead.id}/follow-ups`, {
        follow_up_type: item.type,
        content: item.content,
        result: item.content,
        next_action: item.next,
        status: item.status
      });
      setMessage(`已记录：${lead.company_name} - ${item.content}`);
      await load();
    } catch (error) {
      setMessage(getErrorMessage(error));
    } finally {
      setWorkingId(null);
    }
  };

  return (
    <>
      <PageHeader
        title="微信跟进工作台"
        desc="先筛出最值得加微信的客户，生成备注和首句，人工复制到微信沟通。系统不自动加好友、不批量骚扰。"
      />

      <div className="mb-5 grid gap-3 md:grid-cols-4">
        <Panel>
          <p className="text-sm text-muted-foreground">待微信跟进</p>
          <p className="mt-1 text-2xl font-semibold">{items.length}</p>
        </Panel>
        <Panel>
          <p className="text-sm text-muted-foreground">S级客户</p>
          <p className="mt-1 text-2xl font-semibold">{items.filter((item) => item.lead.tier === "S").length}</p>
        </Panel>
        <Panel>
          <p className="text-sm text-muted-foreground">有微信号</p>
          <p className="mt-1 text-2xl font-semibold">{items.filter((item) => item.lead.wechat).length}</p>
        </Panel>
        <Panel>
          <p className="text-sm text-muted-foreground">需电话要微信</p>
          <p className="mt-1 text-2xl font-semibold">{items.filter((item) => !item.lead.wechat && item.lead.phone).length}</p>
        </Panel>
      </div>

      <Panel className="mb-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-semibold">今天建议这样做</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              先处理有微信号的S/A级客户；没有微信号的客户，只打一个短电话确认采购负责人并请求加微信。
            </p>
          </div>
          <Button variant="secondary" onClick={load} disabled={loading}>
            <RefreshCcw size={16} />
            刷新名单
          </Button>
        </div>
      </Panel>

      {message ? <p className="mb-4 rounded-md border border-border bg-white px-3 py-2 text-sm">{message}</p> : null}

      <div className="grid gap-4 xl:grid-cols-2">
        {items.map(({ lead, priority_score, contact_hint, reason }) => {
          const script = scripts[lead.id];
          return (
            <Panel key={lead.id} className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-lg font-semibold">{lead.company_name}</h2>
                    <span className="rounded-md bg-primary px-2 py-1 text-xs font-medium text-primary-foreground">{lead.tier || "未评级"}</span>
                    <span className="rounded-md bg-muted px-2 py-1 text-xs">分数 {lead.score ?? "-"}</span>
                    <span className="rounded-md bg-amber-50 px-2 py-1 text-xs text-amber-800">微信优先 {priority_score}</span>
                  </div>
                  <p className="mt-1 text-sm text-muted-foreground">
                    {[lead.province, lead.city].filter(Boolean).join(" ") || "地区未知"} · {lead.customer_type || "客户类型待确认"}
                  </p>
                </div>
                <Link className="text-sm text-primary" href={`/leads/${lead.id}`}>查看详情</Link>
              </div>

              <div className="grid gap-2 sm:grid-cols-2">
                <CopyBox label="微信号" value={lead.wechat || "暂无微信号"} disabled={!lead.wechat} onCopy={() => copyText(lead.wechat || "", "微信号")} />
                <CopyBox label="电话" value={lead.phone || "暂无电话"} disabled={!lead.phone} onCopy={() => copyText(lead.phone || "", "电话")} />
              </div>

              <div className="rounded-md border border-border bg-muted p-3 text-sm">
                <p className="font-medium">系统建议</p>
                <p className="mt-1 text-muted-foreground">{contact_hint}</p>
                <p className="mt-2 line-clamp-3 text-muted-foreground">{reason}</p>
              </div>

              <div className="flex flex-wrap gap-2">
                <Button size="sm" onClick={() => prepare(lead.id)} disabled={workingId === lead.id}>
                  <MessageCircle size={15} />
                  生成微信话术
                </Button>
                {!lead.wechat && lead.phone ? (
                  <Button size="sm" variant="secondary" onClick={() => prepare(lead.id)} disabled={workingId === lead.id}>
                    <PhoneCall size={15} />
                    生成电话要微信
                  </Button>
                ) : null}
              </div>

              {script ? (
                <div className="space-y-3">
                  <ScriptBlock title="加好友备注" text={script.add_friend_note} onCopy={() => copyText(script.add_friend_note, "加好友备注")} />
                  <ScriptBlock title="通过后第一句话" text={script.first_message} onCopy={() => copyText(script.first_message, "通过后第一句话")} />
                  {!lead.wechat ? <ScriptBlock title="电话要微信话术" text={script.phone_to_wechat_script} onCopy={() => copyText(script.phone_to_wechat_script, "电话要微信话术")} /> : null}
                  <ScriptBlock title="确认意向问题" text={script.intent_question} onCopy={() => copyText(script.intent_question, "确认意向问题")} />
                  <ScriptBlock title="二次跟进" text={script.second_follow_up} onCopy={() => copyText(script.second_follow_up, "二次跟进话术")} />
                </div>
              ) : null}

              <div className="grid gap-2 sm:grid-cols-3">
                <ActionButton icon="sent" label="已发起添加" onClick={() => recordAction(lead, "sent")} />
                <ActionButton icon="passed" label="已通过" onClick={() => recordAction(lead, "passed")} />
                <ActionButton icon="rejected" label="未通过" onClick={() => recordAction(lead, "rejected")} />
                <ActionButton icon="chatted" label="已沟通" onClick={() => recordAction(lead, "chatted")} />
                <ActionButton icon="intent" label="有意向" onClick={() => recordAction(lead, "intent")} />
                <ActionButton icon="no_need" label="无需求" onClick={() => recordAction(lead, "no_need")} />
              </div>
            </Panel>
          );
        })}
      </div>

      {!items.length && !loading ? (
        <Panel>
          <p className="text-sm text-muted-foreground">暂无可微信跟进客户。请先导入或发现客户，并完成AI评分。</p>
        </Panel>
      ) : null}
    </>
  );
}

function CopyBox({ label, value, disabled, onCopy }: { label: string; value: string; disabled?: boolean; onCopy: () => void }) {
  return (
    <div className="rounded-md border border-border p-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <div className="mt-1 flex items-center justify-between gap-2">
        <p className="min-w-0 break-all text-sm font-medium">{value}</p>
        <Button size="sm" variant="secondary" disabled={disabled} onClick={onCopy}>
          <Copy size={14} />
          复制
        </Button>
      </div>
    </div>
  );
}

function ScriptBlock({ title, text, onCopy }: { title: string; text: string; onCopy: () => void }) {
  return (
    <div className="rounded-md border border-border bg-white p-3">
      <div className="mb-2 flex items-center justify-between gap-2">
        <p className="font-medium">{title}</p>
        <Button size="sm" variant="secondary" onClick={onCopy}>
          <Copy size={14} />
          复制
        </Button>
      </div>
      <p className="whitespace-pre-wrap text-sm leading-6 text-muted-foreground">{text}</p>
    </div>
  );
}

function ActionButton({ icon, label, onClick }: { icon: keyof typeof actionMap; label: string; onClick: () => void }) {
  const Icon = icon === "rejected" || icon === "no_need" ? XCircle : icon === "intent" ? ThumbsUp : CheckCircle2;
  return (
    <Button size="sm" variant="secondary" onClick={onClick} className="w-full">
      <Icon size={15} />
      {label}
    </Button>
  );
}
