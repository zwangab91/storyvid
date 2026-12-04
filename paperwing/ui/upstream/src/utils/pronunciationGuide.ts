export interface PronunciationOverride {
  from: string;
  to: string;
}

export interface ParsedPronunciationGuide {
  overrides: PronunciationOverride[];
  phoneticHints: string[];
}

export function normalizePronunciationGuide(
  projectGuide?: string,
  sceneNotes?: string
): string {
  return [projectGuide || '', sceneNotes || '']
    .map((s) => s.trim())
    .filter(Boolean)
    .join('\n');
}

export function parsePronunciationGuide(guide?: string): ParsedPronunciationGuide {
  const overrides: PronunciationOverride[] = [];
  const phoneticHints: string[] = [];

  if (!guide || !guide.trim()) {
    return { overrides, phoneticHints };
  }

  const entries = guide
    .split(/[,，;；\n]+/)
    .map((s) => s.trim())
    .filter(Boolean);

  for (const entry of entries) {
    // Support ASCII and full-width replacement separators: =, ＝, ->, →, ⇒
    const replaceMatch = entry.match(/^(.+?)\s*(?:=|＝|->|→|⇒)\s*(.+)$/);
    if (replaceMatch) {
      const from = replaceMatch[1].trim();
      const to = replaceMatch[2].trim();
      if (from && to) {
        overrides.push({ from, to });
      }
      continue;
    }
    phoneticHints.push(entry);
  }

  return { overrides, phoneticHints };
}

export function previewScenePronunciation(
  narrationText: string,
  guide?: string
): {
  spokenText: string;
  matchedOverrides: PronunciationOverride[];
  matchedHints: string[];
  isAffected: boolean;
} {
  const { overrides, phoneticHints } = parsePronunciationGuide(guide);
  let spokenText = narrationText;
  const matchedOverrides: PronunciationOverride[] = [];

  for (const ov of overrides) {
    if (spokenText.includes(ov.from)) {
      spokenText = spokenText.split(ov.from).join(ov.to);
      matchedOverrides.push(ov);
    }
  }

  // Check if any phonetic hint references a term present in the scene text (e.g. "word(phonetic)")
  const matchedHints = phoneticHints.filter((hint) => {
    const termMatch = hint.match(/^([^\s(（:：]+)/);
    const term = termMatch ? termMatch[1].trim() : '';
    return term ? narrationText.includes(term) : true;
  });

  return {
    spokenText,
    matchedOverrides,
    matchedHints,
    isAffected: matchedOverrides.length > 0 || matchedHints.length > 0,
  };
}

export function isScenePronunciationOutdated(params: {
  narrationText: string;
  hasAudio: boolean;
  recordedPronunciationGuide?: string;
  currentGuide: string;
}): boolean {
  if (!params.hasAudio) return false;
  const recorded = (params.recordedPronunciationGuide || '').trim();
  const current = params.currentGuide.trim();
  if (recorded === current) return false;

  const currMatch = previewScenePronunciation(params.narrationText, current);
  const prevMatch = previewScenePronunciation(params.narrationText, recorded);
  if (!currMatch.isAffected && !prevMatch.isAffected) {
    return false;
  }

  // Re-record needed if spoken text changed OR matched phonetic hints changed
  if (currMatch.spokenText !== prevMatch.spokenText) return true;
  if (currMatch.matchedHints.join('|') !== prevMatch.matchedHints.join('|')) return true;
  return false;
}
