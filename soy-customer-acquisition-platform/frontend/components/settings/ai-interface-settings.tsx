"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, KeyRound, Save, Sparkles, Trash2, Wand2 } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Panel } from "@/components/ui/panel";

type AiConfig = {
  api_key: string;
  base_url: string;
  model_name: string;
};

const defaultConfig: AiConfig = {
  api_key: "",
  base_url: "",
  model_name: ""
};

const commonModels = ["gpt-4o", "gpt-4o-mini", "gpt-4.1", "gpt-4.1-mini", "deepseek-chat", "deepseek-reasoner"];

export function AiInterfaceSettings() {
  const [config, setConfig] = useState<AiConfig>(defaultConfig);
  const [models, setModels] = useState<string[]>([]);
  const [message, setMessage] = useState("");
  const [detecting, setDetecting] = useState(false);
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api
      .get("/settings/ai")
      .then((res) => {
        setConfig({
          api_key: res.data.api_key || "",
          base_url: res.data.base_url || "",
          model_name: res.data.model_name || ""
        });
      })
      .catch((err) => setMessage(getErrorMessage(err)));
  }, []);

  const setValue = (key: keyof AiConfig, value: string) => {
    setConfig((current) => ({ ...current, [key]: value }));
  };

  const save = async (silent = false) => {
    setSaving(true);
    if (!silent) setMessage("");
    try {
      const res = await api.put("/settings/ai", config);
      setConfig({
        api_key: res.data.api_key || "",
        base_url: res.data.base_url || "",
        model_name: res.data.model_name || ""
      });
      if (!silent) setMessage(res.data.message || "AI接口设置已保存。");
      return true;
    } catch (error) {
      setMessage(getErrorMessage(error));
      return false;
    } finally {
      setSaving(false);
    }
  };

  const autoDetect = async () => {
    setDetecting(true);
    setMessage("正在自动检测接口和模型...");
    try {
      const res = await api.post("/settings/ai/auto-detect", config);
      setModels(res.data.models || []);
      setConfig((current) => ({
        ...current,
        base_url: res.data.base_url || current.base_url,
        model_name: res.data.model_name || current.model_name
      }));
      setMessage(res.data.message || "自动检测成功。");
    } catch (error) {
      setModels([]);
      setMessage(getErrorMessage(error));
    } finally {
      setDetecting(false);
    }
  };

  const testConnection = async () => {
    setTesting(true);
    setMessage("正在测试连接...");
    try {
      const res = await api.post("/settings/ai/test", config);
      setMessage(res.data.message || "测试连接成功。");
    } catch (error) {
      setMessage(getErrorMessage(error));
    } finally {
      setTesting(false);
    }
  };

  const hasSavedKey = config.api_key.startsWith("已配置：");
  const modelOptions = models.length ? models : commonModels;

  return (
    <Panel className="mb-5 border-primary/30">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <KeyRound size={20} />
            AI模型设置（大脑）
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            用于客户分析、精准度判断、AI评分、开发信和微信/电话话术。支持 OpenAI-Compatible API。
          </p>
        </div>
        <span className="rounded-md bg-muted px-3 py-2 text-sm">{hasSavedKey ? "已保存API Key" : "未保存API Key"}</span>
      </div>

      {message ? <p className="mb-4 rounded-md border border-border bg-muted px-3 py-2 text-sm">{message}</p> : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Field label="AI_API_KEY">
          <div className="grid gap-2 sm:grid-cols-[1fr_auto]">
            <Input
              className="h-12 text-base"
              value={config.api_key}
              onChange={(e) => setValue("api_key", e.target.value.trim())}
              placeholder="OpenAI、DeepSeek 或第三方中转站的模型 Key"
              type="password"
            />
            <Button type="button" variant="secondary" onClick={() => setValue("api_key", "")}>
              <Trash2 size={16} />
              清空
            </Button>
          </div>
        </Field>

        <Field label="AI_MODEL_NAME">
          {models.length ? (
            <Select className="h-12 text-base" value={config.model_name} onChange={(e) => setValue("model_name", e.target.value)}>
              {modelOptions.map((model) => (
                <option key={model} value={model}>
                  {model}
                </option>
              ))}
            </Select>
          ) : (
            <Input
              className="h-12 text-base"
              value={config.model_name}
              onChange={(e) => setValue("model_name", e.target.value.trim())}
              placeholder="例如 gpt-4o-mini、deepseek-chat"
              list="common-models"
            />
          )}
          <datalist id="common-models">
            {commonModels.map((model) => (
              <option key={model} value={model} />
            ))}
          </datalist>
        </Field>

        <Field label="AI_BASE_URL" wide>
          <Input
            className="h-12 text-base"
            value={config.base_url}
            onChange={(e) => setValue("base_url", e.target.value.trim())}
            placeholder="例如 https://api.openai.com/v1 或中转站 Base URL"
          />
        </Field>
      </div>

      <div className="mt-4 grid gap-3 md:grid-cols-3">
        <Button onClick={autoDetect} disabled={saving || detecting || testing}>
          <Wand2 size={16} />
          {detecting ? "正在检测..." : "自动检测模型"}
        </Button>
        <Button variant="secondary" onClick={testConnection} disabled={saving || detecting || testing}>
          <Sparkles size={16} />
          {testing ? "正在测试..." : "测试AI连接"}
        </Button>
        <Button variant="secondary" onClick={() => save()} disabled={saving || detecting || testing}>
          <Save size={16} />
          {saving ? "正在保存..." : "保存"}
        </Button>
      </div>

      <div className="mt-4 rounded-md border border-border bg-muted p-3 text-sm text-muted-foreground">
        <p className="mb-1 flex items-center gap-2 font-medium text-foreground">
          <CheckCircle2 size={16} />
          AI模型接口负责
        </p>
        <p>分析客户、判断精准度、生成话术、客户评分。搜索客户网页请配置下面的搜索引擎接口。</p>
      </div>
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
