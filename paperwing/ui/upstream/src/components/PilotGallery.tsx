import { ArrowRight, Film, Plus, Trash2 } from 'lucide-react';
import type { StoryProject } from '../types/studio';

interface PilotGalleryProps {
  projects: StoryProject[];
  activeProjectId: string;
  onOpenProject: (projectId: string) => void;
  onOpenScreening: (projectId: string) => void;
  onOpenNewStory: () => void;
  onDeleteCustomProject: (projectId: string) => void;
}

export function PilotGallery({
  projects,
  activeProjectId,
  onOpenProject,
  onOpenScreening,
  onOpenNewStory,
  onDeleteCustomProject,
}: PilotGalleryProps) {
  const pilots = projects.filter((p) => p.isPilot);
  const customProjects = projects.filter((p) => !p.isPilot);

  const renderProgressText = (project: StoryProject) => {
    const keyframes = project.scenes.filter((s) => Boolean(s.keyframeImage)).length;
    const videos = project.scenes.filter((s) => Boolean(s.videoClipUrl)).length;
    const voices = project.scenes.filter((s) => Boolean(s.narrationAudio)).length;
    const langLabel = project.language === 'zh' ? '中文' : 'English';
    return `${langLabel} · ${project.scenes.length} scenes · ${keyframes}/${project.scenes.length} art · ${videos} AI clips · ${voices} voiceovers`;
  };

  return (
    <main className="mx-auto max-w-[1440px] px-6 py-10 lg:px-8 lg:py-14">
      {/* Split-screen editorial intro */}
      <section className="grid grid-cols-1 gap-10 lg:grid-cols-12 lg:items-stretch pb-12 border-b border-[#E4E1DA]">
        <div className="lg:col-span-6 flex flex-col justify-between gap-6">
          <div className="space-y-4">
            <p className="text-xs font-medium tracking-wide text-[#57534E]">
              Hand-painted tissue-paper collage animation pipeline
            </p>
            <h1
              className="font-display text-4xl font-semibold tracking-tight text-[#18181B] sm:text-5xl leading-[1.12]"
              style={{ textWrap: 'balance' }}
            >
              Turn any story into a painted paper-cut film
            </h1>
            <p className="max-w-xl text-[15px] leading-relaxed text-[#57534E]">
              Inspired by Eric Carle’s <span className="italic text-[#18181B]">The Very Hungry Caterpillar</span>, this
              five-stage studio breaks a story into beats, builds a painted tissue-paper character sheet, generates
              consistent collage keyframes, renders gentle 2D cutout or AI video motion, records bilingual narration and
              acoustic music, and exports a finished story film.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4 pt-2">
            <button
              type="button"
              onClick={() => onOpenProject(activeProjectId || pilots[0]?.id)}
              className="inline-flex items-center gap-2 rounded-lg bg-[#D63A2A] px-5 py-2.5 text-sm font-medium text-white transition-colors duration-150 hover:bg-[#B92E20] whitespace-nowrap shrink-0 cursor-pointer"
            >
              Open Active Pipeline
              <ArrowRight className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={onOpenNewStory}
              className="inline-flex items-center gap-2 rounded-lg border border-[#E4E1DA] bg-white px-5 py-2.5 text-sm font-medium text-[#18181B] transition-colors duration-150 hover:border-[#18181B]/30 hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Plus className="h-4 w-4" />
              Create Custom Story
            </button>
          </div>
        </div>

        <div className="lg:col-span-6">
          <div className="h-full overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white">
            <img
              src={pilots[0]?.coverImage}
              alt="The Very Hungry Caterpillar hand-painted tissue-paper collage reference illustration"
              referrerPolicy="no-referrer"
              className="h-full min-h-[260px] w-full object-cover"
            />
          </div>
        </div>
      </section>

      {/* Pipeline 5-stage overview row */}
      <section className="grid grid-cols-1 gap-6 py-8 border-b border-[#E4E1DA] sm:grid-cols-2 lg:grid-cols-5">
        {[
          { num: '01', name: 'Story & Beats', desc: 'Structure narrative beats, bilingual captions, and motion cues.' },
          { num: '02', name: 'Collage Style', desc: 'Lock acrylic tissue textures, swatches, and character sheet.' },
          { num: '03', name: 'Scene Keyframes', desc: 'Generate consistent 16:9 paper-collage plates from reference.' },
          { num: '04', name: 'Video & Audio', desc: 'Render AI cutout video clips, native TTS voiceover, and music.' },
          { num: '05', name: 'Screening Room', desc: 'Preview full story with bilingual captions and export WebM.' },
        ].map((step) => (
          <div key={step.num} className="space-y-1.5">
            <div className="font-mono text-xs text-[#57534E] tabular-nums">{step.num}</div>
            <h2 className="font-sans text-sm font-semibold text-[#18181B]">{step.name}</h2>
            <p className="text-[13px] leading-relaxed text-[#57534E]">{step.desc}</p>
          </div>
        ))}
      </section>

      {/* Four Pilot Benchmark Stories */}
      <section className="pt-10">
        <div className="flex flex-col gap-1 pb-6 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 className="font-display text-2xl font-semibold tracking-tight text-[#18181B]">
              Pilot Benchmark Stories
            </h2>
            <p className="text-sm text-[#57534E]">
              Four curated English and Chinese stories pre-loaded to evaluate tissue-paper consistency across Western fables and classical myths.
            </p>
          </div>
          <span className="font-mono text-xs text-[#57534E] tabular-nums">4 pilot suites ready</span>
        </div>

        <div className="grid grid-cols-1 gap-8 md:grid-cols-2">
          {pilots.map((pilot, idx) => {
            const isSelected = pilot.id === activeProjectId;
            return (
              <article
                key={pilot.id}
                className={`group flex flex-col overflow-hidden rounded-2xl border bg-white transition-colors duration-150 ${
                  isSelected ? 'border-[#18181B]/40' : 'border-[#E4E1DA] hover:border-[#18181B]/25'
                }`}
              >
                <div className="relative aspect-video w-full overflow-hidden bg-[#F2F0EB] border-b border-[#E4E1DA]">
                  <img
                    src={pilot.coverImage}
                    alt={`${pilot.title} tissue-paper collage artwork`}
                    referrerPolicy="no-referrer"
                    className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.02]"
                  />
                </div>

                <div className="flex flex-1 flex-col justify-between p-6 space-y-5">
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-4 text-xs text-[#57534E] tabular-nums">
                      <span className="font-mono">Pilot 0{idx + 1}</span>
                      <span>{renderProgressText(pilot)}</span>
                    </div>

                    <div className="flex items-baseline gap-2.5 flex-wrap">
                      <h3 className="font-display text-xl font-semibold text-[#18181B]">
                        {pilot.nativeTitle}
                      </h3>
                      {pilot.nativeTitle !== pilot.title && (
                        <span className="text-sm text-[#57534E]">{pilot.title}</span>
                      )}
                    </div>

                    <p className="text-sm leading-relaxed text-[#57534E] line-clamp-2">
                      {pilot.sourceText}
                    </p>
                  </div>

                  {/* Painted tissue-paper palette strip */}
                  <div className="flex items-center justify-between gap-4 pt-2 border-t border-[#E4E1DA]">
                    <div className="flex items-center gap-1.5" aria-label="Painted paper palette">
                      {pilot.styleProfile.palette.slice(0, 5).map((swatch) => (
                        <span
                          key={swatch.name}
                          title={`${swatch.name}: ${swatch.usage}`}
                          className="h-4 w-4 rounded-sm border border-black/10"
                          style={{ backgroundColor: swatch.hex }}
                        />
                      ))}
                    </div>

                    <div className="flex items-center gap-3">
                      <button
                        type="button"
                        onClick={() => onOpenScreening(pilot.id)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] px-3 py-1.5 text-xs font-medium text-[#18181B] transition-colors hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer"
                      >
                        <Film className="h-3.5 w-3.5" />
                        Preview
                      </button>
                      <button
                        type="button"
                        onClick={() => onOpenProject(pilot.id)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[#18181B] px-3.5 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#D63A2A] whitespace-nowrap shrink-0 cursor-pointer"
                      >
                        Open Pipeline
                        <ArrowRight className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      </section>

      {/* Custom Stories Section (if created) */}
      {customProjects.length > 0 && (
        <section className="mt-14 pt-10 border-t border-[#E4E1DA]">
          <div className="flex items-end justify-between pb-6">
            <div>
              <h2 className="font-display text-2xl font-semibold tracking-tight text-[#18181B]">
                Custom Stories
              </h2>
              <p className="text-sm text-[#57534E]">
                Your original story pipelines saved locally in this browser.
              </p>
            </div>
            <span className="font-mono text-xs text-[#57534E] tabular-nums">
              {customProjects.length} custom
            </span>
          </div>

          <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
            {customProjects.map((project) => {
              const previewImg = project.scenes.find((s) => s.keyframeImage)?.keyframeImage || project.referenceSheetImage;
              return (
                <article
                  key={project.id}
                  className="flex flex-col justify-between overflow-hidden rounded-2xl border border-[#E4E1DA] bg-white"
                >
                  <div className="aspect-video w-full overflow-hidden border-b border-[#E4E1DA] bg-[#F2F0EB] flex items-center justify-center">
                    {previewImg ? (
                      <img
                        src={previewImg}
                        alt={project.title}
                        referrerPolicy="no-referrer"
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <span className="font-display text-lg text-[#57534E] px-6 text-center">
                        {project.nativeTitle}
                      </span>
                    )}
                  </div>
                  <div className="p-5 space-y-4">
                    <div className="space-y-1">
                      <p className="text-xs text-[#57534E] tabular-nums">
                        {renderProgressText(project)}
                      </p>
                      <h3 className="font-display text-lg font-semibold text-[#18181B]">
                        {project.nativeTitle}
                      </h3>
                      <p className="text-sm text-[#57534E] line-clamp-2">{project.sourceText}</p>
                    </div>
                    <div className="flex items-center justify-between pt-2 border-t border-[#E4E1DA]">
                      <button
                        type="button"
                        onClick={() => onDeleteCustomProject(project.id)}
                        className="inline-flex items-center gap-1 text-xs text-[#57534E] hover:text-[#D63A2A] cursor-pointer"
                        aria-label={`Delete ${project.title}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete
                      </button>
                      <button
                        type="button"
                        onClick={() => onOpenProject(project.id)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[#18181B] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#D63A2A] transition-colors cursor-pointer"
                      >
                        Open Pipeline
                        <ArrowRight className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}
    </main>
  );
}
