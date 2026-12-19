// Saved rankings are ordinary HTML. landscape.js holds a subset of the May 2021 plot.
(() => {
  "use strict";
  const id = name => document.getElementById(name);
  const first = selector => document.querySelector(selector);
  const steps = Array.from(document.querySelectorAll(".steps button"));
  const play = id("play");
  const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const descriptions = [
    "The closest match was the peer-reviewed version of this very preprint, published in GigaScience.",
    "Journal of Computational Biology ranked first for similarity. GigaScience, the eventual venue, ranked tenth.",
    "The model placed the preprint among computational biology papers. Select another square or compare the language patterns with paper density."
  ];
  let current = 2;
  let timer = null;
  let remaining;
  let deadline;
  let paused = false;
  let started = false;

  function stop() {
    clearTimeout(timer);
    timer = null;
    paused = false;
    play.dataset.state = "idle";
    play.textContent = started ? "Replay example" : "Play example";
    id("example").classList.remove("playing");
  }

  function show(index) {
    current = index;
    steps.forEach((button, i) => {
      button.setAttribute("aria-pressed", String(index === i));
      id(button.getAttribute("aria-controls")).hidden = index !== i;
    });
    id("position").textContent = "Step " + (index + 1) + " of 3";
    first(".narrative").textContent = descriptions[index];
  }

  function advance(delay = 6400) {
    if (current === 2) return stop();
    play.dataset.state = "playing";
    play.textContent = "Pause";
    deadline = performance.now() + delay;
    timer = setTimeout(() => {
      show(current + 1);
      advance();
    }, delay);
  }

  function pause() {
    if (timer === null) return;
    clearTimeout(timer);
    timer = null;
    remaining = Math.max(0, deadline - performance.now());
    paused = true;
    play.dataset.state = "paused";
    play.textContent = "Resume";
  }

  play.addEventListener("click", () => {
    if (timer !== null) return pause();
    if (paused) {
      paused = false;
      return advance(remaining);
    }
    started = true;
    select(home);
    color(false);
    if (motion.matches) {
      show((current + 1) % steps.length);
      play.textContent = current === 2 ? "Replay example" : "Next step";
      return;
    }
    id("example").classList.add("playing");
    show(0);
    advance();
  });

  for (const [index, button] of steps.entries()) {
    button.addEventListener("click", () => {
      stop();
      show(index);
    });
  }
  // Do not hide results while a visitor is interacting with them.
  for (const event of ["focusin", "pointerdown"]) first(".results").addEventListener(event, pause);
  document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
  motion.addEventListener("change", stop);

  const grid = id("grid");
  const svgns = "http://www.w3.org/2000/svg";
  const { bins, journals } = landscape;
  const home = bins.findIndex(([x, y]) => x === 18 && y === 11);
  const format = new Intl.NumberFormat("en-US");
  const totalLabel = n => format.format(n) + (n === 1 ? " paper" : " papers");
  const label = i => i === home ? "Preprint square" : "Square " + (bins[i][0] + 1) + ", " + (bins[i][1] + 1);
  const rects = [];
  let selected;

  function select(index) {
    if (selected !== undefined) {
      rects[selected].setAttribute("tabindex", "-1");
      rects[selected].setAttribute("aria-pressed", "false");
    }
    selected = index;
    rects[index].setAttribute("tabindex", "0");
    rects[index].setAttribute("aria-pressed", "true");
    const [, , count, , top] = bins[index];
    id("selection").textContent = label(index);
    id("total").textContent = totalLabel(count);
    id("reset").hidden = index === home;
    id("top").replaceChildren(...top.map(([journal, n]) => {
      const li = document.createElement("li");
      const name = document.createElement("span");
      name.textContent = journals[journal].replaceAll("_", " ");
      const value = document.createElement("b");
      value.textContent = format.format(n);
      li.append(name, value);
      return li;
    }));
  }

  // One tab stop. Move to the nearest available bin in the requested direction.
  const arrows = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
  grid.addEventListener("keydown", event => {
    if (event.key !== "Home" && !Object.hasOwn(arrows, event.key)) return;
    event.preventDefault();
    if (event.key === "Home") {
      select(home);
    } else {
      const [dx, dy] = arrows[event.key];
      const [x, y] = bins[selected];
      let best = Infinity;
      let next = selected;
      bins.forEach(([u, v], i) => {
        if ((u - x) * dx + (v - y) * dy <= 0) return;
        const distance = Math.hypot(u - x, v - y) + Math.abs((u - x) * dy - (v - y) * dx);
        if (distance < best) {
          best = distance;
          next = i;
        }
      });
      select(next);
    }
    rects[selected].focus();
  });

  bins.forEach(([x, y, count], i) => {
    const rect = document.createElementNS(svgns, "rect");
    const attributes = {
      x, y, width: 1, height: 1, role: "button", tabindex: -1,
      "aria-pressed": "false", "aria-label": label(i) + ", " + totalLabel(count)
    };
    for (const [key, value] of Object.entries(attributes)) rect.setAttribute(key, value);
    rect.addEventListener("click", () => select(i));
    rect.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        select(i);
      }
    });
    rects.push(rect);
    grid.append(rect);
  });
  const marker = document.createElementNS(svgns, "circle");
  marker.setAttribute("cx", bins[home][0] + 0.5);
  marker.setAttribute("cy", bins[home][1] + 0.5);
  marker.setAttribute("fill", "#ff392c");
  marker.setAttribute("stroke", "#140d04");
  marker.setAttribute("stroke-width", "0.24");
  marker.setAttribute("r", 0.56);
  marker.setAttribute("aria-hidden", "true");
  grid.append(marker);

  // Same density boost as frontend/src/math.js and PC1 scale as map.js.
  const min = Math.min(...bins.map(b => b[2]));
  const max = Math.max(...bins.map(b => b[2]));
  const peak = Math.max(...bins.map(b => Math.abs(b[3])));
  function color(pc) {
    id("pc1").setAttribute("aria-pressed", String(pc));
    id("count").setAttribute("aria-pressed", String(!pc));
    id("map").classList.toggle("pc", pc);
    id("left-label").textContent = pc ? "Cell biology" : "Fewer";
    id("right-label").textContent = pc ? "Informatics" : "More papers";
    id("metric").textContent = pc
      ? "The first principal component separates cell biology from informatics language."
      : "Darker squares contain more papers.";
    bins.forEach(([, , count, score], i) => {
      const x = (count - min) / (max - min);
      const shade = Math.round(224 - 128 * Math.sqrt(2 * x - x * x));
      const endpoint = score > 0 ? [255, 152, 0] : [33, 150, 243];
      const rgb = pc ? endpoint.map(c => Math.round(255 + (c - 255) * Math.abs(score) / peak))
        : [shade, shade, shade];
      rects[i].setAttribute("fill", "rgb(" + rgb.join(",") + ")");
    });
  }
  id("count").addEventListener("click", () => color(false));
  id("pc1").addEventListener("click", () => color(true));
  id("reset").addEventListener("click", () => {
    select(home);
    rects[home].focus();
  });
  select(home);
  color(true);
  show(2);
  for (const selector of [".steps", ".playback", ".explorer", "#map-help"]) first(selector).hidden = false;
})();
