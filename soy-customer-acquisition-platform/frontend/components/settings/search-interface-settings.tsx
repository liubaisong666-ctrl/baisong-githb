"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Globe2, Save, Search, Sparkles } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Panel } from "@/components/ui/panel";

type SearchConfig = {
  provider: string;
  api_key: string;
  test_query: string;
  source?: string;
  key_warning?: string;
};

const defaultConfig: SearchConfig = {
  provider: "qianfan",
  api_key: "",
  test_query: "豆腐厂 大豆豆瓣 采购 联系电话"
};

const providers = [
  { label: "百度千帆（推荐）", value: "qianfan" },
  { label: "SerpAPI", value: "serpapi" },
  { label: "Tavily", value: "tavily" },
  { label: "Bing Search API", value: "bing" },
  { label: "Brave Search API", value: "brave" },
  { label: "Exa", value: "exa" }
];

export function SearchInterfaceSettings() {
  const [config, setConfig] = useState<SearchConfig>(defaultConfig);
  const [message, setMessage] = useState("");
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [sampleUrls, setSampleUrls] = useState<string[]>([]);

  useEffect(() => {
    api
      .get("/settings/search")
      .then((res) => {
        setConfig({
          provider: res.data.provider || defaultConfig.provider,
          api_key: res.data.api_key || "",
          test_query: res.data.test_query || defaultConfig.test_query,
          source: res.data.source,
          key_warning: res.data.key_warning
        });
      })
      .catch((err) => setMessage(getErrorMessage(err)));
  }, []);

  const setValue = (key: keyof SearchConfig, value: string) => {
    setConfig((current) => ({ ...current, [key]: value }));
  };

  const save = async (silent = false) => {
    setSaving(true);
    if (!silent) setMessage("");
    try {
      const res = await api.put("/settings/search", config);
      setConfig({
        provider: res.data.provider || config.provider,
        api_key: res.data.api_key || "",
        test_query: res.data.test_query || config.test_query,
        source: res.data.source,
        key_warning: res.data.key_warning
      });
      if (!silent) setMessage(res.data.message || "搜索引擎设置已保存。");
      return true;
    } catch (error) {
      setMessage(getErrorMessage(error));
      return false;
    } finally {
      setSaving(false);
    }
  };

  const testConnection = async () => {
    setTesting(true);
    setSampleUrls([]);
    setMessage("正在测试搜索引擎连接...");
    try {
      const res = await api.post("/settings/search/test", config);
      setSampleUrls(res.data.urls || []);
      setMessage(res.data.message || "搜索引擎连接成功。");
    } catch (error) {
      setMessage(getErrorMessage(error));
    } finally {
      setTesting(false);
    }
  };

  const hasSavedKey = config.api_key.startsWith("已配置：");

  return (
    <Panel className="mb-5 border-primary/30">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Globe2 size={20} />
            搜索引擎设置（眼睛）
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            用于联网搜索客户、公司官网、联系方式、采购信息、B2B网站和百度结果。
          </p>
        </div>
        <span className="rounded-md bg-muted px-3 py-2 text-sm">
          {hasSavedKey ? `已保存搜索Key${config.source ? `（${config.source}）` : ""}` : "未保存搜索Key"}
        </span>
      </div>

      {message ? <p className="mb-4 rounded-md border border-border bg-muted px-3 py-2 text-sm">{message}</p> : null}
      {config.key_warning ? (
        <p className="mb-4 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
          {config.key_warning}
        </p>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Field label="SEARCH_PROVIDER">
          <Select className="h-12 text-base" value={config.provider} onChange={(e) => setValue("provider", e.target.value)}>
            {providers.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </Select>
        </Field>

        <Field label="SEARCH_API_KEY">
          <Input
            className="h-12 text-base"
            value={config.api_key}
            onChange={(e) => setValue("api_key", e.target.value.trim())}
            placeholder="粘贴百度千帆 API Key"
            type="password"
          />
        </Field>

        <Field label="测试搜索词" wide>
          <Input
            className="h-12 text-base"
            value={config.test_query}
            onChange={(e) => setValue("test_query", e.target.value)}
            placeholder="豆腐厂 大豆豆瓣 采购 联系电话"
          />
        </Field>
      </div>

      <div className="mt-4 grid gap-3 md:grid-cols-2">
        <Button onClick={testConnection} disabled={saving || testing}>
          <Search size={16} />
          {testing ? "正在测试..." : "测试搜索连接"}
        </Button>
        <Button variant="secondary" onClick={() => save()} disabled={saving || testing}>
          <Save size={16} />
          {saving ? "正在保存..." : "保存搜索设置"}
        </Button>
      </div>

      {sampleUrls.length ? (
        <div className="mt-4 rounded-md border border-border bg-muted p-3 text-sm">
          <p className="mb-2 flex items-center gap-2 font-medium">
            <CheckCircle2 size={16} />
            搜索连接成功，已解析到网页结果
          </p>
          <div className="space-y-1">
            {sampleUrls.map((url) => (
              <p key={url} className="break-all text-muted-foreground">
                {url}
              </p>
            ))}
          </div>
        </div>
      ) : (
        <div className="mt-4 rounded-md border border-border bg-muted p-3 text-sm text-muted-foreground">
          <p className="mb-1 flex items-center gap-2 font-medium text-foreground">
            <Sparkles size={16} />
            搜索引擎接口负责
          </p>
          <p>联网搜索潜在客户。百度千帆搜索使用 SEARCH_API_KEY；没有 Key 时，自动找客户会明确提示无法联网找客户。</p>
        </div>
      )}
    </Panel>
  );
}

function Field({ label, children, wide }: { label: string; children: React.ReactNode; wide?: boolean }) {
  return (
    <label className={wide ? "block lg:col-span-2" : "block"}>
      <span className="mb-1 block text-sm font-medium">{label}</span>
      {children}
    </label>
  );
}
