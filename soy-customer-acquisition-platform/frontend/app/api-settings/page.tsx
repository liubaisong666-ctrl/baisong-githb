import { AiInterfaceSettings } from "@/components/settings/ai-interface-settings";
import { SearchInterfaceSettings } from "@/components/settings/search-interface-settings";
import { PageHeader } from "@/components/ui/panel";

export default function ApiSettingsPage() {
  return (
    <>
      <PageHeader
        title="接口设置"
        desc="AI模型是大脑，搜索引擎是眼睛；两个接口分开配置。"
      />
      <AiInterfaceSettings />
      <SearchInterfaceSettings />
    </>
  );
}
