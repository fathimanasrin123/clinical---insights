"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, FileImage, LockKeyhole, ScanLine, UploadCloud, X } from "lucide-react";
import { PageHead } from "@/components/page-head";
import { api } from "@/lib/api";
import { BODY_PARTS, bodyPartLabel } from "@/lib/body-parts";
import type { BodyPart, Study } from "@/lib/types";

const GROUPS = ["Diagnostic models"];

type ModelCapability = {
  body_part: BodyPart;
  display_name: string;
  analysis_available: boolean;
  task: string;
  limitations: string;
};

export default function Upload() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File>();
  const [notes, setNotes] = useState("");
  const [modality, setModality] = useState("CR");
  const [bodyPart, setBodyPart] = useState<BodyPart>("chest");
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [validatedStudy, setValidatedStudy] = useState<Study>();
  const { data: capabilities = [] } = useQuery({
    queryKey: ["model-registry"],
    queryFn: () => api<ModelCapability[]>("/models/registry"),
  });
  const selectedCapability = capabilities.find((item) => item.body_part === bodyPart);
  const supportsAnalysis = selectedCapability?.analysis_available ?? bodyPart === "chest";

  const choose = (next?: File) => {
    setError("");
    setValidatedStudy(undefined);
    if (!next) return;
    if (!["image/jpeg", "image/png", "application/dicom", "application/octet-stream"].includes(next.type)) {
      setError("Choose a JPEG, PNG, or DICOM radiograph.");
      return;
    }
    if (next.size > 15 * 1024 * 1024) {
      setError("The file exceeds 15 MB.");
      return;
    }
    setFile(next);
  };

  const submit = async () => {
    if (!file) return setError("Select a radiograph first.");
    setBusy(true);
    setError("");
    setValidatedStudy(undefined);
    try {
      setProgress(15);
      const study = await api<Study>("/studies", {
        method: "POST",
        body: JSON.stringify({ modality, body_part: bodyPart, notes: notes || null }),
      });
      setProgress(38);
      const form = new FormData();
      form.append("file", file);
      await api(`/studies/${study.id}/images`, { method: "POST", body: form });
      setProgress(70);
      if (supportsAnalysis) {
        await api(`/studies/${study.id}/analyze`, { method: "POST" });
        setProgress(100);
        router.push(`/analysis/${study.id}`);
      } else {
        setProgress(100);
        setValidatedStudy(study);
        setBusy(false);
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The request failed.");
      setBusy(false);
    }
  };

  return (
    <>
      <PageHead
        eyebrow="New study"
        title="Validate and route a radiograph"
        description="Select the anatomical region before uploading a de-identified CR or DX image."
      />
      <div className="grid upload-layout">
        <section className="card">
          <div className="field">
            <label>Body part</label>
            <select className="input" value={bodyPart} onChange={(event) => {
              setBodyPart(event.target.value as BodyPart);
              setValidatedStudy(undefined);
            }}>
              {GROUPS.map((group) => (
                <optgroup key={group} label={group}>
                  {BODY_PARTS.filter((part) => part.group === group).map((part) => (
                    <option key={part.value} value={part.value}>{part.label}</option>
                  ))}
                </optgroup>
              ))}
            </select>
          </div>
          <div style={{ height: 16 }} />
          <div className="field">
            <label>Imaging modality</label>
            <select className="input" value={modality} onChange={(event) => setModality(event.target.value)}>
              <option value="CR">CR — Computed radiography</option>
              <option value="DX">DX — Digital radiography</option>
            </select>
          </div>
          <div style={{ height: 16 }} />
          <input ref={input} hidden type="file" accept=".jpg,.jpeg,.png,.dcm,application/dicom" onChange={(event) => choose(event.target.files?.[0])} />
          <div className="dropzone" onClick={() => input.current?.click()} onDragOver={(event) => event.preventDefault()} onDrop={(event) => {
            event.preventDefault();
            choose(event.dataTransfer.files[0]);
          }}>
            {file ? (
              <>
                <div className="upload-icon"><FileImage /></div>
                <b>{file.name}</b>
                <p>{(file.size / 1024 / 1024).toFixed(2)} MB · selected as {bodyPartLabel(bodyPart)}</p>
                <button className="button secondary" onClick={(event) => {
                  event.stopPropagation();
                  setFile(undefined);
                }}><X size={16} />Remove</button>
              </>
            ) : (
              <>
                <div className="upload-icon"><UploadCloud /></div>
                <b>Drop a radiograph here</b>
                <p>or click to browse · JPEG, PNG, DICOM · up to 15 MB</p>
              </>
            )}
          </div>
          <div style={{ height: 16 }} />
          <div className="field">
            <label>Study notes <span style={{ color: "#82908f", fontWeight: 400 }}>(optional; no patient-identifying information)</span></label>
            <textarea className="input" rows={4} maxLength={2000} value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Projection, laterality, technical note, or educational context…" />
          </div>
          {!supportsAnalysis && (
            <div className="notice" style={{ marginTop: 16 }}>
              {bodyPartLabel(bodyPart)} supports anatomy validation and safe routing. No verified pathology model is configured, so the system will not generate findings or a report.
            </div>
          )}
          {error && <div className="notice error" style={{ marginTop: 16 }}>{error}</div>}
          {validatedStudy && (
            <div className="notice" style={{ marginTop: 16 }}>
              <b><CheckCircle2 size={16} style={{ verticalAlign: "text-bottom" }} /> Anatomy validated</b>
              <div>{validatedStudy.reference_number} was stored as a {bodyPartLabel(validatedStudy.body_part)} study. No diagnostic prediction was generated.</div>
            </div>
          )}
          {busy && (
            <div style={{ marginTop: 18 }}>
              <div className="bar" style={{ height: 8 }}><span style={{ width: `${progress}%` }} /></div>
              <p style={{ color: "var(--muted)" }}>
                {progress < 38 ? "Creating study…" : progress < 70 ? "Validating selected anatomy…" : "Running regional model and Grad-CAM…"}
              </p>
            </div>
          )}
          <button className="button" style={{ width: "100%", marginTop: 18 }} disabled={busy || !file} onClick={submit}>
            <ScanLine size={18} />{busy ? "Processing…" : supportsAnalysis ? "Validate & analyze" : "Validate anatomy"}
          </button>
        </section>
        <aside className="grid">
          <div className="card">
            <div className="card-title"><h3>Before you upload</h3><LockKeyhole size={18} color="var(--teal)" /></div>
            <div className="steps">
              <div className="step"><span className="step-num">1</span><div><b>De-identify</b><small>Remove names, dates of birth, and medical record numbers.</small></div></div>
              <div className="step"><span className="step-num">2</span><div><b>Select the region</b><small>The image and DICOM metadata must match the body part selected above.</small></div></div>
              <div className="step"><span className="step-num">3</span><div><b>Review capability</b><small>Chest produces chest labels. Shoulder, elbow, and wrist produce a binary abnormality signal when the validated MURA checkpoint is installed.</small></div></div>
            </div>
          </div>
          <div className="notice">
            Conventional CR/DX only. CT, MRI, ultrasound, photographs, mammography, and dental images are outside the supported input scope.
          </div>
        </aside>
      </div>
    </>
  );
}
