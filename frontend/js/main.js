// Animated counter
function animateCounters() {
  document.querySelectorAll('.stat-value[data-target]').forEach(el => {
    const target = parseInt(el.dataset.target);
    const duration = 1500;
    const start = performance.now();

    function update(now) {
      const elapsed = now - start;
      const progress = Math.min(elapsed / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = Math.round(eased * target);
      if (progress < 1) requestAnimationFrame(update);
    }
    requestAnimationFrame(update);
  });
}

// Intersection Observer for scroll animations
const observer = new IntersectionObserver((entries) => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add('visible');
      if (entry.target.classList.contains('hero-stats')) animateCounters();
    }
  });
}, { threshold: 0.2 });

document.querySelectorAll('.fade-in, .hero-stats, .features-grid, .pricing-card, .endpoints-list')
  .forEach(el => observer.observe(el));

// Demo tabs
document.querySelectorAll('.demo-tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.demo-tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.demo-panel').forEach(p => p.classList.remove('active'));
    tab.classList.add('active');
    document.getElementById('panel-' + tab.dataset.tab).classList.add('active');
  });
});

// API demo send
document.getElementById('demo-send')?.addEventListener('click', async () => {
  const btn = document.getElementById('demo-send');
  const model = document.getElementById('demo-model').value;
  const msg = document.getElementById('demo-message').value;
  const output = document.getElementById('demo-output');
  const status = document.getElementById('demo-status');

  btn.disabled = true;
  btn.innerHTML = '<div class="spinner"></div> Sending...';
  status.textContent = 'Loading...';
  status.style.color = 'var(--text-muted)';
  output.innerHTML = '<div class="loading-bar"></div>';

  try {
    const res = await fetch('/api/v1/chat/completions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model, messages: [{ role: 'user', content: msg }] })
    });
    const data = await res.json();
    status.textContent = res.ok ? 'Success' : 'Error';
    status.style.color = res.ok ? 'var(--green)' : 'var(--red)';
    output.innerHTML = `<pre style="margin:0;font-size:13px;line-height:1.6;width:100%;overflow-x:auto;"><code style="color:var(--text-primary)">${JSON.stringify(data, null, 2)}</code></pre>`;
  } catch (err) {
    status.textContent = 'Error';
    status.style.color = 'var(--red)';
    output.innerHTML = `<p style="color:var(--red)">Request failed: ${err.message}</p>`;
  }

  btn.disabled = false;
  btn.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 2L11 13"/><path d="M22 2l-7 20-4-9-9-4 20-7z"/></svg> Send Request';
});

// Mobile nav
document.querySelector('.nav-toggle')?.addEventListener('click', () => {
  document.querySelector('.nav-links').classList.toggle('open');
});

document.querySelectorAll('.nav-links a').forEach(link => {
  link.addEventListener('click', () => {
    document.querySelector('.nav-links')?.classList.remove('open');
  });
});

// Endpoint method colors
document.querySelectorAll('.endpoint-item').forEach(item => {
  const method = item.querySelector('.endpoint-method');
  if (method) {
    method.classList.add(method.textContent.trim() === 'GET' ? 'method-get' : 'method-post');
  }
});

// Inject loading bar keyframe
const s = document.createElement('style');
s.textContent = `@keyframes loading-slide{0%{transform:translateX(-100%)}100%{transform:translateX(400%)}}`;
document.head.appendChild(s);