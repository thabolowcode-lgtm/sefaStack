"use client";

import { Button, Form, Input, Select } from "antd";
import { SYMBOLS, TIMEFRAMES } from "@/lib/trading";

export interface ProjectFormValues {
  name: string;
  description: string;
  symbol: string;
  timeframe: string;
}

export default function ProjectForm({
  initial,
  submitLabel,
  busy,
  onSubmit,
}: {
  initial?: ProjectFormValues;
  submitLabel: string;
  busy?: boolean;
  onSubmit: (values: ProjectFormValues) => void;
}) {
  const [form] = Form.useForm();

  return (
    <Form
      form={form}
      layout="vertical"
      initialValues={{
        name: initial?.name ?? "",
        description: initial?.description ?? "",
        symbol: initial?.symbol ?? SYMBOLS[0],
        timeframe: initial?.timeframe ?? "H1",
      }}
      onFinish={(values) => onSubmit(values)}
    >
      <Form.Item label="Name" name="name" rules={[{ required: true, message: "Name is required" }]}>
        <Input autoFocus />
      </Form.Item>
      <Form.Item label="Description (optional)" name="description">
        <Input.TextArea rows={3} placeholder="What is this strategy about?" />
      </Form.Item>
      <Form.Item label="Symbol" name="symbol">
        <Select options={SYMBOLS.map((s) => ({ value: s, label: s }))} />
      </Form.Item>
      <Form.Item label="Timeframe" name="timeframe">
        <Select options={TIMEFRAMES.map((t) => ({ value: t, label: t }))} />
      </Form.Item>
      <Button type="primary" htmlType="submit" loading={busy} block>
        {submitLabel}
      </Button>
    </Form>
  );
}
