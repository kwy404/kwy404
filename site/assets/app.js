/*! kwy404 portfolio. Interactive islands with Voodoo.js, icons from glyphfox, one living light. */
(function () {
  'use strict'
  var doc = document.documentElement
  var I = {}
  try { I = JSON.parse(document.getElementById('k-i18n').textContent) } catch (e) {}

  function remember(lang) { try { localStorage.setItem('kwy:lang', lang) } catch (e) {} }
  document.addEventListener('click', function (ev) {
    var a = ev.target.closest && ev.target.closest('a[data-lang]')
    if (a) remember(a.getAttribute('data-lang'))
  })

  // roving focus helper for menus and radio groups
  function move(items, current, key) {
    var i = items.indexOf(current)
    if (key === 'ArrowDown' || key === 'ArrowRight') i = (i + 1) % items.length
    else if (key === 'ArrowUp' || key === 'ArrowLeft') i = (i - 1 + items.length) % items.length
    else if (key === 'Home') i = 0
    else if (key === 'End') i = items.length - 1
    else return null
    return items[i]
  }

  function focusSoon(get) {
    var n = 0
    var tick = function () {
      var el = get()
      if (el) el.focus()
      if ((!el || document.activeElement !== el) && n++ < 20) setTimeout(tick, 25)
    }
    setTimeout(tick, 0)
  }

  var V = window.V
  if (V && V.config) {
    var G = V.config.globals

    G.menu = function () {
      return {
        open: false,
        toggle: function () { this.open = !this.open },
        close: function () { this.open = false }
      }
    }

    G.langs = function () {
      return {
        open: false,
        items: function (root) { return Array.prototype.slice.call(root.querySelectorAll('[role=menuitem]')) },
        toggle: function () {
          this.open = !this.open
          if (this.open) {
            var root = document.getElementById('k-lang-menu')
            focusSoon(function () { return root.querySelector('[aria-current]') || root.querySelector('[role=menuitem]') })
          }
        },
        key: function (ev) {
          var root = ev.currentTarget
          var btn = root.querySelector('button')
          if (ev.key === 'Escape' && this.open) { this.open = false; btn.focus(); ev.preventDefault(); return }
          if ((ev.key === 'ArrowDown' || ev.key === 'ArrowUp') && document.activeElement === btn) {
            ev.preventDefault(); this.open = true
            var list = this.items(root)
            var up = ev.key === 'ArrowUp'
            focusSoon(function () { return up ? list[list.length - 1] : list[0] })
            return
          }
          if (!this.open) return
          var next = move(this.items(root), document.activeElement, ev.key)
          if (next) { ev.preventDefault(); next.focus() }
        },
        blur: function (ev) {
          var root = ev.currentTarget
          if (!ev.relatedTarget || !root.contains(ev.relatedTarget)) this.open = false
        }
      }
    }

    G.theme = function () {
      return {
        dark: doc.getAttribute('data-theme') === 'dark',
        flip: function () {
          var next = this.dark ? 'light' : 'dark'
          if (V.theme && V.theme.set) V.theme.set(next)
          else { doc.setAttribute('data-theme', next); try { localStorage.setItem('voodoo:theme', next) } catch (e) {} }
          doc.setAttribute('data-theme', next)
          doc.style.colorScheme = 'only ' + next
          var cs = document.querySelector('meta[name=color-scheme]'); if (cs) cs.setAttribute('content', 'only ' + next)
          this.dark = next === 'dark'
        },
        label: function () { return this.dark ? I.light : I.dark }
      }
    }

    G.projects = function () {
      var index = I.index || {}
      var slugs = Object.keys(index)
      return {
        cat: 'all',
        q: '',
        show: function (slug) {
          var p = index[slug]
          if (!p) return true
          if (this.cat !== 'all' && p.c !== this.cat) return false
          var q = String(this.q || '').trim().toLowerCase()
          if (!q) return true
          return q.split(/\s+/).every(function (w) { return p.s.indexOf(w) > -1 })
        },
        visible: function () { var self = this; return slugs.filter(function (s) { return self.show(s) }).length },
        countText: function () { var n = this.visible(); return n === 1 ? I.count_one : String(I.count || '{n}').replace('{n}', n) },
        none: function () { return this.visible() === 0 },
        pick: function (c) { this.cat = c },
        segKey: function (ev) {
          var btns = Array.prototype.slice.call(ev.currentTarget.querySelectorAll('[role=radio]'))
          var next = move(btns, document.activeElement, ev.key)
          if (next) { ev.preventDefault(); next.focus(); this.cat = next.getAttribute('data-cat') }
        },
        clear: function () { this.q = ''; var i = document.getElementById('k-q'); i && i.focus() },
        reset: function () { this.q = ''; this.cat = 'all' }
      }
    }

    G.orgs = function () {
      var idx = {}
      Array.prototype.forEach.call(document.querySelectorAll('.k-org'), function (el) { idx[el.id.slice(4)] = el.getAttribute('data-q') || '' })
      return {
        q: '',
        opened: {},
        isOpen: function (s) { return !!this.opened[s] },
        toggle: function (s) { var o = Object.assign({}, this.opened); o[s] = !o[s]; this.opened = o },
        openOnly: function (s) { var o = Object.assign({}, this.opened); o[s] = true; this.opened = o; this.q = '' },
        match: function (s) {
          var q = String(this.q || '').trim().toLowerCase()
          return !q || (idx[s] || '').indexOf(q) > -1
        },
        none: function () { var self = this; return !Object.keys(idx).some(function (s) { return self.match(s) }) }
      }
    }

    G.mail = function () {
      return {
        done: false,
        copy: function () {
          var self = this
          var addr = 'thekaway404@gmail.com'
          var ok = function () { self.done = true; setTimeout(function () { self.done = false }, 2000) }
          if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(addr).then(ok, function () { location.href = 'mailto:' + addr })
          else location.href = 'mailto:' + addr
        }
      }
    }

    G.faq = function () {
      return {
        opened: -1,
        isOpen: function (i) { return this.opened === i },
        toggle: function (i) { this.opened = this.opened === i ? -1 : i }
      }
    }

    V.start()
  }

  // links to an organization open its card (bars, old addresses, shared links)
  // organization pull request lists stay in a template until opened, which keeps the page light
  function hydrate(org) {
    var b = org && org.querySelector('.k-org-body'), t = b && b.querySelector('template')
    if (t) { b.appendChild(t.content.cloneNode(true)); t.remove() }
  }
  document.addEventListener('click', function (ev) { var h = ev.target.closest && ev.target.closest('.k-org-head'); if (h) hydrate(h.parentNode) }, true)
  function openOrg(hash) {
    if (/^#org-/.test(hash || '')) hydrate(document.getElementById(hash.slice(1)))
    if (!hash || hash.indexOf('#org-') !== 0) return
    var el = document.getElementById(hash.slice(1))
    var btn = el && el.querySelector('.k-org-head')
    if (btn && btn.getAttribute('aria-expanded') !== 'true') btn.click()
  }
  addEventListener('hashchange', function () { openOrg(location.hash) })
  setTimeout(function () { openOrg(location.hash) }, 60)

  // "/" focuses the project search
  document.addEventListener('keydown', function (ev) {
    if (ev.key !== '/' || ev.ctrlKey || ev.metaKey || ev.altKey) return
    var t = ev.target
    if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable)) return
    var q = document.querySelector('[data-slash]')
    if (q) { ev.preventDefault(); q.focus(); q.scrollIntoView({ block: 'center', behavior: 'smooth' }) }
  })

  // header condenses on scroll
  var head = document.querySelector('[data-head]')
  var onScroll = function () { head && head.classList.toggle('is-solid', scrollY > 12) }
  addEventListener('scroll', onScroll, { passive: true }); onScroll()

  // ---------------------------------------------------------------- the light
  // one energy value drives the edge glow and the orb; weak devices get the light mode (CSS only, 24 fps)
  var lite = doc.classList.contains('lite')
  var edge = document.querySelector('.k-edge')
  var orbs = Array.prototype.slice.call(document.querySelectorAll('[data-orb]'))
  var hero = document.querySelector('[data-hero]')
  var hidden = false
  var energy = 0, target = 0, listen = 0, raf = 0
  function frame() {
    raf = 0
    energy += (Math.max(target, listen) - energy) * 0.07
    target *= 0.95
    var v = energy.toFixed(3)
    if (edge) edge.style.setProperty('--e', v)
    for (var i = 0; i < orbs.length; i++) orbs[i].style.setProperty('--e', v)
    if (energy > 0.003 || target > 0.003 || listen) raf = requestAnimationFrame(frame)
  }
  function wake(v) { if (hidden) return; target = Math.min(1, Math.max(target, v)); if (!raf) raf = requestAnimationFrame(frame) }
  setTimeout(function () { edge && edge.classList.add('is-breathe') }, 2600)

  // motion is always on; only a weak device (boot.js) or a low frame rate turns on the light mode.
  // measured after load, over two windows, so a busy start or a background tab is not taken for a weak device
  function measure(left) {
    var n = 0, t0 = 0, off = false
    var probe = function (t) {
      if (!t0) t0 = t
      if (hidden) off = true
      n++
      if (t - t0 < 1000) return requestAnimationFrame(probe)
      if (off) return measure(left)
      if (n >= 25) return
      if (left) return measure(left - 1)
      lite = true; doc.classList.add('lite')
    }
    requestAnimationFrame(probe)
  }

  // the hero light follows the pointer
  if (hero) {
    var mx = 0, my = 0, mq = 0
    hero.addEventListener('pointermove', function (ev) {
      mx = ev.clientX; my = ev.clientY
      if (mq) return
      mq = requestAnimationFrame(function () {
        mq = 0
        var r = hero.getBoundingClientRect()
        hero.style.setProperty('--mx', (mx - r.left) + 'px')
        hero.style.setProperty('--my', (my - r.top) + 'px')
        var o = orbs[0]
        if (o) { var q = o.getBoundingClientRect(), dx = mx - q.left - q.width / 2, dy = my - q.top - q.height / 2; var d = Math.sqrt(dx * dx + dy * dy) / (q.width * 2.2); if (d < 1) wake(0.55 * (1 - d)) }
      })
    }, { passive: true })
  }
  // call to action hover, typing and fast scroll charge the light
  document.addEventListener('pointerover', function (ev) { if (ev.target.closest && ev.target.closest('[data-charge],.k-btn-primary')) wake(0.85) })
  document.addEventListener('keydown', function () { wake(0.5) })
  document.addEventListener('input', function () { wake(0.7) })
  document.addEventListener('focusin', function (ev) {
    var t = ev.target
    if (t && (t.tagName === 'INPUT' || (t.closest && t.closest('.k-mail')))) { listen = 0.5; doc.classList.add('is-listening'); wake(0.6) }
  })
  document.addEventListener('focusout', function () { listen = 0; doc.classList.remove('is-listening') })
  var ly = scrollY, lt = performance.now()
  addEventListener('scroll', function () {
    var t = performance.now(), v = Math.abs(scrollY - ly) / Math.max(16, t - lt)
    ly = scrollY; lt = t
    if (v > 2.2) wake(Math.min(0.9, v / 8))
  }, { passive: true })

  // pause everything off screen and in background tabs
  var vis = 'IntersectionObserver' in window ? new IntersectionObserver(function (list) {
    list.forEach(function (en) { en.target.classList.toggle('is-off', !en.isIntersecting) })
  }) : null
  orbs.forEach(function (o) { vis && vis.observe(o) })
  document.addEventListener('visibilitychange', function () { hidden = document.hidden; doc.classList.toggle('is-hidden-tab', hidden) })

  // reveals, counters; a section entering stirs the light
  var io = 'IntersectionObserver' in window ? new IntersectionObserver(function (list) {
    list.forEach(function (en) {
      if (!en.isIntersecting) return
      en.target.classList.add('is-in')
      io.unobserve(en.target)
      if (en.target.hasAttribute('data-count')) count(en.target)
      if (en.target.classList.contains('k-sec-head')) wake(0.4)
    })
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0.12 }) : null
  function count(el) {
    var to = Number(el.getAttribute('data-count')), s = performance.now()
    var step = function (t) { var k = Math.min(1, (t - s) / 1600); el.textContent = Math.round(to * (1 - Math.pow(1 - k, 4))); if (k < 1) requestAnimationFrame(step) }
    requestAnimationFrame(step)
  }
  Array.prototype.forEach.call(document.querySelectorAll('.rv, [data-count]'), function (el) {
    if (io) io.observe(el); else el.classList.add('is-in')
  })
  setTimeout(function () { wake(0.75) }, 400)

  // the terminal types its lines once, the caret keeps blinking
  var term = document.querySelector('[data-term]')
  if (term) {
    var lines = Array.prototype.slice.call(term.querySelectorAll('.k-tl'))
    var full = lines.map(function (l) { return l.innerHTML })
    term.classList.add('is-typing')
    lines.forEach(function (l) { if (l.classList.contains('k-tc')) l.innerHTML = '<b>$</b> ' })
    var li = 0
    var next = function () {
      if (li >= lines.length) { term.classList.remove('is-typing'); return }
      var l = lines[li]; l.classList.add('is-on'); l.appendChild(caret)
      if (!l.classList.contains('k-tc')) { li++; setTimeout(next, 260); return }
      var txt = full[li].replace(/^<b>\$<\/b> /, ''), k = 0, tmp = document.createElement('textarea')
      tmp.innerHTML = txt; txt = tmp.value
      var tick = function () {
        if (hidden) return setTimeout(tick, 400)
        k++
        l.textContent = ''; l.insertAdjacentHTML('beforeend', '<b>$</b> '); l.appendChild(document.createTextNode(txt.slice(0, k))); l.appendChild(caret)
        wake(0.18)
        if (k < txt.length) setTimeout(tick, 28 + Math.random() * 40); else { li++; setTimeout(next, 420) }
      }
      setTimeout(tick, 300)
    }
    var caret = term.querySelector('.k-caret')
    setTimeout(next, 1100)
  }

  // cards: a soft light follows the pointer
  document.addEventListener('pointermove', function (ev) {
    var c = ev.target.closest && ev.target.closest('.k-pc')
    if (!c) return
    var r = c.getBoundingClientRect()
    c.style.setProperty('--px', (ev.clientX - r.left) + 'px')
    c.style.setProperty('--py', (ev.clientY - r.top) + 'px')
  }, { passive: true })

  // ---------------------------------------------------------------- the orb: translucent ribbons in canvas, after first paint
  function startOrb(host) {
    var cv = document.createElement('canvas'), g = cv.getContext && cv.getContext('2d')
    if (!g) return
    host.appendChild(cv)
    var dpr = Math.min(2, devicePixelRatio || 1), S = 0, on = true, last = 0
    var fit = function () { S = Math.round(host.clientWidth * dpr); cv.width = cv.height = S }
    fit(); addEventListener('resize', fit, { passive: true })
    var C = [[255, 255, 255], [207, 227, 255], [216, 205, 255], [255, 216, 198]]
    if ('IntersectionObserver' in window) new IntersectionObserver(function (l) { on = l[0].isIntersecting; if (on) requestAnimationFrame(draw) }).observe(host)
    var draw = function (t) {
      if (!on || hidden || lite) return
      requestAnimationFrame(draw)
      if (t - last < 30) return // about 30 fps is plenty for a slow light
      last = t
      var s = t / 1000, R = S / 2, e = energy
      g.setTransform(1, 0, 0, 1, 0, 0)
      g.globalCompositeOperation = 'source-over'
      g.clearRect(0, 0, S, S)
      g.save(); g.beginPath(); g.arc(R, R, R * 0.98, 0, 6.283); g.clip()
      var bg = g.createRadialGradient(R, R * 1.1, 0, R, R, R)
      bg.addColorStop(0, 'rgba(20,22,32,1)'); bg.addColorStop(1, 'rgba(0,0,0,1)')
      g.fillStyle = bg; g.fillRect(0, 0, S, S)
      g.globalCompositeOperation = 'lighter'
      for (var i = 0; i < 4; i++) {
        var sp = (0.35 + i * 0.13) * (1 + e * 1.6), a = s * sp + i * 1.7
        var tilt = Math.sin(s * (0.4 + i * 0.11) + i) * 0.5 + 0.5
        g.setTransform(1, 0, 0, 1, R, R); g.rotate(a)
        g.scale(1, 0.18 + tilt * 0.7 + Math.sin(s * 1.3 + i) * 0.04 * (1 + e * 3))
        var w = R * (0.2 + 0.08 * Math.sin(s * 0.9 + i * 2)) * (1 + e * 0.5)
        var c = C[i], lg = g.createLinearGradient(-R, 0, R, 0)
        lg.addColorStop(0, 'rgba(' + c + ',0)'); lg.addColorStop(0.5, 'rgba(' + c + ',' + (0.55 + e * 0.35) + ')'); lg.addColorStop(1, 'rgba(' + c + ',0.05)')
        g.strokeStyle = lg; g.lineWidth = w
        g.beginPath(); g.arc(0, 0, R * (0.56 - i * 0.05), 0, 6.283); g.stroke()
        g.lineWidth = w * 0.25; g.strokeStyle = 'rgba(255,255,255,' + (0.18 + e * 0.3) + ')'; g.stroke()
      }
      g.restore()
    }
    host.classList.add('has-gl')
    requestAnimationFrame(draw)
  }
  var boot = function () { if (lite) return; measure(1); orbs.forEach(function (o) { if (o.classList.contains('k-orb-hero') || o.offsetWidth > 120) startOrb(o) }) }
  if (document.readyState === 'complete') setTimeout(boot, 1200); else addEventListener('load', function () { setTimeout(boot, 1200) })
})()
