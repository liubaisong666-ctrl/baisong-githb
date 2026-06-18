import axios from "axios";

export const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_BASE_URL || "/api",
  withCredentials: true
});

export function getErrorMessage(error: unknown) {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail || error.response?.data?.message;
    if (detail) return detail;
    if ((error.response?.status || 0) >= 500) {
      return "服务端处理失败。请稍后重试，或先减少提取数量、关闭自动 AI 评分。";
    }
    return error.message;
  }
  return error instanceof Error ? error.message : "操作失败";
}
