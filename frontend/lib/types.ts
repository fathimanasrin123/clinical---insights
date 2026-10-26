export type Role = "admin" | "doctor" | "student";

export type BodyPart =
  | "chest"
  | "ribs"
  | "shoulder"
  | "clavicle"
  | "humerus"
  | "elbow"
  | "forearm"
  | "wrist"
  | "hand"
  | "finger"
  | "pelvis_hip"
  | "femur"
  | "knee"
  | "lower_leg"
  | "ankle"
  | "foot"
  | "cervical_spine"
  | "thoracic_spine"
  | "lumbar_spine"
  | "skull"
  | "abdomen";

export type User = {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
};

export type Study = {
  id: string;
  reference_number: string;
  modality: string;
  body_part: BodyPart;
  notes?: string;
  status: "uploaded" | "processing" | "completed" | "failed";
  review_status: "pending" | "approved" | "rejected";
  error_message?: string;
  created_at: string;
  updated_at: string;
};

export type Prediction = {
  label: string;
  score: number;
  threshold: number;
  is_positive: boolean;
};

export type DashboardData = {
  totals: {
    uploaded: number;
    completed: number;
    pending: number;
    failed: number;
    requiring_review: number;
  };
  monthly: { month: string; count: number }[];
  modalities: { name: string; value: number }[];
  recent: Study[];
};
