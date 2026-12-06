"use client";

import { useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Button, ConfigProvider, Layout, Menu, theme } from "antd";
import {
  FileTextOutlined,
  FundOutlined,
  HomeOutlined,
  MoonOutlined,
  PlaySquareOutlined,
  QuestionCircleOutlined,
  SettingOutlined,
  SunOutlined,
  UploadOutlined,
  UserOutlined,
} from "@ant-design/icons";
import { RunWatcherProvider } from "@/lib/runWatcher";

const { Header, Content, Footer } = Layout;

const MENU = [
  { key: "home", icon: <HomeOutlined />, label: "Home", href: "/" },
  { key: "strategies", icon: <FundOutlined />, label: "Strategies", href: "/projects" },
  { key: "runs", icon: <PlaySquareOutlined />, label: "Runs", href: "/runs" },
  { key: "uploads", icon: <UploadOutlined />, label: "Uploads", href: "/uploads" },
  { key: "reports", icon: <FileTextOutlined />, label: "Reports", href: "/reports" },
  { key: "settings", icon: <SettingOutlined />, label: "Settings", href: "/settings" },
  { key: "howto", icon: <QuestionCircleOutlined />, label: "How to", href: "/setup" },
  { key: "profile", icon: <UserOutlined />, label: "Profile", href: "/profile" },
];

function activeKey(pathname: string): string {
  for (const it of MENU) {
    if (it.href === "/" ? pathname === "/" : pathname === it.href || pathname.startsWith(it.href + "/")) {
      return it.key;
    }
  }
  return "home";
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [dark, setDark] = useState(false);
  const selected = activeKey(pathname || "/");

  return (
    <ConfigProvider
      theme={{
        algorithm: dark ? theme.darkAlgorithm : theme.defaultAlgorithm,
        token: {
          colorPrimary: "#1B7F8E",
          colorLink: "#0F5A68",
          colorWarning: "#F4A300",
          borderRadius: 8,
        },
      }}
    >
      <Layout style={{ minHeight: "100vh" }}>
        <Header
          style={{
            position: "sticky",
            top: 0,
            zIndex: 1000,
            width: "100%",
            display: "flex",
            alignItems: "center",
            gap: 16,
            padding: "0 24px",
            background: dark ? "#141414" : "#ffffff",
            borderBottom: "1px solid rgba(5,5,5,0.06)",
          }}
        >
          <div style={{ fontSize: 18, fontWeight: 700, whiteSpace: "nowrap" }}>
            <span style={{ color: "#0F5A68" }}>Sefa</span>
            <span style={{ color: "#F4A300" }}>Stack</span>
          </div>
          <Menu
            mode="horizontal"
            selectedKeys={[selected]}
            items={MENU.map((m) => ({ key: m.key, icon: m.icon, label: m.label }))}
            onClick={({ key }) => {
              const it = MENU.find((m) => m.key === key);
              if (it) router.push(it.href);
            }}
            style={{ flex: 1, minWidth: 0, borderBottom: "none" }}
          />
          <Button
            type="text"
            icon={dark ? <SunOutlined /> : <MoonOutlined />}
            onClick={() => setDark((d) => !d)}
            aria-label="Toggle theme"
          />
        </Header>
        <Content style={{ padding: 24, maxWidth: 1200, width: "100%", margin: "0 auto" }}>
          <RunWatcherProvider>{children}</RunWatcherProvider>
        </Content>
        <Footer style={{ textAlign: "center", fontSize: 12, color: "rgba(0,0,0,0.45)" }}>
          SefaStack is a research tool, not financial advice. Results are historical.
        </Footer>
      </Layout>
    </ConfigProvider>
  );
}
