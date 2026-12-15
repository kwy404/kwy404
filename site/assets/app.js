/*! kwy404 portfolio. Interactive islands with Voodoo.js, icons from glyphfox, one living light. */
(function () {
  'use strict'
  var doc = document.documentElement
  var I = {}
  try { I = JSON.parse(document.getElementById('k-i18n').textContent) } catch (e) {}
  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches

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
  function openOrg(hash) {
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
    if (q) { ev.preventDefault(); q.focus(); q.scrollIntoView({ block: 'center', behavior: reduce ? 'auto' : 'smooth' }) }
  })

  // header condenses on scroll
  var head = document.querySelector('[data-head]')
  var onScroll = function () { head && head.classList.toggle('is-solid', scrollY > 12) }
  addEventListener('scroll', onScroll, { passive: true }); onScroll()

  // the light: one energy value drives every orb and the edge glow
  var orbs = Array.prototype.slice.call(document.querySelectorAll('[data-orb]'))
  var low = (navigator.hardwareConcurrency || 4) <= 4 || (navigator.deviceMemory || 4) <= 2
  if (low) doc.classList.add('is-low')
  var energy = 0, target = 0, listen = false, raf = 0, last = 0
  function frame(t) {
    raf = 0
    if (low && t - last < 33) { raf = requestAnimationFrame(frame); return }
    last = t
    energy += (Math.max(target, listen ? 0.55 : 0) - energy) * 0.08
    target *= 0.94
    doc.style.setProperty('--e', energy.toFixed(3))
    if (energy > 0.004 || target > 0.004 || listen) raf = requestAnimationFrame(frame)
  }
  function wake(v) { if (reduce) return; target = Math.max(target, v); if (!raf) raf = requestAnimationFrame(frame) }
  function ripple(el) {
    if (reduce || !el) return
    el.classList.remove('is-ripple'); void el.offsetWidth; el.classList.add('is-ripple')
  }
  var hero = orbs[0]
  if (hero && !reduce) {
    addEventListener('pointermove', function (ev) {
      var r = hero.getBoundingClientRect()
      if (r.bottom < 0 || r.top > innerHeight) return
      var dx = ev.clientX - (r.left + r.width / 2), dy = ev.clientY - (r.top + r.height / 2)
      var d = Math.sqrt(dx * dx + dy * dy) / Math.max(r.width, 1)
      if (d < 1.1) wake(0.5 * (1.1 - d))
      hero.style.setProperty('--px', (dx / r.width).toFixed(3))
      hero.style.setProperty('--py', (dy / r.height).toFixed(3))
    }, { passive: true })
  }
  document.addEventListener('focusin', function (ev) {
    var t = ev.target
    if (t && (t.tagName === 'INPUT' || t.closest && t.closest('.k-mail'))) { listen = true; doc.classList.add('is-listening'); wake(0.6) }
  })
  document.addEventListener('focusout', function () { listen = false; doc.classList.remove('is-listening') })
  // pause the drift when an orb is off screen or the tab is hidden
  var vis = 'IntersectionObserver' in window ? new IntersectionObserver(function (list) {
    list.forEach(function (en) { en.target.classList.toggle('is-off', !en.isIntersecting) })
  }) : null
  orbs.forEach(function (o) { vis && vis.observe(o) })
  document.addEventListener('visibilitychange', function () { doc.classList.toggle('is-hidden-tab', document.hidden) })

  // reveal on scroll, counters; a section entering stirs the light
  var io = 'IntersectionObserver' in window && !reduce ? new IntersectionObserver(function (list) {
    list.forEach(function (en) {
      if (!en.isIntersecting) return
      en.target.classList.add('is-in')
      io.unobserve(en.target)
      if (en.target.hasAttribute('data-count')) count(en.target)
      if (en.target.classList.contains('k-sec-head')) { wake(0.35); ripple(hero) }
    })
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0.12 }) : null
  function count(el) {
    var to = Number(el.getAttribute('data-count')), t0 = performance.now()
    var step = function (t) { var k = Math.min(1, (t - t0) / 1600); el.textContent = Math.round(to * (1 - Math.pow(1 - k, 4))); if (k < 1) requestAnimationFrame(step) }
    requestAnimationFrame(step)
  }
  Array.prototype.forEach.call(document.querySelectorAll('.rv, .k-bars-list, [data-count]'), function (el) {
    if (io) io.observe(el); else el.classList.add('is-in')
  })
  doc.classList.add('is-ready')
  if (!reduce) setTimeout(function () { wake(0.7); ripple(hero) }, 500)

  // cards: a soft light follows the pointer
  document.addEventListener('pointermove', function (ev) {
    var c = ev.target.closest && ev.target.closest('.k-pc, .k-org, .k-hl, .k-svc, .k-path')
    if (!c) return
    var r = c.getBoundingClientRect()
    c.style.setProperty('--mx', (ev.clientX - r.left) + 'px')
    c.style.setProperty('--my', (ev.clientY - r.top) + 'px')
  }, { passive: true })
})()
