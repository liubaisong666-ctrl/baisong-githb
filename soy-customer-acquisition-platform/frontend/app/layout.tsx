import type { Metadata } from "next";
import "./globals.css";
import { AppShell } from "@/components/layout/app-shell";

export const metadata: Metadata = {
  title: "SoyMaster AI",
  description: "大豆行业 AI 自动获客销售系统",
  manifest: "/manifest.webmanifest",
  applicationName: "SoyMaster AI",
  appleWebApp: {
    capable: true,
    title: "SoyMaster AI",
    statusBarStyle: "default"
  },
  icons: {
    icon: "/icons/soymaster-icon.svg",
    apple: "/icons/soymaster-icon.svg"
  }
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="zh-CN">
      <body>
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
