/* Presidentes do Vitória · leitor da revista
   Os dados vêm de acervo.json (capítulos, nomes, texto e áreas clicáveis de cada página, temas e fontes).
   As páginas ficam em paginas/p001.webp ... p100.webp (miniaturas em mini/).
   Para trocar a edição: substitua o PDF, as imagens das páginas e o acervo.json. */
{
  const $ = s => document.querySelector(s);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const norm = s => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const ev = (n, p) => { try { if (window.gtag) gtag('event', n, p || {}); } catch (e) {} };
  const tres = n => String(n).padStart(3, '0'), dois = n => String(n).padStart(2, '0');
  const CHAVE = 'c1899_presidentes_pagina';
  const W = 420, H = 594;
  let A, N = 100, atual = 0, TXT = [];

  const mini = n => `mini/p${tres(n)}.webp`, pag = n => `paginas/p${tres(n)}.webp`;
  const capDe = n => { let c = null; for (const x of A.ch) if (x[0] <= n) c = x; return c; };

  function montar() {
    N = A.pages.length;
    TXT = A.pages.map(p => norm(p.text));
    $('#cap-l').textContent = `Escolha um dos ${A.ch.length} capítulos para começar.`;
    $('#caps').innerHTML = A.ch.map((c, i) => `<li><a href="#p${c[0]}"><img src="${mini(c[0])}" alt="" loading="lazy" width="240" height="339"><b>${dois(i + 1)} · p. ${dois(c[0])}</b><span>${esc(c[1])}</span></a></li>`).join('');
    $('#rotas').innerHTML = A.routes.map(r => `<div class="rota"><h3>${esc(r[0])}</h3><p>${esc(r[1])}</p><div class="pgs">${r[2].map(n => `<a href="#p${n}" aria-label="Página ${n}">${dois(n)}</a>`).join('')}</div></div>`).join('');
    const nomes = [...A.names].sort((a, b) => a[1].localeCompare(b[1], 'pt'));
    $('#nm').innerHTML = nomes.map(x => `<li><a href="#p${x[0]}"><span>${esc(x[1])}</span><i>p. ${dois(x[0])}</i></a></li>`).join('');
    const curta = (lista, bt, txt) => { const L = $(lista), B = $(bt), n = L.children.length, lim = L.classList.contains('fn') ? 8 : 12;
      if (n <= lim) { L.classList.remove('curta'); return; }
      B.hidden = false; B.textContent = txt(n);
      B.onclick = () => { const ab = L.classList.toggle('curta'); B.textContent = ab ? txt(n) : 'Mostrar menos'; if (ab) L.parentElement.scrollIntoView({ block: 'start' }); }; };
    $('#fn').innerHTML = A.sources.map(s => `<li><a href="${esc(s[1])}" target="_blank" rel="noopener" data-ev="revista_fonte">${esc(s[0])}</a><span class="pp">${s[2].map(n => `<a href="#p${n}" aria-label="Página ${n}">p. ${dois(n)}</a>`).join('')}</span></li>`).join('');
    curta('#nm', '#nm-mais', n => `Ver todos os ${n} nomes`);
    curta('#fn', '#fn-mais', n => `Ver todas as ${n} fontes`);
    let v = 0; try { v = +localStorage.getItem(CHAVE) || 0; } catch (e) {}
    if (v > 1 && v <= N) { $('#volta').innerHTML = `Você parou na página ${v}. <a href="#p${v}">Continuar a leitura →</a>`; $('#volta').hidden = false; }
  }

  function buscar() {
    const bruto = $('#q').value.trim(), s = norm(bruto), L = $('#acha');
    if (s.length < 2) { L.innerHTML = ''; $('#res').textContent = ''; return; }
    const achou = [];
    TXT.forEach((t, i) => { const k = t.indexOf(s); if (k > -1) achou.push([i + 1, k]); });
    $('#res').textContent = achou.length ? `${achou.length} página${achou.length > 1 ? 's' : ''} com “${bruto}”` : 'Nada encontrado. Tente outro nome, ano ou conquista.';
    L.innerHTML = achou.slice(0, 40).map(([n, k]) => {
      const t = A.pages[n - 1].text, a = Math.max(0, k - 70), b = Math.min(t.length, k + s.length + 90);
      const trecho = (a ? '…' : '') + esc(t.slice(a, k)) + '<mark>' + esc(t.slice(k, k + s.length)) + '</mark>' + esc(t.slice(k + s.length, b)) + (b < t.length ? '…' : '');
      const c = capDe(n);
      return `<li><a href="#p${n}"><img src="${mini(n)}" alt="" loading="lazy" width="240" height="339"><div><b>Página ${dois(n)}${c ? ' · ' + esc(c[1]) : ''}</b><span>${trecho}</span></div></a></li>`;
    }).join('');
  }

  function encaixar() {
    const p = $('#palco'), seta = getComputedStyle($('#seta-d')).display !== 'none', w = p.clientWidth - (seta ? 180 : 16), h = p.clientHeight - 8;
    let fw = Math.min(w, h * W / H); const f = $('#folha');
    f.style.width = fw + 'px'; f.style.height = (fw * H / W) + 'px';
  }

  function abrir(n) {
    n = Math.min(Math.max(1, n | 0), N);
    const L = $('#leitor'), primeira = L.hidden;
    L.hidden = false; document.body.classList.add('lendo');
    atual = n;
    const p = A.pages[n - 1], img = $('#img');
    img.src = pag(n);
    const c = capDe(n);
    img.alt = `Página ${n} da revista Presidentes do Vitória` + (c ? `, ${c[1]}` : '');
    $('#pg').textContent = `${dois(n)} / ${N}`;
    $('#cap').textContent = c ? c[1] : 'Presidentes do Vitória';
    $('#alvos').innerHTML = (p.links || []).map(([r, d]) => {
      const st = `left:${r[0] / W * 100}%;top:${r[1] / H * 100}%;width:${(r[2] - r[0]) / W * 100}%;height:${(r[3] - r[1]) / H * 100}%`;
      return typeof d === 'number'
        ? `<a href="#p${d}" style="${st}" aria-label="Abrir a página ${d}"></a>`
        : `<a href="${esc(d)}" target="_blank" rel="noopener" style="${st}" aria-label="Abrir fonte externa" data-ev="revista_fonte"></a>`;
    }).join('');
    $('#aviso').textContent = '';
    $('#ant').disabled = $('#seta-e').disabled = n <= 1;
    $('#prox').disabled = $('#seta-d').disabled = n >= N;
    encaixar();
    if (primeira) { let viu = 0; try { viu = +localStorage.getItem(CHAVE + '_dica'); localStorage.setItem(CHAVE + '_dica', 1); } catch (e) {}
      if (!viu) { const d = document.createElement('div'); d.className = 'dica'; d.textContent = (window.matchMedia && matchMedia('(hover:hover)').matches) ? 'Use as setas para virar a página' : 'Arraste para o lado para virar a página'; $('#palco').appendChild(d); setTimeout(() => d.remove(), 4200); } }
    [n + 1, n - 1].forEach(k => { if (k >= 1 && k <= N) { const i = new Image(); i.src = pag(k); } });
    try { localStorage.setItem(CHAVE, n); } catch (e) {}
    document.title = `Página ${n} · Presidentes do Vitória · Colecionador 1899`;
    if (primeira) { ev('revista_abrir', { pagina: n }); $('#fechar').focus({ preventScroll: true }); }
    ev('revista_pagina', { pagina: n });
  }

  function fechar() {
    $('#leitor').hidden = true; document.body.classList.remove('lendo');
    document.title = 'Presidentes do Vitória · 1899 a 2026 · Colecionador 1899';
    if (/^#p\d+$/.test(location.hash)) history.replaceState(null, '', location.pathname + location.search + '#pesquisa');
  }
  const ir = n => { if (n >= 1 && n <= N) location.hash = 'p' + n; };

  function rota() {
    const m = location.hash.match(/^#p(\d+)$/);
    if (m && A) abrir(+m[1]);
    else if (!$('#leitor').hidden) fechar();
  }

  async function compartilhar() {
    const url = location.href.split('#')[0].split('?')[0] + '#p' + atual, t = `Presidentes do Vitória · página ${atual}`;
    ev('revista_compartilhar', { pagina: atual });
    try { if (navigator.share) { await navigator.share({ title: t, url }); return; } } catch (e) { if (e && e.name === 'AbortError') return; }
    let ok = false; try { await navigator.clipboard.writeText(url); ok = true; } catch (e) {}
    $('#aviso').innerHTML = (ok ? 'Link copiado. ' : '') + `<a href="https://wa.me/?text=${encodeURIComponent(t + ' ' + url)}" target="_blank" rel="noopener">Enviar no WhatsApp</a>`;
  }

  $('#fechar').onclick = fechar;
  $('#ant').onclick = () => ir(atual - 1);
  $('#prox').onclick = () => ir(atual + 1);
  $('#seta-e').onclick = () => ir(atual - 1);
  $('#seta-d').onclick = () => ir(atual + 1);
  $('#comp').onclick = compartilhar;
  document.querySelectorAll('[data-ir]').forEach(b => b.onclick = () => ir(+b.dataset.ir));
  document.addEventListener('keydown', e => {
    if ($('#leitor').hidden) return;
    if (e.key === 'ArrowRight') ir(atual + 1); else if (e.key === 'ArrowLeft') ir(atual - 1); else if (e.key === 'Escape') fechar();
  });
  let x0 = null, y0 = null;
  $('#palco').addEventListener('touchstart', e => { if (e.touches.length === 1) { x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; } }, { passive: true });
  $('#palco').addEventListener('touchend', e => {
    if (x0 === null) return; const dx = e.changedTouches[0].clientX - x0, dy = e.changedTouches[0].clientY - y0; x0 = null;
    if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.5) ir(atual + (dx < 0 ? 1 : -1));
  });
  addEventListener('resize', () => { if (!$('#leitor').hidden) encaixar(); });
  addEventListener('hashchange', rota);
  document.addEventListener('click', e => { const a = e.target.closest('[data-ev]'); if (a) ev(a.dataset.ev, a.dataset.ev === 'revista_fonte' ? { url: a.href } : {}); });
  let tq; $('#q').addEventListener('input', () => { buscar(); clearTimeout(tq); tq = setTimeout(() => { const v = $('#q').value.trim(); if (v.length > 1) ev('search', { search_term: v }); }, 1500); });

  fetch('acervo.json', { cache: 'no-cache' }).then(r => r.json()).then(d => { A = d; montar(); rota(); })
    .catch(() => { $('#cap-l').innerHTML = 'Não foi possível carregar a revista agora. <a href="Presidentes_do_Vitoria.pdf">Baixe o PDF</a>.'; });
}
