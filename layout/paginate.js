// In-browser pagination for the cookbook interior.
(async function () {
  await document.fonts.ready;
  await Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; })));
  const BOOK = 'THE COMPLETE AMISH DRY MIX PANTRY COOKBOOK';
  const report = { overflow: [], shrunk: [] };

  // 0. Compact edition: pair consecutive items that fit in half a page.
  const pool = document.getElementById('pool');
  if (pool) {
    const items = [...pool.querySelectorAll(':scope > .item')];
    // measure each half version in a test page
    const test = document.createElement('section');
    test.className = 'page duo right'; test.innerHTML = '<div class="slot s2"></div>';
    pool.parentNode.insertBefore(test, pool);
    const slot = test.querySelector('.slot');
    const hgt = el => { const l = el.lastElementChild; return l ? l.offsetTop + l.offsetHeight - el.offsetTop : 0; };
    const fits = items.map(it => {
      const h = it.querySelector('.half'); if (!h) return true; // openers always can go half
      slot.innerHTML = ''; slot.appendChild(h);
      const ok = () => slot.scrollHeight <= slot.clientHeight + 1;
      if (!ok()) { // balance: move side boxes under the directions
        const [c1, c2] = h.querySelectorAll('.cols > div');
        const boxes = [...c1.querySelectorAll(':scope > .box')];
        if (boxes.length) {
          const before = Math.max(hgt(c1), hgt(c2)), anchor = c2.querySelector('.keeps, .box.tip');
          boxes.forEach(b => c2.insertBefore(b, anchor));
          if (Math.max(hgt(c1), hgt(c2)) >= before) boxes.forEach(b => c1.appendChild(b));
        }
      }
      const ph = h.querySelector('.ph');
      for (let ht = 1.92; !ok() && ht > 1.55; ht -= 0.06) ph.style.height = ht + 'in';
      const res = ok();
      it.appendChild(h);
      return res;
    });
    test.remove();
    const out = [];
    for (let i = 0; i < items.length; i++) {
      const it = items[i], nx = items[i + 1];
      const pairable = nx && nx.dataset.kind === 'recipe' && nx.dataset.ch === it.dataset.ch && fits[i] && fits[i + 1];
      if (pairable) {
        const pg = document.createElement('section');
        if (it.dataset.kind === 'opener') {
          const oh = it.querySelector('.ohalf');
          pg.className = 'page duo withopener';
          pg.dataset.toc = oh.dataset.toc; pg.dataset.ch = oh.dataset.ch; pg.dataset.chtitle = oh.dataset.chtitle;
          pg.innerHTML = '<div class="slot s1"></div><div class="mid"></div><div class="slot s2"></div><div class="folio"></div>';
          pg.insertBefore(oh, pg.firstChild);
        } else {
          pg.className = 'page duo recipe2';
          pg.dataset.ch = it.dataset.ch;
          pg.innerHTML = '<div class="slot s1"></div><div class="mid"></div><div class="slot s2"></div><div class="folio"></div>';
          pg.querySelector('.s1').appendChild(it.querySelector('.half'));
        }
        pg.querySelector('.s2').appendChild(nx.querySelector('.half'));
        out.push(pg); i++;
      } else {
        out.push(it.querySelector('section.page'));
      }
    }
    out.forEach(pg => pool.parentNode.insertBefore(pg, pool));
    pool.remove();
    report.paired = out.filter(p => p.classList.contains('duo')).length;
  }

  // 1. Expand flowing sections into as many pages as needed.
  for (const tpl of [...document.querySelectorAll('template.flowsec')]) {
    const blocks = JSON.parse(tpl.innerHTML.replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&#x27;/g, "'").replace(/&amp;/g, '&'));
    const cols = tpl.dataset.cols === '1';
    let first = true, page, content, holder;
    const newPage = () => {
      page = document.createElement('section');
      page.className = 'page flow right';
      if (first && tpl.dataset.toc === '1') page.dataset.toc = tpl.dataset.title;
      page.innerHTML = '<div class="content"></div><div class="folio"></div>';
      content = page.querySelector('.content');
      if (first) {
        content.insertAdjacentHTML('beforeend', `<div class="sec-head"><span class="kicker">${tpl.dataset.kicker}</span><h1>${tpl.dataset.title}</h1><div class="rule"></div></div>`);
      }
      holder = document.createElement('div');
      if (cols) holder.className = 'colwrap';
      content.appendChild(holder);
      tpl.parentNode.insertBefore(page, tpl);
      first = false;
    };
    const overflowing = () => {
      if (cols) { holder.style.cssText = `column-count:2;column-gap:.32in;column-fill:auto;height:${content.clientHeight - holder.offsetTop}px`; return holder.scrollWidth > holder.clientWidth + 1; }
      return content.scrollHeight > content.clientHeight + 1;
    };
    newPage();
    for (const b of blocks) {
      holder.insertAdjacentHTML('beforeend', b);
      if (overflowing()) {
        holder.lastElementChild.remove();
        newPage();
        holder.insertAdjacentHTML('beforeend', b);
        if (overflowing()) report.overflow.push(tpl.dataset.title);
      }
    }
    tpl.remove();
  }

  // 2. Number pages, set left/right sides and folios, record positions.
  const pages = [...document.querySelectorAll('.page')];
  const where = {};
  let chTitle = '';
  pages.forEach((p, i) => {
    const n = i + 1;
    p.classList.remove('left', 'right');
    p.classList.add(n % 2 ? 'right' : 'left');
    if (p.dataset.chtitle) chTitle = p.dataset.chtitle;
    if (p.dataset.toc) where[p.dataset.toc] = n;
    const slugEl = p.querySelector('.photo');
    if (slugEl) { const m = slugEl.style.backgroundImage.match(/images\/(.*)\.jpg/); if (m) where['r:' + m[1]] = n; }
    p.querySelectorAll('.half[data-slug]').forEach(h => { where['r:' + h.dataset.slug] = n; });
    const f = p.querySelector('.folio');
    if (!f || p.dataset.nofolio || p.classList.contains('opener') || p.classList.contains('withopener')) { if (f) f.innerHTML = ''; return; }
    f.innerHTML = n % 2 ? `${BOOK}<span class="n">${n}</span>` : `<span class="n">${n}</span>${((p.classList.contains('recipe') || p.classList.contains('recipe2') || p.classList.contains('withopener')) ? 'CHAPTER ' + p.dataset.ch + ' · ' + chTitle : 'THE COMPLETE AMISH DRY MIX PANTRY COOKBOOK').toUpperCase()}`;
  });

  // 3. Recipe pages: shrink the photo, then the type, until the recipe fits its page.
  for (const p of document.querySelectorAll('.page.recipe')) {
    const body = p.querySelector('.body'), photo = p.querySelector('.photo');
    const limit = () => p.clientHeight - 0.78 * 96;
    const over = () => body.offsetTop + body.offsetHeight > limit();
    let h = photo.offsetHeight, fs = 10.6, changed = false;
    // First try balancing the columns: move side boxes (How to Use / Gift Tag) under the directions.
    const [c1, c2] = p.querySelectorAll('.cols > div');
    const boxes = [...c1.querySelectorAll(':scope > .box')];
    const hgt = el => { const l = el.lastElementChild; return l ? l.offsetTop + l.offsetHeight - el.offsetTop : 0; };
    if (over() && boxes.length && hgt(c1) > hgt(c2)) {
      const before = Math.max(hgt(c1), hgt(c2));
      const anchor = c2.querySelector('.keeps, .box.tip');
      boxes.forEach(b => c2.insertBefore(b, anchor));
      if (Math.max(hgt(c1), hgt(c2)) >= before) boxes.forEach(b => c1.appendChild(b)); // no gain: undo
      else changed = true;
    }
    while (over() && h > 2.8 * 96) { h -= 8; photo.style.height = h + 'px'; changed = true; }
    while (over() && fs > 9.0) { fs -= 0.2; body.style.fontSize = fs + 'pt'; changed = true; }
    if (changed) report.shrunk.push(p.querySelector('h1').textContent);
    if (over()) report.overflow.push(p.querySelector('h1').textContent);
  }

  // 4. Contents and recipe index page numbers.
  const toc = document.getElementById('toc');
  const rows = Object.entries(where).filter(([k]) => !k.startsWith('r:'));
  toc.innerHTML = rows.map(([k, n]) => {
    const m = k.match(/^Chapter (\d+): (.*)$/);
    return m ? `<div class="toc-row ch"><span class="ttl"><small>Chapter ${m[1]}</small>${m[2]}</span><span class="pg">${n}</span></div>`
             : `<div class="toc-row"><span class="ttl">${k}</span><span class="pg">${n}</span></div>`;
  }).join('');
  document.querySelectorAll('[data-ref]').forEach(s => { s.textContent = where['r:' + s.dataset.ref] || '?'; });

  // 5. Photos: report every photo box (for pre-baking) and, if baked files exist, swap them in as plain images.
  const FADE = { photo: 0.5, hero: 0.9, banner: 0.5, ph: 0 };
  report.photos = [];
  document.querySelectorAll('.photo, .hero, .banner, .ph').forEach(el => {
    const kind = [...el.classList].find(c => c in FADE);
    const m = (el.style.backgroundImage || '').match(/images\/(.*?)\.jpg/);
    if (!kind || !m) return;
    const r = el.getBoundingClientRect();
    const key = `${kind}|${m[1]}|${Math.round(r.width)}x${Math.round(r.height)}`;
    report.photos.push({ key, kind, slug: m[1], w: r.width, h: r.height, fade: FADE[kind] });
    const baked = (window.__BAKED || {})[key];
    if (baked) {
      el.style.backgroundImage = 'none';
      el.classList.add('baked');
      el.innerHTML = `<img src="${baked}" alt="" style="display:block;width:100%;height:100%">` + el.innerHTML;
    }
  });
  report.missingBaked = window.__BAKED ? report.photos.filter(p => !window.__BAKED[p.key]).length : null;

  report.pages = pages.length;
  report.halfOverflow = [...document.querySelectorAll('.duo .slot')].filter(s => s.scrollHeight > s.clientHeight + 1).length;
  window.__report = report;
  window.__paginated = true;
})();
