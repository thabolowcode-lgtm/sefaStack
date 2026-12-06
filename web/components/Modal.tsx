"use client";

import { Modal as AntModal } from "antd";
import type { ReactNode } from "react";

export default function Modal({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
}) {
  return (
    <AntModal open={open} onCancel={onClose} title={title} footer={null} width={560}>
      {children}
    </AntModal>
  );
}
