"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Alert, Button, Card, Form, Input, Space, Typography } from "antd";
import { createClient } from "@/lib/supabase";
import { clearToken, setToken } from "@/lib/auth";

export default function ProfilePage() {
  const router = useRouter();
  const [loaded, setLoaded] = useState(false);
  const [signedIn, setSignedIn] = useState(false);
  const [email, setEmail] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    (async () => {
      const supabase = createClient();
      const { data } = await supabase.auth.getUser();
      if (data.user) {
        setSignedIn(true);
        setEmail(data.user.email || "");
      }
      setLoaded(true);
    })();
  }, []);

  function done(res: { error: { message: string } | null; data?: { session?: { access_token?: string } | null } }) {
    setBusy(false);
    if (res.error) {
      setError(res.error.message);
      setNotice("");
      return;
    }
    if (res.data?.session?.access_token) setToken(res.data.session.access_token);
  }

  async function updateProfile(values: { display_name?: string }) {
    const supabase = createClient();
    setBusy(true);
    setError("");
    setNotice("");
    const res = await supabase.auth.updateUser({ data: { display_name: values.display_name || "" } });
    done({ error: res.error, data: res.data as { session?: { access_token?: string } | null } });
    if (!res.error) setNotice("Profile updated.");
  }

  async function updateEmail(values: { newEmail: string }) {
    if (!values.newEmail) return;
    const supabase = createClient();
    setBusy(true);
    setError("");
    setNotice("");
    const res = await supabase.auth.updateUser({ email: values.newEmail });
    done({ error: res.error, data: res.data as { session?: { access_token?: string } | null } });
    if (!res.error) setNotice("Email update requested. Check your inbox to confirm it.");
  }

  async function updatePassword(values: { newPassword: string }) {
    if (!values.newPassword) return;
    const supabase = createClient();
    setBusy(true);
    setError("");
    setNotice("");
    const res = await supabase.auth.updateUser({ password: values.newPassword });
    done({ error: res.error, data: res.data as { session?: { access_token?: string } | null } });
    if (!res.error) setNotice("Password updated.");
  }

  async function signOut() {
    if (busy) return;
    setBusy(true);
    try {
      const supabase = createClient();
      await supabase.auth.signOut();
      clearToken();
      router.push("/login");
    } finally {
      setBusy(false);
    }
  }

  if (!loaded) return <div style={{ textAlign: "center", padding: 48 }}>Loading…</div>;
  if (!signedIn)
    return (
      <Typography.Paragraph style={{ textAlign: "center", padding: 48 }}>
        Please <Link href="/login">sign in</Link> to view your profile.
      </Typography.Paragraph>
    );

  return (
    <Space direction="vertical" size="large" style={{ width: "100%", maxWidth: 640, margin: "0 auto", display: "flex" }}>
      <Typography.Title level={4} style={{ margin: 0 }}>
        Profile
      </Typography.Title>

      {error && <Alert type="error" message={error} showIcon />}
      {notice && <Alert type="success" message={notice} showIcon />}

      <Card title="Account">
        <Typography.Paragraph type="secondary" style={{ marginBottom: 16 }}>
          Signed in as <strong>{email || "—"}</strong>
        </Typography.Paragraph>
        <Form layout="vertical" onFinish={updateProfile}>
          <Form.Item label="Display name" name="display_name">
            <Input placeholder="Your name" />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={busy}>
            Save profile
          </Button>
        </Form>
      </Card>

      <Card title="Change email">
        <Form layout="vertical" onFinish={updateEmail}>
          <Form.Item
            label="New email address"
            name="newEmail"
            rules={[{ required: true, message: "Email is required" }, { type: "email", message: "Enter a valid email" }]}
          >
            <Input />
          </Form.Item>
          <Button htmlType="submit" loading={busy}>
            Update email
          </Button>
        </Form>
      </Card>

      <Card title="Change password">
        <Form layout="vertical" onFinish={updatePassword}>
          <Form.Item
            label="New password (min 6 characters)"
            name="newPassword"
            rules={[{ required: true, message: "Password is required" }, { min: 6, message: "At least 6 characters" }]}
          >
            <Input.Password />
          </Form.Item>
          <Button htmlType="submit" loading={busy}>
            Update password
          </Button>
        </Form>
      </Card>

      <div style={{ display: "flex", justifyContent: "flex-end" }}>
        <Button danger type="text" onClick={signOut} loading={busy}>
          Sign out
        </Button>
      </div>
    </Space>
  );
}
