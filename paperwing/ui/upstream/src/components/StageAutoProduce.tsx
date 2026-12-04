import {
  AlertCircle,
  ArrowRight,
  Check,
  ChevronDown,
  ChevronUp,
  Film,
  Globe,
  Loader2,
  Play,
  RotateCcw,
  Square,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import type { StageId, StoryProject } from '../types/studio';
import {
  buildIdleStepsForProject,
  resolveAutoParameters,
  type AutoPipelineMode,
  type AutoPipelineRunState,
} from '../utils/autoPipelineRunner';

interface StageAutoProduceProps {
  project: StoryProject;
  runState: AutoPipelineRunState | null;
  openScreeningOnComplete: boolean;
  onToggleOpenScreening: (enabled: boolean) => void;
  onUpdateProject: (updater: (prev: StoryProject) => StoryProject) => void;
  onStartPipeline: (mode: AutoPipelineMode) => void;
  onStopPipeline: () => void;
  onJumpToStage: (stage: StageId) => void;
  onSelectProject: (projectId: string) => void;
}

function formatElapsed(ms: number): string {
  const totalSec = Math.max(0, Math.floor(ms / 1000));
  const mins = Math.floor(totalSec / 60);
  const secs = totalSec % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export function StageAutoProduce({
  project,
  runState,
  openScreeningOnComplete,
  onToggleOpenScreening,
  onUpdateProject,
  onStartPipeline,
  onStopPipeline,
  onJumpToStage,
  onSelectProject,
}: StageAutoProduceProps) {
  const [mode, setMode] = useState<AutoPipelineMode>('smart-complete');
  const [showManuscript, setShowManuscript] = useState(() => !project.isPilot);
  const [nowMs, setNowMs] = useState(() => Date.now());

  const isRunningAny = runState?.status === 'running';
  const isThisProjectRun = runState?.projectId === project.id;
  const isRunningThisProject = isRunningAny && isThisProjectRun;
  const isRunningOtherProject = isRunningAny && !isThisProjectRun;

  useEffect(() => {
    if (!isRunningThisProject) return;
    const timer = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [isRunningThisProject]);

  const autoParams = resolveAutoParameters(project);
  const idleSteps = buildIdleStepsForProject(project);
  const displaySteps = isThisProjectRun && runState ? runState.steps : idleSteps;

  const completedStepsCount = displaySteps.filter(
    (s) => s.status === 'completed' || s.status === 'skipped'
  ).length;
  const allStepsReady =
    idleSteps.length > 0 && idleSteps.every((s) => s.status === 'completed');
  const canPreviewInScreening = project.scenes.some((s) => Boolean(s.keyframeImage));

  const elapsedMs =
    isThisProjectRun && runState
      ? (runState.finishedAt ?? nowMs) - runState.startedAt
      : 0;

  const primaryButtonLabel = isRunningThisProject
    ? 'Stop Pipeline'
    : mode === 'fresh-rebuild'
      ? 'Rebuild Full Film'
      : allStepsReady
        ? 'Re-verify & Complete'
        : 'Run Full Pipeline';

  return (
    <div className="mx-auto max-w-[960px] space-y-8">
      {/* Header */}
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between border-b border-[#E4E1DA] pb-6">
        <div className="space-y-1.5 min-w-0">
          <div className="font-mono text-xs uppercase tracking-[0.14em] text-[#57534E]">
            One-Click End-to-End Studio
          </div>
          <h1 className="font-display text-3xl font-semibold tracking-tight text-[#18181B]">
            Auto Produce
          </h1>
          <p className="text-sm text-[#57534E] max-w-xl">
            Run all stages automatically for{' '}
            <span className="font-medium text-[#18181B]">
              {project.nativeTitle === project.title
                ? project.title
                : `${project.nativeTitle} (${project.title})`}
            </span>{' '}
            — storyboard, continuous One-Take voiceover, cast sheets, collage keyframes, AI
            animation, and acoustic score.
          </p>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          {canPreviewInScreening && !isRunningThisProject && (
            <button
              type="button"
              onClick={() => onJumpToStage('screening')}
              className="inline-flex items-center gap-2 rounded-lg border border-[#E4E1DA] bg-white px-4 py-2.5 text-sm font-medium text-[#18181B] transition-colors hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Film className="h-4 w-4 text-[#57534E]" />
              Screening Room
            </button>
          )}

          {isRunningThisProject ? (
            <button
              type="button"
              onClick={onStopPipeline}
              className="inline-flex items-center gap-2 rounded-lg bg-[#18181B] px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#27272A] whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Square className="h-3.5 w-3.5 fill-current" />
              Stop Pipeline
            </button>
          ) : (
            <button
              type="button"
              disabled={isRunningOtherProject || !project.sourceText.trim()}
              onClick={() => onStartPipeline(mode)}
              className="inline-flex items-center gap-2 rounded-lg bg-[#D63A2A] px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#B92E20] disabled:opacity-45 disabled:cursor-not-allowed whitespace-nowrap shrink-0 cursor-pointer"
            >
              {mode === 'fresh-rebuild' ? (
                <RotateCcw className="h-4 w-4" />
              ) : (
                <Play className="h-4 w-4 fill-current" />
              )}
              {primaryButtonLabel}
            </button>
          )}
        </div>
      </header>

      {/* Notice if another story is currently running */}
      {isRunningOtherProject && runState && (
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between rounded-xl border border-[#E4E1DA] bg-white px-5 py-4">
          <div className="flex items-center gap-3 min-w-0">
            <Loader2 className="h-4 w-4 animate-spin text-[#D63A2A] shrink-0" />
            <p className="text-sm text-[#18181B] truncate">
              Pipeline is currently running for{' '}
              <span className="font-medium">{runState.projectTitle}</span>.
            </p>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => onSelectProject(runState.projectId)}
              className="rounded-lg border border-[#E4E1DA] bg-white px-3 py-1.5 text-xs font-medium text-[#18181B] hover:bg-[#F2F0EB] whitespace-nowrap cursor-pointer"
            >
              View Running Story
            </button>
            <button
              type="button"
              onClick={onStopPipeline}
              className="rounded-lg border border-[#E4E1DA] bg-white px-3 py-1.5 text-xs font-medium text-[#DC2626] hover:bg-[#FEF2F2] whitespace-nowrap cursor-pointer"
            >
              Stop Run
            </button>
          </div>
        </div>
      )}

      {/* Run Controls & Auto-Chosen Studio Settings */}
      <section className="rounded-xl border border-[#E4E1DA] bg-white divide-y divide-[#E4E1DA]">
        <div className="p-5 flex flex-col gap-4">
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div className="space-y-1">
              <div className="text-xs font-medium text-[#57534E]">Run Mode</div>
              <div className="inline-flex rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] p-0.5">
                <button
                  type="button"
                  disabled={isRunningThisProject}
                  onClick={() => setMode('smart-complete')}
                  className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer disabled:opacity-60 ${
                    mode === 'smart-complete'
                      ? 'bg-white text-[#18181B] shadow-2xs border border-[#E4E1DA]'
                      : 'text-[#57534E] hover:text-[#18181B] border border-transparent'
                  }`}
                >
                  Complete Missing Steps
                </button>
                <button
                  type="button"
                  disabled={isRunningThisProject}
                  onClick={() => setMode('fresh-rebuild')}
                  className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer disabled:opacity-60 ${
                    mode === 'fresh-rebuild'
                      ? 'bg-white text-[#18181B] shadow-2xs border border-[#E4E1DA]'
                      : 'text-[#57534E] hover:text-[#18181B] border border-transparent'
                  }`}
                >
                  Rebuild From Scratch
                </button>
              </div>
            </div>

            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:gap-5">
              <label className="inline-flex items-center gap-2 text-xs text-[#18181B] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={autoParams.useSearchGrounding}
                  disabled={isRunningThisProject}
                  onChange={(e) =>
                    onUpdateProject((prev) => ({
                      ...prev,
                      useSearchGrounding: e.target.checked,
                      updatedAt: Date.now(),
                    }))
                  }
                  className="h-3.5 w-3.5 rounded border-[#D6D3CD] accent-[#D63A2A] cursor-pointer"
                />
                <Globe className="h-3.5 w-3.5 text-[#57534E]" />
                <span>Google Search grounding</span>
              </label>

              <label className="inline-flex items-center gap-2 text-xs text-[#18181B] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={openScreeningOnComplete}
                  onChange={(e) => onToggleOpenScreening(e.target.checked)}
                  className="h-3.5 w-3.5 rounded border-[#D6D3CD] accent-[#D63A2A] cursor-pointer"
                />
                <span>Open Screening Room when done</span>
              </label>
            </div>
          </div>
        </div>

        {/* Auto-chosen parameters readout (unboxed editorial metadata) */}
        <div className="px-5 py-3 bg-[#FAFAF8]/70 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs text-[#57534E]">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1 tabular-nums">
            <span className="font-medium text-[#18181B]">Auto parameters:</span>
            <span>Voice {autoParams.voiceName} (One-Take)</span>
            <span aria-hidden="true">·</span>
            <span>High-Res Collage</span>
            <span aria-hidden="true">·</span>
            <span>Voice-Matched AI Clips (≤15s)</span>
            <span aria-hidden="true">·</span>
            <span>
              {autoParams.musicCueCount} Mood Score {autoParams.musicCueCount === 1 ? 'Cue' : 'Cues'}
            </span>
          </div>

          <button
            type="button"
            onClick={() => setShowManuscript((prev) => !prev)}
            className="inline-flex items-center gap-1 text-xs font-medium text-[#18181B] hover:text-[#D63A2A] transition-colors whitespace-nowrap cursor-pointer"
          >
            <span>{showManuscript ? 'Hide Story Input' : 'Edit Story & Pronunciation'}</span>
            {showManuscript ? (
              <ChevronUp className="h-3.5 w-3.5" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5" />
            )}
          </button>
        </div>

        {/* Collapsible Story Manuscript + Pronunciation Guide inline editor */}
        {showManuscript && (
          <div className="p-5 space-y-4">
            <div className="space-y-1.5">
              <label
                htmlFor="auto-manuscript-input"
                className="block text-xs font-medium text-[#57534E]"
              >
                Source Story Manuscript ({project.language === 'zh' ? '中文' : 'English'})
              </label>
              <textarea
                id="auto-manuscript-input"
                rows={4}
                disabled={isRunningThisProject}
                value={project.sourceText}
                onChange={(e) =>
                  onUpdateProject((prev) => ({
                    ...prev,
                    sourceText: e.target.value,
                    updatedAt: Date.now(),
                  }))
                }
                placeholder="Paste or write your story here..."
                className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3.5 py-2.5 text-sm leading-relaxed text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none disabled:opacity-60"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="auto-pronunciation-input"
                className="block text-xs font-medium text-[#57534E]"
              >
                Optional Pronunciation Guide{' '}
                <span className="font-normal text-[#78716C]">
                  (e.g. term=reading; applied automatically during One-Take recording)
                </span>
              </label>
              <input
                id="auto-pronunciation-input"
                type="text"
                disabled={isRunningThisProject}
                value={project.pronunciationGuide ?? ''}
                onChange={(e) =>
                  onUpdateProject((prev) => ({
                    ...prev,
                    pronunciationGuide: e.target.value,
                    updatedAt: Date.now(),
                  }))
                }
                placeholder={
                  project.language === 'zh'
                    ? '例如：女娃=女哇；精卫=晶卫'
                    : 'e.g. Aesop=EE-sop; Persephone=per-SEF-oh-nee'
                }
                className="w-full rounded-lg border border-[#E4E1DA] bg-[#FAFAF8] px-3.5 py-2 text-sm text-[#18181B] focus:border-[#18181B] focus:bg-white focus:outline-none disabled:opacity-60"
              />
            </div>
          </div>
        )}
      </section>

      {/* Run Status Banner (Error / Cancelled / Completed) */}
      {isThisProjectRun && runState && runState.status === 'error' && (
        <div className="flex items-start gap-3 rounded-xl border border-[#FCA5A5] bg-[#FEF2F2] px-5 py-4 text-sm text-[#991B1B]">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <div className="font-medium">Pipeline stopped with an error</div>
            <p className="text-xs text-[#7F1D1D]">
              {runState.summaryError ||
                'One of the stages failed. Any previously generated assets are saved — fix the issue or click Run Full Pipeline to resume.'}
            </p>
          </div>
        </div>
      )}

      {isThisProjectRun && runState && runState.status === 'cancelled' && (
        <div className="flex items-center justify-between gap-4 rounded-xl border border-[#E4E1DA] bg-white px-5 py-4 text-sm text-[#57534E]">
          <span>
            Pipeline stopped at <span className="font-mono tabular-nums">{formatElapsed(elapsedMs)}</span>.
            All completed assets remain saved — click <strong className="font-medium text-[#18181B]">Run Full Pipeline</strong> to resume from the next missing step.
          </span>
        </div>
      )}

      {((isThisProjectRun && runState?.status === 'completed') ||
        (!isThisProjectRun && allStepsReady)) && (
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between rounded-xl border border-[#BBF7D0] bg-[#F0FDF4] px-5 py-4">
          <div className="flex items-start gap-3">
            <Check className="h-4 w-4 text-[#16A34A] shrink-0 mt-0.5" />
            <div className="space-y-0.5">
              <div className="text-sm font-medium text-[#14532D]">
                {runState?.hadWarnings
                  ? 'Production finished with partial warnings'
                  : 'Full story film is ready to screen'}
              </div>
              <p className="text-xs text-[#166534] tabular-nums">
                {project.scenes.length} animated scenes · continuous voiceover & acoustic score
                {isThisProjectRun && elapsedMs > 0 ? ` · finished in ${formatElapsed(elapsedMs)}` : ''}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onJumpToStage('screening')}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#18181B] px-4 py-2 text-xs font-medium text-white hover:bg-[#27272A] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            Watch in Screening Room
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* 6-Step Live Pipeline Tracker */}
      <section className="rounded-xl border border-[#E4E1DA] bg-white overflow-hidden">
        <div className="flex items-center justify-between gap-4 border-b border-[#E4E1DA] px-5 py-3.5">
          <div className="flex items-center gap-3">
            <h2 className="text-sm font-semibold text-[#18181B]">Production Sequence</h2>
            <span className="font-mono text-xs text-[#57534E] tabular-nums">
              {completedStepsCount}/{displaySteps.length} steps
            </span>
          </div>

          <div className="flex items-center gap-3 font-mono text-xs text-[#57534E] tabular-nums">
            {isRunningThisProject && (
              <span className="text-[#D63A2A] font-medium">
                Running · {formatElapsed(elapsedMs)}
              </span>
            )}
            {!isRunningThisProject && isThisProjectRun && runState?.finishedAt && (
              <span>Elapsed {formatElapsed(elapsedMs)}</span>
            )}
          </div>
        </div>

        <ol className="divide-y divide-[#E4E1DA]">
          {displaySteps.map((step) => {
            const isStepRunning = step.status === 'running';
            const isStepDone = step.status === 'completed' || step.status === 'skipped';
            const isStepError = step.status === 'error';
            const hasItemProgress =
              typeof step.totalItems === 'number' &&
              step.totalItems > 0 &&
              typeof step.completedItems === 'number';
            const progressPct = hasItemProgress
              ? Math.min(100, Math.round((step.completedItems! / step.totalItems!) * 100))
              : isStepDone
                ? 100
                : 0;

            return (
              <li
                key={step.id}
                className={`relative px-5 py-4 transition-colors ${
                  isStepRunning ? 'bg-[#FAFAF8]' : 'bg-white'
                }`}
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex items-start gap-3.5 min-w-0">
                    <span
                      className={`font-mono text-xs tabular-nums mt-0.5 ${
                        isStepRunning
                          ? 'text-[#D63A2A] font-semibold'
                          : isStepDone
                            ? 'text-[#2B7A4B] font-medium'
                            : isStepError
                              ? 'text-[#DC2626] font-medium'
                              : 'text-[#78716C]'
                      }`}
                    >
                      {step.stepNum}
                    </span>

                    <div className="min-w-0 space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium text-[#18181B]">{step.label}</span>
                        {isStepRunning && (
                          <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D63A2A] shrink-0" />
                        )}
                        {isStepDone && (
                          <Check className="h-3.5 w-3.5 text-[#2B7A4B] shrink-0" />
                        )}
                        {isStepError && (
                          <AlertCircle className="h-3.5 w-3.5 text-[#DC2626] shrink-0" />
                        )}
                      </div>

                      <p
                        className={`text-xs leading-relaxed ${
                          isStepError
                            ? 'text-[#B91C1C]'
                            : isStepRunning
                              ? 'text-[#18181B]'
                              : 'text-[#57534E]'
                        }`}
                      >
                        {step.detail}
                      </p>

                      {step.error && step.error !== step.detail && (
                        <p className="text-xs text-[#DC2626]">{step.error}</p>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-4 shrink-0">
                    {hasItemProgress && (
                      <span className="font-mono text-xs text-[#57534E] tabular-nums">
                        {step.completedItems}/{step.totalItems}
                      </span>
                    )}

                    <button
                      type="button"
                      onClick={() => onJumpToStage(step.stageId)}
                      className="inline-flex items-center gap-1 text-xs font-medium text-[#57534E] hover:text-[#18181B] transition-colors whitespace-nowrap cursor-pointer"
                    >
                      Inspect
                      <ArrowRight className="h-3 w-3" />
                    </button>
                  </div>
                </div>

                {/* Hairline active progress track */}
                {isStepRunning && (
                  <div className="mt-3 ml-7 h-[2px] w-auto overflow-hidden rounded-full bg-[#E4E1DA]">
                    <div
                      className="h-full bg-[#D63A2A] transition-all duration-300"
                      style={{ width: `${Math.max(8, progressPct)}%` }}
                    />
                  </div>
                )}
              </li>
            );
          })}
        </ol>
      </section>

      {/* Live Keyframe Strip (appears cleanly once at least one keyframe exists) */}
      {canPreviewInScreening && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-medium uppercase tracking-[0.12em] text-[#57534E]">
              Generated Scenes ({project.scenes.filter((s) => Boolean(s.keyframeImage)).length}/
              {project.scenes.length})
            </h2>
            <button
              type="button"
              onClick={() => onJumpToStage('keyframes')}
              className="text-xs font-medium text-[#57534E] hover:text-[#18181B] transition-colors cursor-pointer"
            >
              Open Scene Keyframes →
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {project.scenes.map((scene) => (
              <button
                key={scene.id}
                type="button"
                onClick={() => onJumpToStage(scene.videoClipUrl ? 'motion' : 'keyframes')}
                className="group text-left rounded-lg border border-[#E4E1DA] bg-white overflow-hidden transition-colors hover:border-[#18181B] cursor-pointer"
              >
                <div className="aspect-video bg-[#F2F0EB] relative overflow-hidden">
                  {scene.keyframeImage ? (
                    <img
                      src={scene.keyframeImage}
                      alt={scene.title}
                      className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.02]"
                    />
                  ) : (
                    <div className="flex h-full w-full items-center justify-center font-mono text-[11px] text-[#78716C] tabular-nums">
                      {scene.keyframeStatus === 'generating' ? 'Illustrating...' : `Scene ${scene.index}`}
                    </div>
                  )}
                </div>
                <div className="px-2.5 py-2 flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-[#18181B] truncate">
                    {String(scene.index).padStart(2, '0')} {scene.title}
                  </span>
                  <span className="font-mono text-[10px] text-[#57534E] tabular-nums shrink-0">
                    {scene.videoClipUrl ? 'AI' : scene.keyframeImage ? 'Img' : '—'}
                  </span>
                </div>
              </button>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
