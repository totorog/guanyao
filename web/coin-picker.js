/* Three visible coins record the user's real throw; they never draw random faces. */
'use strict';
(() => {
  function bindCoinPicker() {
    const picker = document.getElementById('coin-picker');
    const input = document.getElementById('toss-entry');
    const help = document.getElementById('coin-picker-help');
    const reset = document.getElementById('coin-picker-reset');
    if (!picker || !input || !help || !reset || picker.dataset.bound === 'true') return;
    const coins = [...picker.querySelectorAll('button.oracle-coin[data-coin]')]
      .sort((a, b) => Number(a.dataset.coin) - Number(b.dataset.coin));
    if (coins.length !== 3) return;
    picker.dataset.bound = 'true';
    help.setAttribute('aria-live', 'polite');
    help.setAttribute('aria-atomic', 'true');
    let sides = Array(3).fill(null);
    let syncQueued = false;
    const flipTimers = new Map();

    function normalize(value) {
      try { return globalThis.CoinCast.normalize(value); }
      catch { return null; }
    }

    function render() {
      const disabled = input.disabled;
      const convention = document.getElementById('back-face');
      picker.dataset.backFace = convention?.value || '反';
      coins.forEach((coin, index) => {
        const side = sides[index];
        coin.disabled = disabled;
        coin.dataset.side = side || 'unknown';
        coin.setAttribute('aria-pressed', side === '反' ? 'true' : 'false');
        coin.setAttribute('aria-label', `第${index + 1}枚硬币，${side ? side + '面，点击切换为' + (side === '正' ? '反' : '正') + '面' : '尚未选择，点击选择正面'}`);
        const glyph = coin.querySelector('.coin-glyph');
        const label = coin.querySelector('.coin-side');
        if (glyph) glyph.textContent = side || '？';
        if (label) label.textContent = side ? side + '面' : '点击选择';
      });
      reset.disabled = disabled;
      const count = sides.filter(Boolean).length;
      const message = disabled
        ? '六次均已记录。可在右侧修改任意一次，或继续核对卦象。'
        : count === 3
          ? `本次 ${sides.join('')}。核对实际朝上的三面，再点击“记录本次”。`
          : count
            ? `已选 ${count} / 3 枚。继续点选剩余硬币；再次点击可切换正反面。`
            : '对照真实投掷结果，点选三枚硬币。每枚第一次为正面，再点切换反面。';
      if (help.textContent !== message) help.textContent = message;
    }

    function syncFromInput() {
      const complete = normalize(input.value);
      if (complete) sides = [...complete];
      else {
        const partial = input.value.replace(/[\s,，、;；]+/g, '');
        sides = /^[正反]{0,3}$/.test(partial)
          ? Array.from({ length: 3 }, (_, index) => partial[index] || null)
          : Array(3).fill(null);
      }
      render();
    }

    // Existing controls update .value directly. Read after their handlers finish.
    function queueSync() {
      if (syncQueued) return;
      syncQueued = true;
      queueMicrotask(() => { syncQueued = false; syncFromInput(); });
    }

    coins.forEach((coin, index) => coin.addEventListener('click', () => {
      if (input.disabled) return;
      sides[index] = sides[index] === '正' ? '反' : '正';
      clearTimeout(flipTimers.get(coin));
      coin.classList.remove('is-flipping');
      // Restart the short CSS flip even on repeated clicks.
      void coin.offsetWidth;
      coin.classList.add('is-flipping');
      flipTimers.set(coin, setTimeout(() => coin.classList.remove('is-flipping'), 400));
      if (sides.every(Boolean)) {
        input.value = sides.join('');
        input.dispatchEvent(new Event('input', { bubbles: true }));
      } else render();
      if (!globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
        const effects = globalThis.GuanYaoEffects;
        if (effects && typeof effects.burst === 'function') {
          const rect = coin.getBoundingClientRect();
          effects.burst(rect.left + rect.width / 2, rect.top + rect.height / 2);
        }
      }
    }));

    reset.addEventListener('click', () => {
      if (input.disabled) return;
      input.value = '';
      input.dispatchEvent(new Event('input', { bubbles: true }));
    });
    input.addEventListener('input', syncFromInput);
    input.addEventListener('change', queueSync);
    document.addEventListener('click', event => {
      if (!(event.target instanceof Element)) return;
      if (event.target.closest('#face-options, #face-records, #record-toss, #undo-toss, #confirm-clear-tosses, #back-to-record, #review-edit')) queueSync();
    });
    document.getElementById('back-face')?.addEventListener('change', queueSync);
    document.getElementById('input-mode')?.addEventListener('change', queueSync);

    const observer = new MutationObserver(queueSync);
    observer.observe(input, { attributes: true, attributeFilter: ['disabled'] });
    for (const id of ['face-records', 'toss-counter', 'face-convention']) {
      const element = document.getElementById(id);
      if (element) observer.observe(element, { childList: true, subtree: true, characterData: true });
    }
    syncFromInput();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bindCoinPicker, { once: true });
  else bindCoinPicker();
})();
