"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  FileUp,
  Globe2,
  KeyRound,
  MessageCircle,
  MessageSquareText,
  Radar,
  Settings,
  Sprout,
  UserCog,
  Users
} from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { PwaInstall } from "@/components/layout/pwa-install";
import { cn } from "@/lib/utils";

const nav = [
  { href: "/dashboard", label: "老板驾驶舱", icon: BarChart3 },
  { href: "/discovery", label: "自动找客户", icon: Radar },
  { href: "/wechat", label: "微信跟进", icon: MessageCircle },
  { href: "/leads", label: "客户管理", icon: Users },
  { href: "/import", label: "导入客户", icon: FileUp },
  { href: "/scrape", label: "公开网页采集", icon: Globe2 },
  { href: "/scripts", label: "AI 话术", icon: MessageSquareText },
  { href: "/api-settings", label: "接口设置", icon: KeyRound },
  { href: "/users", label: "账号管理", icon: UserCog },
  { href: "/settings", label: "系统设置", icon: Settings }
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();

  const logout = async () => {
    await api.post("/auth/logout");
    router.push("/login");
  };

  if (pathname === "/login") return <>{children}</>;

  return (
    <div className="min-h-screen bg-background">
      <aside className="fixed left-0 top-0 hidden h-screen w-64 border-r border-border bg-white p-4 lg:block">
        <Link href="/dashboard" className="mb-8 flex items-center gap-2 text-lg font-semibold">
          <span className="flex h-9 w-9 items-center justify-center rounded-md bg-primary text-primary-foreground">
            <Sprout size={19} />
          </span>
          SoyMaster AI
        </Link>
        <nav className="space-y-1">
          {nav.map((item) => {
            const active = pathname.startsWith(item.href);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex h-10 items-center gap-2 rounded-md px-3 text-sm font-medium",
                  active ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:bg-muted hover:text-foreground"
                )}
              >
                <Icon size={17} />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <Button variant="secondary" className="absolute bottom-4 left-4 right-4" onClick={logout}>
          退出登录
        </Button>
      </aside>

      <header className="sticky top-0 z-20 border-b border-border bg-white/95 px-3 py-3 lg:hidden">
        <div className="flex items-center justify-between">
          <Link href="/dashboard" className="flex items-center gap-2 font-semibold">
            <Sprout size={20} />
            SoyMaster AI
          </Link>
          <Button variant="secondary" size="sm" onClick={logout}>
            退出
          </Button>
        </div>
        <nav className="no-scrollbar mt-3 flex gap-2 overflow-x-auto pb-1">
          {nav.map((item) => {
            const active = pathname.startsWith(item.href);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex shrink-0 items-center gap-1 rounded-md border px-3 py-2 text-sm",
                  active ? "border-primary bg-primary text-primary-foreground" : "border-border bg-white text-foreground"
                )}
              >
                <Icon size={15} />
                {item.label}
              </Link>
            );
          })}
        </nav>
      </header>

      <main className="px-3 py-5 lg:ml-64 lg:px-8">{children}</main>
      <PwaInstall />
    </div>
  );
}
