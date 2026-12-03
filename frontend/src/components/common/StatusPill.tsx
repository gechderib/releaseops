import Badge from "./Badge";

const STATUS_COLORS: Record<string, "slate" | "green" | "yellow" | "red" | "blue"> = {
  open: "yellow",
  investigating: "blue",
  awaiting_approval: "yellow",
  resolved: "green",
  closed: "slate",
  proposed: "yellow",
  approved: "blue",
  rejected: "slate",
  executed: "green",
  failed: "red",
  running: "blue",
  completed: "green",
  low: "green",
  medium: "yellow",
  high: "red",
  critical: "red",
  pending: "slate",
  processing: "blue",
};

export default function StatusPill({ status }: { status: string }) {
  const color = STATUS_COLORS[status] ?? "slate";
  return <Badge color={color}>{status.replace(/_/g, " ")}</Badge>;
}
