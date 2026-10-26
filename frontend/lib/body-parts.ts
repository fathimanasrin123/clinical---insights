import type { BodyPart } from "@/lib/types";

export const BODY_PARTS: { value: BodyPart; label: string; group: string }[] = [
  { value: "chest", label: "Chest", group: "Diagnostic models" },
  { value: "shoulder", label: "Shoulder", group: "Diagnostic models" },
  { value: "elbow", label: "Elbow", group: "Diagnostic models" },
  { value: "wrist", label: "Wrist", group: "Diagnostic models" },
];

export const bodyPartLabel = (value: BodyPart) =>
  BODY_PARTS.find((part) => part.value === value)?.label ?? value;
