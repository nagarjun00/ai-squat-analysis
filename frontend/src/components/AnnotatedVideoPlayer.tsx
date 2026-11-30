"use client";

import React, { useEffect, useRef, useState } from "react";
import { FrameTracking, Point2D, RepSummary } from "@/types/analysis";

interface Props {
  videoUrl: string;
  frames: FrameTracking[];
  reps: RepSummary[];
  seekTargetSec: number | null;
}

function findNearestFrame(frames: FrameTracking[], timeSec: number): FrameTracking | null {
  if (!frames.length) return null;
  let lo = 0;
  let hi = frames.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (frames[mid].timestamp_sec < timeSec) lo = mid + 1;
    else hi = mid;
  }
  if (
    lo > 0 &&
    Math.abs(frames[lo - 1].timestamp_sec - timeSec) <
      Math.abs(frames[lo].timestamp_sec - timeSec)
  ) {
    return frames[lo - 1];
  }
  return frames[lo];
}

function drawLandmark(
  ctx: CanvasRenderingContext2D,
  pt: Point2D | null,
  w: number,
  h: number,
  label: string,
  color: string
) {
  if (!pt) return;
  const x = pt.x * w;
  const y = pt.y * h;

  ctx.save();
  ctx.beginPath();
  ctx.arc(x, y, 5.5, 0, Math.PI * 2);

  if (pt.source === "observed") {
    ctx.fillStyle = color;
    ctx.fill();
    ctx.lineWidth = 1.75;
    ctx.strokeStyle = "#ffffff";
    ctx.stroke();
  } else {
    ctx.setLineDash([3, 2]);
    ctx.lineWidth = 2;
    ctx.strokeStyle = pt.source === "estimated" ? "#f59e0b" : "#ef4444";
    ctx.stroke();
  }

  ctx.font = "600 11px Inter, sans-serif";
  ctx.fillStyle = "rgba(17, 24, 39, 0.78)";
  const textW = ctx.measureText(label).width;
  ctx.fillRect(x + 8, y - 9, textW + 8, 16);
  ctx.fillStyle = pt.source === "observed" ? "#f9fafb" : "#fde68a";
  ctx.fillText(label, x + 12, y + 3);
  ctx.restore();
}

function drawSegment(
  ctx: CanvasRenderingContext2D,
  a: Point2D | null,
  b: Point2D | null,
  w: number,
  h: number,
  color: string
) {
  if (!a || !b) return;
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(a.x * w, a.y * h);
  ctx.lineTo(b.x * w, b.y * h);
  ctx.lineWidth = 2.5;
  ctx.strokeStyle = color;
  if (a.source !== "observed" || b.source !== "observed") {
    ctx.setLineDash([5, 4]);
  }
  ctx.stroke();
  ctx.restore();
}

