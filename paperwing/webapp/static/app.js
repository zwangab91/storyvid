/* Paperwing Studio web app. Vanilla JS, no build step.
   Live: talks to `python -m paperwing studio` (api/…, files/…, pilot/…).
   Hosted: talks to the Vercel function (paperwing/webapp/hosted.py) over the generated-assets branch; media URLs come
   from the payload, clip frames are the clips themselves seeked in the browser, runs are GitHub Actions dispatches,
   and edits need a sign-in.
   Snapshot: reads window.__STUDIO_SNAPSHOT__ from data.js and relative media paths; everything is read-only. */
(() => {
  'use strict';

  const SNAP = window.__STUDIO_SNAPSHOT__ || null;
  let READONLY = !!SNAP; // hosted: true until signed in (syncAccess sets it from the server's answer)
  const PILOT = '/src/assets/images/';
  const FRAME_PCTS = [0, 35, 65, 97];
  const MOODS = ['heroic-warm', 'somber-tense', 'joyful-finale'];
  const PIPE = ['storyboard', 'voices', 'sheets', 'keyframes', 'videos', 'music'];
  const PIPE_LABEL = { storyboard: 'Storyboard', voices: 'Voices', sheets: 'Cast sheets', keyframes: 'Keyframes', videos: 'Clips', music: 'Music cues' };
  const PIPE_STAGE = { storyboard: 'story', voices: 'voice', sheets: 'cast', keyframes: 'keyframes', videos: 'clips', music: 'music' };

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const enc = encodeURIComponent;
  const pad = (n) => String(n).padStart(2, '0');
  const usd = (x) => '$' + (Number(x) || 0).toFixed(2);
  const fmtSec = (s) => { s = Math.max(0, Number(s) || 0); const m = Math.floor(s / 60); return `${m}:${String(Math.floor(s % 60)).padStart(2, '0')}`; };
  const mb = (b) => (b / 1048576).toFixed(1) + ' MB';
  const when = (t) => { if (!t) return ''; const d = new Date(typeof t === 'number' && t < 1e12 ? t * 1000 : t); return isNaN(d) ? String(t) : d.toLocaleString(undefined, { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }); };

  const OPT = {
    language: [['en', 'English'], ['zh', 'Chinese (中文)']],
    voiceName: [['Kore', 'Kore · firm'], ['Zephyr', 'Zephyr · bright'], ['Puck', 'Puck · upbeat'], ['Charon', 'Charon · informative'], ['Fenrir', 'Fenrir · excitable']],
    imageQuality: [['standard', 'Standard'], ['high', 'High']],
    videoClipDuration: [['auto', 'Auto (fit the narration)'], ['5s', '5 s'], ['8s', '8 s'], ['10s', '10 s'], ['12s', '12 s'], ['15s', '15 s']],
    captionMode: [['bilingual', 'Bilingual'], ['native', 'Story language only'], ['en', 'English only'], ['zh', 'Chinese only'], ['off', 'No captions']],
    backgroundTone: [['daylight-paper', 'Daylight paper'], ['moonlit-indigo', 'Moonlit indigo'], ['warm-dusk', 'Warm dusk']],
    musicMood: [['heroic-warm', 'Heroic & warm'], ['somber-tense', 'Somber & tense'], ['joyful-finale', 'Joyful finale']],
    referenceMode: [['auto', 'Auto'], ['full', 'Full cast sheets'], ['style-only', 'Style only']],
    motionMode: [['ai-video', 'AI video clip'], ['cutout-2d', 'Cut-out 2D (still keyframe)']],
    paperTexture: [['delicate', 'Delicate Wash'], ['rich-acrylic', 'Rich Acrylic'], ['heavy-impasto', 'Heavy Impasto']],
    edgeStyle: [['crisp-scissor', 'Scissor-Cut'], ['hand-torn-deckle', 'Hand-Torn']],
    backdropStyle: [['archival-cream', 'Archival Cream'], ['painted-wash', 'Painted Wash'], ['storybook-mixed', 'Storybook Mixed']],
  };
  const label = (k, v) => ((OPT[k] || []).find((o) => o[0] === v) || [v, v])[1];
  const MOOD_NOTE = {
    'heroic-warm': 'Quests, courage and wonder',
    'somber-tense': 'Danger, loss and suspense',
    'joyful-finale': 'The happy turn and the ending',
  };

  const VIEWS = {
    story: { n: '01', rail: 'Story & Beats', title: 'Story, Beats & Narration', stage: 'story', pipe: 'storyboard',
      desc: 'The Director turns the manuscript into beats: narration, translation, a visual for each keyframe and a motion for each clip. Every field saves when you leave it.' },
    voice: { n: '02', rail: 'Voiceover', title: 'One-Take Voiceover (Audio-First)', stage: 'voice', pipe: 'voices',
      desc: 'One take narrates the whole story and is cut per beat, so the voice sets each beat’s length. A beat over 13.8 s is split on the next run.' },
    cast: { n: '03', rail: 'Collage Style', title: 'Paper Collage Style & Cast Sheets', stage: 'cast', pipe: 'sheets',
      desc: 'The painted-paper style every image follows, and one reference sheet per character that keyframes use to keep the cast on-model.' },
    keyframes: { n: '04', rail: 'Scene Keyframes', title: 'Scene Keyframes', stage: 'keyframes', pipe: 'keyframes',
      desc: 'One painted-paper still per beat, drawn from its visual prompt with the sheets of the characters in it.' },
    clips: { n: '05', rail: 'AI Animation', title: 'AI Cutout Animation', stage: 'clips', pipe: 'videos',
      desc: 'Each keyframe animated into one clip sized to its narration. The strip shows the keyframe, then frames at 0, 35, 65 and 97 % of the clip.' },
    music: { n: '06', rail: 'Music Cues', title: 'Mood Score', stage: 'music', pipe: 'music',
      desc: 'Three mood cues score the film. Each beat picks one, and the mix crossfades between them under the narration.' },
    screening: { n: '07', rail: 'Screening & Mix', title: 'Screening Room & Audio Mix', stage: 'screening', pipe: null,
      desc: 'The finished film, its timeline and what it cost. Exporting is free: the film is drawn locally from the media above.' },
    drift: { n: '✓', rail: 'Drift check', title: 'Identity Drift Check', stage: null, pipe: null, tool: true,
      desc: 'Compare every clip’s frames with its keyframe and the cast sheets. Mark what drifts, then clear that clip in AI Animation so the next run makes it again.' },
    history: { n: '⟲', rail: 'History', title: 'Versions & History', stage: null, pipe: null, tool: true,
      desc: 'Every save of this film is a version: each run, each edit here, each restore. Restoring saves the old version again as the newest, so it can be undone; the spend ledger stays as it is.' },
    auto: { n: '★', rail: 'Auto Produce', title: 'Auto Produce', stage: null, pipe: null, tool: true,
      desc: 'Run the pipeline end to end. Complete Missing Steps makes only what is missing or marked to redo; Fresh rebuild re-runs the Director and remakes every asset.' },
  };
  const ORDER = ['story', 'voice', 'cast', 'keyframes', 'clips', 'music', 'screening'];

  const S = {
    state: null, key: null, view: 'story', data: null,
    job: null, jobSince: 0, pollT: 0, queue: Promise.resolve(),
    autoMode: 'smart-complete', autoStages: null, estSeq: 0,
  };
  const HOSTED = () => !!(S.state && S.state.mode === 'hosted');
  const AUTH = () => ((S.data || S.state || {}).auth || {});
  function syncAccess() { READONLY = !!SNAP || !!(S.data || S.state || {}).readOnly; }
  const roWhy = () => (SNAP ? 'Read-only snapshot' : AUTH().reason || 'Read-only');
  const BUCKET = () => (S.state || {}).storage === 'bucket';
  const onBranch = () => (HOSTED() ? (BUCKET() ? 'in the bucket' : 'on the generated-assets branch') : 'on disk');

  // ------------------------------------------------------------------------------------------ data access
  async function http(method, url, body) {
    const opt = { method, headers: {} };
    if (body !== undefined) { opt.headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(body); }
    const r = await fetch(url, opt);
    let data = null;
    try { data = await r.json(); } catch (e) { data = null; }
    if (!r.ok) {
      const err = new Error((data && data.error) || `${r.status} ${r.statusText}`);
      err.status = r.status; err.data = data;
      throw err;
    }
    return data;
  }
  const api = {
    state: () => (SNAP ? Promise.resolve(SNAP.state) : http('GET', 'api/state')),
    project: (k, fresh) => (SNAP ? Promise.resolve(SNAP.projects[k]) : http('GET', `api/projects/${enc(k)}${fresh ? '?fresh=1' : ''}`)),
    patch: (k, changes) => http('PATCH', `api/projects/${enc(k)}`, { changes }),
    post: (k, action, body) => http('POST', `api/projects/${enc(k)}/${action}`, body || {}),
    job: (id, since) => http('GET', `api/jobs/${enc(id)}?since=${since}`),
    history: (k) => http('GET', `api/projects/${enc(k)}/history`),
    login: (password) => http('POST', 'api/login', { password }),
    logout: () => http('POST', 'api/logout', {}),
  };

  function mediaUrl(rel) {
    if (!rel || typeof rel !== 'string') return null;
    if (rel.startsWith('data:')) return rel;
    if (HOSTED()) return ((S.data && S.data.media) || {})[rel] || null;
    if (SNAP) {
      const m = (SNAP.media[S.key] || {})[rel];
      if (m) return m;
      if (rel.startsWith(PILOT)) return (SNAP.pilot || {})[rel.slice(PILOT.length).split('?')[0]] || null;
      return null;
    }
    if (rel.startsWith(PILOT)) return 'pilot/' + enc(rel.slice(PILOT.length).split('?')[0]);
    return 'files/' + enc(S.key) + '/' + rel.split('/').map(enc).join('/');
  }
  const downloadUrl = (rel) => (HOSTED() ? ((S.data && S.data.downloads) || {})[rel] || mediaUrl(rel) : mediaUrl(rel));
  function frameUrl(rel, pct) {
    if (!rel) return null;
    if (SNAP) return (((SNAP.frames || {})[S.key] || {})[rel] || {})[pct] || null;
    return `api/frame/${enc(S.key)}?src=${enc(rel)}&pct=${pct}`;
  }
  const P = () => S.data.project;
  const D = () => S.data.derived;
  const sceneD = (sid) => D().scenes.find((x) => x.id === sid);
  const sceneP = (sid) => (P().scenes || []).find((x) => x.id === sid);
  const charP = (cid) => (P().characters || []).find((x) => x.id === cid);
  // a running job blocks edits here; a dry run (saves nothing) or a run writing another folder does not
  const jobRunning = () => !!(S.job && S.job.status === 'running' && !S.job.dryRun && (!S.job.key || S.job.key === S.key));
  const canRun = () => !READONLY && !!S.data && !!(S.data.canRun ?? S.data.hasKey);
  const disText = () => (READONLY ? 'readonly' : jobRunning() ? 'disabled' : '');
  const disCtl = () => (READONLY || jobRunning() ? 'disabled' : '');
  const safeHref = (u) => (/^https?:\/\//i.test(String(u || '')) ? String(u) : '#');

  // ------------------------------------------------------------------------------------------ field helpers
  const knob = (t, id, f) => `data-knob="1" data-target="${t}" data-id="${esc(id ?? '')}" data-field="${esc(f)}"`;
  let uid = 0;
  const nid = () => `f${++uid}`;

  function fText(lbl, t, id, f, val, o = {}) {
    const i = nid();
    const lang = o.lang ? ` lang="${esc(o.lang)}"` : '';
    const ctl = o.rows
      ? `<textarea id="${i}" rows="${o.rows}" ${knob(t, id, f)}${lang} ${disText()}>${esc(val)}</textarea>`
      : `<input id="${i}" type="text" value="${esc(val)}" ${knob(t, id, f)}${lang} ${disText()}>`;
    return `<div class="field ${o.cls || ''}"><label class="lbl" for="${i}">${esc(lbl)}${o.right ? `<small>${o.right}</small>` : ''}</label>${ctl}${o.hint ? `<span class="hint">${o.hint}</span>` : ''}</div>`;
  }
  function fSelect(lbl, t, id, f, val, opts, o = {}) {
    const i = nid();
    const list = opts.slice();
    if (val != null && val !== '' && !list.some((x) => x[0] === val)) list.unshift([val, String(val)]);
    if (val == null || val === '') list.unshift(['', '—']);
    return `<div class="field ${o.cls || ''}"><label for="${i}" class="lbl">${esc(lbl)}</label><select id="${i}" ${knob(t, id, f)} ${disCtl()}>${list.map(([v, l]) => `<option value="${esc(v)}"${v === val ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select>${o.hint ? `<span class="hint">${o.hint}</span>` : ''}</div>`;
  }
  function fToggle(lbl, sub, t, id, f, val) {
    return `<label class="toggle"><input type="checkbox" ${knob(t, id, f)} ${val ? 'checked' : ''} ${disCtl()}><span class="t-text"><b>${esc(lbl)}</b><small>${sub}</small></span></label>`;
  }
  function fNum(lbl, t, id, f, val, min, max, step, o = {}) {
    const i = nid();
    return `<div class="field"><label for="${i}" class="lbl">${esc(lbl)}</label><input id="${i}" type="number" min="${min}" max="${max}" step="${step}" value="${esc(val ?? '')}" ${knob(t, id, f)} ${READONLY ? 'readonly' : disCtl()}>${o.hint ? `<span class="hint">${o.hint}</span>` : ''}</div>`;
  }
  function fRange(lbl, t, id, f, val, o = {}) {
    const i = nid();
    const v = Number(val ?? 0);
    return `<div class="field"><label for="${i}" class="lbl">${esc(lbl)}<output class="mono" for="${i}" data-out="${i}">${Math.round(v * 100)}%</output></label><input id="${i}" type="range" min="0" max="1" step="0.01" value="${v}" ${knob(t, id, f)} ${disCtl()}>${o.hint ? `<span class="hint">${o.hint}</span>` : ''}</div>`;
  }
  function thumb(url, cap, o = {}) {
    const corner = o.corner ? `<div class="corner">${o.corner}</div>` : '';
    if (!url) return `<div class="thumb ${o.cls || ''}"><div class="ph">${esc(o.ph || 'Not made yet')}</div>${corner}</div>`;
    const zoom = o.zoom === false ? '' : `<button class="zoom" type="button" data-zoom="${esc(url)}" data-cap="${esc(cap)}" data-group="${esc(o.group || 'g')}" aria-label="Enlarge: ${esc(cap)}"></button>`;
    return `<div class="thumb ${o.cls || ''}"><img src="${esc(url)}" alt="${esc(cap)}" loading="lazy" decoding="async">${zoom}${corner}</div>`;
  }
  function clearBtn(asset, id, has, what) {
    const dis = READONLY || jobRunning() || !has;
    const why = READONLY ? roWhy() : !has ? 'Nothing to clear' : `Drop the reference so the next run makes it again (the file stays ${onBranch()})`;
    return `<button class="btn small" type="button" data-action="clear" data-asset="${asset}" data-id="${esc(id ?? '')}" data-what="${esc(what || asset)}" title="${esc(why)}" ${dis ? 'disabled' : ''}>↺ Clear &amp; regenerate</button>`;
  }
  function audio(url, o = {}) {
    if (!url) return `<span class="muted">${esc(o.none || '—')}</span>`;
    return `<audio controls preload="${o.preload || 'none'}" src="${esc(url)}"></audio>`;
  }
  const moodTag = (m) => `<span class="mood-tag" style="--mood:var(--mood-${esc(m)})">${esc(label('musicMood', m))}</span>`;

  // ------------------------------------------------------------------------------------------ status
  const STATE_LABEL = { fresh: 'Ready', missing: 'Not made', redo: 'Redo on next run', outdated: 'Out of date' };
  const badge = (state, what, title) => `<span class="badge ${esc(state)}"${title ? ` title="${esc(title)}"` : ''}>${what ? `<span class="what">${esc(what)}</span> ` : ''}${esc(STATE_LABEL[state] || state)}</span>`;
  function statusBlock(info, what, compact) {
    if (!info) return '';
    let h = badge(info.state, what, compact ? (info.reasons || []).join('\n') : '');
    if (info.error) h += ` <span class="badge error" title="${esc(info.error)}">Failed</span>`;
    if (compact) return h;
    h = `<div class="row tight">${h}</div>`;
    if ((info.reasons || []).length) h += `<ul class="reasons ${info.state === 'redo' ? 'redo' : ''}">${info.reasons.map((r) => `<li>${esc(r)}</li>`).join('')}</ul>`;
    if (info.error) h += `<div class="err">${esc(info.error)}</div>`;
    return h;
  }
  function durBar(sd) {
    const v = sd.voice;
    const meas = Number(v.measured) || 0;
    const est = Number(v.estimate) || 0;
    const scale = Math.max(13.8, meas, est) * 1.08;
    const pct = (x) => Math.min(100, (x / scale) * 100).toFixed(1);
    return `<div class="dur-bar" role="img" aria-label="${meas ? `measured ${meas.toFixed(2)} s, ` : ''}estimated ${est} s, limit 13.8 s">
      <div class="est" style="width:${pct(est)}%"></div>${meas ? `<div class="meas ${meas > 13.8 ? 'over' : ''}" style="width:${pct(meas)}%"></div>` : ''}<div class="limit" style="left:${pct(13.8)}%"></div></div>
      <div class="dur-legend">${meas ? `<b>${meas.toFixed(2)} s</b> measured · ` : ''}≈${est} s estimated</div>`;
  }
  function clipLen(sd) {
    const c = sd.clip;
    if (!c.duration) return `<span class="len">target ${c.target} s</span>`;
    return `<span class="len ${c.lengthOff ? 'off' : ''}" title="${c.lengthOff ? 'The clip length differs from what the current narration asks for' : ''}">${c.duration} s clip · target ${c.target} s</span>`;
  }
  function storyCallout() {
    const st = D().stages.story;
    if (!(st.reasons || []).length) return '';
    return `<div class="callout warn"><b>The story settings changed after this storyboard was made.</b> The beats stay as they are; a Fresh rebuild in Auto Produce re-runs the Director with the new settings.<ul>${st.reasons.map((r) => `<li>${esc(r)}</li>`).join('')}</ul></div>`;
  }
  function statusHTML(kind, sid) {
    const d = D();
    const sd = sid ? sceneD(sid) : null;
    switch (kind) {
      case 'voice': return sd ? statusBlock(sd.voice, 'Voice') : '';
      case 'keyframe': return sd ? statusBlock(sd.keyframe, 'Keyframe') : '';
      case 'clip': return sd ? statusBlock(sd.clip, 'Clip') : '';
      case 'beatmini': return sd ? ['voice', 'keyframe', 'clip'].map((k) => statusBlock(sd[k], { voice: 'Voice', keyframe: 'Keyframe', clip: 'Clip' }[k], true)).join('') : '';
      case 'sheet': return statusBlock(d.sheets[sid], 'Sheet');
      case 'cue': return statusBlock(d.cues[sid], 'Cue');
      case 'film': return statusBlock(d.film, 'Film');
      case 'story': return storyCallout();
      case 'est': return sd ? `≈${sd.voice.estimate} s spoken` : '';
      case 'voicedur': return sd ? durBar(sd) : '';
      case 'cliplen': return sd ? clipLen(sd) : '';
      default: return '';
    }
  }
  function refreshStatus() {
    $$('[data-st]').forEach((el) => { el.innerHTML = statusHTML(el.dataset.st, el.dataset.sid); });
    renderRail();
    renderHead(true);
  }
  function dotFor(st) {
    if (!st) return ['empty', ''];
    if (st.errors) return ['error', '!'];
    if (st.redo) return ['redo', ''];
    if (st.outdated) return ['outdated', ''];
    if (st.complete) return ['done', '✓'];
    if (st.done > 0) return ['partial', ''];
    return ['empty', ''];
  }
  function metricFor(view) {
    const d = D(); const st = d.stages;
    switch (view) {
      case 'story': return `${st.story.total} beats`;
      case 'voice': return `${st.voice.done}/${st.voice.total} voiced`;
      case 'cast': return st.cast.total ? `${st.cast.done}/${st.cast.total} sheets` : (d.legacySheet.exists ? '1 sheet' : 'no sheets');
      case 'keyframes': return `${st.keyframes.done}/${st.keyframes.total} stills`;
      case 'clips': return `${st.clips.done}/${st.clips.total} clips`;
      case 'music': return `${st.music.done}/${st.music.total} cues`;
      case 'screening': return d.film.state === 'missing' ? 'no film yet' : d.film.state === 'fresh' ? fmtSec(d.runtime) + ' film' : 'film out of date';
      case 'drift': { const r = driftCounts(); return `${r.reviewed}/${r.total} reviewed`; }
      default: return '';
    }
  }
  function headMetrics(view) {
    const d = D(); const st = d.stages[VIEWS[view].stage];
    const bits = [metricFor(view)];
    if (st) {
      if (st.redo) bits.push(`${st.redo} to redo`);
      if (st.outdated) bits.push(`${st.outdated} out of date`);
      if (st.errors) bits.push(`${st.errors} failed`);
    }
    if (view === 'story' || view === 'screening') bits.push(`${fmtSec(d.runtime)} runtime`);
    if (view === 'voice') {
      const tot = d.scenes.reduce((a, s) => a + (Number(s.voice.measured) || 0), 0);
      if (tot) bits.push(`${fmtSec(tot)} narrated`);
    }
    return bits.join(' · ');
  }

  // ------------------------------------------------------------------------------------------ chrome
  function renderRail() {
    const ol = $('#stageList');
    if (!S.data) { ol.innerHTML = ''; return; }
    ol.innerHTML = ORDER.map((v) => {
      const V = VIEWS[v];
      const [cls, sym] = dotFor(D().stages[V.stage]);
      return `<li><a class="stage-link" href="#/${enc(S.key)}/${v}" ${S.view === v ? 'aria-current="page"' : ''} title="${esc(V.title)} (${ORDER.indexOf(v) + 1})"><span class="stage-num">${V.n}</span><span class="stage-name">${esc(V.rail)}<span class="stage-metric">${esc(metricFor(v))}</span></span><span class="dot ${cls}" aria-label="${cls}">${sym}</span></a></li>`;
    }).join('');
    const dc = driftCounts();
    const dcls = dc.drift ? 'error' : dc.total && dc.reviewed === dc.total ? 'done' : dc.reviewed ? 'partial' : 'empty';
    const stg = S.data.storage;
    $('#toolList').innerHTML = `<a class="tool-link" href="#/${enc(S.key)}/drift" ${S.view === 'drift' ? 'aria-current="page"' : ''} title="Identity drift check (d)"><span class="stage-num">✓</span><span class="stage-name">Drift check<span class="stage-metric">${esc(metricFor('drift'))}${dc.drift ? ` · ${dc.drift} drift` : ''}</span></span><span class="dot ${dcls}">${dcls === 'done' ? '✓' : dcls === 'error' ? '!' : ''}</span></a>`
      + (stg ? `<a class="tool-link" href="#/${enc(S.key)}/history" ${S.view === 'history' ? 'aria-current="page"' : ''} title="Versions of this ${stg.area === 'experiments' ? 'experiment' : 'film'}"><span class="stage-num">⟲</span><span class="stage-name">History<span class="stage-metric">version ${stg.version}${stg.verdict ? ` · ${esc(stg.verdict)}` : ''}</span></span><span class="dot ${stg.area === 'experiments' ? 'partial' : 'done'}"></span></a>` : '');
    const auto = $('#autoLink');
    auto.href = `#/${enc(S.key)}/auto`;
    if (S.view === 'auto') auto.setAttribute('aria-current', 'page'); else auto.removeAttribute('aria-current');
    $('#autoSub').textContent = jobRunning() ? `Running: ${S.job.label}` : SNAP ? 'One-click end-to-end studio' : HOSTED() || !S.data.hasKey ? 'Runs in GitHub Actions' : 'One-click end-to-end studio';
    const pal = ((P().styleProfile || {}).palette || []).slice(0, 6);
    $('#railPalette').innerHTML = pal.map((sw) => `<span style="background:#${esc(String(sw.hex || '').replace('#', ''))}" title="${esc(sw.name)}"></span>`).join('');
    $('#railFoot').innerHTML = SNAP
      ? `Read-only snapshot<br>${esc(when(SNAP.builtAt))}`
      : HOSTED() ? hostedFoot()
        : `Live · ${S.data.hasKey ? 'paid runs on' : 'paid runs off (no key)'}<br><code>${esc(S.key)}</code>`;
  }
  function authButtons(cls = 'small') {
    const a = AUTH();
    let h = '';
    if (a.role !== 'edit' && a.editConfigured) h += `<button class="btn ${cls}" type="button" data-action="login">Sign in</button>`;
    if (a.role === 'edit' || a.role === 'view') h += `<button class="btn ${cls} ghost" type="button" data-action="logout">Sign out</button>`;
    return h;
  }
  function hostedFoot() {
    const a = AUTH();
    const btns = authButtons();
    const where = S.data.storage
      ? `<code title="the film's current version in ${esc(S.data.storage.bucket)}">version ${S.data.storage.version}</code>`
      : `<code title="generated-assets commit">${esc(String(S.data.commit || '').slice(0, 7))}</code>`;
    const mode = a.canEdit ? (a.canRun === false ? 'signed in · edits on, runs off (no GitHub token)' : 'signed in · edits and runs on') : 'read-only';
    return `Hosted · ${mode}<br><code>${esc(S.key)}</code> @ ${where}${btns ? `<div class="row tight" style="margin-top:6px">${btns}</div>` : ''}`;
  }
  // One entry per story; a story made more than once (pw_kuafu, pw_kuafu_r2, pw_kuafu_r3) gets a second menu for its
  // runs, newest first. Runs are told apart by the folder's _rN suffix (none = r1), then by when they last changed.
  function runNum(p) { const m = /_r(\d+)$/.exec(p.key); return m ? +m[1] : 1; }
  function storyName(p) { const t = p.title || p.key; return p.nativeTitle && p.nativeTitle !== t ? `${t} · ${p.nativeTitle}` : t; }
  function storyGroups() {
    const groups = new Map();
    for (const p of S.state.projects) {
      const k = `${p.title || p.key}\u0000${p.nativeTitle || ''}`;
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(p);
    }
    const out = [...groups.values()];
    const isExp = (p) => p.area === 'experiments';
    for (const g of out) g.sort((a, b) => isExp(a) - isExp(b) || runNum(b) - runNum(a) || (b.updatedAt || 0) - (a.updatedAt || 0) || b.key.localeCompare(a.key));
    return out;
  }
  function runLabel(p, newest) {
    const day = p.updatedAt ? new Date(p.updatedAt).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) : '';
    if (p.area === 'experiments') return [`experiment ${p.film}`, p.verdict || '', day, `${p.clips}/${p.beats} clips`].filter(Boolean).join(' · ');
    return [`r${runNum(p)}${newest ? ' (latest)' : ''}`, day, `${p.beats} beats`, `${p.clips}/${p.beats} clips`].filter(Boolean).join(' · ');
  }
  function renderStorySelect() {
    const groups = storyGroups();
    const cur = groups.find((g) => g.some((p) => p.key === S.key)) || groups[0];
    $('#storySelect').innerHTML = groups.map((g) => `<option value="${esc(g[0].key)}"${g === cur ? ' selected' : ''}>${esc(storyName(g[0]))}</option>`).join('');
    const row = $('#runRow');
    row.hidden = !cur || cur.length < 2;
    $('#runSelect').innerHTML = row.hidden ? '' : cur.map((p, i) => `<option value="${esc(p.key)}" title="${esc(p.key)}"${p.key === S.key ? ' selected' : ''}>${esc(runLabel(p, i === 0))}</option>`).join('');
  }
  function renderHead(metricsOnly) {
    const V = VIEWS[S.view];
    const head = $('#stageHead');
    const kicker = V.tool ? (S.view === 'auto' ? '1-Click' : 'Review') : `Stage ${V.n}`;
    const metrics = V.tool && S.view === 'auto' ? `${P().title}` : headMetrics(S.view);
    if (metricsOnly) { const k = $('.k-muted', head); if (k) k.textContent = metrics; return; }
    const p = P();
    const idx = ORDER.indexOf(S.view);
    const next = idx >= 0 && idx < ORDER.length - 1 ? ORDER[idx + 1] : S.view === 'screening' ? 'drift' : null;
    let actions = '<span class="saving" id="saving" aria-live="polite"></span>';
    if (V.pipe && HOSTED()) {
      const ok = canRun() && !!S.data.runManifest;
      const why = READONLY ? roWhy() : !ok ? 'No manifest in paperwing/runs/ writes this folder' : jobRunning() ? 'A run of this folder is in progress' : 'Run this folder’s manifest in GitHub Actions: it makes whatever is missing in every stage (paid; shows the estimate and budget first)';
      actions += `<button class="btn" type="button" data-action="dispatch" data-kind="run" data-manifest="${esc(S.data.runManifest || '')}" title="${esc(why)}" ${ok && !jobRunning() ? '' : 'disabled'}>▶ Run in Actions <span class="cost">paid</span></button>`;
    } else if (V.pipe) {
      const why = READONLY ? roWhy() : !S.data.hasKey ? 'Paid runs need GEMINI_API_KEY in the server’s environment; see Auto Produce for the workflow command' : jobRunning() ? 'A job is running' : `Make what is missing or out of date in this stage (paid; asks for a spend cap first)`;
      actions += `<button class="btn" type="button" data-action="run-stage" data-pipe="${V.pipe}" title="${esc(why)}" ${canRun() && !jobRunning() ? '' : 'disabled'}>▶ Run ${esc(PIPE_LABEL[V.pipe].toLowerCase())} <span class="cost">paid</span></button>`;
    }
    if (S.view === 'screening' && HOSTED()) {
      const ok = canRun() && !!S.data.runManifest;
      const why = READONLY ? roWhy() : !ok ? 'No manifest in paperwing/runs/ writes this folder' : 'Export runs this folder’s manifest in GitHub Actions: it makes anything still missing (paid), then renders the WebM and MP4';
      actions += `<button class="btn primary" type="button" data-action="dispatch" data-kind="export" title="${esc(why)}" ${ok && !jobRunning() ? '' : 'disabled'}>⤓ Export film <span class="cost">in Actions</span></button>`;
    } else if (S.view === 'screening') {
      actions += `<button class="btn primary" type="button" data-action="export" title="${READONLY ? esc(roWhy()) : 'Render the WebM and MP4 locally (free)'}" ${READONLY || jobRunning() ? 'disabled' : ''}>⤓ Export film <span class="cost">free</span></button>`;
    }
    if (next) actions += `<a class="btn dark" href="#/${enc(S.key)}/${next}">Next: ${esc(VIEWS[next].rail)} →</a>`;
    head.innerHTML = `<div><div class="stage-kicker">${esc(kicker)}<span class="sep">·</span><span class="k-muted">${esc(metrics)}</span></div>
      <h1>${esc(V.title)}${S.view === 'story' && p.nativeTitle ? '' : ''}</h1><p class="desc">${esc(V.desc)}</p></div>
      <div class="head-actions">${actions}</div>`;
  }
  function renderBanner() {
    const b = $('#banner');
    let h = '';
    if (HOSTED()) {
      const a = AUTH();
      const bits = [];
      if (a.storage === 'bucket') {  // retired: the studio (/studio/, docs/STUDIO.md) does all of this for the bucket's films
        const to = S.key ? `/studio/#/film/${encodeURIComponent(S.key)}` : '/studio/';
        bits.push(`<b>This page is retired.</b> The studio reviews, edits, runs and publishes the films: <a href="${to}">open this film in the studio</a>.`);
      }
      if (jobRunning()) bits.push(`<b>${esc(S.job.label)}</b> is ${S.job.queued ? 'queued' : 'running'} in GitHub Actions. Edits to this folder wait until it has saved; the log is at the bottom of the page.`);
      else if (READONLY) bits.push(`<b>Read-only.</b> ${esc(a.reason || '')} ${a.editConfigured && a.role !== 'edit' ? authButtons() : ''}`);
      const days = a.tokenExpiresAt ? Math.floor((a.tokenExpiresAt - Date.now()) / 86400000) : null;
      if (days !== null && days <= 14 && !a.tokenRefused) {
        const on = new Date(a.tokenExpiresAt).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
        bits.push(`<b>GITHUB_TOKEN expires ${days < 1 ? 'today' : `on ${esc(on)} (in ${days} day${days === 1 ? '' : 's'})`}.</b> Regenerate it on GitHub (Settings → Developer settings → Fine-grained tokens → paperwing-studio → Regenerate token), replace GITHUB_TOKEN in Vercel and redeploy. Until then the app stays viewable, read-only.`);
      }
      ((S.data && S.data.notes) || []).forEach((n) => bits.push(esc(n)));
      h = bits.join('<br>');
    } else if (SNAP) {
      h = `<b>Read-only snapshot</b> of ${S.state.projects.length} project folder${S.state.projects.length === 1 ? '' : 's'}, built ${esc(when(SNAP.builtAt))}. Every knob shows its value; to edit, clear or run stages, start the live studio: <code class="mono">python -m paperwing studio --projects &lt;folders&gt;</code>`;
    } else if (jobRunning()) {
      h = `<b>${esc(S.job.label)}</b> is running. Edits wait until it finishes; the log is at the bottom of the page.`;
    }
    b.hidden = !h;
    b.innerHTML = h;
  }
  function setSaving(t) { const el = $('#saving'); if (el) { el.textContent = t; clearTimeout(setSaving.t); if (t && t !== 'Saving…') setSaving.t = setTimeout(() => { el.textContent = ''; }, 2200); } }

  // ------------------------------------------------------------------------------------------ views
  function vStory() {
    const p = P(); const d = D();
    const chars = p.characters || [];
    const spent = d.spend.total_usd;
    let h = `<div class="grid g2">
      <section class="card stack" aria-labelledby="h-ms"><h3 id="h-ms">Manuscript <small>${p.isPilot ? 'Paperwing pilot' : 'Custom story'}${p.language === 'zh' ? ' · 中文' : ''}</small></h3>
        <div class="grid g2">${fText('Title', 'project', null, 'title', p.title)}${fText('Native title', 'project', null, 'nativeTitle', p.nativeTitle, { lang: 'zh' })}</div>
        ${fText('Subtitle', 'project', null, 'subtitle', p.subtitle)}
        ${fText('Source text', 'project', null, 'sourceText', p.sourceText, { rows: 8, lang: p.language, right: `${(p.sourceText || '').length} characters` })}
        <div class="grid g2">
          ${fToggle('Search grounding', 'The Director checks the tale’s canonical sources before it storyboards', 'project', null, 'useSearchGrounding', p.useSearchGrounding !== false)}
          ${fToggle('Keep cast locked', 'Re-storyboarding keeps these characters’ names, looks and ids', 'project', null, 'castLocked', !!p.castLocked)}
        </div>
      </section>
      <section class="card stack" aria-labelledby="h-ps"><h3 id="h-ps">Production settings</h3>
        <div class="grid g2">
          ${fSelect('Language', 'project', null, 'language', p.language, OPT.language)}
          ${fSelect('Narrator voice', 'project', null, 'voiceName', p.voiceName, OPT.voiceName)}
          ${fSelect('Image quality', 'project', null, 'imageQuality', p.imageQuality, OPT.imageQuality, { hint: 'Auto Produce always uses High: every run sets it back' })}
          ${fSelect('Clip length', 'project', null, 'videoClipDuration', p.videoClipDuration || 'auto', OPT.videoClipDuration, { hint: 'Auto Produce always uses Auto: every run sets it back' })}
          ${fSelect('Captions', 'project', null, 'captionMode', p.captionMode || 'bilingual', OPT.captionMode)}
          ${fRange('Music volume', 'project', null, 'musicVolume', p.musicVolume ?? 0.28)}
        </div>
        <div class="kpis">
          <div class="kpi"><span class="eyebrow">Beats</span><span class="v">${(p.scenes || []).length}</span></div>
          <div class="kpi"><span class="eyebrow">Runtime</span><span class="v">${fmtSec(d.runtime)}</span></div>
          <div class="kpi"><span class="eyebrow">Cast</span><span class="v">${chars.length}</span></div>
          <div class="kpi"><span class="eyebrow">Spent</span><span class="v">${usd(spent)}</span></div>
        </div>
      </section>
    </div>
    <div data-st="story" style="margin-top:16px">${storyCallout()}</div>`;
    h += groundingFold(p);
    h += `<h2 class="section-title">Beats <small>${(p.scenes || []).length} beats · fields save when you leave them</small></h2><div class="beats">`;
    h += (p.scenes || []).map((s, i) => beatCard(s, i)).join('') || '<div class="empty-state">No beats yet. Auto Produce runs the Director on the manuscript.</div>';
    return h + '</div>';
  }
  function groundingFold(p) {
    const t = p.groundingTrace;
    const sources = (t && t.sources) || p.groundingSources || [];
    if (!t && !sources.length) return '';
    let body = '';
    if (t && t.notes) body += `<pre class="prose">${esc(t.notes)}</pre>`;
    if (sources.length) body += `<div><b>Sources</b><ol class="note">${sources.map((s) => `<li><a href="${esc(safeHref(s.uri))}" target="_blank" rel="noopener noreferrer">${esc(s.title || s.uri)}</a></li>`).join('')}</ol></div>`;
    if (t && t.characterBibleAfter && t.characterBibleBefore !== t.characterBibleAfter) {
      body += `<div class="grid g2"><div><b class="note">Character bible before research</b><pre class="prose">${esc(t.characterBibleBefore || '—')}</pre></div><div><b class="note">After research</b><pre class="prose">${esc(t.characterBibleAfter)}</pre></div></div>`;
    }
    return `<details class="fold" style="margin-top:16px"><summary>Search grounding trace <span class="badge plain">${sources.length} source${sources.length === 1 ? '' : 's'}</span>${t && t.generatedAt ? `<span class="muted" style="font-weight:400;font-size:12px">${esc(when(t.generatedAt))}</span>` : ''}</summary><div class="fold-body stack">${body}</div></details>`;
  }
  function beatCard(s, i) {
    const p = P(); const sd = sceneD(s.id);
    const n = s.index ?? i + 1;
    const zh = p.language === 'zh';
    const chips = (p.characters || []).map((c) => {
      const on = (s.characterIds || []).includes(c.id);
      const img = mediaUrl(c.referenceSheetImage);
      return `<button type="button" class="chip" data-action="toggle-cast" data-sid="${esc(s.id)}" data-cid="${esc(c.id)}" aria-pressed="${on}" ${disCtl()}>${img ? `<img src="${esc(img)}" alt="" loading="lazy">` : ''}${esc(c.name || c.id)}</button>`;
    }).join('') || '<span class="note">No characters yet.</span>';
    return `<article class="beat" id="beat-${esc(s.id)}" aria-label="Beat ${n}">
      <div class="beat-side">
        <div class="beat-num"><b>${pad(n)}</b>${moodTag(sd.mood)}</div>
        ${thumb(mediaUrl(s.keyframeImage), `Beat ${n} · ${s.title || ''}`, { group: 'beats', ph: 'No keyframe yet' })}
        <div class="beat-status" data-st="beatmini" data-sid="${esc(s.id)}">${statusHTML('beatmini', s.id)}</div>
        <div class="note mono">${fmtSec(sd.effective)} on screen</div>
      </div>
      <div class="beat-body">
        <input type="text" class="title-input" aria-label="Beat ${n} title" value="${esc(s.title)}" ${knob('scene', s.id, 'title')} ${disText()}>
        <div class="grid g2">
          ${fText(zh ? 'Narration (中文)' : 'Narration', 'scene', s.id, 'narrationText', s.narrationText, { rows: 3, lang: p.language, right: `<span data-st="est" data-sid="${esc(s.id)}">${statusHTML('est', s.id)}</span>` })}
          ${fText(zh ? 'English translation' : 'Translation', 'scene', s.id, 'translationText', s.translationText, { rows: 3, lang: zh ? 'en' : 'zh' })}
        </div>
        <div class="grid g2">
          ${fText('Visual · keyframe prompt', 'scene', s.id, 'visualPrompt', s.visualPrompt, { rows: 4 })}
          ${fText('Motion · clip prompt', 'scene', s.id, 'motionPrompt', s.motionPrompt, { rows: 4 })}
        </div>
        <div class="beat-meta">
          ${fSelect('Background', 'scene', s.id, 'backgroundTone', s.backgroundTone, OPT.backgroundTone)}
          ${fSelect('Music mood', 'scene', s.id, 'musicMood', s.musicMood || 'heroic-warm', OPT.musicMood)}
          ${fSelect('Cast reference', 'scene', s.id, 'referenceMode', s.referenceMode || 'auto', OPT.referenceMode)}
          ${fNum('Storyboard length (s)', 'scene', s.id, 'durationSec', s.durationSec, 3, 15, 1)}
        </div>
        <div class="cast-chips" role="group" aria-label="Characters in beat ${n}"><span class="lbl">In this beat</span>${chips}</div>
      </div>
    </article>`;
  }

  function vVoice() {
    const p = P(); const d = D();
    const masters = Object.entries(p.masterNarrationTracks || {});
    let h = `<div class="grid g2">
      <section class="card stack"><h3>Narrator</h3>
        ${fSelect('Voice', 'project', null, 'voiceName', p.voiceName, OPT.voiceName, { hint: 'A new voice re-records every beat on the next run.' })}
        ${fText('Pronunciation guide', 'project', null, 'pronunciationGuide', p.pronunciationGuide || '', { rows: 4, lang: p.language, hint: 'One hint per line, e.g. <span class="mono">精卫 = jīng wèi</span>. Beats whose words it changes are re-recorded.' })}
      </section>
      <section class="card stack"><h3>One-take master${masters.length === 1 ? '' : 's'} <small>${masters.length} track${masters.length === 1 ? '' : 's'}</small></h3>
        ${masters.length ? masters.map(([tid, rel]) => masterTrack(tid, rel)).join('') : '<p class="note">No master take yet. Voices are recorded in one take, then cut per beat.</p>'}
      </section>
    </div>
    <h2 class="section-title">Per-beat narration <small>measured length vs the estimate from the text; the dashed line is the estimate, red marks 13.8 s</small></h2>
    <table class="vtable"><thead><tr><th>#</th><th>Narration</th><th>Take</th><th>Length</th><th>In master</th><th>Status</th><th></th></tr></thead><tbody>`;
    h += (p.scenes || []).map((s, i) => {
      const sd = d.scenes[i];
      const span = sd.voice.span;
      return `<tr id="voice-${esc(s.id)}">
        <td class="num">${pad(s.index ?? i + 1)}</td>
        <td class="narr"><div lang="${esc(p.language)}">${esc(s.narrationText)}</div><div class="tr">${esc(s.translationText || '')}</div>
          <details style="margin-top:6px"><summary class="note" style="cursor:pointer">Pronunciation notes${s.pronunciationNotes ? ' ·' : ''}</summary>${fText('Notes for this beat', 'scene', s.id, 'pronunciationNotes', s.pronunciationNotes || '', { rows: 2 })}</details>
          <a class="note" href="#/${enc(S.key)}/story/beat-${enc(s.id)}">Edit text in Story →</a></td>
        <td style="min-width:220px">${audio(mediaUrl(s.narrationAudio), { none: 'Not recorded' })}</td>
        <td data-st="voicedur" data-sid="${esc(s.id)}" style="min-width:170px">${durBar(sd)}</td>
        <td class="num">${span && span[0] != null ? `${Number(span[0]).toFixed(2)}–${Number(span[1]).toFixed(2)} s${s.pauseAfterSec ? `<div class="note">+${Number(s.pauseAfterSec).toFixed(2)} s pause</div>` : ''}` : '—'}</td>
        <td data-st="voice" data-sid="${esc(s.id)}" style="max-width:240px">${statusHTML('voice', s.id)}</td>
        <td>${clearBtn('voice', s.id, !!s.narrationAudio, `the voice for beat ${s.index ?? i + 1}`)}</td></tr>`;
    }).join('');
    return h + '</tbody></table>';
  }
  function masterTrack(tid, rel) {
    const p = P();
    const segs = (p.scenes || []).filter((s) => s.oneTakeTrackId === tid && s.oneTakeEndSec != null);
    const end = Math.max(1, ...segs.map((s) => Number(s.oneTakeEndSec) + (Number(s.pauseAfterSec) || 0)));
    return `<div class="master"><div class="row" style="justify-content:space-between"><span class="mono note">${esc(tid)}</span><span class="mono note">${fmtSec(end)}</span></div>
      ${audio(mediaUrl(rel), { preload: 'metadata' })}
      <div class="master-strip" aria-hidden="true">${segs.map((s) => `<span style="left:${(s.oneTakeStartSec / end * 100).toFixed(2)}%;width:${((s.oneTakeEndSec - s.oneTakeStartSec) / end * 100).toFixed(2)}%" title="Beat ${s.index}">${s.index}</span>`).join('')}</div></div>`;
  }

  function vCast() {
    const p = P(); const d = D();
    const sp = p.styleProfile || {};
    const chars = p.characters || [];
    let h = `<section class="card stack"><h3>Collage style</h3>
      <div class="grid g3">
        ${fSelect('Paper texture', 'project', null, 'styleProfile.paperTexture', sp.paperTexture, OPT.paperTexture)}
        ${fSelect('Edges', 'project', null, 'styleProfile.edgeStyle', sp.edgeStyle, OPT.edgeStyle)}
        ${fSelect('Backdrop', 'project', null, 'styleProfile.backdropStyle', sp.backdropStyle, OPT.backdropStyle)}
      </div>
      <div class="grid g2">
        <div class="stack"><div class="lbl">Palette <small>up to 8 swatches</small></div>${paletteEditor(sp.palette || [])}</div>
        <div class="stack">
          ${fText('Character bible', 'project', null, 'styleProfile.characterBible', sp.characterBible || '', { rows: 6 })}
          ${fText('Style notes', 'project', null, 'styleProfile.styleNotes', sp.styleNotes || '', { rows: 4 })}
        </div>
      </div>
      <p class="note" style="margin:0">Style changes mark existing sheets and keyframes out of date; they stay until you clear them.</p>
    </section>
    <h2 class="section-title">Cast sheets <small>${chars.length} character${chars.length === 1 ? '' : 's'}</small></h2>
    <div class="grid g2">`;
    h += chars.map((c) => {
      const beats = (p.scenes || []).filter((s) => (s.characterIds || []).includes(c.id));
      return `<section class="card char-card" id="char-${esc(c.id)}">
        <div class="char-head"><h3 style="margin:0">${esc(c.name || c.id)}</h3><span class="mono note">${esc(c.id)}</span></div>
        ${thumb(mediaUrl(c.referenceSheetImage), `${c.name || c.id} · cast sheet`, { group: 'sheets', ph: 'No sheet yet', cls: 'sheet' })}
        <div data-st="sheet" data-sid="${esc(c.id)}">${statusHTML('sheet', c.id)}</div>
        <div class="grid g2">${fText('Name', 'character', c.id, 'name', c.name)}${fText('Role', 'character', c.id, 'role', c.role || '')}</div>
        ${fText('Description', 'character', c.id, 'description', c.description || '', { rows: 5 })}
        <div class="row tight"><span class="note">In beats:</span>${beats.map((s) => `<a class="chip static" href="#/${enc(S.key)}/keyframes/kf-${enc(s.id)}">${pad(s.index)}</a>`).join('') || '<span class="note">none</span>'}<span class="spacer"></span>${clearBtn('sheet', c.id, !!c.referenceSheetImage, `${c.name || c.id}’s sheet`)}</div>
      </section>`;
    }).join('') || '<div class="empty-state">No characters. The storyboard names the cast.</div>';
    h += '</div>';
    if (p.referenceSheetImage) {
      h += `<h2 class="section-title">Project sheet <small>Paperwing’s single cast sheet, used where characters have no sheet of their own</small></h2>
      <section class="card" style="max-width:640px">${thumb(mediaUrl(p.referenceSheetImage), 'Project cast sheet', { group: 'sheets' })}
        <div class="row" style="margin-top:10px"><span class="badge ${d.legacySheet.exists ? 'fresh' : 'missing'}">${d.legacySheet.exists ? 'On disk' : 'File missing'}</span><span class="spacer"></span>${clearBtn('legacySheet', null, true, 'the project sheet')}</div></section>`;
    }
    return h;
  }
  function paletteEditor(pal) {
    const rows = pal.map((sw, i) => {
      const hex = '#' + String(sw.hex || '888888').replace('#', '').slice(0, 6);
      return `<div class="swatch-row" data-i="${i}">
        <input type="color" value="${esc(hex.toLowerCase())}" data-swatch="hex" aria-label="Swatch ${i + 1} colour" ${disCtl()}>
        <input type="text" value="${esc(sw.name || '')}" data-swatch="name" aria-label="Swatch ${i + 1} name" placeholder="Name" ${disText()}>
        <input type="text" class="usage" value="${esc(sw.usage || '')}" data-swatch="usage" aria-label="Swatch ${i + 1} usage" placeholder="Where it is used" ${disText()}>
        <button class="icon-btn" type="button" data-action="swatch-del" data-i="${i}" aria-label="Remove swatch ${i + 1}" ${disCtl()}>✕</button></div>`;
    }).join('');
    return `<div class="palette-editor" id="paletteEditor">${rows}<div><button class="btn small" type="button" data-action="swatch-add" ${READONLY || jobRunning() || pal.length >= 8 ? 'disabled' : ''}>+ Add swatch</button></div></div>`;
  }

  function sheetsUsed(s, sd) {
    const tagged = sd.keyframe.tagged || [];
    const mode = sd.keyframe.resolvedMode || s.referenceMode || 'auto';
    if (mode === 'style-only') return `<div class="sheets-used">Style only: no cast sheets sent${tagged.length ? ` (${tagged.length} tagged)` : ''}</div>`;
    if (!tagged.length) {
      const legacy = mediaUrl(P().referenceSheetImage);
      return `<div class="sheets-used">${legacy ? `<span class="mini">${`<img src="${esc(legacy)}" alt="Project sheet" loading="lazy"><button type="button" data-zoom="${esc(legacy)}" data-cap="Project sheet" data-group="kfsheets" aria-label="Enlarge the project sheet"></button>`}</span>Project sheet` : 'No cast tagged'}</div>`;
    }
    return `<div class="sheets-used"><span>Sheets${sd.keyframe.resolvedMode ? ` (${esc(label('referenceMode', sd.keyframe.resolvedMode))})` : ''}:</span>${tagged.map((cid) => {
      const c = charP(cid); const u = mediaUrl(c && c.referenceSheetImage);
      const nm = (c && c.name) || cid;
      return `<span class="row tight" style="gap:4px"><span class="mini">${u ? `<img src="${esc(u)}" alt="${esc(nm)} sheet" loading="lazy"><button type="button" data-zoom="${esc(u)}" data-cap="${esc(nm)} · cast sheet" data-group="kfsheets" aria-label="Enlarge ${esc(nm)}’s sheet"></button>` : ''}</span>${esc(nm)}</span>`;
    }).join('')}</div>`;
  }
  function vKeyframes() {
    const p = P(); const d = D();
    return `<div class="grid gauto">` + (p.scenes || []).map((s, i) => {
      const sd = d.scenes[i]; const n = s.index ?? i + 1;
      const corner = sd.keyframe.pilotArt ? '<span class="badge info">Pilot art</span>' : '';
      return `<article class="card kf-card" id="kf-${esc(s.id)}">
        <div class="kf-title"><b>${pad(n)} · ${esc(s.title || '')}</b><span class="mono">${esc(label('backgroundTone', s.backgroundTone))}</span></div>
        ${thumb(mediaUrl(s.keyframeImage), `Beat ${n} · ${s.title || ''}`, { group: 'kf', ph: 'No keyframe yet', corner })}
        <div data-st="keyframe" data-sid="${esc(s.id)}">${statusHTML('keyframe', s.id)}</div>
        ${sheetsUsed(s, sd)}
        ${fText('Visual prompt', 'scene', s.id, 'visualPrompt', s.visualPrompt, { rows: 5 })}
        <div class="grid g2">${fSelect('Background', 'scene', s.id, 'backgroundTone', s.backgroundTone, OPT.backgroundTone)}${fSelect('Cast reference', 'scene', s.id, 'referenceMode', s.referenceMode || 'auto', OPT.referenceMode)}</div>
        <div class="row">${sd.keyframe.pilotArt ? '<span class="note">Paperwing’s bundled pilot art</span>' : ''}<span class="spacer"></span>${clearBtn('keyframe', s.id, !!s.keyframeImage, `the keyframe for beat ${n}`)}</div>
      </article>`;
    }).join('') + '</div>';
  }

  function frameStrip(s, n, group, cls = 'frames') {
    const kf = mediaUrl(s.keyframeImage);
    const ref = `<figure class="ref">${thumb(kf, `Beat ${n} · keyframe`, { group, ph: 'No keyframe' })}<figcaption>keyframe</figcaption></figure>`;
    if (!s.videoClipUrl) return `<div class="${cls}">${ref}${FRAME_PCTS.map((pc) => `<figure>${thumb(null, '', { ph: '—' })}<figcaption>${pc}%</figcaption></figure>`).join('')}</div>`;
    return `<div class="${cls}">${ref}${FRAME_PCTS.map((pc) => `<figure>${frameThumb(s, n, pc, group)}<figcaption>${pc}%</figcaption></figure>`).join('')}</div>`;
  }
  function frameThumb(s, n, pc, group) {
    const cap = `Beat ${n} · clip at ${pc}%`;
    if (!(S.data && S.data.frames === 'video')) return thumb(frameUrl(s.videoClipUrl, pc), cap, { group, ph: 'No frame' });
    // hosted: no ffmpeg, so the frame is the clip itself, loaded when it scrolls into view and seeked to pc %
    const url = mediaUrl(s.videoClipUrl);
    if (!url) return thumb(null, '', { ph: 'Clip file missing' });
    return `<div class="thumb"><video class="frame" muted playsinline preload="none" data-frame="${esc(url)}" data-pct="${pc}" aria-label="${esc(cap)}"></video><button class="zoom" type="button" data-zoom="${esc(url)}" data-kind="video" data-pct="${pc}" data-cap="${esc(cap)}" data-group="${esc(group)}" aria-label="Enlarge: ${esc(cap)}"></button></div>`;
  }
  const seekTo = (v, pct) => { const d = v.duration; if (isFinite(d) && d > 0) v.currentTime = Math.max(0.01, Math.min(d - 0.05, (d * pct) / 100)); };
  function loadFrame(v) {
    const pct = Number(v.dataset.pct) || 0;
    v.addEventListener('loadedmetadata', () => seekTo(v, pct), { once: true });
    v.addEventListener('error', () => { const t = v.closest('.thumb'); if (t && !t.querySelector('.ph')) t.insertAdjacentHTML('beforeend', '<div class="ph">Frame unavailable</div>'); }, { once: true });
    v.preload = 'metadata';
    v.src = v.dataset.frame;
  }
  const frameObs = 'IntersectionObserver' in window
    ? new IntersectionObserver((ents) => ents.forEach((e) => { if (e.isIntersecting) { frameObs.unobserve(e.target); loadFrame(e.target); } }), { rootMargin: '400px 0px' })
    : null;
  function wireFrames() {
    if (frameObs) frameObs.disconnect();
    $$('video[data-frame]', $('#view')).forEach((v) => { if (!v.getAttribute('src')) { if (frameObs) frameObs.observe(v); else loadFrame(v); } });
  }
  function vClips() {
    const p = P(); const d = D();
    return `<div class="stack">` + (p.scenes || []).map((s, i) => {
      const sd = d.scenes[i]; const n = s.index ?? i + 1;
      const clip = mediaUrl(s.videoClipUrl);
      const player = clip
        ? `<video class="player" controls preload="metadata" playsinline src="${esc(clip)}" poster="${esc(mediaUrl(s.keyframeImage) || '')}"></video>`
        : `<div class="thumb"><div class="ph">${s.motionMode === 'cutout-2d' ? 'Cut-out 2D: the film moves the still keyframe' : 'No clip yet'}</div></div>`;
      return `<article class="card clip-row" id="clip-${esc(s.id)}">
        <div class="clip-pair">
          <div class="kf-title"><b>${pad(n)} · ${esc(s.title || '')}</b><span data-st="cliplen" data-sid="${esc(s.id)}">${clipLen(sd)}</span></div>
          ${player}
          ${frameStrip(s, n, 'clip-' + s.id)}
        </div>
        <div class="stack">
          <div data-st="clip" data-sid="${esc(s.id)}">${statusHTML('clip', s.id)}</div>
          ${sheetsUsed(s, sd)}
          ${fText('Motion prompt', 'scene', s.id, 'motionPrompt', s.motionPrompt, { rows: 6 })}
          <div class="grid g2">${fSelect('Motion', 'scene', s.id, 'motionMode', s.motionMode || 'cutout-2d', OPT.motionMode)}${fNum('Storyboard length (s)', 'scene', s.id, 'durationSec', s.durationSec, 3, 15, 1)}</div>
          <div class="row"><a class="note" href="#/${enc(S.key)}/drift/drift-${enc(s.id)}">Drift check →</a><span class="spacer"></span>${clearBtn('clip', s.id, !!s.videoClipUrl, `the clip for beat ${n}`)}</div>
        </div>
      </article>`;
    }).join('') + '</div>';
  }

  function vMusic() {
    const p = P(); const d = D();
    const scenes = p.scenes || [];
    let h = `<div class="grid g2"><section class="card stack"><h3>Mix</h3>
      ${fRange('Music volume under the narration', 'project', null, 'musicVolume', p.musicVolume ?? 0.28)}
      <div><div class="note" style="margin-bottom:6px">Mood by beat</div><div class="timeline" style="height:30px" aria-hidden="true">${scenes.map((s, i) => `<span class="seg-t" style="flex:${Math.max(1, d.scenes[i].effective)};--mood:var(--mood-${d.scenes[i].mood})"><span>${s.index ?? i + 1}</span></span>`).join('')}</div></div>
    </section>
    <section class="card stack"><h3>Score brief <small>the Director’s overall music prompt</small></h3>
      ${fText('Music prompt', 'project', null, 'musicPrompt', p.musicPrompt || '', { rows: 5, hint: 'Older projects use this one cue for every beat (as the heroic & warm cue).' })}
    </section></div>
    <h2 class="section-title">Mood cues <small>${d.usedMoods.length} of 3 used</small></h2><div class="grid g3">`;
    h += MOODS.map((m) => {
      const c = d.cues[m];
      return `<section class="card cue ${c.used ? '' : 'unused'}" style="--mood:var(--mood-${m})" id="cue-${m}">
        <h3 style="margin:0">${esc(label('musicMood', m))}<small>${esc(MOOD_NOTE[m])}</small></h3>
        <div class="note">${c.used ? `Beats ${c.beats.join(', ')}` : 'Not used by any beat'}</div>
        ${audio(mediaUrl(c.audio), { none: 'Not made yet', preload: 'metadata' })}
        <div data-st="cue" data-sid="${m}">${statusHTML('cue', m)}</div>
        ${fText('Cue prompt', 'cue', m, 'prompt', c.prompt, { rows: 6 })}
        <div class="row"><span class="spacer"></span>${clearBtn('cue', m, !!c.audio, `the ${label('musicMood', m).toLowerCase()} cue`)}</div>
      </section>`;
    }).join('');
    return h + '</div>';
  }

  const LOCALE_NAME = { en: 'English', zh: 'Chinese' };
  // a dub's film (manifest "dub", Paperwing's audio locales): master_<locale>.webm/.mp4 next to the main film
  const filmNote = (file) => { const m = /^master_([a-z]{2})\.(mp4|webm)$/.exec(file); return m ? `${LOCALE_NAME[m[1]] || m[1]} narration` : 'other'; };
  function vScreening() {
    const p = P(); const d = D();
    const films = d.films || [];
    const main = films.find((f) => f.main && f.format === 'mp4') || films.find((f) => f.format === 'mp4') || films[0];
    const scenes = p.scenes || [];
    const total = d.runtime || 1;
    let t = 2.6;
    const segs = [`<button type="button" class="seg-t card-t" style="flex:2.6" data-action="seek" data-t="0" aria-label="Title card at 0:00"><span>Title</span></button>`];
    scenes.forEach((s, i) => {
      const sd = d.scenes[i];
      const kf = mediaUrl(s.keyframeImage);
      segs.push(`<button type="button" class="seg-t" style="flex:${sd.effective};--mood:var(--mood-${sd.mood})" data-action="seek" data-t="${t.toFixed(2)}" aria-label="Beat ${s.index ?? i + 1} at ${fmtSec(t)}" title="Beat ${s.index ?? i + 1} · ${esc(s.title || '')} · ${fmtSec(t)} · ${sd.effective.toFixed(1)} s">${kf ? `<img src="${esc(kf)}" alt="" loading="lazy">` : ''}<span>${s.index ?? i + 1}</span></button>`);
      t += sd.effective;
    });
    segs.push(`<button type="button" class="seg-t card-t" style="flex:3.5" data-action="seek" data-t="${t.toFixed(2)}" aria-label="End card at ${fmtSec(t)}"><span>End</span></button>`);
    const sp = d.spend;
    let h = `<div class="film-wrap">
      <div class="stack">
        ${main ? `<video class="player" id="filmPlayer" controls preload="metadata" playsinline src="${esc(mediaUrl(main.file) || '')}" poster="${esc(mediaUrl(p.coverImage) || mediaUrl((scenes[0] || {}).keyframeImage) || '')}"></video>` : `<div class="thumb"><div class="ph">No film yet. Export renders it from the beats’ media (free).</div></div>`}
        <div><div class="timeline" id="timeline">${segs.join('')}<span class="playhead" id="playhead" style="left:0"></span></div>
        <div class="tl-scale"><span>0:00</span><span>title 2.6 s · ${scenes.length} beats · end card 3.5 s · 0.9 s dissolves</span><span>${fmtSec(total)}</span></div></div>
      </div>
      <div class="stack">
        <section class="card stack"><h3>${esc(p.title)}${p.nativeTitle ? ` <span class="zh" style="color:var(--ink-muted)">${esc(p.nativeTitle)}</span>` : ''}</h3>
          <div data-st="film">${statusHTML('film')}</div>
          <div class="kpis"><div class="kpi"><span class="eyebrow">Runtime</span><span class="v">${fmtSec(d.runtime)}</span></div><div class="kpi"><span class="eyebrow">Clips</span><span class="v">${d.stages.clips.done}/${d.stages.clips.total}</span></div></div>
          <div class="note">Captions: ${esc(label('captionMode', p.captionMode || 'bilingual'))} · music at ${Math.round((p.musicVolume ?? 0.28) * 100)}% · voice ${esc(p.voiceName || '')}</div>
          ${films.length ? `<table class="ledger"><thead><tr><th>File</th><th class="r">Size</th><th>Made</th></tr></thead><tbody>${films.map((f) => { const u = downloadUrl(f.file); const play = mediaUrl(f.file); return `<tr><td>${u ? `<a href="${esc(u)}" download>${esc(f.file)}</a>` : esc(f.file)}${f.main ? '' : ` <span class="note">(${esc(filmNote(f.file))})</span>`}${play ? ` <button class="btn small ghost" type="button" data-action="play-film" data-src="${esc(play)}" title="Play this file above">▶</button>` : ''}</td><td class="r">${mb(f.bytes)}</td><td class="note">${esc(when(f.mtime))}</td></tr>`; }).join('')}</tbody></table>` : ''}
        </section>
      </div>
    </div>
    <h2 class="section-title">Spend <small>from spend.json · ${sp.calls} call${sp.calls === 1 ? '' : 's'}${sp.first ? ` · ${esc(when(sp.first))} to ${esc(when(sp.last))}` : ''}</small></h2>
    <div class="grid g2">
      <section class="card"><div class="row" style="align-items:baseline;margin-bottom:10px"><span class="big-num">${usd(sp.total_usd)}</span><span class="note">in all</span></div>
        <table class="ledger"><thead><tr><th>Model</th><th class="r">Calls</th><th class="r">USD</th></tr></thead><tbody>${sp.by_model.map((r) => `<tr><td class="mono" style="font-size:12px">${esc(r.model)}${r.estimate ? ' <span class="badge plain" title="Price is an estimate">est.</span>' : ''}</td><td class="r">${r.calls}</td><td class="r">${usd(r.usd)}</td></tr>`).join('') || '<tr><td colspan="3" class="note">No paid calls recorded.</td></tr>'}</tbody>
        <tfoot><tr><td>Total</td><td class="r">${sp.calls}</td><td class="r">${usd(sp.total_usd)}</td></tr></tfoot></table></section>
      <section class="card"><h3>By step</h3><table class="ledger"><thead><tr><th>Step</th><th class="r">Calls</th><th class="r">USD</th></tr></thead><tbody>${sp.by_purpose.map((r) => `<tr><td>${esc(r.purpose)}</td><td class="r">${r.calls}</td><td class="r">${usd(r.usd)}</td></tr>`).join('') || '<tr><td colspan="3" class="note">—</td></tr>'}</tbody></table></section>
    </div>`;
    return h;
  }

  // ---- drift check (verdicts live in this browser's localStorage, keyed by the clip file)
  const driftKey = (s) => `pw-drift:${P().id}:${s.id}:${s.videoClipUrl}`;
  function driftGet(s) { try { return localStorage.getItem(driftKey(s)) || ''; } catch (e) { return ''; } }
  function driftSet(s, v) { try { if (v) localStorage.setItem(driftKey(s), v); else localStorage.removeItem(driftKey(s)); } catch (e) { /* private mode */ } }
  function driftCounts() {
    const scenes = (P().scenes || []).filter((s) => s.videoClipUrl);
    let reviewed = 0; let drift = 0;
    scenes.forEach((s) => { const v = driftGet(s); if (v) reviewed++; if (v === 'drift') drift++; });
    return { total: scenes.length, reviewed, drift };
  }
  // ------------------------------------------------------------------------------------------ history (bucket)
  function loadHistory() {
    if (S.histLoading === S.key) return;
    const key = S.key;
    S.histLoading = key;
    api.history(key).then((h) => { S.hist = h; }).catch((e) => { S.hist = { key, error: e.message }; })
      .finally(() => { S.histLoading = null; if (S.key === key && S.view === 'history') renderView(); });
  }
  function vHistory() {
    const st = S.data.storage;
    if (!st) return `<div class="empty-state">Versions are kept for films in the bucket. This folder is ${esc(onBranch())}, where git keeps its history.</div>`;
    const H = S.hist;
    if (!H || H.key !== S.key || (!H.error && H.current !== st.version)) { loadHistory(); return '<div class="loading">Loading versions…</div>'; }
    if (H.error) return `<div class="empty-state err">${esc(H.error)}</div>`;
    const exp = st.area === 'experiments';
    const first = H.versions.find((v) => v.version === 1) || {};
    const origin = exp && /^films\/([^@]+)/.exec(first.parent || '');
    let h = '';
    if (exp) {
      const v = st.verdict || '';
      const chip = (val, label) => `<button type="button" class="chip" data-action="verdict" data-v="${val}" aria-pressed="${v === val}" ${disCtl()}>${label}</button>`;
      h += `<section class="card stack" style="margin-bottom:16px"><h3>Experiment ${esc(st.film)}</h3>
        <p class="note" style="margin:0">${first.parent ? `Started from <b>${esc(first.parent)}</b>. ` : 'Started from scratch. '}Its files are kept forever; its rendered films for 30 days. The official film changes only when this is promoted.</p>
        <div class="verdict" role="group" aria-label="Verdict">${chip('pass', 'Passes')}${chip('unsure', 'Unsure')}${chip('fail', 'Fails')}</div>
        <div class="field"><label class="lbl" for="histNote">What changed, and how it looks</label><textarea id="histNote" rows="3" ${disCtl()}>${esc(st.note || '')}</textarea></div>
        <div class="row"><button class="btn small" type="button" data-action="save-note" ${disCtl()}>Save note</button>
        ${origin ? `<button class="btn primary" type="button" data-action="promote" data-film="${esc(origin[1])}" ${disCtl()}>Promote to ${esc(origin[1])}</button><span class="note">Makes this version ${st.version} the next version of the official film (files are copied, not made again).</span>` : ''}</div></section>`;
    }
    const rows = H.versions.map((v) => {
      const cur = v.version === H.current;
      const by = v.link ? `<a href="${esc(v.link)}" target="_blank" rel="noopener">${esc(v.by || '')}</a>` : esc(v.by || '');
      const act = cur ? '<span class="badge plain">current</span>'
        : `<button class="btn small" type="button" data-action="restore" data-v="${v.version}" ${disCtl()} title="Save version ${v.version} again as the newest version">Restore</button>`;
      return `<tr${cur ? ' class="current"' : ''}><td class="mono">v${v.version}</td><td class="note">${esc(when(v.saved))}</td><td>${by}</td><td>${esc(v.what || '')}${v.verdict ? ` <span class="badge plain">${esc(v.verdict)}</span>` : ''}${v.restoredFrom ? ` <span class="note">(from v${esc(v.restoredFrom)})</span>` : ''}</td><td class="r">${usd(v.usd || 0)}</td><td class="r">${v.clips ?? ''}/${v.beats ?? ''}</td><td>${act}</td></tr>`;
    }).join('');
    h += `<section class="card"><table class="ledger history"><thead><tr><th>Version</th><th>Saved</th><th>By</th><th>What changed</th><th class="r">Spent so far</th><th class="r">Clips</th><th></th></tr></thead><tbody>${rows}</tbody></table>
      <p class="note">Stored in <span class="mono">gs://${esc(st.bucket)}/${esc(st.area)}/${esc(st.film)}/</span>. Media files are never overwritten: a new take adds a file, so every version above can be restored.</p></section>`;
    return h;
  }
  async function doRestore(btn) {
    const v = Number(btn.dataset.v);
    const ok = await ask({ title: `Restore version ${v}?`, ok: 'Restore it',
      html: `<p>Version ${v} becomes the newest version (${S.data.storage.version + 1}). Nothing is deleted: the current version stays in the history and can be restored again.</p><p class="note">The spend ledger and the latest rendered film stay as they are; export again for a film that matches.</p>` });
    if (!ok) return;
    try { S.data = await api.post(S.key, 'restore', { version: v }); S.hist = null; syncAccess(); toast(`Restored version ${v}.`); renderAll(); } catch (e) { toast(e.message, 'error'); }
  }
  async function doMark(body) {
    try { S.data = await api.post(S.key, 'mark', body); S.hist = null; syncAccess(); toast('Saved.'); renderAll(); } catch (e) { toast(e.message, 'error'); }
  }
  async function doPromote(btn) {
    const film = btn.dataset.film;
    const ok = await ask({ title: `Promote to ${film}?`, ok: 'Promote',
      html: `<p>This experiment's version ${S.data.storage.version} becomes the next version of the official film <b>${esc(film)}</b>. Its files are copied inside the bucket; nothing is generated or paid for.</p><p class="note">The film's earlier versions stay in its history and can be restored.</p>` });
    if (!ok) return;
    try {
      const r = await api.post(S.key, 'promote', { film });
      toast(`${film} is now at version ${r.version}.`);
      S.state = await api.state();
      location.hash = `#/${enc(r.key)}/history`;
    } catch (e) { toast(e.message, 'error'); }
  }

  function vDrift() {
    const p = P(); const d = D();
    const scenes = (p.scenes || []).map((s, i) => [s, d.scenes[i]]).filter(([s]) => s.videoClipUrl);
    const c = driftCounts();
    let h = `<div class="callout info" style="margin-bottom:16px">Omni sometimes ignores the keyframe as its first frame, and late in long clips with several characters it can drift off-model. Look along each row: the sheets and keyframe on the left are the reference. <b>${c.reviewed} of ${c.total}</b> clips reviewed${c.drift ? `, <b>${c.drift}</b> marked as drifting` : ''}. Marks are kept in this browser.</div><div class="stack">`;
    h += scenes.map(([s, sd]) => {
      const n = s.index ?? 0; const v = driftGet(s);
      const many = (sd.keyframe.tagged || []).length > 1;
      const long = (s.videoDurationSec || 0) > 10;
      return `<article class="card drift-row" id="drift-${esc(s.id)}">
        <div class="side"><b style="font-family:var(--font-display);font-size:16px">${pad(n)} · ${esc(s.title || '')}</b>
          <span class="note">${s.videoDurationSec || '?'} s clip · ${(sd.keyframe.tagged || []).length} in cast${many && long ? ' · <b style="color:var(--amber)">long, several characters</b>' : ''}</span>
          ${sheetsUsed(s, sd)}
          <div class="verdict" role="group" aria-label="Verdict for beat ${n}">
            <button type="button" class="chip" data-action="drift" data-sid="${esc(s.id)}" data-v="ok" aria-pressed="${v === 'ok'}">On-model</button>
            <button type="button" class="chip" data-action="drift" data-sid="${esc(s.id)}" data-v="drift" aria-pressed="${v === 'drift'}">Drifts</button>
          </div>
          <div data-st="clip" data-sid="${esc(s.id)}">${statusHTML('clip', s.id)}</div>
        </div>
        ${frameStrip(s, n, 'drift-' + s.id, 'frames drift-grid')}
      </article>`;
    }).join('') || '<div class="empty-state">No clips yet.</div>';
    return h + '</div>';
  }

  // ---- auto produce
  function vAuto() {
    const p = P(); const d = D();
    if (!S.autoStages) S.autoStages = PIPE.slice();
    const st = d.stages;
    const stInfo = { storyboard: st.story, voices: st.voice, sheets: st.cast, keyframes: st.keyframes, videos: st.clips, music: st.music };
    const dis = READONLY || jobRunning() ? 'disabled' : '';
    const lock = HOSTED() ? 'disabled' : ''; // hosted: the manifest decides the mode, and a run makes every stage
    const manifests = S.data.manifests || [];
    let h = `<div class="grid g2" style="align-items:start">
      <div class="stack">
        <section class="card stack"><h3>Mode</h3>
          <div class="mode-cards" role="radiogroup" aria-label="Auto Produce mode">
            <label class="mode-card"><input type="radio" name="automode" value="smart-complete" data-auto="mode" ${S.autoMode === 'smart-complete' ? 'checked' : ''} ${jobRunning() || lock ? 'disabled' : ''}><span><b>Complete Missing Steps</b><small>Keeps what is done and fresh; makes what is missing, failed or marked to redo. Running it again continues a stopped run.</small></span></label>
            <label class="mode-card"><input type="radio" name="automode" value="fresh-rebuild" data-auto="mode" ${S.autoMode === 'fresh-rebuild' ? 'checked' : ''} ${jobRunning() || lock ? 'disabled' : ''}><span><b>Fresh rebuild</b><small>Re-runs the Director on the manuscript${p.castLocked ? ' (cast locked)' : ''} and remakes every voice, sheet, keyframe, clip and cue. Old files stay on disk.</small></span></label>
          </div>
          ${HOSTED() ? `<p class="note" style="margin:0">In the hosted studio a run is the folder’s manifest: its mode for the next run is ${S.data.runMode === 'fresh-rebuild' ? '<b>Fresh rebuild</b> (a manifest rebuilds once per folder)' : '<b>Complete Missing Steps</b>'}.</p>` : ''}
        </section>
        <section class="card stack"><h3>Stages</h3>
          <div class="stage-checks">${PIPE.map((k) => { const x = stInfo[k]; return `<label class="stage-check"><input type="checkbox" data-auto="stage" value="${k}" ${S.autoStages.includes(k) ? 'checked' : ''} ${dis || lock}><span><b>${esc(PIPE_LABEL[k])}</b><small>${x ? `${x.done}/${x.total}${x.redo ? ` · ${x.redo} redo` : ''}${x.outdated ? ` · ${x.outdated} out of date` : ''}` : ''}</small></span></label>`; }).join('')}</div>
          <p class="note" style="margin:0">Stages run in pipeline order. Out-of-date assets (an input edited after they were made) are kept by Paperwing until you clear them; “redo” ones are remade.</p>
        </section>
      </div>
      <div class="stack">
        <section class="card estimate" id="estBox"><h3>Estimate</h3><div class="loading" style="padding:10px">…</div></section>
        <section class="card stack"><h3>${HOSTED() ? 'Run in GitHub Actions' : 'Run here'} <small>paid · Gemini</small></h3>
          ${SNAP ? '<p class="note" style="margin:0">Read-only snapshot: runs happen in the live studio or the workflow.</p>'
            : HOSTED() ? hostedRunCard()
            : S.data.hasKey ? `<div class="grid g2">
              <div class="field"><label for="autoBudget" class="lbl">Spend cap for this run (USD)</label><input id="autoBudget" type="number" min="0.5" step="0.5" ${dis}></div>
              <div class="field"><label for="autoMinutes" class="lbl">Time limit (minutes)</label><input id="autoMinutes" type="number" min="5" step="5" value="150" ${dis}></div></div>
              <div class="row"><button class="btn primary" type="button" data-action="auto-run" ${dis}>▶ Auto Produce</button><span class="note">Asks you to confirm the estimate first. Spend is logged to spend.json.</span></div>`
            : `<div class="callout info">This server has no <span class="mono">GEMINI_API_KEY</span>, so paid steps run in GitHub Actions with the repo secret. Dispatch a manifest below; when it finishes, fetch its folder and open it here.</div>`}
        </section>
      </div>
    </div>
    <h2 class="section-title">Manifests <small>paperwing/runs/ · the workflow names its output folder after the manifest</small></h2>`;
    h += manifests.length ? `<div class="grid g2">${manifests.map((m) => manifestCard(m)).join('')}</div>` : '<div class="empty-state">No manifest in paperwing/runs/ matches this folder. Copy one (pilot or custom story, with budget_usd and minutes) to dispatch a run.</div>';
    return h;
  }
  function hostedRunCard() {
    const m = (S.data.manifests || []).find((x) => x.continues);
    if (!m) return '<div class="callout info">No manifest in <span class="mono">paperwing/runs/</span> writes this folder, so there is nothing to run for it here. A manifest below can start a new folder.</div>';
    const dis = canRun() && !jobRunning() ? '' : 'disabled';
    return `<p class="note" style="margin:0">Runs <span class="mono">${esc(m.path)}</span> with the Generate assets workflow on <span class="mono">${esc(S.state.branch)}</span>: every stage, up to 12 new images, within the manifest’s budget (${m.budget_usd != null ? `${usd(m.budget_usd)} for the folder in all` : 'none set'}${m.minutes ? `, ${m.minutes} min` : ''}). It saves to generated-assets/${esc(m.name)} and renders the film once every beat has a clip.</p>
      <div class="row"><button class="btn primary" type="button" data-action="dispatch" data-kind="run" data-manifest="${esc(m.path)}" ${dis}>▶ Run in Actions…</button><button class="btn" type="button" data-action="dispatch" data-kind="dry" data-manifest="${esc(m.path)}" ${dis}>Dry run</button><span class="note">${READONLY ? esc(roWhy()) : 'Shows the estimate and budget first.'}</span></div>`;
  }
  function manifestCard(m) {
    const cmd = (c, lbl) => `<div><div class="note" style="margin-bottom:4px">${esc(lbl)}</div><pre class="cmd"><button type="button" class="copy" data-action="copy" data-text="${esc(c)}">Copy</button>${esc(c)}</pre></div>`;
    return `<section class="manifest"><h4><span class="mono">${esc(m.path)}</span>${m.continues ? '<span class="badge fresh">this folder</span>' : '<span class="badge plain">new folder</span>'}<span class="badge info">${esc(m.mode === 'fresh-rebuild' ? 'Fresh rebuild' : 'Complete Missing Steps')}</span></h4>
      <div class="note">${m.budget_usd != null ? `Budget ${usd(m.budget_usd)}` : 'No budget set'}${m.minutes ? ` · ${m.minutes} min` : ''}${m.continues ? ' · a re-run continues this folder without paying twice' : ` · writes generated-assets/${esc(m.name)}`}</div>
      ${HOSTED() ? `<div class="row"><button class="btn small primary" type="button" data-action="dispatch" data-kind="run" data-manifest="${esc(m.path)}" ${canRun() && !jobRunning() ? '' : 'disabled'} title="${esc(READONLY ? roWhy() : 'Shows the estimate and budget first')}">▶ Run in Actions…</button><button class="btn small" type="button" data-action="dispatch" data-kind="dry" data-manifest="${esc(m.path)}" ${canRun() ? '' : 'disabled'}>Dry run in Actions</button></div>` : ''}
      ${cmd(m.dryRun, 'Dry run first (plan and estimate, no calls)')}
      ${cmd(m.dispatch, 'Then dispatch the workflow')}
      ${cmd(m.fetch, 'Get the outputs')}</section>`;
  }
  async function updateEstimate() {
    const box = $('#estBox');
    if (!box) return;
    const seq = ++S.estSeq;
    let est;
    try {
      if (SNAP) {
        est = ((SNAP.estimates || {})[S.key] || {})[S.autoMode];
        if (est) est = { ...est, note: (est.note || '') + ' · computed for all six stages when this snapshot was built' };
      } else {
        if (!S.autoStages.length) { box.innerHTML = '<h3>Estimate</h3><p class="note">Choose at least one stage.</p>'; return; }
        est = await api.post(S.key, 'estimate', { stages: S.autoStages, mode: S.autoMode });
      }
    } catch (e) { est = null; box.innerHTML = `<h3>Estimate</h3><div class="err">${esc(e.message)}</div>`; return; }
    if (seq !== S.estSeq || !est) return;
    box.innerHTML = `<h3>Estimate</h3><div class="usd">≈ ${usd(est.usd)}</div><ul>${est.items.map((x) => `<li>${esc(x)}</li>`).join('')}</ul><div class="note">${esc(est.note || '')}</div>`;
    const b = $('#autoBudget');
    if (b && !b.dataset.touched) b.value = Math.max(1, Math.ceil(est.usd * 1.25 + 0.5));
  }

  // ------------------------------------------------------------------------------------------ render
  const RENDER = { story: vStory, voice: vVoice, cast: vCast, keyframes: vKeyframes, clips: vClips, music: vMusic, screening: vScreening, drift: vDrift, auto: vAuto, history: vHistory };
  function renderView() {
    const view = $('#view');
    const y = window.scrollY;
    view.innerHTML = RENDER[S.view]();
    window.scrollTo(0, y);
    if (S.view === 'auto') updateEstimate();
    if (S.view === 'screening') wireFilm();
    wireFrames();
  }
  function renderAll() {
    document.title = `${VIEWS[S.view].rail} · ${P().title || S.key} · Paperwing Studio`;
    renderStorySelect();
    renderRail();
    renderHead();
    renderBanner();
    renderView();
  }
  function wireFilm() {
    const v = $('#filmPlayer'); const ph = $('#playhead');
    if (!v || !ph) return;
    const total = D().runtime || 1;
    v.addEventListener('timeupdate', () => { ph.style.left = Math.min(100, (v.currentTime / Math.max(total, v.duration || total)) * 100) + '%'; });
  }

  // ------------------------------------------------------------------------------------------ edits
  function knobValue(el) {
    if (el.type === 'checkbox') return el.checked;
    if (el.type === 'number' || el.type === 'range') return el.value === '' ? null : Number(el.value);
    return el.value;
  }
  function sendChanges(make, el) {
    if (READONLY) return Promise.resolve();
    S.queue = S.queue.then(async () => {
      const changes = make();
      if (!changes || !changes.length) return;
      setSaving('Saving…');
      try {
        const res = await api.patch(S.key, changes);
        S.data = res;
        syncAccess();
        setSaving(res.changed ? 'Saved ✓' : 'No change');
        if (el && el.isConnected) { el.classList.remove('saved-flash'); void el.offsetWidth; el.classList.add('saved-flash'); }
        refreshStatus();
      } catch (err) {
        setSaving('');
        toast(err.message, 'error');
        renderView();
      }
    });
    return S.queue;
  }
  function savePalette(rerender) {
    return sendChanges(() => {
      const rows = $$('#paletteEditor .swatch-row');
      return [{ target: 'project', field: 'styleProfile.palette', value: rows.map((r) => ({
        hex: $('[data-swatch="hex"]', r).value, name: $('[data-swatch="name"]', r).value, usage: $('[data-swatch="usage"]', r).value,
      })) }];
    }).then(() => { if (rerender) renderView(); });
  }

  // ------------------------------------------------------------------------------------------ actions
  async function doClear(btn) {
    const asset = btn.dataset.asset; const id = btn.dataset.id || null;
    const ok = await ask({
      title: 'Clear & regenerate?',
      html: `<p>This drops the reference to ${esc(btn.dataset.what)} so the next run makes a new one. That run is paid.</p><p class="note">The file itself stays ${onBranch()}; nothing is deleted.</p>`,
      ok: 'Clear it',
    });
    if (!ok) return;
    try {
      S.data = await api.post(S.key, 'clear', { asset, id });
      syncAccess();
      toast('Cleared. The next run of this stage makes it again.');
      renderAll();
    } catch (e) { toast(e.message, 'error'); }
  }
  async function openRun(stages, mode) {
    if (!canRun()) return;
    let est;
    try { est = await api.post(S.key, 'estimate', { stages, mode }); } catch (e) { toast(e.message, 'error'); return; }
    const budget0 = Number(($('#autoBudget') || {}).value) || Math.max(1, Math.ceil(est.usd * 1.25 + 0.5));
    const minutes0 = Number(($('#autoMinutes') || {}).value) || 150;
    const res = await ask({
      title: mode === 'fresh-rebuild' ? 'Fresh rebuild?' : `Run ${stages.map((s) => PIPE_LABEL[s].toLowerCase()).join(', ')}?`,
      html: `<div class="estimate"><div class="usd">≈ ${usd(est.usd)}</div><ul>${est.items.map((x) => `<li>${esc(x)}</li>`).join('')}</ul><div class="note">${esc(est.note || '')}</div></div>
        ${mode === 'fresh-rebuild' ? '<div class="callout warn">Fresh rebuild replaces the storyboard and every asset reference. The old media files stay on disk.</div>' : ''}
        <div class="grid g2"><div class="field"><label for="runBudget" class="lbl">Spend cap for this run (USD)</label><input id="runBudget" type="number" min="0.5" step="0.5" value="${budget0}"></div>
        <div class="field"><label for="runMinutes" class="lbl">Time limit (minutes)</label><input id="runMinutes" type="number" min="5" step="5" value="${minutes0}"></div></div>
        <p class="note" style="margin:0">The run stops at the cap or the time limit and keeps what it made; running again continues from there. Nothing is retried in a loop.</p>`,
      ok: `Spend up to the cap`, read: () => ({ budget: Number($('#runBudget').value), minutes: Number($('#runMinutes').value) }),
    });
    if (!res) return;
    if (!(res.budget > 0)) { toast('Give a spend cap above $0.', 'error'); return; }
    try {
      const job = await api.post(S.key, 'run', { stages, mode, budget_usd: res.budget, minutes: res.minutes > 0 ? res.minutes : null });
      startJob(job);
    } catch (e) { toast(e.message, 'error'); }
  }
  async function doExport() {
    try { startJob(await api.post(S.key, 'export', {})); } catch (e) { toast(e.message, 'error'); }
  }
  // hosted: a run, an export or a dry run is a "Generate assets" dispatch of a manifest, confirmed against its plan
  async function openDispatch(kind, manifest) {
    if (!canRun()) return;
    let plan;
    try { plan = await api.post(S.key, 'plan', { manifest: kind === 'export' ? null : manifest }); } catch (e) { toast(e.message, 'error'); return; }
    const m = plan.manifest; const est = plan.estimate; const full = plan.dryRunEstimate;
    const left = plan.budgetLeft;
    const intro = kind === 'dry' ? 'A dry run prints the plan and the estimate in GitHub Actions. It makes no paid calls and saves nothing.'
      : kind === 'export' ? 'In the hosted studio, exporting runs this folder’s manifest in GitHub Actions: it first makes anything still missing (paid), then renders the WebM and MP4 once every beat has a clip.'
        : 'This runs the manifest in GitHub Actions with the repository’s Gemini key. It makes what is missing or marked to redo, saves to generated-assets, and renders the film once every beat has a clip.';
    const html = `<p style="margin-top:0">${intro}</p>
      <table class="ledger"><tbody>
        <tr><td>Manifest</td><td class="mono">${esc(m.path)}</td></tr>
        <tr><td>Saves to</td><td class="mono">generated-assets/${esc(plan.target)}${plan.continues ? '' : plan.targetExists ? ' (another folder)' : ' (a new folder)'}</td></tr>
        <tr><td>Mode</td><td>${plan.mode === 'fresh-rebuild' ? 'Fresh rebuild' : 'Complete Missing Steps'}</td></tr>
        <tr><td>Workflow on</td><td class="mono">${esc(plan.ref)}</td></tr>
        <tr><td>Budget</td><td>${plan.budget != null ? `${usd(plan.budget)} for the folder in all · ${usd(plan.spent)} spent · <b>${usd(Math.max(0, left))} left</b>` : 'none set in the manifest'}</td></tr>
        ${plan.minutes ? `<tr><td>Time limit</td><td>${esc(plan.minutes)} min</td></tr>` : ''}
        ${plan.clips ? `<tr><td>Clips</td><td>${plan.clips[0]} of ${plan.clips[1]} beats</td></tr>` : ''}
      </tbody></table>
      ${est ? `<div class="estimate"><div class="usd">≈ ${usd(est.usd)}</div><ul>${est.items.map((x) => `<li>${esc(x)}</li>`).join('') || '<li>Nothing is missing: the run would only re-render the film.</li>'}</ul><div class="note">${esc(est.note || 'What this folder is missing, at list prices.')}</div></div>` : ''}
      ${full ? `<p class="note">The workflow prints its own figure first: ≈ ${usd(full.usd)} for the whole film (${full.beats} beats, ${full.video_seconds} s of video, ${full.images} images${full.dub_usd ? `, ${usd(full.dub_usd)} of dub` : ''}). A run makes only what is missing.</p>` : ''}
      ${plan.activeRun ? `<div class="callout warn">A run of this manifest is already ${plan.activeRun.queued ? 'queued' : 'running'} (<a href="${esc(safeHref(plan.activeRun.url))}" target="_blank" rel="noopener">open it</a>). ${kind === 'dry' ? 'This dry run will wait for it.' : 'Wait for it to finish.'}</div>` : ''}
      ${left != null && left <= 0 && kind !== 'dry' ? '<div class="callout warn">The budget is spent: the run would stop before its first paid call. Raise budget_usd in the manifest first.</div>' : ''}
      ${kind === 'dry' ? '' : '<p class="note" style="margin:0">The run stops at the budget or the time limit and saves what it made; running it again continues from there. Nothing is retried in a loop.</p>'}`;
    const ok = await ask({
      title: kind === 'dry' ? 'Dry run in GitHub Actions?' : kind === 'export' ? 'Export the film in GitHub Actions?' : 'Run in GitHub Actions?',
      html, ok: kind === 'dry' ? 'Start the dry run' : left != null ? `Run, up to ${usd(Math.max(0, left))}` : 'Run it',
    });
    if (!ok) return;
    try {
      const job = await api.post(S.key, kind === 'export' ? 'export' : 'run', kind === 'export' ? {} : { manifest: m.path, dry_run: kind === 'dry' });
      startJob(job);
      toast(kind === 'dry' ? 'Dry run dispatched.' : 'Run dispatched.');
    } catch (e) {
      if (e.data && e.data.job) startJob(e.data.job);
      toast(e.message, 'error');
    }
  }
  async function reload() {
    try { S.state = await api.state(); } catch (e) {
      if (e.status === 401 && e.data && e.data.login) { showGate(); return; }
      toast(e.message, 'error'); return;
    }
    S.data = null;
    syncAccess();
    await route();
  }
  async function doLogin() {
    const res = await ask({
      title: 'Sign in',
      html: '<p class="note" style="margin-top:0">Edits and runs need the studio password.</p><div class="field"><label for="pwField" class="lbl">Password</label><input id="pwField" type="password" autocomplete="current-password"></div>',
      ok: 'Sign in', read: () => ({ password: $('#pwField').value }), focus: '#pwField',
    });
    if (!res || !res.password) return;
    try { await api.login(res.password); toast('Signed in.'); await reload(); } catch (e) { toast(e.message, 'error'); }
  }
  async function doLogout() {
    try { await api.logout(); toast('Signed out.'); } catch (e) { toast(e.message, 'error'); }
    await reload();
  }
  function showGate() {
    READONLY = true;
    $('#drawer').hidden = true;
    $('#stageList').innerHTML = ''; $('#toolList').innerHTML = ''; $('#railFoot').innerHTML = '';
    $('#banner').hidden = true;
    $('#stageHead').innerHTML = '<div><div class="stage-kicker">Paperwing Studio</div><h1>Sign in</h1><p class="desc">This studio is private. Sign in with the viewing or the studio password.</p></div>';
    $('#view').innerHTML = '<section class="card stack" style="max-width:420px"><div class="field"><label for="gatePw" class="lbl">Password</label><input id="gatePw" type="password" autocomplete="current-password"></div><div class="row"><button class="btn primary" type="button" data-action="gate-login">Sign in</button></div></section>';
    const f = $('#gatePw');
    f.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); gateLogin(); } });
    f.focus();
  }
  async function gateLogin() {
    const pw = ($('#gatePw') || {}).value;
    if (!pw) return;
    try { await api.login(pw); await reload(); } catch (e) { toast(e.message, 'error'); }
  }

  document.addEventListener('change', (e) => {
    const el = e.target;
    if (el.matches('[data-knob]')) { sendChanges(() => [{ target: el.dataset.target, id: el.dataset.id || undefined, field: el.dataset.field, value: knobValue(el) }], el); return; }
    if (el.matches('[data-swatch]')) { savePalette(false); return; }
    if (el.matches('[data-auto="mode"]')) { S.autoMode = el.value; updateEstimate(); return; }
    if (el.matches('[data-auto="stage"]')) { S.autoStages = $$('[data-auto="stage"]').filter((x) => x.checked).map((x) => x.value); updateEstimate(); return; }
    if (el.id === 'autoBudget') el.dataset.touched = '1';
    if (el.id === 'storySelect' || el.id === 'runSelect') { go(el.value, S.view); }
  });
  document.addEventListener('input', (e) => {
    const el = e.target;
    if (el.type === 'range' && el.id) { const o = $(`[data-out="${el.id}"]`); if (o) o.textContent = Math.round(el.value * 100) + '%'; }
  });
  document.addEventListener('click', (e) => {
    const z = e.target.closest('[data-zoom]');
    if (z) { e.preventDefault(); openLightbox(z); return; }
    const a = e.target.closest('[data-action]');
    if (!a || a.disabled) return;
    const act = a.dataset.action;
    if (act === 'clear') doClear(a);
    else if (act === 'toggle-cast') {
      const sid = a.dataset.sid; const cid = a.dataset.cid;
      a.setAttribute('aria-pressed', a.getAttribute('aria-pressed') === 'true' ? 'false' : 'true');
      sendChanges(() => {
        const cur = (sceneP(sid).characterIds || []).slice();
        const next = cur.includes(cid) ? cur.filter((x) => x !== cid) : cur.concat([cid]);
        return [{ target: 'scene', id: sid, field: 'characterIds', value: next }];
      });
    } else if (act === 'swatch-add') {
      const ed = $('#paletteEditor');
      const row = document.createElement('div');
      row.className = 'swatch-row';
      row.innerHTML = '<input type="color" value="#c8a165" data-swatch="hex"><input type="text" value="New swatch" data-swatch="name"><input type="text" class="usage" value="" data-swatch="usage">';
      ed.insertBefore(row, ed.lastElementChild);
      savePalette(true);
    } else if (act === 'swatch-del') {
      a.closest('.swatch-row').remove();
      savePalette(true);
    } else if (act === 'run-stage') openRun([a.dataset.pipe], 'smart-complete');
    else if (act === 'auto-run') openRun(S.autoStages, S.autoMode);
    else if (act === 'export') doExport();
    else if (act === 'dispatch') openDispatch(a.dataset.kind, a.dataset.manifest || null);
    else if (act === 'login') doLogin();
    else if (act === 'restore') doRestore(a);
    else if (act === 'promote') doPromote(a);
    else if (act === 'verdict') doMark({ verdict: a.dataset.v });
    else if (act === 'save-note') doMark({ note: ($('#histNote') || {}).value || '' });
    else if (act === 'logout') doLogout();
    else if (act === 'gate-login') gateLogin();
    else if (act === 'play-film') { const v = $('#filmPlayer'); if (v) { v.src = a.dataset.src; v.play().catch(() => {}); v.scrollIntoView({ block: 'nearest' }); } }
    else if (act === 'seek') { const v = $('#filmPlayer'); if (v) { v.currentTime = Number(a.dataset.t) + 0.05; v.play().catch(() => {}); } }
    else if (act === 'copy') { copyText(a.dataset.text).then(() => { a.textContent = 'Copied'; setTimeout(() => { a.textContent = 'Copy'; }, 1500); }); }
    else if (act === 'drift') {
      const s = sceneP(a.dataset.sid);
      const v = a.getAttribute('aria-pressed') === 'true' ? '' : a.dataset.v;
      driftSet(s, v);
      $$(`[data-action="drift"][data-sid="${CSS.escape(s.id)}"]`).forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === v)));
      renderRail(); renderHead(true);
      const c = driftCounts();
      const info = $('.callout.info', $('#view'));
      if (info) info.innerHTML = info.innerHTML.replace(/<b>\d+ of \d+<\/b> clips reviewed(, <b>\d+<\/b> marked as drifting)?/, `<b>${c.reviewed} of ${c.total}</b> clips reviewed${c.drift ? `, <b>${c.drift}</b> marked as drifting` : ''}`);
    }
  });
  async function copyText(t) {
    try { await navigator.clipboard.writeText(t); } catch (e) {
      const ta = document.createElement('textarea'); ta.value = t; document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); } catch (e2) { /* ignore */ }
      ta.remove();
    }
  }

  // ------------------------------------------------------------------------------------------ jobs
  function startJob(view) {
    S.job = view; S.jobSince = 0;
    $('#jobLog').textContent = '';
    showDrawer(true);
    appendJob(view);
    renderAll();
    if (view.status === 'running') schedulePoll(view.pollMs ? 3000 : 800);
  }
  function schedulePoll(ms) { clearTimeout(S.pollT); S.pollT = setTimeout(poll, ms); }
  async function poll() {
    if (!S.job || SNAP) return;
    const key = S.key;
    try {
      const v = await api.job(S.job.id, S.jobSince);
      appendJob(v);
      const wasRunning = S.job.status === 'running';
      S.job = v;
      if (v.status === 'running') { schedulePoll(v.pollMs || 1000); return; }
      if (wasRunning) {
        toast(`${v.label}: ${v.status}${v.result && v.result.spent_usd != null ? ` · spent ${usd(v.result.spent_usd)}` : ''}`, v.status === 'done' ? '' : 'error');
        if (key === S.key) { S.data = await api.project(S.key, HOSTED()); syncAccess(); renderAll(); }
      } else renderBanner();
    } catch (e) { schedulePoll(HOSTED() ? 20000 : 3000); }
  }
  function appendJob(v) {
    const log = $('#jobLog');
    const near = log.scrollHeight - log.scrollTop - log.clientHeight < 40;
    if (v.replace) log.textContent = (v.lines || []).join('\n'); // hosted: the whole view of the Actions run each time
    else if (v.lines && v.lines.length) log.textContent += (log.textContent ? '\n' : '') + v.lines.join('\n');
    S.jobSince = v.total;
    const pill = $('#jobPill');
    pill.textContent = v.queued ? 'queued' : v.status; pill.className = `pill ${v.status}`;
    const link = $('#jobLink');
    if (link) { link.hidden = !v.url; if (v.url) link.href = safeHref(v.url); }
    $('#jobLabel').textContent = v.label;
    const end = v.finished || Date.now() / 1000;
    $('#jobTime').textContent = fmtSec(end - v.started);
    if (near) log.scrollTop = log.scrollHeight;
  }
  function showDrawer(open) {
    const dr = $('#drawer');
    dr.hidden = false;
    dr.classList.toggle('collapsed', !open);
    $('#drawerToggle').setAttribute('aria-expanded', String(open));
  }
  $('#drawerToggle').addEventListener('click', () => showDrawer($('#drawer').classList.contains('collapsed')));
  $('#drawerClose').addEventListener('click', () => { $('#drawer').hidden = true; });

  // ------------------------------------------------------------------------------------------ lightbox, modal, toasts
  const LB = { items: [], i: 0, back: null };
  function openLightbox(el) {
    const group = el.dataset.group || 'g';
    const item = (x) => ({ src: x.dataset.zoom, cap: x.dataset.cap, kind: x.dataset.kind || 'img', pct: Number(x.dataset.pct) || 0 });
    LB.items = $$(`[data-zoom][data-group="${CSS.escape(group)}"]`, $('#view')).map(item);
    if (!LB.items.length) LB.items = [item(el)];
    LB.i = Math.max(0, LB.items.findIndex((x) => x.src === el.dataset.zoom && x.cap === el.dataset.cap));
    LB.back = el;
    $('#lightbox').hidden = false;
    showLb();
    $('#lbClose').focus();
  }
  function showLb() {
    const it = LB.items[LB.i];
    const img = $('#lbImg'); const vid = $('#lbVid');
    if (it.kind === 'video') { // a clip frame (hosted): the clip itself, paused at that point, with controls
      img.hidden = true; img.removeAttribute('src');
      vid.hidden = false; vid.pause();
      if (vid.getAttribute('src') !== it.src) { vid.addEventListener('loadedmetadata', () => seekTo(vid, it.pct), { once: true }); vid.src = it.src; }
      else if (vid.readyState >= 1) seekTo(vid, it.pct);
    } else {
      vid.pause(); vid.hidden = true; vid.removeAttribute('src');
      img.hidden = false; img.src = it.src; img.alt = it.cap || '';
    }
    $('#lbCap').textContent = `${it.cap || ''}${LB.items.length > 1 ? `  ·  ${LB.i + 1} / ${LB.items.length}` : ''}`;
    $('#lbPrev').style.visibility = LB.items.length > 1 ? 'visible' : 'hidden';
    $('#lbNext').style.visibility = LB.items.length > 1 ? 'visible' : 'hidden';
  }
  function closeLb() { $('#lightbox').hidden = true; $('#lbImg').removeAttribute('src'); $('#lbVid').pause(); $('#lbVid').removeAttribute('src'); if (LB.back && LB.back.isConnected) LB.back.focus(); }
  const lbStep = (k) => { LB.i = (LB.i + k + LB.items.length) % LB.items.length; showLb(); };
  $('#lbClose').addEventListener('click', closeLb);
  $('#lbPrev').addEventListener('click', () => lbStep(-1));
  $('#lbNext').addEventListener('click', () => lbStep(1));
  $('#lightbox').addEventListener('click', (e) => { if (e.target.id === 'lightbox') closeLb(); });

  function ask({ title, html, ok = 'OK', cancel = 'Cancel', read, focus }) {
    const dlg = $('#modal');
    $('#modalTitle').textContent = title;
    $('#modalBody').innerHTML = html;
    $('#modalOk').textContent = ok;
    $('#modalCancel').textContent = cancel;
    return new Promise((resolve) => {
      let values = null;
      const onSubmit = (e) => { if (e.submitter && e.submitter.value === 'ok' && read) values = read(); };
      $('#modalForm').addEventListener('submit', onSubmit, { once: true });
      dlg.addEventListener('close', () => {
        const yes = dlg.returnValue === 'ok';
        resolve(yes ? (read ? values : true) : false);
      }, { once: true });
      dlg.returnValue = '';
      dlg.showModal();
      const f = focus && $(focus);
      if (f) { f.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); $('#modalOk').click(); } }); f.focus(); } else $('#modalOk').focus();
    });
  }
  function toast(msg, kind) {
    const t = document.createElement('div');
    t.className = `toast ${kind || ''}`;
    t.textContent = msg;
    $('#toasts').appendChild(t);
    setTimeout(() => t.remove(), kind === 'error' ? 7000 : 3500);
  }

  // ------------------------------------------------------------------------------------------ theme, keys
  function toggleTheme() {
    const root = document.documentElement;
    const dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    root.dataset.theme = dark ? 'light' : 'dark';
    try { localStorage.setItem('pw-studio-theme', root.dataset.theme); } catch (e) { /* ignore */ }
  }
  $('#themeBtn').addEventListener('click', toggleTheme);
  document.addEventListener('keydown', (e) => {
    if (!$('#lightbox').hidden) {
      if (e.key === 'Escape') closeLb();
      else if (e.key === 'ArrowLeft') lbStep(-1);
      else if (e.key === 'ArrowRight') lbStep(1);
      else if (e.key === 'Tab') { const f = [$('#lbClose'), $('#lbPrev'), $('#lbNext')]; const i = f.indexOf(document.activeElement); e.preventDefault(); f[(i + (e.shiftKey ? 2 : 1)) % 3].focus(); }
      return;
    }
    if ($('#modal').open || e.metaKey || e.ctrlKey || e.altKey) return;
    const tag = (e.target.tagName || '').toLowerCase();
    if (['input', 'textarea', 'select'].includes(tag) || e.target.isContentEditable) return;
    if (!S.key) return;
    const n = Number(e.key);
    if (n >= 1 && n <= ORDER.length) { go(S.key, ORDER[n - 1]); e.preventDefault(); }
    else if (e.key === 'a') go(S.key, 'auto');
    else if (e.key === 'd') go(S.key, 'drift');
    else if (e.key === 't') toggleTheme();
    else if (e.key === '[' || e.key === ']') {
      const all = ORDER.concat(['drift', 'auto']);
      const i = all.indexOf(S.view);
      go(S.key, all[(i + (e.key === ']' ? 1 : all.length - 1)) % all.length]);
    }
  });

  // ------------------------------------------------------------------------------------------ routing
  function go(key, view) { location.hash = `#/${enc(key)}/${view}`; }
  function parseHash() {
    const m = location.hash.match(/^#\/([^/]+)(?:\/([a-z]+))?(?:\/(.+))?$/);
    return m ? { key: decodeURIComponent(m[1]), view: m[2], anchor: m[3] ? decodeURIComponent(m[3]) : null } : {};
  }
  async function route() {
    const h = parseHash();
    const projects = S.state.projects;
    if (!projects.length) {
      $('#stageHead').innerHTML = '<div><div class="stage-kicker">Paperwing Studio</div><h1>No projects</h1></div>';
      $('#view').innerHTML = HOSTED()
        ? (BUCKET() ? `<div class="empty-state">No films in <span class="mono">${esc(S.state.assetsBranch)}</span> yet. A film appears once a Generate assets run has saved it.</div>`
          : `<div class="empty-state">No project folders on <span class="mono">${esc(S.state.assetsBranch || 'generated-assets')}</span>${S.state.repo ? ` of <span class="mono">${esc(S.state.repo)}</span>` : ''} match. A folder appears once a Generate assets run has saved its project.json.</div>`)
        : '<div class="empty-state">No project folders found. Start the studio with <span class="mono">--projects DIR</span> pointing at folders that hold project.json (or folders of them).</div>';
      return;
    }
    const key = h.key && projects.some((p) => p.key === h.key) ? h.key : storyGroups()[0][0].key;
    const view = RENDER[h.view] ? h.view : 'story';
    if (h.key !== key || h.view !== view) { history.replaceState(null, '', `#/${enc(key)}/${view}${h.anchor ? '/' + enc(h.anchor) : ''}`); }
    const changed = key !== S.key;
    if (changed || !S.data) {
      S.key = key;
      $('#view').innerHTML = '<div class="loading">Loading…</div>';
      try { S.data = await api.project(key); } catch (e) {
        if (e.status === 401 && e.data && e.data.login) { showGate(); return; }
        $('#view').innerHTML = `<div class="empty-state err">${esc(e.message)}</div>`; return;
      }
      syncAccess();
      S.autoStages = null; S.autoMode = 'smart-complete';
      if (HOSTED()) { S.autoStages = PIPE.slice(); S.autoMode = S.data.runMode || 'smart-complete'; }
      clearTimeout(S.pollT);
      S.job = null;
      if (S.data.job) {
        S.job = S.data.job; S.jobSince = 0;
        $('#jobLog').textContent = '';
        appendJob(S.data.job);
        showDrawer(S.data.job.status === 'running');
        if (S.data.job.status === 'running') schedulePoll(S.data.job.pollMs || 1000);
      } else { $('#drawer').hidden = true; }
    }
    const viewChanged = view !== S.view || changed;
    S.view = view;
    renderAll();
    if (h.anchor) {
      const el = document.getElementById(h.anchor);
      if (el) { el.scrollIntoView({ block: 'start' }); const f = el.querySelector('input,textarea,select,button,a,video'); if (f && !READONLY) f.focus({ preventScroll: true }); }
    } else if (viewChanged) { window.scrollTo(0, 0); }
  }
  window.addEventListener('hashchange', route);

  async function init() {
    try { S.state = await api.state(); } catch (e) {
      if (e.status === 401 && e.data && e.data.login) { showGate(); return; }
      $('#view').innerHTML = `<div class="empty-state err">Could not reach the studio server: ${esc(e.message)}</div>`;
      return;
    }
    syncAccess();
    await route();
  }
  init();
})();
