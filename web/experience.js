/* Decorative interactions only. The casting form and calculation engine own all hexagram data. */
(() => {
  'use strict';

  const body = document.body;
  if (!body) return;
  const canvas = document.getElementById('atmosphere');
  const surface = canvas?.closest('.cast-hero');
  const toggle = document.getElementById('motion-toggle');
  const status = document.getElementById('motion-status');
  const stage = document.querySelector('.oracle-stage');
  const angleLabel = document.getElementById('oracle-angle');
  const reset = document.getElementById('oracle-reset');
  const note = document.getElementById('oracle-note');
  const progress = document.getElementById('toss-progress');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const compactScreen = window.matchMedia('(max-width: 700px)');
  const settingsKey = 'guanyao-background-motion';
  let userMotion = null;
  try {
    const saved = localStorage.getItem(settingsKey);
    if (saved === 'on' || saved === 'off') userMotion = saved === 'on';
  } catch (_) { /* The experience also works when browser storage is disabled. */ }
  let motion = userMotion === null ? !reducedMotion.matches : userMotion;
  let context = null;
  try { context = canvas ? canvas.getContext('2d', { alpha: true }) : null; } catch (_) { /* Optional decoration. */ }
  let width = 1;
  let height = 1;
  let ratio = 1;
  let frame = 0;
  let previousFrame = 0;
  let elapsed = 0;
  let particles = [];
  let ripples = [];
  let pointer = { x: .54, y: .42, targetX: .54, targetY: .42 };
  let completeTimer;
  let castCount = -1;
  let rotation = 0;
  let drag = null;
  let suppressClick = false;
  let clickTimer;

  const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
  const normalize = value => ((value % 360) + 360) % 360;
  const isVisible = () => !document.hidden && (!surface || surface.offsetParent !== null);

  function createParticles() {
    const count = compactScreen.matches ? 25 : 54;
    particles = Array.from({ length: count }, () => ({
      x: Math.random(), y: Math.random(), depth: .25 + Math.random() * .75,
      size: .6 + Math.random() * 1.5, phase: Math.random() * Math.PI * 2,
      speed: .002 + Math.random() * .005
    }));
  }

  function sizeCanvas() {
    const bounds = surface?.getBoundingClientRect();
    width = Math.max(1, bounds?.width || width);
    height = Math.max(1, bounds?.height || height);
    ratio = Math.min(window.devicePixelRatio || 1, 1.5);
    if (canvas && context) {
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
      canvas.style.width = '100%';
      canvas.style.height = '100%';
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
    }
    if (!particles.length) createParticles();
    draw(0, false);
  }

  function draw(delta, advancing) {
    if (!context) return;
    if (advancing) {
      elapsed += delta;
      pointer.x += (pointer.targetX - pointer.x) * .035;
      pointer.y += (pointer.targetY - pointer.y) * .035;
    }
    const ctx = context;
    ctx.clearRect(0, 0, width, height);
    ctx.globalCompositeOperation = 'source-over';

    // Long, restrained currents sit behind the form and never intercept pointer input.
    const flow = elapsed * .12;
    const currents = compactScreen.matches ? 2 : 3;
    for (let line = 0; line < currents; line += 1) {
      const baseY = height * (.67 + line * .11);
      ctx.beginPath();
      for (let x = -24; x <= width + 24; x += 24) {
        const y = baseY + Math.sin(x / 220 + flow + line * 1.8) * (13 + line * 5)
          + Math.sin(x / 400 - flow * .6) * 12;
        if (x === -24) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = `rgba(204,174,117,${.035 - line * .006})`;
      ctx.lineWidth = .7;
      ctx.stroke();
    }

    ctx.globalCompositeOperation = 'lighter';
    for (const particle of particles) {
      const drift = elapsed * particle.speed;
      const x = ((particle.x + Math.sin(elapsed * .08 + particle.phase) * .018 + 1) % 1) * width
        + (pointer.x - .5) * particle.depth * 25;
      const y = ((particle.y - drift + Math.cos(elapsed * .07 + particle.phase) * .01 + 100) % 1) * height
        + (pointer.y - .5) * particle.depth * 17;
      const twinkle = .55 + Math.sin(elapsed * .7 + particle.phase) * .24;
      const opacity = (.12 + particle.depth * .24) * twinkle;
      ctx.fillStyle = `rgba(239,204,139,${opacity})`;
      ctx.beginPath();
      ctx.arc(x, y, particle.size, 0, Math.PI * 2);
      ctx.fill();
      if (particle.depth > .72) {
        ctx.fillStyle = `rgba(218,179,99,${opacity * .11})`;
        ctx.beginPath();
        ctx.arc(x, y, particle.size * 4, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    if (advancing) ripples.forEach(ripple => { ripple.life += delta; });
    ripples = ripples.filter(ripple => ripple.life < ripple.duration);
    for (const ripple of ripples) {
      const fraction = ripple.life / ripple.duration;
      const eased = 1 - Math.pow(1 - fraction, 3);
      const radius = 8 + eased * ripple.radius;
      ctx.strokeStyle = `rgba(227,192,122,${(1 - fraction) * .34})`;
      ctx.lineWidth = .8;
      ctx.beginPath();
      ctx.ellipse(ripple.x, ripple.y, radius, radius * .36, 0, 0, Math.PI * 2);
      ctx.stroke();
      ctx.strokeStyle = `rgba(227,192,122,${(1 - fraction) * .13})`;
      ctx.beginPath();
      ctx.ellipse(ripple.x, ripple.y, radius * .7, radius * .25, 0, 0, Math.PI * 2);
      ctx.stroke();
      for (let ray = 0; ray < 8; ray += 1) {
        const radians = ray * Math.PI / 4 + ripple.phase;
        const sparkX = ripple.x + Math.cos(radians) * radius * .7;
        const sparkY = ripple.y + Math.sin(radians) * radius * .4 - fraction * 20;
        ctx.fillStyle = `rgba(249,217,157,${(1 - fraction) * .6})`;
        ctx.fillRect(sparkX, sparkY, 1.5, 1.5);
      }
    }
    ctx.globalCompositeOperation = 'source-over';
  }

  function animate(timestamp) {
    frame = 0;
    if (!motion || !isVisible() || !context) return;
    if (!previousFrame) previousFrame = timestamp;
    const difference = timestamp - previousFrame;
    // A 30 fps ceiling and capped DPR keep the decorative layer inexpensive.
    if (difference >= 1000 / 30) {
      draw(Math.min(difference / 1000, .08), true);
      previousFrame = timestamp - (difference % (1000 / 30));
    }
    frame = requestAnimationFrame(animate);
  }

  function syncMotion() {
    body.dataset.motion = motion ? 'on' : 'off';
    if (toggle) {
      toggle.textContent = motion ? '暂停背景' : '开启动态';
      toggle.setAttribute('aria-pressed', String(motion));
      toggle.setAttribute('aria-label', motion ? '暂停背景流光与涟漪' : '开启背景流光与涟漪');
    }
    if (status) status.textContent = motion ? '流光随指 · 轻点生涟' : '静观模式 · 旋盘仍可交互';
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    previousFrame = 0;
    if (motion && isVisible() && context) frame = requestAnimationFrame(animate);
    else {
      ripples = [];
      body.classList.remove('cast-complete');
      draw(0, false);
    }
  }

  function burst(x, y) {
    if (!motion || !isVisible() || !context) return;
    const bounds = canvas.getBoundingClientRect();
    x = x === undefined ? width * .5 : x - bounds.left;
    y = y === undefined ? height * .5 : y - bounds.top;
    if (!Number.isFinite(x) || !Number.isFinite(y)) return;
    if (x < 0 || y < 0 || x > width || y > height) return;
    ripples.push({
      x: clamp(x, 0, width), y: clamp(y, 0, height), life: 0,
      duration: 1.8, radius: compactScreen.matches ? 100 : 170, phase: Math.random()
    });
    if (ripples.length > 7) ripples.shift();
  }

  function paintRotation() {
    const angle = normalize(rotation);
    if (stage) {
      stage.style.setProperty('--ring-angle', `${rotation}deg`);
      stage.setAttribute('aria-valuenow', String(Math.round(angle) % 360));
      stage.setAttribute('aria-valuetext', `展示盘已旋转 ${Math.round(angle) % 360} 度，不改变实际卦象`);
    }
    if (angleLabel) angleLabel.textContent = `${Math.round(angle) % 360}°`;
  }

  function stageCenter() {
    const rectangle = stage.getBoundingClientRect();
    return { x: rectangle.left + rectangle.width / 2, y: rectangle.top + rectangle.height / 2 };
  }

  function pointerAngle(event) {
    const center = stageCenter();
    return Math.atan2(event.clientY - center.y, event.clientX - center.x) * 180 / Math.PI;
  }

  function updateTilt(event) {
    if (!stage) return;
    const rectangle = stage.getBoundingClientRect();
    const x = clamp((event.clientX - rectangle.left) / Math.max(1, rectangle.width) - .5, -.5, .5);
    const y = clamp((event.clientY - rectangle.top) / Math.max(1, rectangle.height) - .5, -.5, .5);
    stage.style.setProperty('--tilt-x', `${(-y * 10).toFixed(2)}deg`);
    stage.style.setProperty('--tilt-y', `${(x * 12).toFixed(2)}deg`);
    stage.style.setProperty('--pointer-x', `${((x + .5) * 100).toFixed(1)}%`);
    stage.style.setProperty('--pointer-y', `${((y + .5) * 100).toFixed(1)}%`);
  }

  function resetTilt() {
    if (!stage) return;
    stage.style.setProperty('--tilt-x', '0deg');
    stage.style.setProperty('--tilt-y', '0deg');
  }

  function endDrag(event) {
    if (!drag || (event && event.pointerId !== drag.id)) return;
    const wasDragged = drag.moved;
    const pointerId = drag.id;
    drag = null;
    stage.classList.remove('is-dragging');
    try { if (stage.hasPointerCapture(pointerId)) stage.releasePointerCapture(pointerId); } catch (_) { /* Capture may have been cancelled by scrolling. */ }
    resetTilt();
    if (wasDragged) {
      suppressClick = true;
      clearTimeout(clickTimer);
      clickTimer = setTimeout(() => { suppressClick = false; }, 450);
      if (note) note.textContent = '盘随指转，卦由钱成 · 旋转不会改变起卦记录';
    }
  }

  function readCastProgress() {
    if (!progress) return;
    const match = progress.textContent.match(/([0-6])\s*[\/／]\s*6/);
    if (!match) return;
    const next = Number(match[1]);
    body.dataset.castCount = String(next);
    if (stage) stage.dataset.castCount = String(next);
    if (next === 6 && castCount >= 0 && castCount < 6 && motion) {
      body.classList.remove('cast-complete');
      clearTimeout(completeTimer);
      body.classList.add('cast-complete');
      if (stage) {
        const center = stageCenter();
        burst(center.x, center.y);
      }
      completeTimer = setTimeout(() => body.classList.remove('cast-complete'), 1400);
    }
    castCount = next;
  }

  if (canvas) {
    canvas.setAttribute('aria-hidden', 'true');
    canvas.style.pointerEvents = 'none';
  }
  if (toggle) toggle.addEventListener('click', () => {
    userMotion = !motion;
    motion = userMotion;
    try { localStorage.setItem(settingsKey, motion ? 'on' : 'off'); } catch (_) { /* Optional preference. */ }
    syncMotion();
  });
  const preferenceChanged = () => {
    if (userMotion === null) { motion = !reducedMotion.matches; syncMotion(); }
  };
  if (reducedMotion.addEventListener) reducedMotion.addEventListener('change', preferenceChanged);
  else if (reducedMotion.addListener) reducedMotion.addListener(preferenceChanged);
  const screenChanged = () => { createParticles(); draw(0, false); };
  if (compactScreen.addEventListener) compactScreen.addEventListener('change', screenChanged);
  else if (compactScreen.addListener) compactScreen.addListener(screenChanged);

  if (stage) {
    stage.tabIndex = 0;
    stage.setAttribute('role', 'slider');
    stage.setAttribute('aria-label', '八卦互动展示盘；左右方向键旋转十五度，Home归位；仅装饰，不用于生成卦象');
    stage.setAttribute('aria-valuemin', '0');
    stage.setAttribute('aria-valuemax', '359');
    stage.setAttribute('aria-orientation', 'horizontal');
    stage.style.touchAction = 'pan-y';
    const image = stage.querySelector('img');
    if (image) image.draggable = false;
    stage.addEventListener('pointerdown', event => {
      if (event.isPrimary === false || event.button !== 0) return;
      if (event.target.closest('button, a, input, select, textarea')) return;
      drag = { id: event.pointerId, angle: pointerAngle(event), x: event.clientX, y: event.clientY, moved: false };
      try { stage.setPointerCapture(event.pointerId); } catch (_) { /* Drag still works within the stage. */ }
      if (event.pointerType !== 'touch') stage.focus({ preventScroll: true });
    });
    stage.addEventListener('pointermove', event => {
      updateTilt(event);
      if (!drag || event.pointerId !== drag.id) return;
      const angle = pointerAngle(event);
      let difference = angle - drag.angle;
      if (difference > 180) difference -= 360;
      if (difference < -180) difference += 360;
      if (!drag.moved && Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 7) return;
      drag.moved = true;
      stage.classList.add('is-dragging');
      rotation += difference;
      drag.angle = angle;
      paintRotation();
      if (event.cancelable && event.pointerType !== 'touch') event.preventDefault();
    });
    stage.addEventListener('pointerup', endDrag);
    stage.addEventListener('pointercancel', endDrag);
    stage.addEventListener('lostpointercapture', endDrag);
    stage.addEventListener('pointerleave', () => { if (!drag) resetTilt(); });
    stage.addEventListener('click', event => {
      if (!suppressClick) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      suppressClick = false;
    }, true);
    stage.addEventListener('keydown', event => {
      if (event.target !== stage) return;
      if (!['ArrowLeft', 'ArrowRight', 'Home'].includes(event.key)) return;
      event.preventDefault();
      if (event.key === 'Home') rotation = 0;
      else rotation += event.key === 'ArrowRight' ? 15 : -15;
      paintRotation();
      if (note) note.textContent = event.key === 'Home' ? '已归位 · 展示旋转不会改变起卦记录' : '左右键转动十五度 · Home 一键归位';
    });
    paintRotation();
  }
  if (reset) reset.addEventListener('click', () => {
    if (drag) endDrag();
    rotation = 0;
    paintRotation();
    resetTilt();
    if (note) note.textContent = '已归位 · 拖动旋盘，或用左右方向键探索';
    if (stage) {
      const center = stageCenter();
      burst(center.x, center.y);
    }
  });

  window.addEventListener('pointermove', event => {
    const bounds = canvas?.getBoundingClientRect();
    pointer.targetX = clamp((event.clientX - (bounds?.left || 0)) / width, 0, 1);
    pointer.targetY = clamp((event.clientY - (bounds?.top || 0)) / height, 0, 1);
  }, { passive: true });
  window.addEventListener('pointerdown', event => {
    if (event.isPrimary === false || event.button !== 0) return;
    if (event.target.closest('input, select, textarea, button, a, summary, dialog, [contenteditable="true"]')) return;
    burst(event.clientX, event.clientY);
  }, { passive: true });
  window.addEventListener('resize', sizeCanvas, { passive: true });
  window.addEventListener('blur', () => { if (drag) endDrag(); });
  document.addEventListener('visibilitychange', syncMotion);
  for (const name of ['guanyao:view', 'guanyao:step']) document.addEventListener(name, () => {
    queueMicrotask(() => { sizeCanvas(); syncMotion(); });
  });
  if (surface && typeof ResizeObserver !== 'undefined') new ResizeObserver(sizeCanvas).observe(surface);
  if (progress) new MutationObserver(readCastProgress).observe(progress, { childList: true, characterData: true, subtree: true });
  readCastProgress();
  sizeCanvas();
  syncMotion();
  window.GuanYaoEffects = Object.freeze({ burst });
})();
