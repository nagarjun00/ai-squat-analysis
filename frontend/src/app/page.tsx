"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Clock,
  FileVideo,
  HelpCircle,
  Loader2,
  Moon,
  RotateCcw,
  ShieldCheck,
  Sun,
  Upload,
  X,
  XCircle,
} from "lucide-react";
import AnnotatedVideoPlayer from "@/components/AnnotatedVideoPlayer";
import {
  AnalysisResponse,
  CriterionFinding,
  LLMProviderSettings,
} from "@/types/analysis";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

function ResultBadge({ result }: { result: CriterionFinding["result"] }) {
  if (result === "meets standard") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
        <CheckCircle2 className="w-3.5 h-3.5" />
        Meets Standard
      </span>
    );
  }
  if (result === "does not meet standard") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800">
        <XCircle className="w-3.5 h-3.5" />
        Does Not Meet
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-amber-50 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300 border border-amber-200 dark:border-amber-800">
      <HelpCircle className="w-3.5 h-3.5" />
      Cannot Assess
    </span>
  );
}

function findingAccentBorder(result: CriterionFinding["result"]) {
  if (result === "meets standard") return "border-l-emerald-500";
  if (result === "does not meet standard") return "border-l-rose-500";
  return "border-l-amber-500";
}

export default function HomePage() {
  const [darkMode, setDarkMode] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [phase, setPhase] = useState<
    "idle" | "uploading" | "analyzing" | "done" | "error"
  >("idle");
  const [uploadPct, setUploadPct] = useState<number>(0);
  const [errorMsg, setErrorMsg] = useState<string>("");
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [activeRepTab, setActiveRepTab] = useState<number | "all">("all");
  const [seekTargetSec, setSeekTargetSec] = useState<number | null>(null);

  const [skillModalOpen, setSkillModalOpen] = useState(false);
  const [skillContent, setSkillContent] = useState<string>("");
  const [skillVersion, setSkillVersion] = useState<string>("");
  const [llmSettings, setLlmSettings] = useState<LLMProviderSettings | null>(null);
  const [isSwitchingProvider, setIsSwitchingProvider] = useState(false);

  useEffect(() => {
    const saved = localStorage.getItem("squatlab_theme");
    const prefersDark =
      saved === "dark" ||
      (!saved && window.matchMedia("(prefers-color-scheme: dark)").matches);
    setDarkMode(prefersDark);
    document.documentElement.classList.toggle("dark", prefersDark);
  }, []);

  useEffect(() => {
    fetch(`${API_BASE}/llm-provider`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data: LLMProviderSettings | null) => setLlmSettings(data))
      .catch(() => setLlmSettings(null));
  }, []);

  const handleProviderChange = async (provider: "gemini" | "ollama") => {
    if (!llmSettings || provider === llmSettings.provider) return;
    setIsSwitchingProvider(true);
    try {
      const res = await fetch(`${API_BASE}/llm-provider`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ provider }),
      });
      if (!res.ok) throw new Error("Unable to switch analysis provider.");
      setLlmSettings(await res.json());
      setErrorMsg("");
    } catch {
      setErrorMsg("Unable to switch the analysis provider. Is the backend running?");
      setPhase("error");
    } finally {
      setIsSwitchingProvider(false);
    }
  };

  const toggleTheme = () => {
    const next = !darkMode;
    setDarkMode(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("squatlab_theme", next ? "dark" : "light");
  };

  const handleOpenSkill = async () => {
    setSkillModalOpen(true);
    try {
      const res = await fetch(`${API_BASE}/skill`);
      if (res.ok) {
        const data = await res.json();
        setSkillContent(data.content);
        setSkillVersion(data.version);
      } else {
        setSkillContent("Unable to load skill from backend.");
      }
    } catch {
      setSkillContent(
        "Backend is not reachable. Start the FastAPI server on port 8000."
      );
    }
  };

  const handleFileChange = (file: File | null) => {
    if (!file) return;
    if (videoUrl) URL.revokeObjectURL(videoUrl);
    setSelectedFile(file);
    setVideoUrl(URL.createObjectURL(file));
    setAnalysis(null);
    setErrorMsg("");
    setPhase("idle");
    setUploadPct(0);
  };

  const handleDrop = (e: React.DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0] || null;
    handleFileChange(file);
  };

  const handleAnalyze = () => {
    if (!selectedFile) return;
    setPhase("uploading");
    setUploadPct(0);
    setErrorMsg("");

    const formData = new FormData();
    formData.append("file", selectedFile);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/analyze`);

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable) {
        const pct = Math.round((evt.loaded / evt.total) * 100);
        setUploadPct(pct);
        if (pct >= 100) {
          setPhase("analyzing");
        }
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          const data: AnalysisResponse = JSON.parse(xhr.responseText);
          setAnalysis(data);
          setPhase("done");
          setActiveRepTab(data.evidence.reps.length > 0 ? 1 : "all");
        } catch {
          setPhase("error");
          setErrorMsg("Received invalid JSON response from analysis server.");
        }
      } else {
        setPhase("error");
        try {
          const err = JSON.parse(xhr.responseText);
          setErrorMsg(err.detail || `Server error (${xhr.status})`);
        } catch {
          setErrorMsg(`Analysis failed with status ${xhr.status}`);
        }
      }
    };

    xhr.onerror = () => {
      setPhase("error");
      setErrorMsg(
        "Network error: could not reach the FastAPI backend at " + API_BASE
      );
    };

    xhr.send(formData);
  };

  const handleReset = () => {
    if (videoUrl) URL.revokeObjectURL(videoUrl);
    setSelectedFile(null);
    setVideoUrl(null);
    setAnalysis(null);
    setPhase("idle");
    setUploadPct(0);
    setErrorMsg("");
    setSeekTargetSec(null);
  };

  const filteredFindings = useMemo(() => {
    if (!analysis) return [];
    if (activeRepTab === "all") return analysis.assessment.findings;
    return analysis.assessment.findings.filter(
      (f) => f.rep_number === activeRepTab || f.rep_number === 0
    );
  }, [analysis, activeRepTab]);

  const selectedRepSummary = useMemo(() => {
    if (!analysis || activeRepTab === "all") return null;
    return (
      analysis.evidence.reps.find((r) => r.rep_number === activeRepTab) || null
    );
  }, [analysis, activeRepTab]);

  const verdictCounts = useMemo(() => {
    if (!analysis) return { meets: 0, fails: 0, unknown: 0 };
    return analysis.assessment.findings.reduce(
      (acc, f) => {
        if (f.result === "meets standard") acc.meets += 1;
        else if (f.result === "does not meet standard") acc.fails += 1;
        else acc.unknown += 1;
        return acc;
      },
      { meets: 0, fails: 0, unknown: 0 }
    );
  }, [analysis]);

  const videoSuitability = useMemo(() => {
    if (!analysis) return null;
    const { pose_detection_rate, bar_tracking_rate, quality_warnings } = analysis.evidence.metadata;
    if (pose_detection_rate >= 0.8 && bar_tracking_rate >= 0.6 && !quality_warnings.length) {
      return { label: "Suitable", tone: "text-emerald-600 dark:text-emerald-400", detail: "Landmarks and bar were tracked reliably." };
    }
    if (pose_detection_rate >= 0.5) {
      return { label: "Review carefully", tone: "text-amber-700 dark:text-amber-300", detail: "Some tracking uncertainty affects the analysis." };
    }
    return { label: "Unsuitable", tone: "text-rose-600 dark:text-rose-400", detail: "Record a clearer, full-body side-view clip." };
  }, [analysis]);

  return (
    <div className="min-h-screen bg-[#f6f6f4] dark:bg-zinc-950 text-zinc-900 dark:text-zinc-100 transition-colors">
      {/* Top Bar */}
      <header className="bg-white dark:bg-zinc-900 border-b border-zinc-200 dark:border-zinc-800 sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-900 flex items-center justify-center">
              <Activity className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-zinc-900 dark:text-zinc-100">
                  SquatLab
                </h1>
                <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300 border border-zinc-200 dark:border-zinc-700">
                  Side-View Biomechanics
                </span>
              </div>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                Evidence-grounded barbell squat review
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {llmSettings && (
              <label className="hidden md:flex items-center gap-1.5 text-xs text-zinc-600 dark:text-zinc-300">
                <span className="sr-only">Analysis provider</span>
                <select
                  value={llmSettings.provider}
                  onChange={(e) =>
                    handleProviderChange(e.target.value as "gemini" | "ollama")
                  }
                  disabled={isSwitchingProvider}
                  className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 px-2.5 py-1.5 text-xs font-medium text-zinc-700 dark:text-zinc-200 disabled:cursor-not-allowed disabled:opacity-60"
                  title={
                    llmSettings.gemini_configured
                      ? "Switch provider for new analyses"
                      : "Configure GEMINI_API_KEY to enable Gemini"
                  }
                >
                  <option value="gemini" disabled={!llmSettings.gemini_configured}>
                    Gemini API
                  </option>
                  <option value="ollama">Ollama Local</option>
                </select>
              </label>
            )}
            <button
              onClick={toggleTheme}
              aria-label="Toggle dark or light theme"
              className="p-2 rounded-lg bg-white dark:bg-zinc-800 hover:bg-zinc-100 dark:hover:bg-zinc-700 border border-zinc-300 dark:border-zinc-700 text-zinc-700 dark:text-zinc-200 transition"
              title={darkMode ? "Switch to Light Mode" : "Switch to Dark Mode"}
            >
              {darkMode ? (
                <Sun className="w-4 h-4 text-amber-400" />
              ) : (
                <Moon className="w-4 h-4 text-zinc-700" />
              )}
            </button>

            <button
              onClick={handleOpenSkill}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-white dark:bg-zinc-800 hover:bg-zinc-50 dark:hover:bg-zinc-700 border border-zinc-300 dark:border-zinc-700 text-zinc-700 dark:text-zinc-200 transition shadow-2xs"
            >
              <BookOpen className="w-3.5 h-3.5 text-blue-600 dark:text-blue-400" />
              Inspect Reference Skill
            </button>
            {analysis && (
              <button
                onClick={handleReset}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-zinc-900 dark:bg-zinc-100 hover:bg-zinc-800 dark:hover:bg-zinc-200 text-white dark:text-zinc-900 transition"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                New Analysis
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        {/* Pre-Analysis Upload Workspace */}
        {!analysis && (
          <div className="space-y-6">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-zinc-200 dark:border-zinc-800 pb-6">
              <div>
                <h2 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-zinc-100">
                  Analyze a Side-View Barbell Squat
                </h2>
                <p className="text-sm text-zinc-600 dark:text-zinc-400 mt-1 max-w-2xl">
                  Upload a side-profile clip to track body landmarks, barbell path, and
                  repetition depth—scored strictly against the attached reference document.
                </p>
              </div>
              <div className="flex items-center gap-2 text-xs font-medium text-zinc-500 dark:text-zinc-400 shrink-0">
                <span className="px-2.5 py-1 rounded-md bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200">
                  1. Upload
                </span>
                <span>&rarr;</span>
                <span className="px-2.5 py-1 rounded-md bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800">
                  2. Track Pose &amp; Bar
                </span>
                <span>&rarr;</span>
                <span className="px-2.5 py-1 rounded-md bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800">
                  3. Skill Report
                </span>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              {/* Upload Dropzone Card */}
              <div className="lg:col-span-8 bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl shadow-xs p-6 space-y-5">
                <label
                  onDragOver={(e) => {
                    e.preventDefault();
                    setIsDragging(true);
                  }}
                  onDragLeave={() => setIsDragging(false)}
                  onDrop={handleDrop}
                  className={`flex flex-col items-center justify-center border-2 border-dashed rounded-xl p-10 cursor-pointer transition ${
                    isDragging
                      ? "border-blue-500 bg-blue-50/50 dark:bg-blue-950/30"
                      : "border-zinc-300 dark:border-zinc-700 hover:border-zinc-400 dark:hover:border-zinc-600 bg-zinc-50/60 dark:bg-zinc-950/40"
                  }`}
                >
                  <input
                    type="file"
                    accept=".mp4,.mov,.webm,.m4v,video/*"
                    className="hidden"
                    onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
                  />
                  <div className="w-12 h-12 rounded-full bg-blue-50 dark:bg-blue-950/60 border border-blue-100 dark:border-blue-900 flex items-center justify-center mb-3">
                    <Upload className="w-5 h-5 text-blue-600 dark:text-blue-400" />
                  </div>
                  <span className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                    {selectedFile
                      ? selectedFile.name
                      : "Drop your squat video here, or click to browse"}
                  </span>
                  <span className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                    MP4, MOV, WebM, or M4V &bull; Up to 50 MB &bull; Max 60 seconds
                  </span>
                </label>

                {selectedFile && videoUrl && (
                  <div className="space-y-4 pt-2 border-t border-zinc-100 dark:border-zinc-800">
                    <div className="rounded-lg overflow-hidden bg-zinc-950 border border-zinc-200 dark:border-zinc-800">
                      <video
                        src={videoUrl}
                        controls
                        className="w-full max-h-80 object-contain mx-auto"
                      />
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-4">
                      <div className="flex items-center gap-2 text-xs text-zinc-600 dark:text-zinc-400">
                        <FileVideo className="w-4 h-4 text-zinc-400" />
                        <span className="font-medium text-zinc-800 dark:text-zinc-200">
                          {selectedFile.name}
                        </span>
                        <span>&bull;</span>
                        <span className="tabular-nums">
                          {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB
                        </span>
                      </div>

                      <button
                        onClick={handleAnalyze}
                        disabled={phase === "uploading" || phase === "analyzing"}
                        className="px-5 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-sm font-semibold text-white transition inline-flex items-center gap-2 shadow-xs"
                      >
                        {(phase === "uploading" || phase === "analyzing") && (
                          <Loader2 className="w-4 h-4 animate-spin" />
                        )}
                        {phase === "uploading"
                          ? `Uploading (${uploadPct}%)...`
                          : phase === "analyzing"
                          ? "Tracking & Assessing..."
                          : "Analyze Squat Form"}
                      </button>
                    </div>
                  </div>
                )}

                {(phase === "uploading" || phase === "analyzing") && (
                  <div className="bg-zinc-50 dark:bg-zinc-950/60 border border-zinc-200 dark:border-zinc-800 rounded-lg p-4 space-y-2">
                    <div className="flex justify-between text-xs font-medium">
                      <span className="text-zinc-800 dark:text-zinc-200">
                        {phase === "uploading"
                          ? "Uploading video to analysis worker..."
                          : "Extracting pose landmarks, barbell path & evaluating skill rules..."}
                      </span>
                      <span className="text-zinc-500 dark:text-zinc-400 tabular-nums">
                        {phase === "uploading" ? `${uploadPct}%` : "Processing"}
                      </span>
                    </div>
                    <div className="w-full h-1.5 bg-zinc-200 dark:bg-zinc-800 rounded-full overflow-hidden">
                      <div
                        className={`h-full bg-blue-600 transition-all duration-300 ${
                          phase === "analyzing" ? "animate-pulse w-full" : ""
                        }`}
                        style={
                          phase === "uploading"
                            ? { width: `${uploadPct}%` }
                            : undefined
                        }
                      />
                    </div>
                  </div>
                )}

                {phase === "error" && (
                  <div className="bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 rounded-lg p-4 flex items-start gap-3 text-sm text-rose-900 dark:text-rose-200">
                    <AlertTriangle className="w-5 h-5 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" />
                    <div>
                      <div className="font-semibold">Unable to Complete Analysis</div>
                      <div className="text-xs text-rose-700 dark:text-rose-300 mt-1">
                        {errorMsg}
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* Guidelines & Scope Sidebar */}
              <aside className="lg:col-span-4 space-y-4">
                <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl shadow-xs p-5 space-y-3.5">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">
                    Recording Guidelines
                  </h3>
                  <ul className="text-xs text-zinc-700 dark:text-zinc-300 space-y-3">
                    <li className="flex items-start gap-2.5">
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
                      <span>
                        <strong>90° Side Profile:</strong> Film perpendicular to the
                        barbell at roughly hip height.
                      </span>
                    </li>
                    <li className="flex items-start gap-2.5">
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
                      <span>
                        <strong>Full Body Visible:</strong> Keep head, hips, knees, and
                        shoes inside the frame.
                      </span>
                    </li>
                    <li className="flex items-start gap-2.5">
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
                      <span>
                        <strong>Multi-Rep Support:</strong> Automatically segments
                        multiple consecutive repetitions.
                      </span>
                    </li>
                  </ul>
                </div>

                <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl shadow-xs p-5 space-y-2.5">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">
                    <ShieldCheck className="w-4 h-4 text-blue-600 dark:text-blue-400" />
                    Honest Assessment Scope
                  </div>
                  <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">
                    Side-view video can verify <strong>depth</strong>,{" "}
                    <strong>barbell path</strong>, <strong>back angle</strong>, and{" "}
                    <strong>hip drive</strong>. Criteria that require a front/rear view
                    (stance width, 30° toe-out, lateral knee cave, grip symmetry) are
                    explicitly marked <em>Cannot Assess</em>.
                  </p>
                </div>
              </aside>
            </div>
          </div>
        )}

        {/* Results Dashboard */}
        {analysis && videoUrl && (
          <div className="space-y-6">
            {/* Top KPI Strip */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-4 shadow-2xs">
                <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">
                  Repetitions Detected
                </div>
                <div className="text-2xl font-bold text-zinc-900 dark:text-zinc-100 mt-1 tabular-nums">
                  {analysis.evidence.reps.length}
                </div>
                <div className="text-[11px] text-zinc-500 dark:text-zinc-400 mt-0.5">
                  Facing {analysis.evidence.metadata.facing_direction} &bull;{" "}
                  {analysis.evidence.metadata.duration_sec}s clip
                </div>
              </div>

              <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-4 shadow-2xs">
                <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">
                  Pose Landmark Lock
                </div>
                <div className="text-2xl font-bold text-zinc-900 dark:text-zinc-100 mt-1 tabular-nums">
                  {(analysis.evidence.metadata.pose_detection_rate * 100).toFixed(0)}%
                </div>
                <div className="text-[11px] text-zinc-500 dark:text-zinc-400 mt-0.5">
                  {analysis.evidence.metadata.analyzed_frames} analyzed frames
                </div>
              </div>

              <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-4 shadow-2xs">
                <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">
                  Direct Barbell Lock
                </div>
                <div className="text-2xl font-bold text-zinc-900 dark:text-zinc-100 mt-1 tabular-nums">
                  {(analysis.evidence.metadata.bar_tracking_rate * 100).toFixed(0)}%
                </div>
                <div className="text-[11px] text-zinc-500 dark:text-zinc-400 mt-0.5">
                  Optical flow + plate center
                </div>
              </div>

              <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-4 shadow-2xs">
                <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">
                  Findings Breakdown
                </div>
                <div className="flex items-center gap-3 mt-1.5 text-sm font-bold tabular-nums">
                  <span className="text-emerald-600 dark:text-emerald-400">
                    {verdictCounts.meets} Pass
                  </span>
                  <span className="text-rose-600 dark:text-rose-400">
                    {verdictCounts.fails} Flag
                  </span>
                  <span className="text-amber-600 dark:text-amber-400">
                    {verdictCounts.unknown} N/A
                  </span>
                </div>
                <div className="text-[11px] text-zinc-500 dark:text-zinc-400 mt-1">
                  Skill v{analysis.assessment.skill_version} &bull; {analysis.assessment.provider_used.replaceAll("_", " ")}
                </div>
              </div>
            </div>

            {/* Overall Summary & Disclosures */}
            <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-5 shadow-2xs space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
                  Coach Summary
                </h2>
                <span className="text-xs text-zinc-500 dark:text-zinc-400">
                  {analysis.evidence.metadata.filename}
                </span>
              </div>
              <p className="text-sm text-zinc-700 dark:text-zinc-300 leading-relaxed">
                {analysis.assessment.overall_summary}
              </p>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                {analysis.assessment.unassessable_note}
              </p>
              {videoSuitability && (
                <div className="rounded-lg bg-zinc-50 dark:bg-zinc-950/60 border border-zinc-200 dark:border-zinc-800 px-3.5 py-3 text-xs">
                  <span className="font-semibold text-zinc-700 dark:text-zinc-200">Video suitability: </span>
                  <span className={`font-semibold ${videoSuitability.tone}`}>{videoSuitability.label}</span>
                  <span className="text-zinc-600 dark:text-zinc-400"> - {videoSuitability.detail}</span>
                </div>
              )}

              {(analysis.assessment.used_fallback ||
                analysis.evidence.metadata.quality_warnings.length > 0) && (
                <div className="bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-lg p-3.5 text-xs text-amber-900 dark:text-amber-200 space-y-1">
                  <div className="font-semibold flex items-center gap-1.5">
                    <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400" />
                    Tracking &amp; System Disclosures
                  </div>
                  {analysis.assessment.used_fallback && (
                    <div>
                      &bull; Deterministic rule-grounded fallback active: {" "}
                      <span className="font-medium">
                        {analysis.assessment.fallback_reason ||
                          "The selected reasoning provider did not return a usable assessment."}
                      </span>
                    </div>
                  )}
                  {analysis.evidence.metadata.quality_warnings.map((w, i) => (
                    <div key={i}>&bull; {w}</div>
                  ))}
                </div>
              )}
            </div>

            {/* Main 2-Column Workspace */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              {/* Left: Annotated Video Player */}
              <div className="lg:col-span-6 lg:sticky lg:top-20 space-y-3">
                <AnnotatedVideoPlayer
                  videoUrl={videoUrl}
                  frames={analysis.evidence.frames}
                  reps={analysis.evidence.reps}
                  seekTargetSec={seekTargetSec}
                />

                {analysis.evidence.reps.length > 0 && (
                  <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-3.5 shadow-2xs flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-medium text-zinc-600 dark:text-zinc-400">
                      Jump to Bottom Position:
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {analysis.evidence.reps.map((r) => (
                        <button
                          key={r.rep_number}
                          onClick={() => setSeekTargetSec(r.bottom_sec)}
                          className="px-2.5 py-1 rounded-md text-xs font-medium bg-zinc-100 dark:bg-zinc-800 hover:bg-zinc-200 dark:hover:bg-zinc-700 text-zinc-800 dark:text-zinc-200 transition tabular-nums"
                        >
                          Rep {r.rep_number} ({r.bottom_sec.toFixed(2)}s)
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Right: Rep Tabs + Biomechanical Snapshot + Findings */}
              <div className="lg:col-span-6 space-y-4">
                <div className="flex flex-wrap items-center gap-1.5 bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl p-1.5 shadow-2xs">
                  <button
                    onClick={() => setActiveRepTab("all")}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                      activeRepTab === "all"
                        ? "bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-900"
                        : "text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800"
                    }`}
                  >
                    All Findings ({analysis.assessment.findings.length})
                  </button>
                  {analysis.evidence.reps.map((r) => (
                    <button
                      key={r.rep_number}
                      onClick={() => setActiveRepTab(r.rep_number)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                        activeRepTab === r.rep_number
                          ? "bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-900"
                          : "text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800"
                      }`}
                    >
                      Rep {r.rep_number}
                    </button>
                  ))}
                </div>

                {/* Selected Rep Biomechanical Snapshot */}
                {selectedRepSummary && (
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                    <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-3">
                      <div className="text-[11px] text-zinc-500 dark:text-zinc-400">
                        Bottom Back
                      </div>
                      <div className="text-sm font-bold text-zinc-900 dark:text-zinc-100 tabular-nums mt-0.5">
                        {selectedRepSummary.bottom_back_angle_deg !== null
                          ? `${selectedRepSummary.bottom_back_angle_deg}°`
                          : "—"}
                      </div>
                    </div>
                    <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-3">
                      <div className="text-[11px] text-zinc-500 dark:text-zinc-400">
                        Bar Drift
                      </div>
                      <div className="text-sm font-bold text-zinc-900 dark:text-zinc-100 tabular-nums mt-0.5">
                        {selectedRepSummary.bar_horizontal_drift_norm !== null
                          ? `${(
                              selectedRepSummary.bar_horizontal_drift_norm * 100
                            ).toFixed(1)}%`
                          : "—"}
                      </div>
                    </div>
                    <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-3">
                      <div className="text-[11px] text-zinc-500 dark:text-zinc-400">
                        Bottom Pause
                      </div>
                      <div className="text-sm font-bold text-zinc-900 dark:text-zinc-100 tabular-nums mt-0.5">
                        {selectedRepSummary.bottom_pause_sec.toFixed(2)}s
                      </div>
                    </div>
                    <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-3">
                      <div className="text-[11px] text-zinc-500 dark:text-zinc-400">
                        Depth Hint
                      </div>
                      <div className="text-sm font-bold text-zinc-900 dark:text-zinc-100 mt-0.5 capitalize">
                        {selectedRepSummary.depth_status_hint.replace("_", " ")}
                      </div>
                    </div>
                  </div>
                )}

                {/* Findings List */}
                <div className="space-y-3">
                  {filteredFindings.map((f, idx) => (
                    <div
                      key={idx}
                      className={`bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 border-l-4 ${findingAccentBorder(
                        f.result
                      )} rounded-xl p-4 shadow-2xs space-y-2.5`}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="text-[11px] font-medium text-zinc-500 dark:text-zinc-400">
                            {f.rep_number === 0
                              ? "Set-Level / Camera Scope"
                              : `Repetition ${f.rep_number}`}{" "}
                            &bull;{" "}
                            <span className="text-blue-700 dark:text-blue-400 font-semibold">
                              {f.source_citation}
                            </span>
                          </div>
                          <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 mt-0.5">
                            {f.criterion}
                          </h3>
                        </div>
                        <ResultBadge result={f.result} />
                      </div>

                      <div className="flex flex-wrap items-center gap-3 text-xs bg-zinc-50 dark:bg-zinc-950/60 rounded-lg px-3 py-2 border border-zinc-200/80 dark:border-zinc-800">
                        {f.timestamp_sec !== null && (
                          <button
                            onClick={() => setSeekTargetSec(f.timestamp_sec!)}
                            className="inline-flex items-center gap-1 text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300 font-semibold tabular-nums"
                          >
                            <Clock className="w-3.5 h-3.5" />
                            {f.timestamp_sec.toFixed(2)}s
                            {f.frame_index !== null ? ` (Frame ${f.frame_index})` : ""}
                          </button>
                        )}
                        <span className="text-zinc-600 dark:text-zinc-400">
                          {f.observed_measurement}
                        </span>
                      </div>

                      <p className="text-xs text-zinc-700 dark:text-zinc-300 leading-relaxed">
                        {f.explanation}
                      </p>

                      <div className="text-xs bg-blue-50/70 dark:bg-blue-950/40 border border-blue-200/70 dark:border-blue-900/60 rounded-lg p-2.5 text-zinc-800 dark:text-blue-100">
                        <strong className="text-blue-900 dark:text-blue-300">
                          Coaching Cue:
                        </strong>{" "}
                        {f.actionable_feedback}
                      </div>

                      {f.uncertainty && (
                        <div className="text-[11px] text-zinc-500 dark:text-zinc-400 flex items-start gap-1.5 pt-0.5">
                          <AlertTriangle className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" />
                          <span>
                            <strong className="text-zinc-700 dark:text-zinc-300">
                              Uncertainty:
                            </strong>{" "}
                            {f.uncertainty}
                          </span>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}
      </main>

      {/* Skill Inspector Modal */}
      {skillModalOpen && (
        <div className="fixed inset-0 z-50 bg-zinc-950/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-2xl shadow-xl max-w-3xl w-full max-h-[85vh] flex flex-col">
            <div className="px-5 py-4 border-b border-zinc-200 dark:border-zinc-800 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                  Active Agent Skill (<code>skills/squat_standards.md</code>)
                </h3>
                <p className="text-xs text-zinc-500 dark:text-zinc-400">
                  Version {skillVersion || "—"} &bull; Loaded dynamically on every
                  analysis
                </p>
              </div>
              <button
                onClick={() => setSkillModalOpen(false)}
                className="p-1.5 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-800 text-zinc-500 dark:text-zinc-400"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <pre className="p-5 text-xs text-zinc-700 dark:text-zinc-300 overflow-auto whitespace-pre-wrap font-mono leading-relaxed bg-zinc-50/50 dark:bg-zinc-950/50">
              {skillContent}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
