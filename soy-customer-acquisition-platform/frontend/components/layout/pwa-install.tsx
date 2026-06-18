"use client";

import { useEffect, useState } from "react";
import { Download, Smartphone, X } from "lucide-react";
import { Button } from "@/components/ui/button";

type BeforeInstallPromptEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
};

export function PwaInstall() {
  const [promptEvent, setPromptEvent] = useState<BeforeInstallPromptEvent | null>(null);
  const [dismissed, setDismissed] = useState(false);
  const [isIos, setIsIos] = useState(false);
  const [isStandalone, setIsStandalone] = useState(false);

  useEffect(() => {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }

    const standalone =
      window.matchMedia("(display-mode: standalone)").matches ||
      Boolean((navigator as Navigator & { standalone?: boolean }).standalone);
    setIsStandalone(standalone);
    setIsIos(/iphone|ipad|ipod/i.test(window.navigator.userAgent));

    const handler = (event: Event) => {
      event.preventDefault();
      setPromptEvent(event as BeforeInstallPromptEvent);
    };
    window.addEventListener("beforeinstallprompt", handler);
    return () => window.removeEventListener("beforeinstallprompt", handler);
  }, []);

  const install = async () => {
    if (!promptEvent) return;
    await promptEvent.prompt();
    const choice = await promptEvent.userChoice;
    if (choice.outcome === "accepted") {
      setPromptEvent(null);
      setDismissed(true);
    }
  };

  if (dismissed || isStandalone || (!promptEvent && !isIos)) return null;

  return (
    <div className="fixed bottom-3 left-3 right-3 z-40 rounded-md border border-border bg-white p-3 shadow-lg lg:left-auto lg:w-[360px]">
      <div className="flex items-start gap-3">
        <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground">
          <Smartphone size={18} />
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold">安装 SoyMaster 到手机</p>
          <p className="mt-1 text-xs text-muted-foreground">
            {promptEvent ? "安装后可以从手机桌面直接打开。" : "iPhone 请点 Safari 分享按钮，再选择添加到主屏幕。"}
          </p>
          {promptEvent ? (
            <Button className="mt-3 h-9" size="sm" onClick={install}>
              <Download size={15} />
              安装
            </Button>
          ) : null}
        </div>
        <button className="rounded-md p-1 text-muted-foreground hover:bg-muted" onClick={() => setDismissed(true)} aria-label="关闭">
          <X size={17} />
        </button>
      </div>
    </div>
  );
}
