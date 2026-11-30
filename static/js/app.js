/* DeepFake & AI Detector — app.js (v2.0)
 * Handles: category selector, upload, 6-step pipeline, AI detection results,
 *          SHA-256 comparison, network graph, error handling.
 */
document.addEventListener('DOMContentLoaded', () => {
    const byId = (id) => document.getElementById(id);
    const setHidden = (id, value) => {
        const el = byId(id);
        if (el) el.hidden = Boolean(value);
    };

    /* ── Refs ─────────────────────────────────────────────────────────────── */
    const categoryCards      = [...document.querySelectorAll('.category-card')];
    const navButtons         = [...document.querySelectorAll('.nav-pill')];
    const menuToggle         = byId('menuToggle');
    const navigation         = byId('primaryNavigation');
    const newAnalysisButtons = [...document.querySelectorAll('[data-new-analysis]')];
    const uploadZone         = byId('uploadZone');
    const fileInput          = byId('fileInput');
    const imagePreview       = byId('imagePreview');
    const videoPreview       = byId('videoPreview');

    document.documentElement.classList.add('js-enabled');
    if (menuToggle) menuToggle.hidden = false;

    /* ── Category config ─────────────────────────────────────────────────── */
    const categoryConfig = {
        image: { formats: 'JPG, PNG, BMP, GIF, WebP',                accept: '.jpg,.jpeg,.png,.bmp,.gif,.webp' },
        video: { formats: 'MP4, AVI, MOV, MKV, WebM, FLV, WMV',    accept: '.mp4,.avi,.mov,.mkv,.webm,.flv,.wmv' },
        text:  { formats: 'TXT, PDF, DOC, DOCX, CSV, JSON, MD, RTF', accept: '.txt,.pdf,.doc,.docx,.csv,.json,.md,.rtf' },
    };

    const contexts = { detect: 'Media verification', network: 'File history', about: 'How it works' };
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

    /* ── State ───────────────────────────────────────────────────────────── */
    let selectedCategory = 'image';
    let selectedFile     = null;
    let previewUrl       = null;
    let busy             = false;
    let analyzedHash     = sessionStorage.getItem('analyzedHash') || '';
    let historyFile = sessionStorage.getItem('historyFile') || '';
    let graphRequest     = 0;

    /* ── Menu ────────────────────────────────────────────────────────────── */
    function closeMenu(returnFocus = false) {
        if (navigation) navigation.classList.remove('is-open');
        if (menuToggle) {
            menuToggle.setAttribute('aria-expanded', 'false');
            menuToggle.setAttribute('aria-label', 'Open navigation');
            if (returnFocus) menuToggle.focus({ preventScroll: true });
        }
    }
    if (menuToggle) menuToggle.addEventListener('click', () => {
        const open = !navigation.classList.contains('is-open');
        if (navigation) navigation.classList.toggle('is-open', open);
        menuToggle.setAttribute('aria-expanded', String(open));
        menuToggle.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
    });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && navigation && navigation.classList.contains('is-open')) closeMenu(true); });
    document.addEventListener('click',   (e) => { const hdr = byId('siteHeader'); if (hdr && !hdr.contains(e.target)) closeMenu(); });
    window.matchMedia('(min-width: 60rem)').addEventListener('change', closeMenu);

    /* ── Navigation ──────────────────────────────────────────────────────── */
    function navigateTo(name, updateUrl = true) {
        name = Object.hasOwn(contexts, name) ? name : 'detect';
        navButtons.forEach((btn) => {
            const active = btn.dataset.section === name;
            btn.classList.toggle('active', active);
            active ? btn.setAttribute('aria-current', 'page') : btn.removeAttribute('aria-current');
        });
        document.querySelectorAll('.section').forEach((s) => {
            const active = s.id === `section-${name}`;
            s.hidden = !active;
            s.classList.toggle('active', active);
        });
        document.title = `DeepFake Detector · ${contexts[name]}`;
        closeMenu();
        if (updateUrl && window.location.hash !== `#${name}`) history.pushState(null, '', `#${name}`);
        if (name === 'network') loadGraphData();
    }
    navButtons.forEach((btn) => btn.addEventListener('click', (e) => {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
        e.preventDefault();
        navigateTo(btn.dataset.section);
        byId('mainContent').focus({ preventScroll: true });
    }));
    window.addEventListener('hashchange', () => navigateTo(window.location.hash.slice(1), false));
    newAnalysisButtons.forEach((btn) => btn.addEventListener('click', () => {
        if (busy) return;
        resetUpload();
        navigateTo('detect');
        uploadZone.focus({ preventScroll: true });
        uploadZone.scrollIntoView({ behavior: reducedMotion.matches ? 'auto' : 'smooth', block: 'center' });
    }));

    /* ── Category selector ───────────────────────────────────────────────── */
    categoryCards.forEach((card) => card.addEventListener('click', () => {
        if (busy) return;
        selectedCategory = card.dataset.category;
        categoryCards.forEach((c) => {
            c.classList.toggle('active', c === card);
            c.setAttribute('aria-pressed', String(c === card));
        });
        byId('uploadFormats').textContent = categoryConfig[selectedCategory].formats;
        fileInput.accept = categoryConfig[selectedCategory].accept;
        resetUpload();
    }));

    /* ── File drag / drop / select ───────────────────────────────────────── */
    uploadZone.addEventListener('click',    () => { if (!busy) fileInput.click(); });
    fileInput.addEventListener('change',    () => { if (fileInput.files.length) handleFile(fileInput.files[0]); });
    uploadZone.addEventListener('dragover', (e) => { e.preventDefault(); if (!busy) uploadZone.classList.add('drag-over'); });
    uploadZone.addEventListener('dragleave',(e) => { if (!uploadZone.contains(e.relatedTarget)) uploadZone.classList.remove('drag-over'); });
    uploadZone.addEventListener('drop',     (e) => {
        e.preventDefault();
        uploadZone.classList.remove('drag-over');
        if (!busy && e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
    });

    function showError(message) {
        byId('uploadError').textContent = message;
        byId('uploadError').hidden = !message;
        uploadZone.setAttribute('aria-invalid', String(Boolean(message)));
    }

    function releasePreview() {
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        previewUrl = null;
        imagePreview.hidden = true;
        imagePreview.removeAttribute('src');
        if (videoPreview) {
            videoPreview.pause();
            videoPreview.hidden = true;
            videoPreview.removeAttribute('src');
            videoPreview.load();
        }
        byId('previewStage').classList.remove('has-image');
    }

    function detectCategoryByExtension(ext) {
        for (const [cat, cfg] of Object.entries(categoryConfig)) {
            if (cfg.accept.split(',').includes(ext)) return cat;
        }
        return null;
    }

    function selectCategory(cat) {
        selectedCategory = cat;
        categoryCards.forEach((c) => {
            const active = c.dataset.category === cat;
            c.classList.toggle('active', active);
            c.setAttribute('aria-pressed', String(active));
        });
        byId('uploadFormats').textContent = categoryConfig[cat].formats;
        fileInput.accept = categoryConfig[cat].accept;
    }

    function handleFile(file) {
        const ext = '.' + file.name.split('.').pop().toLowerCase();
        if (!categoryConfig[selectedCategory].accept.split(',').includes(ext)) {
            const matchedCat = detectCategoryByExtension(ext);
            if (matchedCat) {
                selectCategory(matchedCat);
            } else {
                showError(`Choose a supported ${selectedCategory === 'text' ? 'text file' : selectedCategory + ' file'}, or change the file category`);
                fileInput.value = '';
                return;
            }
        }
        const maxBytes = Number(byId('uploadLimit').dataset.bytes);
        if (file.size > maxBytes) {
            showError('This file exceeds the displayed upload limit');
            fileInput.value = '';
            return;
        }
        showError('');
        clearGraphSelection();
        selectedFile = file;
        byId('fileName').textContent = file.name;
        byId('fileSize').textContent  = formatBytes(file.size);
        uploadZone.hidden                 = true;
        byId('filePreview').hidden        = false;
        byId('actionButtons').hidden      = false;
        byId('pipelineSection').hidden    = true;
        byId('resultsSection').hidden     = true;
        releasePreview();

        if (selectedCategory === 'image') {
            previewUrl = URL.createObjectURL(file);
            imagePreview.src = previewUrl;
            imagePreview.hidden = false;
            byId('previewStage').classList.add('has-image');
        } else if (selectedCategory === 'video' && videoPreview) {
            previewUrl = URL.createObjectURL(file);
            videoPreview.src = previewUrl;
            videoPreview.hidden = false;
            byId('previewStage').classList.add('has-image');
        }
    }
    imagePreview.addEventListener('error', releasePreview);

    function clearGraphSelection() {
        analyzedHash = '';
        historyFile = '';
        sessionStorage.removeItem('historyFile');
        graphRequest++;
        sessionStorage.removeItem('analyzedHash');
    }

    function resetUpload() {
        clearGraphSelection();
        selectedFile = null;
        fileInput.value = '';
        releasePreview();
        showError('');
        uploadZone.hidden              = false;
        byId('filePreview').hidden     = true;
        byId('actionButtons').hidden   = true;
        byId('pipelineSection').hidden = true;
        byId('resultsSection').hidden  = true;
    }
    byId('btnRemove').addEventListener('click',   () => { if (busy) return; resetUpload(); uploadZone.focus(); });
    byId('btnCheck').addEventListener('click',    () => uploadAndAnalyze('check'));
    byId('btnRegister').addEventListener('click', () => uploadAndAnalyze('register'));
    window.addEventListener('pagehide', releasePreview);

    /* ── Busy state (disable all controls while processing) ─────────────── */
    function setBusy(value) {
        busy = value;
        [...categoryCards, ...newAnalysisButtons,
         byId('btnCheck'), byId('btnRegister'), byId('btnRemove')
        ].forEach((el) => { if (el) el.disabled = value; });
        byId('actionButtons').setAttribute('aria-busy', String(value));
        byId('btnCheck').lastChild.textContent = value ? ' Processing…' : 'Verify file';
    }

    /* ── Pipeline step state ─────────────────────────────────────────────── */
    function setStep(number, state) {
        const step = byId(`step${number}`);
        if (!step) return;
        step.classList.remove('active', 'done', 'fail');
        if (state) step.classList.add(state);
        step.querySelector('.step-status').textContent =
            ({ active: 'Processing', done: 'Complete', fail: 'Failed' })[state] || 'Pending';
    }

    /* ── Upload & analyse ────────────────────────────────────────────────── */
    async function uploadAndAnalyze(action) {
        if (!selectedFile || busy) return;
        showError('');
        setBusy(true);

        byId('pipelineSection').hidden = false;
        byId('resultsSection').hidden  = true;
        byId('pipelineStatus').textContent = 'Analyzing file…';
        for (let i = 1; i <= 6; i++) setStep(i, i === 1 ? 'active' : '');

        const formData = new FormData();
        formData.append('file',     selectedFile);
        formData.append('action',   action);
        formData.append('category', selectedCategory);

        try {
            const response = await fetch('/upload', { method: 'POST', body: formData });
            const isJson   = response.headers.get('content-type')?.includes('application/json');

            if (!isJson) {
                throw new Error(response.status === 413
                    ? 'This file exceeds the server upload limit.'
                    : 'The server could not analyze this file. Please try again.');
            }

            const data = await response.json();
            if (!response.ok || data.error) throw new Error(data.error || 'The file could not be analyzed.');

            /* Animate pipeline steps */
            setStep(1, 'done');
            await delay(120);
            setStep(2, data.logic.overall ? 'done' : 'fail');
            await delay(120);
            setStep(3, 'done');
            await delay(120);
            setStep(4, data.hash.original && !data.hash.match ? 'fail' : 'done');
            await delay(120);

            const aiVerdict = data.ai_detection?.verdict;
            setStep(5, (aiVerdict === 'AI_GENERATED' || aiVerdict === 'LIKELY_AI') ? 'fail' : 'done');
            await delay(120);

            const bad = ['TAMPERED', 'SUSPICIOUS'];
            setStep(6, bad.includes(data.final_verdict) ? 'fail' : 'done');

            byId('pipelineStatus').textContent = 'Analysis complete';
            historyFile = data.file.name;
            sessionStorage.setItem('historyFile', historyFile);
            analyzedHash = data.history_hash || data.hash.current;
            sessionStorage.setItem('analyzedHash', analyzedHash);
            if (!byId('section-network').hidden) loadGraphData();
            displayResults(data);

        } catch (error) {
            for (let i = 1; i <= 6; i++) setStep(i, i === 1 ? 'fail' : '');
            byId('pipelineStatus').textContent = 'Analysis interrupted';
            showError(error.message || 'Could not connect to the server. Please try again.');
        } finally {
            setBusy(false);
        }
    }

    const delay = (ms) => new Promise((r) => setTimeout(r, ms));

    /* ── Display results ─────────────────────────────────────────────────── */
    function displayResults(data) {
        /* Verdict banner */
        const registered = /^Registered/.test(data.hash.verdict);
        let kind = data.final_verdict.toLowerCase();
        if (registered && data.logic.overall) kind = 'registered';

        const aiV = data.ai_detection?.verdict || '';
        if (aiV === 'AI_GENERATED' && kind !== 'tampered') kind = 'ai_generated';

        const verdicts = {
            authentic:    { title: 'Fingerprint matches',         icon: 'check', description: 'The file matches the registered original byte for byte.' },
            tampered:     { title: 'File has been modified',      icon: 'close', description: 'The current fingerprint differs from the registered original.' },
            suspicious:   { title: 'Metadata checks failed',      icon: 'alert', description: 'The file type, size or metadata did not pass validation.' },
            registered:   { title: 'Original registered',         icon: 'check', description: 'This fingerprint is now the baseline for future comparisons.' },
            unverified:   { title: 'No original to compare',      icon: 'info',  description: 'Register a trusted original with this filename to establish a baseline.' },
            ai_generated: { title: 'AI-generated content detected', icon: 'bot', description: `AI probability score: ${data.ai_detection?.score ?? '?'}%. High confidence signals detected.` },
        };

        const v = verdicts[kind] || verdicts.unverified;
        byId('verdictBanner').className = `verdict-banner ${kind}`;
        byId('verdictIcon').innerHTML   = `<svg class="icon" aria-hidden="true"><use href="#icon-${v.icon}"/></svg>`;
        byId('verdictTitle').textContent = v.title;
        byId('verdictDesc').textContent  = v.description;

        /* File info */
        byId('resFilename').textContent = data.file.name;
        byId('resType').textContent     = data.file.extension;
        byId('resSize').textContent     = formatBytes(data.file.size);
        byId('resCategory').textContent = capitalise(data.file.category);

        /* Logic */
        setBadge('resP',     data.logic.P_file_type);
        setBadge('resQ',     data.logic.Q_file_size);
        setBadge('resR',     data.logic.R_metadata);
        setBadge('resLogic', data.logic.overall, data.logic.overall ? 'Pass' : 'Flagged');

        /* Hash */
        byId('resHashCurrent').textContent  = data.hash.current  || 'Unavailable';
        byId('resHashOriginal').textContent = data.hash.original || 'No original registered';
        document.querySelectorAll('.hash-row').forEach((row) =>
            row.classList.toggle('hash-different', Boolean(data.hash.original) && !data.hash.match));
        setBadge('resHashMatch', data.hash.original ? data.hash.match : null,
            registered ? 'Baseline stored' : data.hash.original
                ? (data.hash.match ? 'Match' : 'Different') : 'No baseline');

        /* AI detection */
        renderAiDetection(data.ai_detection);

        /* Network */
        setHidden('graphCard', !data.graph);
        if (data.graph) {
            byId('resUsers').textContent = formatNumber(data.graph.after_registration);
            byId('resConnections').textContent = formatNumber(data.graph.total_uploads);
            const first = data.graph.events.find((event) => event.type === 'registered')?.timestamp || null;
            byId('resPatientZero').textContent = data.graph.registered ? new Date(first).toLocaleString() : 'Not registered';
        }

        /* Timestamp & report downloads */
        const ts = new Date(data.timestamp);
        byId('resultTimestamp').textContent = Number.isNaN(ts.getTime())
            ? '' : ts.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

        const reportActions = byId('reportActions');
        if (reportActions && data.report?.txt_url && data.report?.json_url) {
            byId('btnDownloadTxt').href  = data.report.txt_url;
            byId('btnDownloadJson').href = data.report.json_url;
            reportActions.hidden = false;
        } else if (reportActions) {
            reportActions.hidden = true;
        }

        setHidden('resultsSection', false);
        const resultsEl = byId('resultsSection');
        if (resultsEl && !byId('section-detect')?.hidden) {
            resultsEl.focus({ preventScroll: true });
            resultsEl.scrollIntoView({ behavior: reducedMotion.matches ? 'auto' : 'smooth', block: 'start' });
        }
    }

    /* ── AI detection panel ──────────────────────────────────────────────── */
    function renderAiDetection(ai) {
        const supported = Boolean(ai && ai.supported);
        setHidden('aiNotSupportedRow', supported);

        if (!supported) {
            const scoreEl = byId('aiScoreNum');
            if (scoreEl) scoreEl.textContent = '—';
            const barEl = byId('aiScoreBar');
            if (barEl) {
                barEl.style.width = '0%';
                barEl.className   = 'ai-score-bar';
            }
            const verdictEl = byId('aiVerdict');
            if (verdictEl) {
                verdictEl.textContent = 'N/A';
                verdictEl.className   = 'badge badge-info';
            }
            const confEl = byId('aiConfidence');
            if (confEl) confEl.textContent = '—';
            const mediaEl = byId('aiMediaType');
            if (mediaEl) mediaEl.textContent = '';
            setHidden('aiSignalsDetails', true);
            setHidden('aiSignaturesRow', true);
            setHidden('frameScoresWrap', true);
            return;
        }

        const score      = ai.score ?? 0;
        const verdict    = ai.verdict || 'UNCERTAIN';
        const confidence = ai.confidence || 'LOW';
        const mediaType  = ai.media_type || '';

        if (byId('aiMediaType')) byId('aiMediaType').textContent  = capitalise(mediaType);
        if (byId('aiScoreNum'))  byId('aiScoreNum').textContent   = `${score.toFixed(1)}%`;

        const bar = byId('aiScoreBar');
        if (bar) {
            bar.style.width = `${score}%`;
            bar.classList.remove('score-low', 'score-medium', 'score-high', 'score-critical');
            if (score < 30)      bar.classList.add('score-low');
            else if (score < 55) bar.classList.add('score-medium');
            else if (score < 80) bar.classList.add('score-high');
            else                 bar.classList.add('score-critical');
        }

        // Verdict badge
        const verdictBadgeClass = {
            AI_GENERATED: 'badge-false',
            LIKELY_AI:    'badge-warn',
            UNCERTAIN:    'badge-info',
            LIKELY_REAL:  'badge-true',
            REAL:         'badge-true',
            NOT_APPLICABLE: 'badge-info',
        }[verdict] || 'badge-info';
        if (byId('aiVerdict')) {
            byId('aiVerdict').textContent = verdict.replace(/_/g, ' ');
            byId('aiVerdict').className   = `badge ${verdictBadgeClass}`;
        }

        if (byId('aiConfidence')) byId('aiConfidence').textContent = confidence;

        // AI signatures found
        const sigs = ai.ai_signatures || [];
        if (sigs.length > 0) {
            setHidden('aiSignaturesRow', false);
            if (byId('aiSignatures')) byId('aiSignatures').textContent = sigs.join(', ');
        } else {
            setHidden('aiSignaturesRow', true);
        }

        // Signal breakdown
        const signals = ai.signals || {};
        const signalKeys = Object.keys(signals);
        const list = byId('aiSignalsList');
        if (signalKeys.length > 0 && list) {
            setHidden('aiSignalsDetails', false);
            list.replaceChildren();
            for (const [key, val] of Object.entries(signals)) {
                const dt = document.createElement('dt');
                dt.textContent = key.replace(/_/g, ' ');
                const dd = document.createElement('dd');
                if (typeof val === 'boolean') {
                    dd.textContent = val ? 'Yes' : 'No';
                    dd.className   = `badge ${val ? 'badge-warn' : 'badge-true'}`;
                } else if (typeof val === 'number') {
                    const pct = (val * 100).toFixed(0);
                    dd.textContent = `${pct}%`;
                    dd.className   = `badge ${val > 0.6 ? 'badge-warn' : val > 0.3 ? 'badge-info' : 'badge-true'}`;
                } else {
                    dd.textContent = String(val);
                }
                list.append(dt, dd);
            }
        } else {
            setHidden('aiSignalsDetails', true);
        }

        // Frame scores (video only)
        const frames = ai.frame_scores || [];
        const container = byId('frameScores');
        if (mediaType === 'video' && frames.length > 0 && container) {
            setHidden('frameScoresWrap', false);
            container.replaceChildren();
            frames.forEach((s, i) => {
                const span = document.createElement('span');
                span.className = `frame-score ${s >= 60 ? 'frame-high' : s >= 35 ? 'frame-mid' : 'frame-low'}`;
                span.textContent = `F${i + 1}: ${s.toFixed(0)}%`;
                container.append(span);
            });
        } else {
            setHidden('frameScoresWrap', true);
        }
    }

    function setBadge(id, value, label) {
        const el = byId(id);
        el.textContent = label || (value ? 'Pass' : 'Fail');
        el.className   = `badge ${value === null ? 'badge-info' : value ? 'badge-true' : 'badge-false'}`;
    }

    /* ── Graph / network ─────────────────────────────────────────────────── */
    async function loadGraphData() {
        const request = ++graphRequest;
        try {
            const url   = '/graph-data' + (analyzedHash ? `?hash=${encodeURIComponent(analyzedHash)}&file=${encodeURIComponent(historyFile)}` : '');
            const resp  = await fetch(url, { cache: 'no-store' });
            if (!resp.ok) throw new Error('Upload activity is unavailable');
            const data = await resp.json();
            if (request !== graphRequest) return;

            byId('statUsers').textContent       = formatNumber(data.after_registration);
            byId('statConnections').textContent = formatNumber(data.total_uploads);
            const first = data.events.find((event) => event.type === 'registered')?.timestamp || null;
            byId('statPatientZero').textContent = data.registered ? new Date(first).toLocaleDateString() : 'Not registered';

            byId('graphMessage').hidden = Boolean(data.total_uploads);
            byId('graphMessage').textContent = analyzedHash
                ? 'No uploads observed for this fingerprint yet'
                : 'Analyze a file to see its upload history';
            byId('activityGraph').hidden = !data.total_uploads;
            byId('activityFile').textContent = 'SHA-256 ' + (data.fingerprint || '').slice(0, 12);

            const nodes   = byId('activityNodes');
            const history = byId('propagationPaths');
            nodes.replaceChildren();
            history.replaceChildren();

            if (data.legacy_uploads) {
                const li = document.createElement('li');
                li.textContent = `${data.legacy_uploads} earlier uploads (aggregate)`;
                nodes.append(li);
            }
            for (const [index, timestamp] of data.events.entries()) {
                const li = document.createElement('li');
                const labels = {
                    registered: 'Original registered',
                    verified: 'Matches registered original',
                    mismatch: 'Does not match registered original',
                    unregistered: 'No original registered',
                };
                li.textContent = `Upload ${data.legacy_uploads + index + 1} | ${new Date(timestamp.timestamp).toLocaleString()} | ${labels[timestamp.type] || 'Recorded upload'}`;
                nodes.append(li);
            }
            if (data.total_uploads) {
                history.textContent = data.registered
                    ? 'The original is the file registered as the baseline. Later events show whether submitted bytes match that fingerprint.'
                    : 'No successful original registration is recorded for this fingerprint yet. Uploads alone do not prove which copy is the original.';
            }
        } catch {
            if (request !== graphRequest) return;
            byId('graphMessage').hidden = false;
            byId('graphMessage').textContent = 'Upload activity is unavailable';
            byId('activityGraph').hidden = true;
            byId('propagationPaths').replaceChildren();
            for (const id of ['statUsers', 'statConnections', 'statPatientZero'])
                byId(id).textContent = 'Unknown';
        }
    }

    // Poll the network graph every 5 s when visible
    window.setInterval(() => {
        if (analyzedHash && !document.hidden && !byId('section-network').hidden)
            loadGraphData();
    }, 5000);

    /* ── Utilities ───────────────────────────────────────────────────────── */
    function formatBytes(bytes) {
        if (!bytes) return '0 B';
        const units = ['B', 'KB', 'MB', 'GB'];
        const idx   = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
        return `${new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(bytes / 1024 ** idx)} ${units[idx]}`;
    }
    function formatNumber(v) { return new Intl.NumberFormat().format(v); }
    function capitalise(v)   { return v ? v.charAt(0).toUpperCase() + v.slice(1) : 'Unknown'; }

    /* ── Init ────────────────────────────────────────────────────────────── */
    navigateTo(window.location.hash.slice(1), false);
});
