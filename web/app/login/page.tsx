"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Alert, Button, Form, Input, Typography } from "antd";
import { createClient } from "@/lib/supabase";
import { setToken } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"signup" | "signin">("signin");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);
  const [expired, setExpired] = useState(false);

  useEffect(() => {
    if (typeof window !== "undefined") {
      setExpired(new URLSearchParams(window.location.search).get("expired") === "1");
    }
  }, []);

  async function onFinish(values: { email: string; password: string }) {
    setError("");
    setNotice("");
    setLoading(true);
    const supabase = createClient();
    if (mode === "signin") {
      const { data, error: err } = await supabase.auth.signInWithPassword(values);
      setLoading(false);
      if (err) {
        setError(err.message);
        return;
      }
      if (data.session) {
        setToken(data.session.access_token);
        router.push("/");
      }
    } else {
      const { data, error: err } = await supabase.auth.signUp(values);
      setLoading(false);
      if (err) {
        setError(err.message);
        return;
      }
      if (data.session) {
        setToken(data.session.access_token);
        router.push("/");
      } else {
        setNotice("Account created. Check your email to confirm it, then sign in.");
        setMode("signin");
      }
    }
  }

  return (
    <div style={{ maxWidth: 400, margin: "48px auto" }}>
      <Typography.Title level={3} style={{ marginTop: 0 }}>
        {mode === "signin" ? "Sign in" : "Create your account"}
      </Typography.Title>

      {expired && (
        <Alert
          type="warning"
          showIcon
          message="Your session expired"
          description="You were signed out. Please sign in again to continue."
          style={{ marginBottom: 16 }}
        />
      )}

      <Form layout="vertical" onFinish={onFinish}>
        <Form.Item
          label="Email"
          name="email"
          rules={[{ required: true, message: "Email is required" }, { type: "email", message: "Enter a valid email" }]}
        >
          <Input />
        </Form.Item>
        <Form.Item
          label="Password"
          name="password"
          rules={[{ required: true, message: "Password is required" }, { min: 6, message: "At least 6 characters" }]}
        >
          <Input.Password />
        </Form.Item>
        {error && <Alert type="error" message={error} showIcon style={{ marginBottom: 16 }} />}
        {notice && <Alert type="info" message={notice} showIcon style={{ marginBottom: 16 }} />}
        <Button type="primary" htmlType="submit" loading={loading} block>
          {mode === "signin" ? "Sign in" : "Create account"}
        </Button>
      </Form>
      <Typography.Paragraph style={{ textAlign: "center", marginTop: 16, color: "rgba(0,0,0,0.45)" }}>
        {mode === "signin" ? (
          <>
            No account?{" "}
            <a onClick={() => setMode("signup")}>Create one</a>
          </>
        ) : (
          <>
            Already have an account?{" "}
            <a onClick={() => setMode("signin")}>Sign in</a>
          </>
        )}
      </Typography.Paragraph>
    </div>
  );
}