export default function AnnotatedVideoPlayer({
  videoUrl,
  frames,
  reps,
  seekTargetSec,
}: Props) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const [showSkeleton, setShowSkeleton] = useState(true);
  const [showBarPath, setShowBarPath] = useState(true);
  const [showMidfootLine, setShowMidfootLine] = useState(true);
  const [currentFrame, setCurrentFrame] = useState<FrameTracking | null>(null);

  useEffect(() => {
    if (seekTargetSec !== null && videoRef.current) {
      videoRef.current.currentTime = seekTargetSec;
      videoRef.current.pause();
    }
  }, [seekTargetSec]);

  useEffect(() => {
    let rafId = 0;

    const renderOverlay = () => {
      const video = videoRef.current;
      const canvas = canvasRef.current;
      if (video && canvas && video.videoWidth > 0) {
        const rect = video.getBoundingClientRect();
        if (
          canvas.width !== Math.round(rect.width) ||
          canvas.height !== Math.round(rect.height)
        ) {
          canvas.width = Math.round(rect.width);
          canvas.height = Math.round(rect.height);
        }
        const ctx = canvas.getContext("2d");
        if (ctx) {
          const w = canvas.width;
          const h = canvas.height;
          ctx.clearRect(0, 0, w, h);

          const t = video.currentTime;
          const ft = findNearestFrame(frames, t);
          setCurrentFrame(ft);

          if (ft) {
            if (showMidfootLine && ft.midfoot) {
              const mx = ft.midfoot.x * w;
              ctx.save();
              ctx.beginPath();
              ctx.setLineDash([6, 5]);
              ctx.moveTo(mx, 0);
              ctx.lineTo(mx, h);
              ctx.lineWidth = 1.75;
              ctx.strokeStyle = "rgba(37, 99, 235, 0.7)";
              ctx.stroke();
              ctx.restore();
            }

            if (showBarPath) {
              const trail = frames.filter(
                (f) => f.frame_index <= ft.frame_index && f.barbell !== null
              );
              for (let i = 1; i < trail.length; i++) {
                const p0 = trail[i - 1].barbell!;
                const p1 = trail[i].barbell!;
                ctx.save();
                ctx.beginPath();
                ctx.moveTo(p0.x * w, p0.y * h);
                ctx.lineTo(p1.x * w, p1.y * h);
                ctx.lineWidth = 2.75;
                if (p0.source === "observed" && p1.source === "observed") {
                  ctx.strokeStyle = "#10b981";
                } else {
                  ctx.setLineDash([4, 4]);
                  ctx.strokeStyle = "#f59e0b";
                }
                ctx.stroke();
                ctx.restore();
              }
              if (ft.barbell) {
                drawLandmark(ctx, ft.barbell, w, h, "Bar", "#10b981");
              }
            }

            if (showSkeleton) {
              drawSegment(ctx, ft.ear, ft.shoulder, w, h, "#cbd5e1");
              drawSegment(ctx, ft.shoulder, ft.hip, w, h, "#3b82f6");
              drawSegment(ctx, ft.hip, ft.knee, w, h, "#3b82f6");
              drawSegment(ctx, ft.knee, ft.ankle, w, h, "#3b82f6");
              drawSegment(ctx, ft.ankle, ft.heel, w, h, "#60a5fa");
              drawSegment(ctx, ft.heel, ft.toe, w, h, "#60a5fa");

              drawLandmark(ctx, ft.shoulder, w, h, "Shoulder", "#3b82f6");
              drawLandmark(ctx, ft.hip, w, h, "Hip (est.)", "#3b82f6");
              drawLandmark(ctx, ft.knee, w, h, "Knee", "#3b82f6");
              drawLandmark(ctx, ft.ankle, w, h, "Ankle", "#3b82f6");
              drawLandmark(ctx, ft.midfoot, w, h, "Midfoot (est.)", "#f59e0b");
            }
          }
        }
      }
      rafId = requestAnimationFrame(renderOverlay);
    };

    rafId = requestAnimationFrame(renderOverlay);
    return () => cancelAnimationFrame(rafId);
  }, [frames, showSkeleton, showBarPath, showMidfootLine]);

  const activeRep = currentFrame
    ? reps.find(
        (r) =>
          currentFrame.timestamp_sec >= r.start_sec &&
          currentFrame.timestamp_sec <= r.end_sec
      )
    : undefined;

  const isNearBottom =
    activeRep &&
    currentFrame &&
    Math.abs(currentFrame.timestamp_sec - activeRep.bottom_sec) <= 0.15;

  return (
    <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-xl shadow-xs overflow-hidden">
      <div className="relative bg-zinc-950">
        <video
          ref={videoRef}
          src={videoUrl}
          controls
          playsInline
          className="w-full h-auto block max-h-[520px] object-contain mx-auto"
        />
        <canvas
          ref={canvasRef}
          className="absolute inset-0 w-full h-full pointer-events-none"
        />

        {currentFrame && (
          <div className="absolute top-3 left-3 bg-zinc-950/85 backdrop-blur-xs border border-white/10 rounded-lg px-3 py-2 text-xs text-white space-y-1 pointer-events-none">
            <div className="flex items-center gap-2 font-semibold tabular-nums">
              <span>{currentFrame.timestamp_sec.toFixed(2)}s</span>
              {activeRep && (
                <span className="px-1.5 py-0.5 rounded bg-blue-500/25 text-blue-200 text-[11px]">
                  Rep {activeRep.rep_number}
                </span>
              )}
              {isNearBottom && (
                <span className="px-1.5 py-0.5 rounded bg-amber-500/30 text-amber-200 text-[11px]">
                  Bottom
                </span>
              )}
            </div>
            <div className="text-zinc-300 flex gap-3 tabular-nums text-[11px]">
              <span>
                Back:{" "}
                <strong className="text-white">
                  {currentFrame.back_angle_deg !== null ? `${currentFrame.back_angle_deg}°` : "—"}
                </strong>
              </span>
              <span>
                Knee:{" "}
                <strong className="text-white">
                  {currentFrame.knee_angle_deg !== null ? `${currentFrame.knee_angle_deg}°` : "—"}
                </strong>
              </span>
              <span>
                Hip:{" "}
                <strong className="text-white">
                  {currentFrame.hip_angle_deg !== null ? `${currentFrame.hip_angle_deg}°` : "—"}
                </strong>
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Controls & Provenance Legend */}
      <div className="px-4 py-3 border-t border-zinc-200 dark:border-zinc-800 bg-zinc-50/70 dark:bg-zinc-950/60 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowSkeleton(!showSkeleton)}
            className={`px-2.5 py-1 rounded-md font-medium border transition ${
              showSkeleton
                ? "bg-blue-50 dark:bg-blue-950/60 border-blue-200 dark:border-blue-800 text-blue-700 dark:text-blue-300"
                : "bg-white dark:bg-zinc-900 border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800"
            }`}
          >
            Skeleton
          </button>
          <button
            type="button"
            onClick={() => setShowBarPath(!showBarPath)}
            className={`px-2.5 py-1 rounded-md font-medium border transition ${
              showBarPath
                ? "bg-emerald-50 dark:bg-emerald-950/60 border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300"
                : "bg-white dark:bg-zinc-900 border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800"
            }`}
          >
            Barbell Path
          </button>
          <button
            type="button"
            onClick={() => setShowMidfootLine(!showMidfootLine)}
            className={`px-2.5 py-1 rounded-md font-medium border transition ${
              showMidfootLine
                ? "bg-blue-50 dark:bg-blue-950/60 border-blue-200 dark:border-blue-800 text-blue-700 dark:text-blue-300"
                : "bg-white dark:bg-zinc-900 border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800"
            }`}
          >
            Midfoot Plumb Line
          </button>
        </div>

        <div className="flex items-center gap-3 text-zinc-500 dark:text-zinc-400">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-blue-600 inline-block" />
            Observed
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full border-2 border-dashed border-amber-500 inline-block" />
            Estimated
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full border-2 border-dashed border-red-500 inline-block" />
            Occluded
          </span>
        </div>
      </div>
    </div>
  );
}
