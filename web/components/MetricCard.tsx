import { Card, Statistic } from "antd";

export default function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <Card size="small">
      <Statistic title={label} value={value} />
    </Card>
  );
}
