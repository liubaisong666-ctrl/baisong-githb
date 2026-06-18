"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { LockKeyhole, LogIn } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Panel } from "@/components/ui/panel";

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("admin123");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setMessage("");
    try {
      await api.post("/auth/login", { username, password });
      router.push("/dashboard");
    } catch (error) {
      setMessage(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="grid min-h-screen place-items-center px-4 py-10">
      <Panel className="w-full max-w-md">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-md bg-primary text-primary-foreground">
            <LockKeyhole size={20} />
          </div>
          <div>
            <h1 className="text-xl font-semibold">SoyMaster AI</h1>
            <p className="text-sm text-muted-foreground">大豆行业 AI 自动获客销售系统</p>
          </div>
        </div>
        <form className="space-y-4" onSubmit={submit}>
          <label className="block text-sm font-medium">
            账号
            <Input className="mt-1" value={username} onChange={(e) => setUsername(e.target.value)} />
          </label>
          <label className="block text-sm font-medium">
            密码
            <Input className="mt-1" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          {message ? <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{message}</p> : null}
          <Button className="w-full" disabled={loading}>
            <LogIn size={17} />
            {loading ? "登录中..." : "登录"}
          </Button>
          <p className="text-center text-xs text-muted-foreground">默认管理员：admin / admin123</p>
        </form>
      </Panel>
    </main>
  );
}
