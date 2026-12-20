// Progressive enhancement only: without this file the page shows everything, finished and still.
(function () {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const root = document.documentElement;
  const small = innerWidth < 768;
  const ratio = Math.min(devicePixelRatio || 1, small ? 1.5 : 2);
  let seed = 7;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  const spread = () => (random() + random() + random()) / 1.5 - 1;

  // ---- sky -------------------------------------------------------------
  const sky = document.createElement("div");
  sky.className = "sky";
  sky.setAttribute("aria-hidden", "true");
  document.body.prepend(sky);
  let skyHeight = sky.offsetHeight; // 100lvh: does not change when the phone's address bar moves
  const longest = Math.max(screen.width, screen.height, innerWidth); // a phone may be turned later

  function canvas(width, height, name) {
    const element = document.createElement("canvas");
    element.className = name;
    element.width = width * ratio;
    element.height = height * ratio;
    const pen = element.getContext("2d");
    pen.scale(ratio, ratio);
    return [element, pen];
  }

  const layers = [[small ? 130 : 280, .7, .03], [small ? 40 : 90, 1, .09]].map(([count, size, speed]) => {
    const width = longest;
    const height = (small ? longest : Math.max(skyHeight, screen.height)) * 1.5;
    const [element, pen] = canvas(width, height, "stars");
    element.style.width = width + "px";
    element.style.height = height + "px";
    if (speed < .05) {
      // Far layer: faint nebulae, painted once. Colours stay dark so text above them keeps its contrast.
      [["#3b2a7a", .5, .22], ["#0f5d6e", .2, .55], ["#6a3a1c", .78, .8], ["#2b3f8f", .88, .2]].forEach(([colour, x, y]) => {
        const r = Math.max(width, height) * (.22 + random() * .14);
        const cloud = pen.createRadialGradient(width * x, height * y, 0, width * x, height * y, r);
        cloud.addColorStop(0, colour);
        cloud.addColorStop(1, "transparent");
        pen.globalAlpha = .2;
        pen.fillStyle = cloud;
        pen.fillRect(0, 0, width, height);
      });
    }
    for (let i = 0; i < count; i++) {
      pen.globalAlpha = .12 + random() * .3; // faint: a bright star could pass for a dot of a Persian letter
      pen.fillStyle = random() < .15 ? "#ffd98a" : random() < .3 ? "#a9dbe8" : "#fff";
      pen.beginPath();
      pen.arc(random() * width, random() * height, size * (.4 + random() * .7), 0, 7);
      pen.fill();
    }
    sky.append(element);
    return { element, speed };
  });

  const size = small ? 660 : Math.min(1180, Math.max(820, innerWidth * .85));
  const tilt = document.createElement("div");
  tilt.className = "tilt";
  const plane = document.createElement("div");
  plane.className = "plane";
  const [galaxy, pen] = canvas(size, size, "galaxy");
  sky.style.setProperty("--size", size + "px");
  pen.translate(size / 2, size / 2);
  pen.globalCompositeOperation = "lighter";
  const radius = size / 2;
  const glow = (x, y, r, colour, alpha) => {
    const light = pen.createRadialGradient(x, y, 0, x, y, r);
    light.addColorStop(0, colour);
    light.addColorStop(1, "transparent");
    pen.globalAlpha = alpha;
    pen.fillStyle = light;
    pen.fillRect(x - r, y - r, r * 2, r * 2);
  };
  const armPoint = (distance, wobble) => {
    const arm = random() < .5 ? 0 : Math.PI;
    const angle = arm + Math.log(distance * 9 + 1) * 2.5 + wobble * spread() * (.55 - distance * .2);
    const r = distance * radius * .94;
    return [Math.cos(angle) * r, Math.sin(angle) * r];
  };
  for (let i = 0; i < 260; i++) {
    const distance = .08 + random() * .8;
    const [x, y] = armPoint(distance, .7);
    glow(x, y, radius * (.06 + random() * .1), distance < .3 ? "#d59a52" : distance < .6 ? "#3f86a3" : "#234f78", .11);
  }
  // Dark dust lanes on the inner side of each arm give the spiral its depth.
  pen.globalCompositeOperation = "source-over";
  for (let i = 0; i < 160; i++) {
    const distance = .14 + random() * .6;
    const [x, y] = armPoint(distance, .25);
    const turn = -.2, cos = Math.cos(turn), sin = Math.sin(turn), r = radius * (.03 + random() * .05);
    const lane = pen.createRadialGradient(x * cos - y * sin, x * sin + y * cos, 0, x * cos - y * sin, x * sin + y * cos, r);
    lane.addColorStop(0, "rgb(4 7 14 / 70%)");
    lane.addColorStop(1, "transparent");
    pen.globalAlpha = .35;
    pen.fillStyle = lane;
    pen.fillRect(x * cos - y * sin - r, x * sin + y * cos - r, r * 2, r * 2);
  }
  pen.globalCompositeOperation = "lighter";
  for (let i = 0; i < (small ? 4200 : 9500); i++) {
    const distance = Math.pow(random(), .75);
    const [x, y] = armPoint(distance, 1);
    pen.globalAlpha = (1 - distance * .8) * (.25 + random() * .65);
    pen.fillStyle = distance < .25 ? "#ffe3ab" : random() < .07 ? "#f2a08e" : random() < .5 ? "#bfe6f0" : "#fff";
    const dot = .45 + random() * (random() < .03 ? 2 : .75);
    pen.fillRect(x, y, dot, dot);
  }
  glow(0, 0, radius * .62, "#c98a3c", .42);
  glow(0, 0, radius * .4, "#ffdf9f", .8);
  plane.append(galaxy);
  tilt.append(plane);
  sky.append(tilt);
  // The portrait is the core of the galaxy; other pages keep it dimmer, beside the text and away from the menu.
  const portrait = document.querySelector(".hero .portrait");
  const brightness = portrait ? 1 : small ? .32 : .75;
  const centre = () => {
    const box = portrait && portrait.getBoundingClientRect();
    tilt.style.left = (box ? box.left + box.width / 2 : innerWidth * (root.dir === "rtl" ? .1 : .9)) + "px";
    tilt.style.top = (box ? box.top + scrollY + box.height / 2 : skyHeight * .66) + "px";
  };
  tilt.style.opacity = brightness;
  centre();
  new ResizeObserver(centre).observe(document.querySelector("main"));
  for (let i = 0; i < (small ? 6 : 14); i++) {
    const star = document.createElement("i");
    const [x, y] = armPoint(.45 + random() * .5, .6);
    star.style.cssText = `left:${x}px;top:${y * .6}px;animation-delay:${-random() * 4.5}s`;
    tilt.append(star);
  }
  // A few bright stars with light spikes, kept to the page edges, away from the text.
  for (let i = 0; i < (small ? 2 : 5); i++) {
    const flare = document.createElement("i");
    flare.className = "flare";
    const edge = random() < .5 ? random() * 9 : 91 + random() * 7;
    flare.style.cssText = `left:${edge}%;top:${8 + random() * 80}%;animation-delay:${-random() * 7}s;scale:${.6 + random() * .6}`;
    sky.append(flare);
  }
  // Shooting stars at random places and moments; none while the tab is hidden.
  if (!still && sky.animate) {
    const shoot = () => {
      setTimeout(shoot, (small ? 16000 : 9000) + Math.random() * 14000);
      if (document.hidden) return;
      const meteor = document.createElement("i");
      meteor.className = "meteor";
      const angle = 150 + Math.random() * 40, length = 260 + Math.random() * 360;
      meteor.style.cssText = `left:${15 + Math.random() * 80}%;top:${Math.random() * 45}%`;
      sky.append(meteor);
      const move = (x, opacity) => ({ opacity, transform: `rotate(${angle}deg) translateX(${x}px)` });
      meteor.animate([move(0, 0), move(length * .1, 1), move(length, 0)], { duration: 900 + Math.random() * 700, easing: "ease-out" })
        .finished.then(() => meteor.remove(), () => meteor.remove());
    };
    setTimeout(shoot, 2500);
  }

  // ---- reveal and terminal ----------------------------------------------
  if (!still && "IntersectionObserver" in window) {
    root.classList.add("motion");
    const seen = new IntersectionObserver((entries) => entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      seen.unobserve(entry.target);
      entry.target.classList.add("seen");
      if (entry.target.classList.contains("terminal")) type(entry.target);
    }), { rootMargin: "0px 0px -6% 0px" });
    document.querySelectorAll(".reveal, .terminal, .connected").forEach((item) => seen.observe(item));
  }
  function type(terminal) {
    const { command, answer } = terminal.dataset;
    const line = (text) => { const prompt = document.createElement("b"); prompt.textContent = "$"; return [prompt, " " + text]; };
    const caret = document.createElement("span");
    caret.className = "caret";
    let typed = 0;
    (function next() {
      terminal.replaceChildren(...line(command.slice(0, typed)), caret);
      if (typed++ < command.length) return setTimeout(next, 65);
      setTimeout(() => terminal.replaceChildren(...line(command), document.createElement("br"), answer, document.createElement("br"), ...line(""), caret), 500);
    }());
  }

  // ---- signal line --------------------------------------------------------
  const story = document.querySelector(".story");
  let place = () => {};
  if (story) {
    const bedSvg = story.querySelector(".cable");
    const bed = bedSvg.querySelector(".cable-bed");
    const persian = root.lang === "fa";
    const digits = new Intl.NumberFormat(persian ? "fa-IR" : "de-CH");
    const signal = document.createElement("div");
    signal.className = "signal";
    signal.setAttribute("aria-hidden", "true");
    signal.innerHTML = '<div class="window"><div class="counter"><svg><defs><clipPath id="open-space"></clipPath></defs><path clip-path="url(#open-space)"/></svg></div></div><div class="probe"><span></span><small></small></div>';
    story.append(signal);
    const reveal = signal.querySelector(".window");
    const counter = signal.querySelector(".counter");
    const svg = signal.querySelector("svg");
    const live = signal.querySelector("path");
    const open = signal.querySelector("clipPath");
    const probe = signal.querySelector(".probe");
    const count = probe.querySelector("span");
    probe.querySelector("small").textContent = persian ? "متر" : "m";
    let top = 0, height = 1, xs = [], shown = -1;

    const layOut = () => {
      const width = signal.clientWidth;
      height = story.offsetHeight;
      top = story.getBoundingClientRect().top + scrollY;
      svg.setAttribute("width", width);
      svg.setAttribute("height", height);
      const turns = Math.max(3, Math.round(height / 420)), step = height / turns;
      let path = `M${width / 2} 0`;
      for (let i = 0; i < turns; i++) path += ` S${i === turns - 1 ? width / 2 : width * (i % 2 ? .3 : .7)} ${step * (i + .5)} ${width / 2} ${step * (i + 1)}`;
      bed.setAttribute("d", path);
      live.setAttribute("d", path);
      // Horizontal position for every 8px of height, so scrolling needs no geometry queries.
      const length = live.getTotalLength();
      xs = [];
      for (let at = 0; at <= length; at += 4) { const point = live.getPointAtLength(at); xs[Math.round(point.y / 8)] = point.x; }
      for (let i = 1; i < xs.length; i++) if (xs[i] === undefined) xs[i] = xs[i - 1];
      open.replaceChildren();
      let from = 0;
      const gap = (to) => {
        const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
        Object.entries({ x: -50, width: width + 100, y: from, height: Math.max(0, to - from) }).forEach(([name, value]) => rect.setAttribute(name, value));
        open.append(rect);
      };
      story.querySelectorAll(".is-highlighted").forEach((block) => { gap(block.offsetTop); from = block.offsetTop + block.offsetHeight; });
      gap(height);
      place();
    };
    place = () => {
      const y = still ? height : Math.min(height, Math.max(0, scrollY + skyHeight * .55 - top));
      reveal.style.transform = `translate3d(0,${y - height}px,0)`;
      counter.style.transform = `translate3d(0,${height - y}px,0)`;
      probe.style.transform = `translate3d(${xs[Math.round(y / 8)] ?? xs.at(-1)}px,${y}px,0)`;
      const left = Math.round(100 * (1 - y / height));
      if (left !== shown) count.textContent = digits.format(shown = left);
    };
    new ResizeObserver(layOut).observe(story);
    addEventListener("load", layOut);
  }

  // ---- one scroll handler for everything -----------------------------------
  let queued = false, pointerX = 0, pointerY = 0;
  function draw() {
    queued = false;
    place();
    if (still) return;
    layers.forEach(({ element, speed }) => { element.style.transform = `translate3d(${pointerX * speed * 90}px,${-Math.min(scrollY * speed, skyHeight * .5) + pointerY * speed * 90}px,0)`; });
    const away = Math.min(1, scrollY / skyHeight);
    tilt.style.transform = `translate3d(${pointerX * -14}px,${-away * 90 + pointerY * -10}px,0) scale(${1 + away * .18})`;
    tilt.style.opacity = brightness * (1 - away * .72);
  }
  const request = () => { if (!queued) { queued = true; requestAnimationFrame(draw); } };
  addEventListener("scroll", request, { passive: true });
  if (!still && matchMedia("(hover: hover) and (pointer: fine)").matches) {
    addEventListener("pointermove", (event) => { pointerX = event.clientX / innerWidth - .5; pointerY = event.clientY / innerHeight - .5; request(); }, { passive: true });
  }

  // ---- Earth: turns only while it is on screen -----------------------------
  const earth = document.querySelector(".earth");
  if (earth && !still && "IntersectionObserver" in window) {
    new IntersectionObserver(([entry]) => earth.classList.toggle("awake", entry.isIntersecting)).observe(earth);
  }
  let width = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth === width) return; // only the address bar moved
    width = innerWidth;
    skyHeight = sky.offsetHeight;
    request();
  });
  draw();
}());
