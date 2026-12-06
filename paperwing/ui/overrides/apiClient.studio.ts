// The studio's (/studio/) copy of upstream src/utils/apiClient.ts. Paperwing's screens call Gemini from their own
// buttons; on this site every paid step runs from Run, which shows the price and the budget first (docs/STUDIO.md).
// So the paid requests answer with that, and everything else (estimates, measuring audio and video) is upstream's.
export * from '../upstream/src/utils/apiClient';

export const PAID_HERE =
  'On this site paid steps run from Run, which shows the price first. Mark the scene for a retake (or edit the words) and press Run.';

function paid(): Promise<never> {
  return Promise.reject(new Error(PAID_HERE));
}

export const requestStoryboard = paid;
export const requestExtractCast = paid;
export const requestSplitBeat = paid;
export const requestStyleSheet = paid;
export const requestSceneKeyframe = paid;
export const requestSceneVideo = paid;
export const requestSceneNarration = paid;
export const requestOneTakeNarrationSession = paid;
export const requestAcousticMusic = paid;
export const requestSaveArchive = paid;
export const requestUploadArchiveAsset = paid;
export const requestSaveArchiveRender = paid;
export const requestSetArchiveLock = paid;
export const requestRestoreArchiveTake = paid;
