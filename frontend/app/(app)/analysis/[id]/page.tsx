"use client";
import { useState } from "react";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Download,
  RotateCcw,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { api, mediaUrl, reportPdfUrl } from "@/lib/api";
import { bodyPartLabel } from "@/lib/body-parts";
import type { Prediction, Study, User } from "@/lib/types";
import { PageHead } from "@/components/page-head";
import { Status } from "@/components/status";
type Report = {
  id: string;
  version: number;
  observations: string;
  specialty: string;
  generated_by_ai: boolean;
  status: string;
};
export default function Analysis() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const [tab, setTab] = useState<"original" | "heatmap" | "overlay">("overlay");
  const [opacity, setOpacity] = useState(65);
  const [zoom, setZoom] = useState(1);
  const [text, setText] = useState("");
  const [comments, setComments] = useState("");
  const { data: me } = useQuery({
    queryKey: ["me"],
    queryFn: () => api<User>("/auth/me"),
  });
  const { data: study, isLoading } = useQuery({
    queryKey: ["study", id],
    queryFn: () => api<Study>(`/studies/${id}`),
  });
  const { data: preds = [] } = useQuery({
    queryKey: ["predictions", id],
    queryFn: () => api<Prediction[]>(`/studies/${id}/predictions`),
    enabled: study?.status === "completed",
  });
  const { data: report } = useQuery({
    queryKey: ["report", id],
    queryFn: () => api<Report>(`/studies/${id}/report`),
    enabled: study?.status === "completed",
  });
  if (report && !text) setText(report.observations);
  const review = useMutation({
    mutationFn: (decision: "approved" | "rejected") =>
      api(`/studies/${id}/reviews`, {
        method: "POST",
        body: JSON.stringify({
          decision,
          comments: comments || null,
          report_text: text,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["study", id] });
      qc.invalidateQueries({ queryKey: ["report", id] });
    },
  });
  if (isLoading) return <div className="skeleton" />;
  if (!study)
    return <div className="notice error">Study could not be loaded.</div>;
  const isChest = study.body_part === "chest";
  const image =
    tab === "original"
      ? mediaUrl(id, "original")
      : tab === "heatmap"
        ? mediaUrl(id, "heatmap")
        : mediaUrl(id, "overlay");
  return (
    <>
      <PageHead
        eyebrow={study.reference_number}
        title="Analysis workspace"
        description={`${bodyPartLabel(study.body_part)} · ${study.modality} radiograph · ${new Date(study.created_at).toLocaleString()}`}
        action={
          <div style={{ display: "flex", gap: 9 }}>
            <Status value={study.status} />
            <Status value={study.review_status} />
          </div>
        }
      />
      {study.error_message && (
        <div className="notice error" style={{ marginBottom: 18 }}>
          {study.error_message}
        </div>
      )}
      {study.status !== "completed" ? (
        <div className="card empty">
          {study.status === "processing"
            ? "Analysis is processing…"
            : isChest
              ? "This study does not yet have a completed analysis."
              : "Anatomy is validated, but regional findings require the validated MURA checkpoint configured on the backend."}
        </div>
      ) : (
        <>
          <div className="viewer">
            <section className="image-panel">
              <div className="viewer-tabs">
                {(["original", "heatmap", "overlay"] as const).map((x) => (
                  <button
                    key={x}
                    className={tab === x ? "active" : ""}
                    onClick={() => setTab(x)}
                  >
                    {x}
                  </button>
                ))}
              </div>
              {tab === "overlay" ? (
                <div
                  style={{
                    position: "absolute",
                    inset: 0,
                    transform: `scale(${zoom})`,
                  }}
                >
                  <img
                    src={mediaUrl(id, "original")}
                    alt="Original radiograph"
                  />
                  <img
                    src={mediaUrl(id, "overlay")}
                    alt="Grad-CAM overlay"
                    style={{
                      position: "absolute",
                      inset: 0,
                      opacity: opacity / 100,
                    }}
                  />
                </div>
              ) : (
                <img
                  src={image}
                  alt={`${tab} radiograph visualization`}
                  style={{ transform: `scale(${zoom})` }}
                />
              )}
              <div
                style={{
                  position: "absolute",
                  bottom: 14,
                  right: 14,
                  display: "flex",
                  gap: 7,
                  zIndex: 2,
                }}
              >
                <a className="button secondary" href={image} download>
                  <Download size={15} />
                </a>
                <button
                  className="button secondary"
                  onClick={() => setZoom(Math.max(0.6, zoom - 0.15))}
                >
                  <ZoomOut size={15} />
                </button>
                <button className="button secondary" onClick={() => setZoom(1)}>
                  <RotateCcw size={15} />
                </button>
                <button
                  className="button secondary"
                  onClick={() => setZoom(Math.min(2.5, zoom + 0.15))}
                >
                  <ZoomIn size={15} />
                </button>
              </div>
            </section>
            <aside className="card">
              <div className="card-title">
                <h3>Model signals</h3>
                <span className="eyebrow">
                  {preds.filter((p) => p.is_positive).length} flagged
                </span>
              </div>
              <div style={{ maxHeight: 430, overflow: "auto" }}>
                {preds.map((p) => (
                  <div className="prediction" key={p.label}>
                    <div className="prediction-head">
                      <b className={p.is_positive ? "finding" : ""}>
                        {p.label}
                      </b>
                      <span>{(p.score * 100).toFixed(1)}%</span>
                    </div>
                    <div className="bar">
                      <span
                        style={{
                          width: `${Math.min(100, p.score * 100)}%`,
                          background: p.is_positive ? "#bd4857" : "#77aaa5",
                        }}
                      />
                    </div>
                    <small style={{ color: "var(--muted)" }}>
                      Operating threshold {(p.threshold * 100).toFixed(1)}%
                    </small>
                  </div>
                ))}
              </div>
              {tab === "overlay" && (
                <div className="field" style={{ marginTop: 17 }}>
                  <label>Overlay opacity · {opacity}%</label>
                  <input
                    className="range"
                    type="range"
                    min="10"
                    max="100"
                    value={opacity}
                    onChange={(e) => setOpacity(+e.target.value)}
                  />
                </div>
              )}
            </aside>
          </div>
          <div className="grid columns">
            <section className="card report-box">
              <div className="card-title">
                <h3>Preliminary report</h3>
                {report && (
                  <a className="button secondary" href={reportPdfUrl(id)}>
                    <Download size={16} />
                    PDF
                  </a>
                )}
              </div>
              <div className="notice" style={{ marginBottom: 16 }}>
                <b>
                  AI-Generated Preliminary Report – Not a Confirmed Diagnosis
                </b>
              </div>
              {me?.role === "doctor" ? (
                <textarea
                  className="input"
                  rows={7}
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                />
              ) : (
                <p>{report?.observations}</p>
              )}
              <h4>Suggested specialty</h4>
              <p>{report?.specialty}</p>
            </section>
            <aside className="card">
              <div className="card-title">
                <h3>Clinical safeguards</h3>
                <CheckCircle2 size={18} color="var(--teal)" />
              </div>
              <p>
                Grad-CAM shows regions that influenced the selected model
                output. It is not a validated lesion boundary.
              </p>
              <p style={{ color: "var(--muted)" }}>
                Model: {isChest ? "TorchXRayVision DenseNet121" : "MURA DenseNet169 abnormality adapter"}
                <br />
                Weights: {isChest ? "densenet121-res224-all" : "locally trained and validated checkpoint"}
                <br />
                Input: {isChest ? "224 × 224 grayscale" : "320 × 320 ImageNet-normalized RGB"}
              </p>
              {!isChest && (
                <p className="notice">
                  This model emits one abnormality signal. It does not determine
                  whether the cause is fracture, hardware, degenerative change,
                  lesion, or subluxation.
                </p>
              )}
              {me?.role === "doctor" && (
                <>
                  <div className="field">
                    <label>Clinical comments</label>
                    <textarea
                      className="input"
                      rows={3}
                      value={comments}
                      onChange={(e) => setComments(e.target.value)}
                      placeholder="Add review rationale…"
                    />
                  </div>
                  <div style={{ display: "flex", gap: 9, marginTop: 14 }}>
                    <button
                      className="button"
                      disabled={review.isPending}
                      onClick={() => review.mutate("approved")}
                    >
                      Approve
                    </button>
                    <button
                      className="button danger"
                      disabled={review.isPending}
                      onClick={() => review.mutate("rejected")}
                    >
                      Reject
                    </button>
                  </div>
                  {review.isError && (
                    <p className="finding">{review.error.message}</p>
                  )}
                </>
              )}
            </aside>
          </div>
        </>
      )}
    </>
  );
}
