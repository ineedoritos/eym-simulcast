/* EYM SIMULCAST — Interacciones locales (tema, progreso, KaTeX, lightbox) */
(function () {
  const THEME_KEY = "eym_theme";
  const PROGRESS_KEY = "eym_progress_v1";

  function loadProgress() {
    try {
      const raw = localStorage.getItem(PROGRESS_KEY);
      if (!raw) return { seenUnits: {}, solvedExercises: {} };
      const parsed = JSON.parse(raw);
      return {
        seenUnits: parsed.seenUnits || {},
        solvedExercises: parsed.solvedExercises || {},
      };
    } catch {
      return { seenUnits: {}, solvedExercises: {} };
    }
  }

  function saveProgress(data) {
    try {
      localStorage.setItem(PROGRESS_KEY, JSON.stringify(data));
    } catch {
      // Ignorar errores de cuota
    }
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    const btn = document.getElementById("theme-toggle");
    if (btn) btn.textContent = theme === "dark" ? "Modo claro" : "Modo oscuro";
  }

  window.EYM = {
    loadProgress,
    saveProgress,
    toggleTheme() {
      const curr = document.documentElement.getAttribute("data-theme") || "light";
      const next = curr === "dark" ? "light" : "dark";
      localStorage.setItem(THEME_KEY, next);
      applyTheme(next);
    },
    toggleSeenUnit(unitId, title) {
      const p = loadProgress();
      if (p.seenUnits[unitId]) {
        delete p.seenUnits[unitId];
      } else {
        p.seenUnits[unitId] = { title: title || unitId, at: new Date().toISOString() };
      }
      saveProgress(p);
      this.syncProgressButtons();
    },
    toggleSolvedExercise(exId, title) {
      const p = loadProgress();
      if (p.solvedExercises[exId]) {
        delete p.solvedExercises[exId];
      } else {
        p.solvedExercises[exId] = { title: title || exId, at: new Date().toISOString() };
      }
      saveProgress(p);
      this.syncProgressButtons();
    },
    resetProgress() {
      saveProgress({ seenUnits: {}, solvedExercises: {} });
      this.syncProgressButtons();
      this.renderProgressPage();
    },
    syncProgressButtons() {
      const p = loadProgress();
      document.querySelectorAll("[data-unit-seen-btn]").forEach((btn) => {
        const id = btn.getAttribute("data-unit-seen-btn");
        const seen = Boolean(p.seenUnits[id]);
        btn.textContent = seen ? "✓ Lección vista" : "Marcar como vista";
        btn.classList.toggle("btn-primary", seen);
      });
      document.querySelectorAll("[data-ex-solved-btn]").forEach((btn) => {
        const id = btn.getAttribute("data-ex-solved-btn");
        const solved = Boolean(p.solvedExercises[id]);
        btn.textContent = solved ? "✓ Resuelto" : "Marcar resuelto";
        btn.classList.toggle("btn-primary", solved);
      });
    },
    toggleSolution(btn) {
      const targetId = btn.getAttribute("data-sol-target");
      const box = document.getElementById(targetId);
      if (!box) return;
      const hidden = box.hasAttribute("hidden");
      if (hidden) {
        box.removeAttribute("hidden");
        btn.textContent = "Ocultar solución";
        btn.setAttribute("aria-expanded", "true");
        this.renderMath(box);
      } else {
        box.setAttribute("hidden", "");
        btn.textContent = "Ver solución";
        btn.setAttribute("aria-expanded", "false");
      }
    },
    toggleVideoLesson(btn) {
      const targetId = btn.getAttribute("data-video-target");
      const box = document.getElementById(targetId);
      if (!box) return;
      const hidden = box.hasAttribute("hidden");
      if (!btn.dataset.openLabel) {
        btn.dataset.openLabel = btn.textContent;
      }
      if (hidden) {
        box.removeAttribute("hidden");
        btn.textContent = "Ocultar clase de solución";
        btn.setAttribute("aria-expanded", "true");
        this.renderMath(box);
      } else {
        box.setAttribute("hidden", "");
        btn.textContent = btn.dataset.openLabel;
        btn.setAttribute("aria-expanded", "false");
      }
    },
    openLightbox(src, caption) {
      const lb = document.getElementById("eym-lightbox");
      const img = document.getElementById("eym-lightbox-img");
      const cap = document.getElementById("eym-lightbox-cap");
      if (!lb || !img || !cap) return;
      img.src = src;
      img.alt = caption || "Figura ampliada";
      cap.textContent = caption || "";
      lb.classList.add("open");
    },
    closeLightbox() {
      const lb = document.getElementById("eym-lightbox");
      if (lb) lb.classList.remove("open");
    },
    renderMath(root) {
      if (typeof window.renderMathInElement !== "function") return;
      window.renderMathInElement(root || document.body, {
        delimiters: [
          { left: "$$", right: "$$", display: true },
          { left: "$", right: "$", display: false },
        ],
        throwOnError: false,
        errorCallback(msg) {
          console.warn("KaTeX aviso:", msg);
        },
      });
    },
    renderProgressPage() {
      const container = document.getElementById("progress-summary");
      if (!container) return;
      const p = loadProgress();
      const totalUnits = Number(container.getAttribute("data-total-units") || "0");
      const totalEx = Number(container.getAttribute("data-total-exercises") || "0");
      const seenKeys = Object.keys(p.seenUnits);
      const solvedKeys = Object.keys(p.solvedExercises);

      const uPct = totalUnits ? Math.round((seenKeys.length / totalUnits) * 100) : 0;
      const ePct = totalEx ? Math.round((solvedKeys.length / totalEx) * 100) : 0;

      const uStat = document.getElementById("prog-units-stat");
      const eStat = document.getElementById("prog-ex-stat");
      const uBar = document.getElementById("prog-units-bar");
      const eBar = document.getElementById("prog-ex-bar");
      if (uStat) uStat.textContent = `${seenKeys.length} / ${totalUnits} (${uPct}%)`;
      if (eStat) eStat.textContent = `${solvedKeys.length} / ${totalEx} (${ePct}%)`;
      if (uBar) uBar.style.width = `${uPct}%`;
      if (eBar) eBar.style.width = `${ePct}%`;

      const uList = document.getElementById("prog-units-list");
      if (uList) {
        uList.innerHTML = seenKeys.length
          ? seenKeys
              .map(
                (id) =>
                  `<li><a href="/leccion/${encodeURIComponent(id)}">${p.seenUnits[id].title || id}</a></li>`
              )
              .join("")
          : '<li class="muted">Aún no has marcado lecciones vistas.</li>';
      }
      const eList = document.getElementById("prog-ex-list");
      if (eList) {
        eList.innerHTML = solvedKeys.length
          ? solvedKeys
              .map((id) => `<li>${p.solvedExercises[id].title || id}</li>`)
              .join("")
          : '<li class="muted">Aún no has marcado ejercicios resueltos.</li>';
      }
    },
  };

  document.addEventListener("DOMContentLoaded", () => {
    const savedTheme = localStorage.getItem(THEME_KEY) || "light";
    applyTheme(savedTheme);
    window.EYM.syncProgressButtons();
    window.EYM.renderProgressPage();
    window.EYM.renderMath(document.body);

    // Lightbox en imágenes dentro de .lesson-content y .figure-thumb
    document.querySelectorAll(".lesson-content img, .figure-thumb img").forEach((img) => {
      img.addEventListener("click", () => {
        window.EYM.openLightbox(img.src, img.alt || "");
      });
    });

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") window.EYM.closeLightbox();
    });
  });
})();
