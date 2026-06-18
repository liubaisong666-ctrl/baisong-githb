import React from "react";
import ReactDOM from "react-dom/client";
import { ConfigProvider, message } from "antd";
import zhCN from "antd/locale/zh_CN";
import { QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import dayjs from "dayjs";
import "dayjs/locale/zh-cn";
import App from "./App";
import "./styles.css";

dayjs.locale("zh-cn");

let lastErrorAt = 0;
let lastErrorText = "";

const queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: (error) => {
      const text = error instanceof Error ? error.message : "数据加载失败";
      const now = Date.now();
      if (text === lastErrorText && now - lastErrorAt < 3000) return;
      lastErrorText = text;
      lastErrorAt = now;
      message.error(text);
    }
  })
});

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ConfigProvider locale={zhCN} theme={{ token: { borderRadius: 6, colorPrimary: "#24745b" } }}>
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    </ConfigProvider>
  </React.StrictMode>
);
