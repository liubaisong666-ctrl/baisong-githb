"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, BarChart3, MapPin, Target } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { PageHeader, Panel } from "@/components/ui/panel";

type Summary = {
  cards: Record<string, number>;
  tier_distribution: { name: string; value: number }[];
  region_distribution: { name: string; value: number }[];
  weekly_new_trend: { date: string; count: number }[];
  high_value_leads: { id: number; company_name: string; score?: number; tier?: string; reason?: string }[];
  recommended_today: { id: number; company_name: string; score?: number; tier?: string; recommended_next_action?: string }[];
};

const emptySummary: Summary = {
  cards: {
    total: 0,
    today_new: 0,
    s_count: 0,
    a_count: 0,
    b_count: 0,
    pending_followups: 0,
    deals: 0,
    followup_records: 0
  },
  tier_distribution: [],
  region_distribution: [],
  weekly_new_trend: [],
  high_value_leads: [],
  recommended_today: []
};

const cardLabels: [string, keyof Summary["cards"], string][] = [
  ["客户总数", "total", "全部客户线索"],
  ["今日新增", "today_new", "今天发现的客户"],
  ["S级客户", "s_count", "最优先联系"],
  ["A级客户", "a_count", "高价值客户"],
  ["待跟进", "pending_followups", "需要销售动作"],
  ["已成交", "deals", "成交客户"]
];

export default function DashboardPage() {
  const [data, setData] = useState<Summary>(emptySummary);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    api
      .get("/dashboard/summary")
      .then((res) => {
        if (!alive) return;
        setData({ ...emptySummary, ...res.data, cards: { ...emptySummary.cards, ...(res.data.cards || {}) } });
        setError("");
      })
      .catch((err) => {
        if (!alive) return;
        setError(getErrorMessage(err));
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const maxTier = useMemo(() => Math.max(1, ...data.tier_distribution.map((item) => item.value)), [data.tier_distribution]);
  const maxRegion = useMemo(() => Math.max(1, ...data.region_distribution.map((item) => item.value)), [data.region_distribution]);
  const maxTrend = useMemo(() => Math.max(1, ...data.weekly_new_trend.map((item) => item.count)), [data.weekly_new_trend]);

  return (
    <>
      <PageHeader title="老板驾驶舱" desc="打开系统先看今天最值得联系的客户、客户等级和待跟进数量。" />

      {error ? (
        <Panel className="mb-4 border-red-200 bg-red-50 text-red-700">
          驾驶舱数据暂时没加载成功：{error}
        </Panel>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-6">
        {cardLabels.map(([label, key, desc]) => (
          <Panel key={key} className="p-4">
            <p className="text-sm text-muted-foreground">{label}</p>
            <p className="mt-2 text-3xl font-semibold">{loading ? "-" : data.cards[key] ?? 0}</p>
            <p className="mt-1 text-xs text-muted-foreground">{desc}</p>
          </Panel>
        ))}
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-3">
        <Panel>
          <h2 className="mb-4 flex items-center gap-2 font-semibold">
            <BarChart3 size={18} />
            客户等级分布
          </h2>
          <div className="space-y-3">
            {data.tier_distribution.length ? (
              data.tier_distribution.map((item) => (
                <MetricBar key={item.name} label={`${item.name}级`} value={item.value} max={maxTier} />
              ))
            ) : (
              <EmptyText text="暂无等级数据，先给客户评分。" />
            )}
          </div>
        </Panel>

        <Panel>
          <h2 className="mb-4 flex items-center gap-2 font-semibold">
            <MapPin size={18} />
            地区分布
          </h2>
          <div className="space-y-3">
            {data.region_distribution.length ? (
              data.region_distribution.map((item) => <MetricBar key={item.name} label={item.name} value={item.value} max={maxRegion} />)
            ) : (
              <EmptyText text="暂无地区数据。" />
            )}
          </div>
        </Panel>

        <Panel>
          <h2 className="mb-4 font-semibold">本周新增趋势</h2>
          <div className="space-y-3">
            {data.weekly_new_trend.length ? (
              data.weekly_new_trend.map((item) => (
                <MetricBar key={item.date} label={item.date.slice(5)} value={item.count} max={maxTrend} />
              ))
            ) : (
              <EmptyText text="暂无新增趋势。" />
            )}
          </div>
        </Panel>
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-2">
        <Panel>
          <h2 className="mb-3 flex items-center gap-2 font-semibold">
            <Target size={18} />
            AI推荐今天优先联系
          </h2>
          <LeadList leads={data.recommended_today} actionText="查看" />
        </Panel>

        <Panel>
          <h2 className="mb-3 font-semibold">最新高价值客户</h2>
          <LeadList leads={data.high_value_leads.map((lead) => ({ ...lead, recommended_next_action: lead.reason }))} actionText="详情" />
        </Panel>
      </div>
    </>
  );
}

function MetricBar({ label, value, max }: { label: string; value: number; max: number }) {
  const width = `${Math.max(6, Math.round((value / max) * 100))}%`;
  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-sm">
        <span className="font-medium">{label || "未知"}</span>
        <span className="text-muted-foreground">{value}</span>
      </div>
      <div className="h-2 rounded-full bg-muted">
        <div className="h-2 rounded-full bg-primary" style={{ width }} />
      </div>
    </div>
  );
}

function LeadList({
  leads,
  actionText
}: {
  leads: { id: number; company_name: string; score?: number; tier?: string; recommended_next_action?: string }[];
  actionText: string;
}) {
  if (!leads.length) return <EmptyText text="暂无客户。先去自动找客户或导入客户。" />;
  return (
    <div className="space-y-3">
      {leads.map((lead) => (
        <div key={lead.id} className="rounded-md border border-border p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="font-medium">{lead.company_name}</p>
              <p className="text-sm text-muted-foreground">
                等级 {lead.tier || "未评分"} · 分数 {lead.score ?? "待评分"}
              </p>
            </div>
            <Link href={`/leads/${lead.id}`}>
              <Button size="sm" variant="secondary">
                {actionText} <ArrowRight size={15} />
              </Button>
            </Link>
          </div>
          {lead.recommended_next_action ? <p className="mt-2 text-sm">{lead.recommended_next_action}</p> : null}
        </div>
      ))}
    </div>
  );
}

function EmptyText({ text }: { text: string }) {
  return <p className="rounded-md border border-dashed border-border p-3 text-sm text-muted-foreground">{text}</p>;
}
