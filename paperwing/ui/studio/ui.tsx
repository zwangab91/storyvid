// Small building blocks in Paperwing's look (paper colours, Fraunces headings, IBM Plex Mono labels).
import { Check, Circle, Loader2, X } from 'lucide-react';
import { useEffect, type ReactNode } from 'react';
import { STATUS, type SceneStatus, type Step } from './status';

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(' ');
}

export function Label({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cx('font-mono text-[11px] uppercase tracking-[0.08em] text-[#57534E]', className)}>{children}</div>
  );
}

export function StatusChip({ status, small }: { status: SceneStatus; small?: boolean }) {
  const s = STATUS[status];
  return (
    <span
      className={cx(
        'inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border font-semibold',
        small ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs',
      )}
      style={{ color: s.fg, background: s.bg, borderColor: s.border }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: s.dot }} />
      {s.label}
    </span>
  );
}

type BtnKind = 'primary' | 'secondary' | 'ghost' | 'approve' | 'danger' | 'dark';

export function Button({
  kind = 'secondary',
  children,
  onClick,
  disabled,
  busy,
  title,
  className,
  type = 'button',
}: {
  kind?: BtnKind;
  children: ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  busy?: boolean;
  title?: string;
  className?: string;
  type?: 'button' | 'submit';
}) {
  const styles: Record<BtnKind, string> = {
    primary: 'bg-[#D63A2A] text-white hover:bg-[#B92E20] border-transparent',
    secondary: 'bg-white text-[#18181B] border-[#D6D3CD] hover:border-[#18181B]',
    ghost: 'bg-transparent text-[#57534E] border-transparent hover:text-[#18181B] hover:bg-[#F2F0EB]',
    approve: 'bg-[#2B7A4B] text-white hover:bg-[#1F5F39] border-transparent',
    danger: 'bg-white text-[#B92E20] border-[#F0B9AF] hover:border-[#B92E20]',
    dark: 'bg-[#18181B] text-white hover:bg-black border-transparent',
  };
  return (
    <button
      type={type}
      title={title}
      onClick={onClick}
      disabled={disabled || busy}
      className={cx(
        'inline-flex items-center justify-center gap-2 rounded-[10px] border px-3.5 py-2 text-sm font-semibold transition-colors',
        'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#18181B] disabled:cursor-not-allowed disabled:opacity-50',
        styles[kind],
        className,
      )}
    >
      {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
}

export function Modal({
  title,
  onClose,
  children,
  wide,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);
  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-[#18181B]/40 p-4 sm:p-10"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className={cx('w-full rounded-2xl border border-[#E4E1DA] bg-[#FAFAF8] shadow-xl', wide ? 'max-w-4xl' : 'max-w-xl')}>
        <div className="flex items-center justify-between gap-4 border-b border-[#E4E1DA] px-5 py-4">
          <h2 className="font-display text-xl font-semibold">{title}</h2>
          <button onClick={onClose} className="rounded-lg p-1.5 text-[#57534E] hover:bg-[#F2F0EB]" aria-label="Close">
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="px-5 py-5">{children}</div>
      </div>
    </div>
  );
}

export function Notice({ tone = 'info', children }: { tone?: 'info' | 'warn' | 'error' | 'ok'; children: ReactNode }) {
  const t = {
    info: 'bg-[#F2F0EB] text-[#18181B] border-[#E4E1DA]',
    warn: 'bg-[#FBF3E2] text-[#5C3B00] border-[#E9D3A6]',
    error: 'bg-[#FCEDEA] text-[#6E1A11] border-[#F0B9AF]',
    ok: 'bg-[#EEF6F0] text-[#1F4630] border-[#BFDCC8]',
  }[tone];
  return <div className={cx('rounded-xl border px-4 py-3 text-sm leading-relaxed', t)}>{children}</div>;
}

const STEP_STYLE: Record<Step['state'], { ring: string; fill: string; text: string }> = {
  done: { ring: '#2B7A4B', fill: '#2B7A4B', text: '#1F5F39' },
  yours: { ring: '#D99A1E', fill: '#FBF3E2', text: '#6B4500' },
  partly: { ring: '#9C8340', fill: '#F5F0E1', text: '#5B4A1E' },
  now: { ring: '#18181B', fill: '#18181B', text: '#18181B' },
  todo: { ring: '#D6D3CD', fill: '#FFFFFF', text: '#57534E' },
};

/** The six steps of a film: Paperwing's run steps with the studio's reviews between them. */
export function StageTrack({ steps, onStep, compact }: { steps: Step[]; onStep?: (s: Step) => void; compact?: boolean }) {
  if (compact) {
    return (
      <div className="flex items-center gap-1" aria-label="Stages">
        {steps.map((s) => (
          <span
            key={s.id}
            title={`${s.label}: ${s.detail}`}
            className="h-1.5 flex-1 rounded-full"
            style={{ background: s.state === 'todo' ? '#E4E1DA' : STEP_STYLE[s.state].ring }}
          />
        ))}
      </div>
    );
  }
  return (
    <ol className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6" aria-label="Stages of the film">
      {steps.map((s, i) => {
        const st = STEP_STYLE[s.state];
        const Inner = (
          <>
            <span className="flex items-center gap-2">
              <span
                className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full border-2"
                style={{ borderColor: st.ring, background: s.state === 'done' ? st.fill : '#fff' }}
              >
                {s.state === 'done' ? (
                  <Check className="h-3 w-3 text-white" strokeWidth={3} />
                ) : s.state === 'yours' ? (
                  <Circle className="h-2 w-2" style={{ fill: st.ring, color: st.ring }} />
                ) : (
                  <span className="font-mono text-[10px]" style={{ color: st.text }}>
                    {i + 1}
                  </span>
                )}
              </span>
              <span className="text-sm font-semibold" style={{ color: s.state === 'todo' ? '#57534E' : '#18181B' }}>
                {s.label}
              </span>
            </span>
            <span className="mt-1 block font-mono text-[11px]" style={{ color: st.text }}>
              {s.state === 'yours' ? 'your turn · ' : ''}
              {s.detail}
            </span>
          </>
        );
        return (
          <li key={s.id}>
            {onStep ? (
              <button
                onClick={() => onStep(s)}
                className={cx(
                  'h-full w-full rounded-xl border px-3 py-2.5 text-left transition-colors hover:border-[#18181B]',
                  s.state === 'yours' ? 'border-[#E9D3A6] bg-[#FBF3E2]' : 'border-[#E4E1DA] bg-white',
                )}
              >
                {Inner}
              </button>
            ) : (
              <div className="rounded-xl border border-[#E4E1DA] bg-white px-3 py-2.5">{Inner}</div>
            )}
          </li>
        );
      })}
    </ol>
  );
}

export function Spinner({ label }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 py-10 text-sm text-[#57534E]" role="status">
      <Loader2 className="h-4 w-4 animate-spin" /> {label ?? 'Loading…'}
    </div>
  );
}
