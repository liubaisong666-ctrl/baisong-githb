"use client";

import { useState } from "react";
import Link from "next/link";
import { Radar, Search, Sparkles } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { Lead } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { PageHeader, Panel } from "@/components/ui/panel";

const defaultProvinces = "山东,河南,河北,江苏,浙江,广东,四川,辽宁,吉林,黑龙江";
const defaultTypes = "豆腐厂,豆制品厂,腐竹厂,豆浆厂,食品加工厂,植物蛋白企业";
const defaultProducts = "大豆豆瓣,脱皮豆瓣,豆腐专用豆瓣,40蛋白豆瓣,45蛋白豆瓣,食品级大豆,大豆原料";

type DiscoveryResult = {
  queries: string[];
  candidate_urls: string[];
  created: Lead[];
  created_count: number;
  errors: { url: string; message: string }[];
  existing_items?: { url: string; message: string }[];
  existing_count?: number;
  filtered_items?: { url: string; message: string }[];
  filtered_count?: number;
  failure_count?: number;
  used_search_api: boolean;
  search_provider?: string;
  zero_result_queries?: string[];
  message: string;
};

export default function DiscoveryPage() {
  const [provinces, setProvinces] = useState(defaultProvinces);
  const [customerTypes, setCustomerTypes] = useState(defaultTypes);
  const [productKeywords, setProductKeywords] = useState(defaultProducts);
  const [seedUrls, setSeedUrls] = useState("");
  const [socialComments, setSocialComments] = useState("");
  const [maxResults, setMaxResults] = useState(5);
  const [autoScore, setAutoScore] = useState(false);
  const [message, setMessage] = useState("");
  const [result, setResult] = useState<DiscoveryResult | null>(null);
  const [loading, setLoading] = useState(false);

  const split = (value: string) => value.split(/[,，\n]/).map((item) => item.trim()).filter(Boolean);

  const discover = async (event: React.FormEvent) => {
    event.preventDefault();
    setMessage("正在寻找公开网页中的精准客户，请稍等");
    setResult(null);
    setLoading(true);
    try {
      const res = await api.post("/discovery/public-search", {
        provinces: split(provinces),
        customer_types: split(customerTypes),
        product_keywords: split(productKeywords),
        seed_urls: split(seedUrls),
        social_comments: socialComments,
        max_results: maxResults,
        auto_score: autoScore
      });
      setResult(res.data);
      setMessage(res.data.message);
    } catch (error) {
      setMessage(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  };

  const existingItems = result?.existing_items?.length
    ? result.existing_items
    : result?.errors.filter((item) => item.message.includes("已存在") || item.message.includes("已在客户库")) || [];
  const failedItems = result?.errors.filter((item) => !item.message.includes("已存在") && !item.message.includes("已在客户库")) || [];
  const existingCount = result?.existing_count ?? existingItems.length;
  const filteredItems = result?.filtered_items || [];
  const filteredCount = result?.filtered_count ?? filteredItems.length;
  const failureCount = result?.failure_count ?? failedItems.length;

  return (
    <>
      <PageHeader title="自动找客户" desc="重点寻找需要大豆、豆瓣、脱皮豆瓣、40-45蛋白豆瓣的豆腐厂和豆制品厂客户。" />
      <Panel>
        <form className="space-y-4" onSubmit={discover}>
          <div className="grid gap-4 lg:grid-cols-2">
            <label className="block">
              <span className="mb-1 block text-sm font-medium">重点地区</span>
              <Textarea value={provinces} onChange={(e) => setProvinces(e.target.value)} />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm font-medium">目标客户类型</span>
              <Textarea value={customerTypes} onChange={(e) => setCustomerTypes(e.target.value)} />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm font-medium">产品关键词</span>
              <Textarea value={productKeywords} onChange={(e) => setProductKeywords(e.target.value)} />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm font-medium">公开网页URL</span>
              <Textarea placeholder="可选。每行一个公开网页URL；没有搜索API时，可以先粘贴行业目录、展会名单、企业官网页面。" value={seedUrls} onChange={(e) => setSeedUrls(e.target.value)} />
            </label>
            <label className="block lg:col-span-2">
              <span className="mb-1 block text-sm font-medium">抖音/视频号/小红书评论文本</span>
              <Textarea
                placeholder="可选。把你看到的公开评论复制到这里，每行一条。比如：我们豆腐厂要大豆豆瓣，微信xxx，电话xxx。系统会提取联系方式并AI评分。"
                value={socialComments}
                onChange={(e) => setSocialComments(e.target.value)}
              />
            </label>
          </div>
          <div className="grid gap-3 md:grid-cols-[160px_1fr_auto] md:items-center">
            <label className="block">
              <span className="mb-1 block text-sm font-medium">最多提取数量</span>
              <Input type="number" min={1} max={30} value={maxResults} onChange={(e) => setMaxResults(Number(e.target.value))} />
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={autoScore} onChange={(e) => setAutoScore(e.target.checked)} />
              找到客户后自动AI评分和真实性判断
            </label>
            <Button disabled={loading}>
              <Radar size={16} />
              {loading ? "正在寻找" : "开始找客户"}
            </Button>
          </div>
          <p className="text-sm text-muted-foreground">
            合规说明：系统只搜索公开网页和公开索引内容；抖音、视频号等评论请粘贴你能公开看到的文本，不绕过登录、验证码或权限限制。
          </p>
        </form>
      </Panel>

      {message ? <p className="my-3 rounded-md border border-border bg-white px-3 py-2 text-sm">{message}</p> : null}

      {result ? (
        <div className="mt-5 grid gap-5 xl:grid-cols-2">
          <Panel>
            <h2 className="mb-3 flex items-center gap-2 font-semibold"><Search size={17} />搜索关键词</h2>
            <div className="mb-3 grid gap-2 text-sm sm:grid-cols-5">
              <div className="rounded-md border border-border bg-muted px-3 py-2">候选 {result.candidate_urls.length}</div>
              <div className="rounded-md border border-border bg-muted px-3 py-2">新增 {result.created_count}</div>
              <div className="rounded-md border border-border bg-muted px-3 py-2">已在库 {existingCount}</div>
              <div className="rounded-md border border-border bg-muted px-3 py-2">已过滤 {filteredCount}</div>
              <div className="rounded-md border border-border bg-muted px-3 py-2">失败 {failureCount}</div>
            </div>
            <div className="space-y-2 text-sm">
              {result.queries.slice(0, 10).map((query) => (
                <div key={query} className="rounded-md border border-border bg-muted px-3 py-2">{query}</div>
              ))}
            </div>
            {!result.used_search_api ? (
              <p className="mt-3 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
                搜索引擎API未配置，无法联网找客户。请去
                <Link className="mx-1 font-medium underline" href="/api-settings">接口设置</Link>
                配置百度千帆的 SEARCH_API_KEY，或先粘贴公开评论/公开URL。
              </p>
            ) : null}
            {result.used_search_api && result.zero_result_queries?.length ? (
              <p className="mt-3 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
                已调用{result.search_provider || "搜索接口"}，但本轮关键词没有返回可解析网页。可以减少地区/产品限制，或换更短的搜索词。
              </p>
            ) : null}
          </Panel>

          <Panel>
            <h2 className="mb-3 flex items-center gap-2 font-semibold"><Sparkles size={17} />新发现客户</h2>
            <div className="space-y-3">
              {result.created.map((lead) => (
                <div key={lead.id} className="rounded-md border border-border p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="font-medium">{lead.company_name}</p>
                      <p className="text-sm text-muted-foreground">
                        电话：{lead.phone || "未提取"} · 微信：{lead.wechat || "未提取"} · 邮箱：{lead.email || "未提取"}
                      </p>
                      <p className="text-sm text-muted-foreground">
                        评分：{lead.score ?? "待评分"} · 真实性：{lead.company_authenticity || "待判断"} · 意向：{lead.purchase_probability || "待判断"}
                      </p>
                    </div>
                    <Link className="text-sm text-primary" href={`/leads/${lead.id}`}>查看客户</Link>
                  </div>
                  <p className="mt-2 line-clamp-2 text-sm text-muted-foreground">{lead.business_scope || lead.source_url}</p>
                </div>
              ))}
              {!result.created.length ? <p className="text-sm text-muted-foreground">本次没有新增客户。可以配置搜索API，或粘贴公开行业目录、企业官网URL、公开视频评论文本。</p> : null}
            </div>
          </Panel>

          {existingItems.length ? (
            <Panel className="xl:col-span-2">
              <h2 className="mb-3 font-semibold">已在客户库</h2>
              <div className="space-y-2 text-sm">
                {existingItems.map((item) => (
                  <div key={`${item.url}-${item.message}`} className="rounded-md border border-border px-3 py-2">
                    <p className="break-all text-muted-foreground">{item.url}</p>
                    <p>{item.message}</p>
                  </div>
                ))}
              </div>
            </Panel>
          ) : null}

          {filteredItems.length ? (
            <Panel className="xl:col-span-2">
              <h2 className="mb-3 font-semibold">已过滤的低精准结果</h2>
              <div className="space-y-2 text-sm">
                {filteredItems.slice(0, 20).map((item) => (
                  <div key={`${item.url}-${item.message}`} className="rounded-md border border-border px-3 py-2">
                    <p className="break-all text-muted-foreground">{item.url}</p>
                    <p>{item.message}</p>
                  </div>
                ))}
              </div>
            </Panel>
          ) : null}

          {failedItems.length ? (
            <Panel className="xl:col-span-2">
              <h2 className="mb-3 font-semibold">失败或需人工检查</h2>
              <div className="space-y-2 text-sm">
                {failedItems.map((item) => (
                  <div key={`${item.url}-${item.message}`} className="rounded-md border border-border px-3 py-2">
                    <p className="break-all text-muted-foreground">{item.url}</p>
                    <p>{item.message}</p>
                  </div>
                ))}
              </div>
            </Panel>
          ) : null}
        </div>
      ) : null}
    </>
  );
}
