import { z } from "zod";

export const leadSchema = z.object({
  company_name: z.string().min(1, "请输入企业名称"),
  contact_name: z.string().optional(),
  phone: z.string().optional(),
  wechat: z.string().optional(),
  email: z.string().optional(),
  province: z.string().optional(),
  city: z.string().optional(),
  address: z.string().optional(),
  website: z.string().optional(),
  business_scope: z.string().optional(),
  customer_type: z.string().optional(),
  status: z.string().default("new")
});

export type LeadForm = z.infer<typeof leadSchema>;

