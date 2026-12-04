import type { StageId } from '../types/studio';

interface TopBarProps {
  activeView: 'gallery' | 'workspace';
  activeStage: StageId;
  onSelectGallery: () => void;
  onSelectStage: (stage: StageId) => void;
  onOpenNewStory: () => void;
}

export function TopBar({
  activeView,
  activeStage,
  onSelectGallery,
  onSelectStage,
  onOpenNewStory,
}: TopBarProps) {
  const navItems: Array<{ label: string; isActive: boolean; onClick: () => void }> = [
    {
      label: 'Pilot Stories',
      isActive: activeView === 'gallery',
      onClick: onSelectGallery,
    },
    {
      label: 'Auto Produce',
      isActive: activeView === 'workspace' && activeStage === 'auto',
      onClick: () => onSelectStage('auto'),
    },
    {
      label: 'Pipeline',
      isActive: activeView === 'workspace' && (activeStage === 'story' || activeStage === 'keyframes' || activeStage === 'motion'),
      onClick: () => onSelectStage('story'),
    },
    {
      label: 'Style Guide',
      isActive: activeView === 'workspace' && activeStage === 'style',
      onClick: () => onSelectStage('style'),
    },
    {
      label: 'Screening',
      isActive: activeView === 'workspace' && activeStage === 'screening',
      onClick: () => onSelectStage('screening'),
    },
  ];

  return (
    <header className="sticky top-0 z-30 border-b border-[#E4E1DA] bg-[#FAFAF8]/95 backdrop-blur-sm">
      <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-8 px-6 lg:px-8">
        <button
          type="button"
          onClick={onSelectGallery}
          className="font-display text-xl font-semibold tracking-tight text-[#18181B] whitespace-nowrap shrink-0 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#D63A2A] cursor-pointer"
        >
          Paperwing Studio
        </button>

        <nav className="hidden md:flex items-center gap-7" aria-label="Primary navigation">
          {navItems.map((item) => (
            <button
              key={item.label}
              type="button"
              onClick={item.onClick}
              className={`relative py-1 text-sm font-medium transition-colors duration-150 whitespace-nowrap shrink-0 cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#D63A2A] ${
                item.isActive
                  ? 'text-[#18181B] after:absolute after:inset-x-0 after:-bottom-[21px] after:h-[2px] after:bg-[#D63A2A]'
                  : 'text-[#57534E] hover:text-[#18181B]'
              }`}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="flex items-center shrink-0">
          <button
            type="button"
            onClick={onOpenNewStory}
            className="rounded-lg bg-[#D63A2A] px-4 py-2 text-sm font-medium text-white transition-colors duration-150 hover:bg-[#B92E20] whitespace-nowrap shrink-0 cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#D63A2A]"
          >
            New Custom Story
          </button>
        </div>
      </div>
    </header>
  );
}
