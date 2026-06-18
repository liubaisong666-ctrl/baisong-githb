"use client";

import { useEffect, useState } from "react";
import { RefreshCcw, UserPlus, UsersRound } from "lucide-react";
import { api, getErrorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PageHeader, Panel } from "@/components/ui/panel";

type User = {
  id: number;
  username: string;
  role: "admin" | "user" | string;
};

export default function UsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("user");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const loadUsers = async () => {
    setMessage("");
    try {
      const res = await api.get<User[]>("/auth/users");
      setUsers(res.data);
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  };

  useEffect(() => {
    loadUsers();
  }, []);

  const createUser = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setMessage("");
    try {
      await api.post("/auth/users", { username, password, role });
      setUsername("");
      setPassword("");
      setRole("user");
      setMessage("账号已创建，对方现在可以登录。");
      await loadUsers();
    } catch (error) {
      setMessage(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <PageHeader title="账号管理" desc="给同事或销售人员创建独立账号，创建后即可用同一个网站地址登录。" />

      {message ? <p className="mb-4 rounded-md border border-border bg-white px-3 py-2 text-sm">{message}</p> : null}

      <div className="grid gap-5 xl:grid-cols-[420px_1fr]">
        <Panel>
          <h2 className="mb-4 flex items-center gap-2 font-semibold">
            <UserPlus size={18} />
            创建登录账号
          </h2>
          <form className="space-y-4" onSubmit={createUser}>
            <label className="block text-sm font-medium">
              账号
              <Input className="mt-1" value={username} onChange={(e) => setUsername(e.target.value)} placeholder="例如 zhangsan" />
            </label>
            <label className="block text-sm font-medium">
              初始密码
              <Input
                className="mt-1"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="至少 6 位"
              />
            </label>
            <label className="block text-sm font-medium">
              角色
              <select
                className="mt-1 h-10 w-full rounded-md border border-border bg-white px-3 text-sm outline-none focus:border-primary"
                value={role}
                onChange={(e) => setRole(e.target.value)}
              >
                <option value="user">普通用户</option>
                <option value="admin">管理员</option>
              </select>
            </label>
            <Button className="w-full" disabled={loading || !username || !password}>
              <UserPlus size={16} />
              {loading ? "创建中..." : "创建账号"}
            </Button>
          </form>
        </Panel>

        <Panel>
          <div className="mb-4 flex items-center justify-between gap-3">
            <h2 className="flex items-center gap-2 font-semibold">
              <UsersRound size={18} />
              已有账号
            </h2>
            <Button variant="secondary" size="sm" onClick={loadUsers}>
              <RefreshCcw size={15} />
              刷新
            </Button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] text-left text-sm">
              <thead className="border-b border-border text-muted-foreground">
                <tr>
                  <th className="py-2 pr-3 font-medium">ID</th>
                  <th className="py-2 pr-3 font-medium">账号</th>
                  <th className="py-2 pr-3 font-medium">角色</th>
                  <th className="py-2 pr-3 font-medium">登录地址</th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => (
                  <tr key={user.id} className="border-b border-border last:border-0">
                    <td className="py-3 pr-3">{user.id}</td>
                    <td className="py-3 pr-3 font-medium">{user.username}</td>
                    <td className="py-3 pr-3">{user.role === "admin" ? "管理员" : "普通用户"}</td>
                    <td className="py-3 pr-3 text-muted-foreground">/login</td>
                  </tr>
                ))}
                {!users.length ? (
                  <tr>
                    <td className="py-6 text-muted-foreground" colSpan={4}>
                      暂无账号或当前账号没有管理权限。
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>
    </>
  );
}
