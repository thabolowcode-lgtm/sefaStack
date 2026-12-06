"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Alert, Button, Card, Form, Input, Select, Space, Typography } from "antd";
import { api } from "@/lib/api";
import { useToken } from "@/lib/useToken";

const PROVIDERS = [
  { value: "deepseek", label: "DeepSeek", model: "deepseek-chat" },
  { value: "openai", label: "OpenAI (ChatGPT)", model: "gpt-4o-mini" },
  { value: "anthropic", label: "Anthropic (Claude)", model: "claude-3-5-sonnet-latest" },
];

interface AiSettings {
  provider: string;
  model: string;
  has_key: boolean;
  key_masked: string;
}

export default function SettingsPage() {
  const token = useToken();
  const [form] = Form.useForm();
  const [settings, setSettings] = useState<AiSettings | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    api<AiSettings>("/api/ai-settings", { token })
      .then((s) => {
        setSettings(s);
        form.setFieldsValue({
          provider: s.provider,
          model: s.model || PROVIDERS.find((p) => p.value === s.provider)?.model || "",
        });
      })
      .catch((e) => setError((e as Error).message));
  }, [token, form]);

  async function save(values: { provider: string; model?: string; api_key?: string }) {
    if (!token) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const s = await api<AiSettings>("/api/ai-settings", {
        method: "PUT",
        token,
        body: JSON.stringify({ provider: values.provider, model: values.model || "", api_key: values.api_key || "" }),
      });
      setSettings(s);
      form.setFieldsValue({ api_key: "" });
      setNotice("AI provider saved.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (token === undefined) return null;

  return (
    <Space direction="vertical" size="large" style={{ width: "100%", maxWidth: 640, margin: "0 auto", display: "flex" }}>
      <Typography.Title level={4} style={{ margin: 0 }}>
        sefaAI settings
      </Typography.Title>
      <Typography.Paragraph type="secondary">
        sefaAI wires the Sefa filter and logger into your EA and writes run insights.
        Bring your own API key — it is stored server-side and never returned in full or logged.
      </Typography.Paragraph>

      {!token && (
        <Typography.Paragraph>
          Please <Link href="/login">sign in</Link> to configure sefaAI.
        </Typography.Paragraph>
      )}
      {error && <Alert type="error" message={error} showIcon />}
      {notice && <Alert type="success" message={notice} showIcon />}

      <Card title="AI provider">
        {settings?.has_key && (
          <Typography.Paragraph type="secondary" style={{ marginTop: 0 }}>
            A key is already saved (shown as <code>{settings.key_masked}</code>). Leave the key blank to keep it.
          </Typography.Paragraph>
        )}
        <Form form={form} layout="vertical" onFinish={save} initialValues={{ provider: "deepseek" }}>
          <Form.Item label="Provider" name="provider" rules={[{ required: true, message: "Choose a provider" }]}>
            <Select
              options={PROVIDERS}
              onChange={(value) => {
                const p = PROVIDERS.find((x) => x.value === value);
                if (p) form.setFieldsValue({ model: p.model });
              }}
            />
          </Form.Item>
          <Form.Item label="Model" name="model" extra="Optional — leave blank to use the provider default.">
            <Input placeholder="e.g. deepseek-chat / gpt-4o-mini / claude-3-5-sonnet-latest" />
          </Form.Item>
          <Form.Item label="API key" name="api_key">
            <Input.Password placeholder="sk-…" autoComplete="off" />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={busy}>
            Save
          </Button>
        </Form>
      </Card>
    </Space>
  );
}
