/* ============================================================
   DEEPFAKE DETECTION — Frontend Logic
   ============================================================ */

document.addEventListener("DOMContentLoaded", () => {
    // ── State ──────────────────────────────────────────────
    let selectedCategory = "image";
    let selectedFile = null;

    // ── DOM Elements ───────────────────────────────────────
    const categoryCards = document.querySelectorAll(".category-card");
    const uploadZone = document.getElementById("uploadZone");
    const fileInput = document.getElementById("fileInput");
    const filePreview = document.getElementById("filePreview");
    const fileName = document.getElementById("fileName");
    const fileSize = document.getElementById("fileSize");
    const actionButtons = document.getElementById("actionButtons");
    const btnCheck = document.getElementById("btnCheck");
    const btnRegister = document.getElementById("btnRegister");
    const btnRemove = document.getElementById("btnRemove");
    const uploadFormats = document.getElementById("uploadFormats");
    const pipelineSection = document.getElementById("pipelineSection");
    const resultsSection = document.getElementById("resultsSection");
    const loadingOverlay = document.getElementById("loadingOverlay");
    const navPills = document.querySelectorAll(".nav-pill");

    // Format mappings
    const formatMap = {
        image: "Supported: JPG, PNG, BMP, GIF, WebP",
        video: "Supported: MP4, AVI, MOV, MKV, WebM, FLV",
        text: "Supported: TXT, PDF, DOC, DOCX, CSV, JSON, MD",
    };

    const acceptMap = {
        image: ".jpg,.jpeg,.png,.bmp,.gif,.webp",
        video: ".mp4,.avi,.mov,.mkv,.webm,.flv,.wmv",
        text: ".txt,.doc,.docx,.pdf,.csv,.json,.md,.rtf",
    };

    // ── Navigation ─────────────────────────────────────────
    navPills.forEach((pill) => {
        pill.addEventListener("click", () => {
            navPills.forEach((p) => p.classList.remove("active"));
            pill.classList.add("active");

            const section = pill.dataset.section;
            document.querySelectorAll(".section").forEach((s) => s.classList.remove("active"));
            document.getElementById(`section-${section}`).classList.add("active");

            if (section === "network") {
                loadGraphData();
            }
        });
    });

    // ── Category Selection ─────────────────────────────────
    categoryCards.forEach((card) => {
        card.addEventListener("click", () => {
            categoryCards.forEach((c) => c.classList.remove("active"));
            card.classList.add("active");
            selectedCategory = card.dataset.category;
            uploadFormats.textContent = formatMap[selectedCategory];
            fileInput.accept = acceptMap[selectedCategory];
            resetUpload();
        });
    });

    // ── File Upload (Click) ────────────────────────────────
    uploadZone.addEventListener("click", () => {
        fileInput.accept = acceptMap[selectedCategory];
        fileInput.click();
    });

    fileInput.addEventListener("change", (e) => {
        if (e.target.files.length > 0) {
            handleFile(e.target.files[0]);
        }
    });

    // ── File Upload (Drag & Drop) ──────────────────────────
    uploadZone.addEventListener("dragover", (e) => {
        e.preventDefault();
        uploadZone.classList.add("drag-over");
    });

    uploadZone.addEventListener("dragleave", () => {
        uploadZone.classList.remove("drag-over");
    });

    uploadZone.addEventListener("drop", (e) => {
        e.preventDefault();
        uploadZone.classList.remove("drag-over");
        if (e.dataTransfer.files.length > 0) {
            handleFile(e.dataTransfer.files[0]);
        }
    });

    // ── Handle File Selection ──────────────────────────────
    function handleFile(file) {
        selectedFile = file;
        fileName.textContent = file.name;
        fileSize.textContent = formatBytes(file.size);

        uploadZone.style.display = "none";
        filePreview.style.display = "block";
        actionButtons.style.display = "flex";
        pipelineSection.style.display = "none";
        resultsSection.style.display = "none";
    }

    function resetUpload() {
        selectedFile = null;
        fileInput.value = "";
        uploadZone.style.display = "block";
        filePreview.style.display = "none";
        actionButtons.style.display = "none";
        pipelineSection.style.display = "none";
        resultsSection.style.display = "none";
        resetPipeline();
    }

    btnRemove.addEventListener("click", resetUpload);

    // ── Actions ────────────────────────────────────────────
    btnCheck.addEventListener("click", () => uploadAndAnalyze("check"));
    btnRegister.addEventListener("click", () => uploadAndAnalyze("register"));

    async function uploadAndAnalyze(action) {
        if (!selectedFile) return;

        // Show pipeline
        pipelineSection.style.display = "block";
        resultsSection.style.display = "none";
        resetPipeline();

        // Animate pipeline steps
        await animateStep("step1", 400);
        await animateStep("step2", 500);
        await animateStep("step3", 600);

        // Upload file
        const formData = new FormData();
        formData.append("file", selectedFile);
        formData.append("action", action);
        formData.append("category", selectedCategory);

        try {
            const response = await fetch("/upload", {
                method: "POST",
                body: formData,
            });

            const data = await response.json();

            if (data.error) {
                alert("Error: " + data.error);
                return;
            }

            // Complete remaining steps
            await animateStep("step4", 300);
            await animateStep("step5", 300, data);

            // Show results
            displayResults(data);
        } catch (err) {
            alert("Error connecting to server: " + err.message);
            resetPipeline();
        }
    }

    // ── Pipeline Animation ─────────────────────────────────
    function resetPipeline() {
        for (let i = 1; i <= 5; i++) {
            const step = document.getElementById(`step${i}`);
            step.classList.remove("active", "done", "fail");
        }
    }

    function animateStep(stepId, delay, data) {
        return new Promise((resolve) => {
            const step = document.getElementById(stepId);
            step.classList.add("active");

            setTimeout(() => {
                step.classList.remove("active");

                // Mark pass/fail based on data (for last step)
                if (data && stepId === "step5") {
                    const v = data.final_verdict;
                    step.classList.add(v === "TAMPERED" || v === "SUSPICIOUS" ? "fail" : "done");
                } else {
                    step.classList.add("done");
                }

                resolve();
            }, delay);
        });
    }

    // ── Display Results ────────────────────────────────────
    function displayResults(data) {
        resultsSection.style.display = "block";
        resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });

        // Verdict banner
        const banner = document.getElementById("verdictBanner");
        const icon = document.getElementById("verdictIcon");
        const title = document.getElementById("verdictTitle");
        const desc = document.getElementById("verdictDesc");

        banner.className = "verdict-banner";
        const v = data.final_verdict;

        if (v === "AUTHENTIC") {
            banner.classList.add("authentic");
            icon.innerHTML = '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#00d4aa" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>';
            title.textContent = "AUTHENTIC";
            title.style.color = "#00d4aa";
            desc.textContent = "File integrity verified — hash matches the original";
        } else if (v === "TAMPERED") {
            banner.classList.add("tampered");
            icon.innerHTML = '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#ff4466" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>';
            title.textContent = "TAMPERED";
            title.style.color = "#ff4466";
            desc.textContent = "File has been modified — hash does NOT match the original";
        } else if (v === "SUSPICIOUS") {
            banner.classList.add("suspicious");
            icon.innerHTML = '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#ffaa33" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>';
            title.textContent = "SUSPICIOUS";
            title.style.color = "#ffaa33";
            desc.textContent = "File failed metadata validation checks";
        } else {
            banner.classList.add("unverified");
            icon.innerHTML = '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#4488ff" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>';
            title.textContent = data.hash.verdict === "Registered (first upload)" ? "REGISTERED" : "UNVERIFIED";
            title.style.color = "#4488ff";
            desc.textContent = data.hash.verdict === "Registered (first upload)"
                ? "File registered as original — hash stored for future comparisons"
                : "No original hash on record for comparison";
        }

        // File info
        document.getElementById("resFilename").textContent = data.file.name;
        document.getElementById("resType").textContent = data.file.extension;
        document.getElementById("resSize").textContent = formatBytes(data.file.size);
        document.getElementById("resCategory").textContent = capitalise(data.file.category);

        // Logic results
        setBadge("resP", data.logic.P_file_type);
        setBadge("resQ", data.logic.Q_file_size);
        setBadge("resR", data.logic.R_metadata);
        setBadge("resLogic", data.logic.overall, data.logic.verdict);

        // Hash results
        document.getElementById("resHashCurrent").textContent = data.hash.current
            ? data.hash.current.substring(0, 32) + "..."
            : "N/A";
        document.getElementById("resHashOriginal").textContent = data.hash.original
            ? data.hash.original.substring(0, 32) + "..."
            : "Not registered";
        setBadge("resHashMatch", data.hash.match, data.hash.verdict);

        // Graph results
        if (data.graph) {
            document.getElementById("graphCard").style.display = "block";
            document.getElementById("resUsers").textContent = data.graph.users;
            document.getElementById("resConnections").textContent = data.graph.connections;
            const pz = data.graph.patient_zero;
            document.getElementById("resPatientZero").textContent = pz.length > 0 ? pz.join(", ") : "Unknown";
        }
    }

    function setBadge(elementId, value, label) {
        const el = document.getElementById(elementId);
        if (typeof value === "boolean") {
            el.textContent = label || (value ? "TRUE" : "FALSE");
            el.className = "badge " + (value ? "badge-true" : "badge-false");
        } else {
            el.textContent = label || String(value);
            el.className = "badge badge-info";
        }
    }

    // ── Graph Visualization ────────────────────────────────
    async function loadGraphData() {
        try {
            const res = await fetch("/graph-data");
            const data = await res.json();

            if (data.error) return;

            // Stats
            document.getElementById("statUsers").textContent = data.total_users;
            document.getElementById("statConnections").textContent = data.total_connections;
            const pz = data.patient_zero;
            document.getElementById("statPatientZero").textContent = pz.length > 0 ? pz[0] : "?";

            // Draw graph on canvas
            drawGraph(data);

            // Propagation paths
            const pathsDiv = document.getElementById("propagationPaths");
            if (data.propagation_paths && Object.keys(data.propagation_paths).length > 0) {
                let html = '<h3 style="font-size:0.95rem;margin-bottom:0.75rem;color:var(--text-primary);">Propagation Paths</h3>';
                for (const [target, path] of Object.entries(data.propagation_paths)) {
                    html += `<div class="path-item"><span class="path-arrow">&#8594;</span> <strong>${target}:</strong> <span>${path}</span></div>`;
                }
                pathsDiv.innerHTML = html;
            }
        } catch (e) {
            console.error("Failed to load graph:", e);
        }
    }

    function drawGraph(data) {
        const canvas = document.getElementById("graphCanvas");
        const ctx = canvas.getContext("2d");

        // High DPI
        const dpr = window.devicePixelRatio || 1;
        const rect = canvas.getBoundingClientRect();
        canvas.width = rect.width * dpr;
        canvas.height = 400 * dpr;
        canvas.style.height = "400px";
        ctx.scale(dpr, dpr);

        const W = rect.width;
        const H = 400;

        ctx.clearRect(0, 0, W, H);

        // Layout nodes in a tree-like structure
        const nodes = data.nodes;
        const edges = data.edges;

        // BFS from patient zero to assign levels
        const pz = data.patient_zero[0] || nodes[0].id;
        const levels = {};
        const queue = [pz];
        levels[pz] = 0;

        while (queue.length > 0) {
            const current = queue.shift();
            edges.forEach((e) => {
                if (e.source === current && !(e.target in levels)) {
                    levels[e.target] = levels[current] + 1;
                    queue.push(e.target);
                }
            });
        }

        // Assign positions
        const maxLevel = Math.max(...Object.values(levels), 0);
        const levelGroups = {};
        for (const [node, level] of Object.entries(levels)) {
            if (!levelGroups[level]) levelGroups[level] = [];
            levelGroups[level].push(node);
        }

        const positions = {};
        for (const [level, group] of Object.entries(levelGroups)) {
            const lv = parseInt(level);
            const y = 60 + (lv / Math.max(maxLevel, 1)) * (H - 120);
            group.forEach((node, i) => {
                const x = (W / (group.length + 1)) * (i + 1);
                positions[node] = { x, y };
            });
        }

        // Draw edges
        edges.forEach((e) => {
            const from = positions[e.source];
            const to = positions[e.target];
            if (!from || !to) return;

            ctx.beginPath();
            ctx.moveTo(from.x, from.y);
            ctx.lineTo(to.x, to.y);
            ctx.strokeStyle = "rgba(100, 220, 200, 0.3)";
            ctx.lineWidth = 2;
            ctx.stroke();

            // Arrowhead
            const angle = Math.atan2(to.y - from.y, to.x - from.x);
            const arrowLen = 12;
            const arrowX = to.x - Math.cos(angle) * 24;
            const arrowY = to.y - Math.sin(angle) * 24;

            ctx.beginPath();
            ctx.moveTo(arrowX, arrowY);
            ctx.lineTo(
                arrowX - arrowLen * Math.cos(angle - Math.PI / 6),
                arrowY - arrowLen * Math.sin(angle - Math.PI / 6)
            );
            ctx.lineTo(
                arrowX - arrowLen * Math.cos(angle + Math.PI / 6),
                arrowY - arrowLen * Math.sin(angle + Math.PI / 6)
            );
            ctx.closePath();
            ctx.fillStyle = "rgba(100, 220, 200, 0.5)";
            ctx.fill();
        });

        // Draw nodes
        nodes.forEach((node) => {
            const pos = positions[node.id];
            if (!pos) return;

            const isSource = node.is_source;
            const radius = isSource ? 28 : 22;
            const color = isSource ? "#ff4466" : "#00d4aa";
            const bgColor = isSource ? "rgba(255, 68, 102, 0.15)" : "rgba(0, 212, 170, 0.12)";

            // Glow
            ctx.beginPath();
            ctx.arc(pos.x, pos.y, radius + 6, 0, Math.PI * 2);
            ctx.fillStyle = bgColor;
            ctx.fill();

            // Circle
            ctx.beginPath();
            ctx.arc(pos.x, pos.y, radius, 0, Math.PI * 2);
            ctx.fillStyle = isSource ? "rgba(255, 68, 102, 0.25)" : "rgba(0, 212, 170, 0.18)";
            ctx.fill();
            ctx.strokeStyle = color;
            ctx.lineWidth = 2;
            ctx.stroke();

            // Label
            ctx.fillStyle = "#e8e8f0";
            ctx.font = "600 11px Inter, sans-serif";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText(node.id, pos.x, pos.y);

            // Patient Zero label
            if (isSource) {
                ctx.fillStyle = "#ff4466";
                ctx.font = "700 9px Inter, sans-serif";
                ctx.fillText("PATIENT ZERO", pos.x, pos.y + radius + 14);
            }
        });
    }

    // ── Helpers ─────────────────────────────────────────────
    function formatBytes(bytes) {
        if (bytes === 0) return "0 Bytes";
        const k = 1024;
        const sizes = ["Bytes", "KB", "MB", "GB"];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
    }

    function capitalise(s) {
        if (!s) return "";
        return s.charAt(0).toUpperCase() + s.slice(1);
    }
});
