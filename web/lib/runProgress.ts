// Map a run status to an antd Progress value. The pipeline does not emit a
// numeric percentage, so we show the stage with an animated "active" bar for
// in-flight stages. This is a stage indicator, not a measured completion %.

export type RunProgressStatus = "success" | "exception" | "normal" | "active";

export function isActiveRun(status: string): boolean {
  return status === "queued" || status === "training" || status === "reporting";
}

export function runProgress(status: string): { percent: number; status: RunProgressStatus } {
  switch (status) {
    case "queued":
      return { percent: 12, status: "normal" };
    case "training":
      return { percent: 60, status: "active" };
    case "reporting":
      return { percent: 92, status: "active" };
    case "ready":
      return { percent: 100, status: "success" };
    case "failed":
    case "contaminated":
      return { percent: 100, status: "exception" };
    default:
      return { percent: 0, status: "normal" };
  }
}
