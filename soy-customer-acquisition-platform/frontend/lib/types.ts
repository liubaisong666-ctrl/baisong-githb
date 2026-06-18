export type Lead = {
  id: number;
  company_name: string;
  contact_name?: string | null;
  phone?: string | null;
  wechat?: string | null;
  email?: string | null;
  province?: string | null;
  city?: string | null;
  address?: string | null;
  website?: string | null;
  business_scope?: string | null;
  customer_type?: string | null;
  lead_source: string;
  source_url?: string | null;
  raw_text?: string | null;
  status: string;
  score?: number | null;
  tier?: string | null;
  industry_match?: boolean | null;
  purchase_probability?: string | null;
  company_authenticity?: string | null;
  contact_completeness?: string | null;
  ai_reason?: string | null;
  recommended_next_action?: string | null;
  last_follow_up_at?: string | null;
  created_at: string;
  updated_at: string;
};

export type FollowUp = {
  id: number;
  lead_id: number;
  follow_up_type: string;
  content: string;
  result?: string | null;
  next_action?: string | null;
  next_follow_up_date?: string | null;
  created_at: string;
};

export type AiScript = {
  id: number;
  lead_id: number;
  scenario: string;
  wechat_script?: string | null;
  phone_script?: string | null;
  sms_script?: string | null;
  email_subject?: string | null;
  email_body?: string | null;
  follow_up_script?: string | null;
  created_at: string;
};

