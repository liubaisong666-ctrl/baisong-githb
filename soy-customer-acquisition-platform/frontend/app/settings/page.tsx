"use client";

import { useEffect, useState } from "react";
import { Save, ShieldCheck } from "lucide-react";
import { AiInterfaceSettings } from "@/components/settings/ai-interface-settings";
import { SearchInterfaceSettings } from "@/components/settings/search-interface-settings";
import { api, getErrorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { PageHeader, Panel } from "@/components/ui/panel";

type Settings = Record<string, string>;

const defaultSettings: Settings = {
  openai_api_key: "",
  openai_base_url: "https://api.openai.com/v1",
  model_name: "gpt-4o-mini",
  openai_model: "gpt-4o-mini",
  openai_max_tokens: "1200",
  company_intro: "我们长期供应食品级大豆、大豆豆瓣、脱皮豆瓣、豆腐专用豆瓣和40-45蛋白豆瓣。",
  product_intro: "长期供应大豆豆瓣、脱皮豆瓣、豆腐专用豆瓣、40-45蛋白豆瓣和大豆原料，适合豆腐厂、豆制品厂、腐竹厂，可寄样品，可按需求报价。",
  sales_name: "销售经理",
  sales_phone: "",
  shipping_region: "东北、山东、河南等产区",
  product_points: "大豆豆瓣,脱皮豆瓣,豆腐专用豆瓣,40蛋白,45蛋白,食品级大豆,干净无灰尘,杂质少,可寄样,长期稳定供货"
};

export default function SettingsPage() {
  const [settings, setSettings] = useState<Settings>(defaultSettings);
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api
      .get("/settings")
      .then((res) => setSettings({ ...defaultSettings, ...res.data }))
      .catch((err) => setMessage(getErrorMessage(err)));
  }, []);

  const setValue = (key: string, value: string) => {
    setSettings((current) => ({ ...current, [key]: value }));
  };

  const cleanPayload = () => {
    const payload = { ...settings };
    return payload;
  };

  const save = async (silent = false) => {
    setSaving(true);
    if (!silent) setMessage("");
    try {
      await api.put("/settings", { settings: cleanPayload() });
      const res = await api.get("/settings");
      setSettings({ ...defaultSettings, ...res.data });
      if (!silent) setMessage("设置已保存。");
      return true;
    } catch (error) {
      setMessage(getErrorMessage(error));
      return false;
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader
        title="系统设置"
        desc="维护销售资料、AI模型接口和搜索引擎接口。"
      />

      {message ? (
        <p className="mb-4 rounded-md border border-border bg-white px-3 py-2 text-sm">{message}</p>
      ) : null}

      <AiInterfaceSettings />
      <SearchInterfaceSettings />

      <Panel className="mb-5">
        <h2 className="mb-3 flex items-center gap-2 font-semibold">
          <ShieldCheck size={18} />
          销售资料
        </h2>
        <div className="grid gap-4 lg:grid-cols-2">
          <Field label="销售人员名称">
            <Input value={settings.sales_name || ""} onChange={(e) => setValue("sales_name", e.target.value)} />
          </Field>
          <Field label="联系电话">
            <Input value={settings.sales_phone || ""} onChange={(e) => setValue("sales_phone", e.target.value)} placeholder="可以先不填" />
          </Field>
          <Field label="默认发货地区">
            <Input value={settings.shipping_region || ""} onChange={(e) => setValue("shipping_region", e.target.value)} />
          </Field>
          <Field label="产品卖点">
            <Input value={settings.product_points || ""} onChange={(e) => setValue("product_points", e.target.value)} />
          </Field>
          <Field label="公司介绍" wide>
            <Textarea value={settings.company_intro || ""} onChange={(e) => setValue("company_intro", e.target.value)} />
          </Field>
          <Field label="产品介绍" wide>
            <Textarea value={settings.product_intro || ""} onChange={(e) => setValue("product_intro", e.target.value)} />
          </Field>
        </div>
        <div className="mt-4 flex justify-end">
          <Button onClick={() => save()} disabled={saving}>
            <Save size={16} />
            {saving ? "正在保存..." : "保存销售资料"}
          </Button>
        </div>
      </Panel>

      <details className="rounded-lg border border-border bg-white p-4 shadow-sm">
        <summary className="cursor-pointer font-semibold">高级设置（一般不用改）</summary>
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <Field label="Token限制">
            <Input value={settings.openai_max_tokens || ""} onChange={(e) => setValue("openai_max_tokens", e.target.value)} />
          </Field>
        </div>
        <div className="mt-4 flex justify-end">
          <Button variant="secondary" onClick={() => save()} disabled={saving}>
            <Save size={16} />
            {saving ? "正在保存..." : "保存高级设置"}
          </Button>
        </div>
      </details>
    </>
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
