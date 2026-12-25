import React, { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Flag,
  ImagePlus,
  Save,
  Send,
  Trash2,
  Upload,
} from "lucide-react";
import { api } from "../api/endpoints";
import { fetchAuthorizedBlobUrl } from "../api/client";
import { useToast } from "../context/ToastContext";
import { LoadingScreen } from "../components/ui/LoadingScreen";
import type { AnswerImageMeta, ExamQuestion, ExamSession } from "../types";
import { formatDuration } from "../utils/cn";

interface LocalDraft {
  selected_option_id?: number | null;
  selected_option_label: string;
  selected_option_text?: string;
  typed_answer: string;
  ocr_verified_text: string;
  ocr_confirmed?: boolean;
  is_flagged: boolean;
}

const slotKeyOf = (q: ExamQuestion): number => q.test_question_id ?? q.id;

export const ExamInterfacePage: React.FC = () => {
  const { testId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const numericTestId = Number(testId);
  const storageKey = `ai_examprep_draft_${numericTestId}`;

  const [session, setSession] = useState<ExamSession | null>(null);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [drafts, setDrafts] = useState<Record<number, LocalDraft>>({});
  const [imagesByQ, setImagesByQ] = useState<Record<number, AnswerImageMeta[]>>({});
  const [previewUrls, setPreviewUrls] = useState<Record<number, string>>({});
  const [saving, setSaving] = useState(false);
  const [lastSaved, setLastSaved] = useState<string>("");
  const [uploading, setUploading] = useState(false);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Load test session & merge any offline localStorage draft
  useEffect(() => {
    let mounted = true;
    api
      .getTestSession(numericTestId)
      .then((data) => {
        if (!mounted) return;
        if (data.status === "evaluated") {
          navigate(`/results/${numericTestId}`, { replace: true });
          return;
        }
        setSession(data);

        let localBackup: Record<number, LocalDraft> = {};
        try {
          const raw = localStorage.getItem(storageKey);
          if (raw) localBackup = JSON.parse(raw);
        } catch {
          // ignore corrupted storage
        }

        const initialDrafts: Record<number, LocalDraft> = {};
        const initialImgs: Record<number, AnswerImageMeta[]> = {};
        data.questions.forEach((q) => {
          const sk = slotKeyOf(q);
          const srv = q.saved_answer;
          const loc = localBackup[sk];
          const latestImg = srv?.images?.[srv.images.length - 1];
          const isConfirmed = Boolean(srv?.ocr_verified_text || loc?.ocr_confirmed);
          initialDrafts[sk] = {
            selected_option_label: loc?.selected_option_label || srv?.selected_option_label || "",
            typed_answer: loc?.typed_answer ?? srv?.typed_answer ?? "",
            // Pre-fill editable preview from extracted text when not yet confirmed
            ocr_verified_text: loc?.ocr_verified_text ?? srv?.ocr_verified_text ?? latestImg?.ocr_extracted_text ?? "",
            ocr_confirmed: isConfirmed,
            is_flagged: loc?.is_flagged ?? srv?.is_flagged_for_review ?? false,
          };
          initialImgs[sk] = srv?.images || [];
        });
        setDrafts(initialDrafts);
        setImagesByQ(initialImgs);
      })
      .catch((err) => {
        toast.push(err.message || "Unable to load test.", "error");
        navigate("/practice-tests");
      });
    return () => {
      mounted = false;
    };
  }, [numericTestId]);

  // Persist drafts locally so refreshes or temporary offline drops never lose answers
  useEffect(() => {
    if (Object.keys(drafts).length > 0) {
      try {
        localStorage.setItem(storageKey, JSON.stringify(drafts));
      } catch {
        // ignore quota errors
      }
    }
  }, [drafts, storageKey]);

  // Load authenticated blob previews for private answer images
  useEffect(() => {
    Object.values(imagesByQ)
      .flat()
      .forEach((img) => {
        if (!previewUrls[img.id] && img.mime_type.startsWith("image/")) {
          fetchAuthorizedBlobUrl(img.preview_url)
            .then((url) => setPreviewUrls((p) => ({ ...p, [img.id]: url })))
            .catch(() => {});
        }
      });
  }, [imagesByQ]);

  // Timer tick
  useEffect(() => {
    if (!session) return;
    const t = setInterval(() => setElapsedSec((e) => e + 1), 1000);
    return () => clearInterval(t);
  }, [session]);

  const saveQuestion = useCallback(
    async (q: ExamQuestion, draftOverride?: LocalDraft, silent = true) => {
      const sk = slotKeyOf(q);
      const d = draftOverride || drafts[sk];
      if (!d) return;
      setSaving(true);
      try {
        await api.saveAnswer(numericTestId, {
          question_id: q.id,
          test_question_id: q.test_question_id,
          answer_mode:
            q.question_type === "mcq"
              ? "mcq"
              : (imagesByQ[sk]?.length || 0) > 0
              ? d.typed_answer
                ? "hybrid"
                : "handwritten"
              : "typed",
          selected_option_id: d.selected_option_id ?? null,
          selected_option_label: d.selected_option_label || null,
          selected_option_text: d.selected_option_text || null,
          typed_answer: d.typed_answer || null,
          // Only send ocr_verified_text to evaluation once student explicitly clicked Confirm OCR Text
          ocr_verified_text: d.ocr_confirmed ? d.ocr_verified_text || null : null,
          is_flagged_for_review: d.is_flagged,
        });
        setLastSaved(new Date().toLocaleTimeString());
        if (!silent) toast.push("Answer saved securely.", "success");
      } catch {
        if (!silent) toast.push("Saved locally — will sync when online.", "info");
      } finally {
        setSaving(false);
      }
    },
    [drafts, imagesByQ, numericTestId, toast]
  );

  // Debounced autosave every 1.2s when student edits
  const activeQ = session?.questions[currentIdx];
  const activeSlotKey = activeQ ? slotKeyOf(activeQ) : -1;
  useEffect(() => {
    if (!activeQ) return;
    const timer = setTimeout(() => {
      saveQuestion(activeQ, undefined, true);
    }, 1200);
    return () => clearTimeout(timer);
  }, [activeSlotKey, drafts[activeSlotKey]?.typed_answer, drafts[activeSlotKey]?.ocr_verified_text]);

  if (!session || !activeQ) {
    return <LoadingScreen message="Loading examination paper..." />;
  }

  const draft = drafts[activeSlotKey] || {
    selected_option_label: "",
    typed_answer: "",
    ocr_verified_text: "",
    is_flagged: false,
  };
  const qImages = imagesByQ[activeSlotKey] || [];

  const updateDraft = (patch: Partial<LocalDraft>, autoSaveNow = false) => {
    const next: LocalDraft = { ...draft, ...patch };
    setDrafts((prev) => ({ ...prev, [activeSlotKey]: next }));
    if (autoSaveNow) {
      saveQuestion(activeQ, next, true);
    }
  };

  const handleUpload = async (file: File | undefined) => {
    if (!file) return;
    setUploading(true);
    try {
      const meta = await api.uploadHandwritten(numericTestId, activeQ.id, file, activeQ.test_question_id);
      setImagesByQ((prev) => ({ ...prev, [activeSlotKey]: [...(prev[activeSlotKey] || []), meta] }));
      // Populate editable textarea as UNCONFIRMED draft — student must click Confirm OCR Text!
      if (meta.ocr_extracted_text) {
        updateDraft({ ocr_verified_text: meta.ocr_extracted_text, ocr_confirmed: false });
      }
      toast.push(meta.message || "Handwritten sheet uploaded & preprocessed.", meta.ocr_status === "processed" ? "success" : "info");
    } catch (err: any) {
      toast.push(err.message || "Upload failed.", "error");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleDeleteImage = async (imgId: number) => {
    try {
      await api.deleteAnswerImage(imgId);
      setImagesByQ((prev) => ({
        ...prev,
        [activeSlotKey]: (prev[activeSlotKey] || []).filter((i) => i.id !== imgId),
      }));
      toast.push("Uploaded sheet removed.", "info");
    } catch (err: any) {
      toast.push(err.message || "Could not remove image.", "error");
    }
  };

  const handleVerifyOcrSave = async (imgId: number) => {
    try {
      await api.verifyOcr(imgId, draft.ocr_verified_text);
      updateDraft({ ocr_confirmed: true }, true);
      setImagesByQ((prev) => ({
        ...prev,
        [activeSlotKey]: (prev[activeSlotKey] || []).map((i) =>
          i.id === imgId ? { ...i, ocr_status: "edited" } : i
        ),
      }));
      toast.push("Confirmed OCR text saved — ready for strict marking-scheme evaluation.", "success");
    } catch (err: any) {
      toast.push(err.message || "Could not save OCR text.", "error");
    }
  };

  const handleFinalSubmit = async () => {
    setSubmitting(true);
    try {
      // Atomically send ALL question instance drafts so quick navigation can never drop an answer
      const allAnswersPayload = session.questions.map((q) => {
        const sk = slotKeyOf(q);
        const d = drafts[sk] || {
          selected_option_id: null,
          selected_option_label: "",
          selected_option_text: "",
          typed_answer: "",
          ocr_verified_text: "",
          is_flagged: false,
        };
        return {
          question_id: q.id,
          test_question_id: q.test_question_id,
          answer_mode:
            q.question_type === "mcq"
              ? "mcq"
              : (imagesByQ[sk]?.length || 0) > 0
              ? d.typed_answer
                ? "hybrid"
                : "handwritten"
              : "typed",
          selected_option_id: d.selected_option_id ?? null,
          selected_option_label: d.selected_option_label || null,
          selected_option_text: d.selected_option_text || null,
          typed_answer: d.typed_answer || null,
          // Only send ocr_verified_text to evaluation once student explicitly clicked Confirm OCR Text
          ocr_verified_text: d.ocr_confirmed ? d.ocr_verified_text || null : null,
          is_flagged_for_review: d.is_flagged,
        };
      });
      await api.submitTest(numericTestId, elapsedSec, allAnswersPayload);
      localStorage.removeItem(storageKey);
      toast.push("Examination submitted and evaluated!", "success");
      navigate(`/results/${numericTestId}`);
    } catch (err: any) {
      toast.push(err.message || "Submission failed.", "error");
    } finally {
      setSubmitting(false);
    }
  };

  const remainingSec =
    session.is_timed && session.duration_seconds
      ? Math.max(0, session.duration_seconds - elapsedSec)
      : null;

  const isAnswered = (q: ExamQuestion) => {
    const sk = slotKeyOf(q);
    const d = drafts[sk];
    if (!d) return false;
    return q.question_type === "mcq"
      ? Boolean(d.selected_option_label)
      : Boolean(d.typed_answer.trim() || d.ocr_verified_text.trim() || (imagesByQ[sk]?.length || 0) > 0);
  };

  const answeredCount = session.questions.filter(isAnswered).length;

  return (
    <div className="min-h-screen flex flex-col bg-navy-950">
      {/* Calm, distraction-free Exam Header */}
      <header className="sticky top-0 z-30 border-b border-white/10 bg-navy-950/90 backdrop-blur-xl px-4 sm:px-6 py-3 flex items-center justify-between gap-4">
        <div className="min-w-0">
          <h1 className="font-display font-semibold text-white text-base sm:text-lg truncate">
            {session.title}
          </h1>
          <p className="text-xs text-slate-400">
            {session.subject_name} · Total {session.total_marks} Marks · {answeredCount}/{session.questions.length} Answered
            {lastSaved && <span className="ml-2 text-emerald-400">· Saved {lastSaved}</span>}
          </p>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <div
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs sm:text-sm font-mono font-semibold ${
              remainingSec !== null && remainingSec < 120
                ? "bg-orange-500/20 border-orange-500/40 text-orange-300"
                : "bg-white/5 border-white/10 text-electric-400"
            }`}
          >
            <Clock className="w-4 h-4" />
            {remainingSec !== null ? formatDuration(remainingSec) : formatDuration(elapsedSec)}
          </div>
          <button onClick={() => setConfirmOpen(true)} className="btn-primary text-xs sm:text-sm py-2 px-4">
            <Send className="w-4 h-4" />
            Submit
          </button>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Question Area */}
        <section className="lg:col-span-9 space-y-5">
          <div className="glass-card p-6 sm:p-8 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-white/10">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="px-2.5 py-1 rounded-lg bg-electric-500/20 text-electric-300 font-semibold">
                  Question {currentIdx + 1} of {session.questions.length}
                </span>
                <span className="px-2.5 py-1 rounded-lg bg-white/5 text-slate-300 font-medium">
                  {activeQ.marks} {activeQ.marks === 1 ? "Mark" : "Marks"}
                </span>
                <span className="px-2.5 py-1 rounded-lg bg-purple-500/15 text-purple-300 capitalize">
                  {activeQ.question_type.replace("_", " ")}
                </span>
                {activeQ.is_demo && (
                  <span className="px-2 py-0.5 rounded bg-amber-500/15 border border-amber-400/30 text-amber-300 font-mono text-[10px]">
                    [DEMO]
                  </span>
                )}
              </div>

              <button
                onClick={() => updateDraft({ is_flagged: !draft.is_flagged }, true)}
                className={`inline-flex items-center gap-1.5 text-xs px-3 py-1 rounded-lg border transition ${
                  draft.is_flagged
                    ? "bg-amber-500/20 border-amber-400/40 text-amber-300"
                    : "bg-white/5 border-white/10 text-slate-400 hover:text-white"
                }`}
              >
                <Flag className="w-3.5 h-3.5" />
                {draft.is_flagged ? "Flagged" : "Flag"}
              </button>
            </div>

            {activeQ.case_passage && (
              <div className="rounded-xl bg-navy-950/70 border border-white/10 p-4 text-sm text-slate-300 leading-relaxed">
                <p className="text-[11px] uppercase tracking-wider text-electric-400 font-semibold mb-1.5">
                  Case Study Passage
                </p>
                {activeQ.case_passage}
              </div>
            )}

            <p className="text-base sm:text-lg text-white leading-relaxed font-medium">
              {activeQ.question_text}
            </p>
            <p className="text-xs text-slate-400">
              Chapter: {activeQ.chapter_name}
              {activeQ.academic_year && ` · Reference Year: ${activeQ.academic_year}`}
            </p>

            {/* MCQ Options */}
            {activeQ.question_type === "mcq" ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
                {activeQ.options.map((opt) => {
                  const selected = draft.selected_option_label === opt.option_label;
                  return (
                    <button
                      key={opt.option_label}
                      type="button"
                      onClick={() =>
                        updateDraft(
                          {
                            selected_option_id: opt.id ?? null,
                            selected_option_label: opt.option_label,
                            selected_option_text: opt.option_text,
                          },
                          true
                        )
                      }
                      className={`text-left p-4 rounded-2xl border transition-all flex items-start gap-3 ${
                        selected
                          ? "bg-electric-500/20 border-electric-400 text-white shadow-glow"
                          : "bg-white/5 border-white/10 text-slate-300 hover:border-white/25 hover:bg-white/[0.07]"
                      }`}
                    >
                      <span
                        className={`w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold shrink-0 ${
                          selected ? "bg-electric-500 text-white" : "bg-white/10 text-slate-300"
                        }`}
                      >
                        {opt.option_label}
                      </span>
                      <span className="text-sm leading-snug pt-0.5">{opt.option_text}</span>
                    </button>
                  );
                })}
              </div>
            ) : (
              /* Descriptive / Short / Numerical / Case-based */
              <div className="space-y-5 pt-2">
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-2">
                    Your Typed Answer (Maximum {activeQ.marks} marks)
                  </label>
                  <textarea
                    rows={6}
                    value={draft.typed_answer}
                    onChange={(e) => updateDraft({ typed_answer: e.target.value })}
                    placeholder="Write a structured, step-by-step answer covering every scientific point required by the marking scheme..."
                    className="input-futuristic text-sm leading-relaxed resize-y"
                  />
                </div>

                {/* Upload Handwritten Answer */}
                <div className="rounded-2xl border border-dashed border-electric-400/35 bg-navy-950/50 p-5 space-y-4">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div>
                      <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                        <ImagePlus className="w-4 h-4 text-electric-400" />
                        Upload Handwritten Answer
                      </h3>
                      <p className="text-xs text-slate-400 mt-0.5">
                        Supports JPG, JPEG, PNG, or PDF (max 10 MB). Enhanced via OpenCV preprocessing before OCR.
                      </p>
                    </div>
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept=".jpg,.jpeg,.png,.pdf"
                      className="hidden"
                      onChange={(e) => handleUpload(e.target.files?.[0])}
                    />
                    <button
                      type="button"
                      disabled={uploading}
                      onClick={() => fileInputRef.current?.click()}
                      className="btn-secondary text-xs py-2 px-4 shrink-0"
                    >
                      <Upload className="w-3.5 h-3.5" />
                      {uploading ? "Processing..." : qImages.length > 0 ? "Replace / Add Sheet" : "Upload Handwritten Answer"}
                    </button>
                  </div>

                  {qImages.length > 0 && (
                    <div className="space-y-4">
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        {qImages.map((img) => (
                          <div key={img.id} className="rounded-xl bg-navy-900 border border-white/10 p-3 space-y-2">
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-xs font-medium text-white truncate">{img.original_filename}</span>
                              <button
                                onClick={() => handleDeleteImage(img.id)}
                                className="p-1 text-slate-400 hover:text-orange-400"
                                title="Remove image"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </div>
                            {previewUrls[img.id] && (
                              <img
                                src={previewUrls[img.id]}
                                alt={img.original_filename}
                                className="w-full h-36 object-contain rounded-lg bg-black/40"
                              />
                            )}
                            <p className="text-[11px] text-slate-400">
                              OCR Engine:{" "}
                              <span className="font-mono text-slate-200">
                                {img.ocr_engine_used || "none"}
                                {img.ocr_engine_used === "tesseract" && " (fallback)"}
                              </span>
                              {img.ocr_confidence !== null && img.ocr_confidence > 0 && (
                                <>
                                  {" "}·{" "}
                                  {img.ocr_engine_used?.startsWith("gemini_vision") ? "Gemini Conf" : "Engine Conf"}:{" "}
                                  <span className="text-cyan-300 font-semibold">{Math.round(img.ocr_confidence * 100)}%</span>
                                </>
                              )}
                              {(img.page_count ?? (img.preprocessing_notes as any)?.page_count) > 1 && (
                                <> · Pages: <span className="text-white">{img.page_count ?? (img.preprocessing_notes as any)?.page_count}</span></>
                              )}
                              {" "}· Status:{" "}
                              <span
                                className={
                                  img.ocr_status === "processed" || img.ocr_status === "edited"
                                    ? "text-emerald-400 capitalize font-medium"
                                    : "text-amber-300 capitalize font-medium"
                                }
                              >
                                {img.ocr_status.replace("_", " ")}
                              </span>
                            </p>
                            {img.fallback_reason && (
                              <p className="text-[10px] text-amber-300/90 leading-snug">
                                Fallback note: {img.fallback_reason}
                              </p>
                            )}
                          </div>
                        ))}
                      </div>

                      <div>
                        <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                          <label className="text-xs font-medium text-cyan-300">
                            Extracted / Verified Handwritten Text{" "}
                            {draft.ocr_confirmed ? (
                              <span className="ml-1 text-emerald-400 font-semibold">(Confirmed)</span>
                            ) : (
                              <span className="ml-1 text-amber-300 font-semibold">(Confirmation required before grading)</span>
                            )}
                          </label>
                          <button
                            type="button"
                            onClick={() => handleVerifyOcrSave(qImages[qImages.length - 1].id)}
                            className="text-xs px-3 py-1 rounded-lg bg-emerald-500/20 border border-emerald-400/35 text-emerald-300 hover:bg-emerald-500/30 font-semibold transition"
                          >
                            {draft.ocr_confirmed ? "Re-confirm OCR Text" : "Confirm OCR Text"}
                          </button>
                        </div>
                        <textarea
                          rows={5}
                          value={draft.ocr_verified_text}
                          onChange={(e) => updateDraft({ ocr_verified_text: e.target.value, ocr_confirmed: false })}
                          placeholder="Review or transcribe the handwritten answer from your uploaded sheet, then click 'Confirm OCR Text' so strict rubric evaluation grades your verified text."
                          className="input-futuristic text-xs leading-relaxed"
                        />
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Action Buttons */}
            <div className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-white/10">
              <button
                type="button"
                disabled={currentIdx === 0}
                onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
                className="btn-secondary text-sm py-2 px-4"
              >
                <ChevronLeft className="w-4 h-4" />
                Previous
              </button>

              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => saveQuestion(activeQ, draft, false)}
                  className="btn-secondary text-sm py-2 px-4"
                >
                  <Save className="w-4 h-4" />
                  Save Answer
                </button>
                {currentIdx < session.questions.length - 1 ? (
                  <button
                    type="button"
                    onClick={() => setCurrentIdx((i) => Math.min(session.questions.length - 1, i + 1))}
                    className="btn-primary text-sm py-2 px-5"
                  >
                    Next
                    <ChevronRight className="w-4 h-4" />
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmOpen(true)}
                    className="btn-primary text-sm py-2 px-5"
                  >
                    Finish &amp; Submit
                    <Send className="w-4 h-4" />
                  </button>
                )}
              </div>
            </div>
          </div>
        </section>

        {/* Question Navigation Palette */}
        <aside className="lg:col-span-3 space-y-4">
          <div className="glass-card p-5 sticky top-20">
            <h3 className="font-display font-semibold text-white text-sm mb-3">Question Navigator</h3>
            <div className="grid grid-cols-5 gap-2">
              {session.questions.map((q, idx) => {
                const sk = slotKeyOf(q);
                const ans = isAnswered(q);
                const flagged = drafts[sk]?.is_flagged;
                const active = idx === currentIdx;
                return (
                  <button
                    key={sk}
                    onClick={() => setCurrentIdx(idx)}
                    className={`h-10 rounded-xl text-xs font-bold border transition ${
                      active
                        ? "border-electric-400 bg-electric-500/30 text-white shadow-glow"
                        : flagged
                        ? "border-amber-400/50 bg-amber-500/20 text-amber-200"
                        : ans
                        ? "border-emerald-400/40 bg-emerald-500/20 text-emerald-300"
                        : "border-white/10 bg-white/5 text-slate-400 hover:text-white"
                    }`}
                  >
                    {idx + 1}
                  </button>
                );
              })}
            </div>
            <div className="mt-4 space-y-1.5 text-[11px] text-slate-400">
              <div className="flex items-center gap-2"><span className="w-3 h-3 rounded bg-emerald-500/30 border border-emerald-400/40" /> Answered ({answeredCount})</div>
              <div className="flex items-center gap-2"><span className="w-3 h-3 rounded bg-amber-500/25 border border-amber-400/50" /> Flagged</div>
              <div className="flex items-center gap-2"><span className="w-3 h-3 rounded bg-white/5 border border-white/10" /> Unanswered ({session.questions.length - answeredCount})</div>
            </div>
          </div>
        </aside>
      </main>

      {/* Final Submission Confirmation Modal */}
      {confirmOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm px-4">
          <div className="glass-panel rounded-3xl max-w-md w-full p-6 border border-white/15 space-y-4">
            <div className="flex items-center gap-3">
              {answeredCount < session.questions.length ? (
                <AlertTriangle className="w-6 h-6 text-amber-400" />
              ) : (
                <CheckCircle2 className="w-6 h-6 text-emerald-400" />
              )}
              <h3 className="font-display text-xl font-bold text-white">Submit Examination?</h3>
            </div>
            <p className="text-sm text-slate-300">
              You have answered <span className="font-semibold text-white">{answeredCount}</span> out of{" "}
              <span className="font-semibold text-white">{session.questions.length}</span> questions.
              Once submitted, answers will be evaluated strictly against the official marking scheme.
            </p>
            <div className="flex justify-end gap-3 pt-2">
              <button onClick={() => setConfirmOpen(false)} className="btn-secondary text-sm">
                Continue Reviewing
              </button>
              <button onClick={handleFinalSubmit} disabled={submitting} className="btn-primary text-sm">
                {submitting ? "Evaluating..." : "Confirm & Submit"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
