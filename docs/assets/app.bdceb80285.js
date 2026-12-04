/*! kwy404 portfolio. Interactive islands with Voodoo.js, styles with Monsoon, icons from glyphfox. */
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

  // keep forced dark modes (Opera GX, Chromium auto dark) away from the chosen theme
  var t = doc.getAttribute('data-theme')
  if (t) {
    doc.style.colorScheme = 'only ' + t
    var cs = document.querySelector('meta[name=color-scheme]'); if (cs) cs.setAttribute('content', 'only ' + t)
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

  // reveal on scroll, counters, bars
  var io = 'IntersectionObserver' in window && !reduce ? new IntersectionObserver(function (list) {
    list.forEach(function (en) {
      if (!en.isIntersecting) return
      en.target.classList.add('is-in')
      io.unobserve(en.target)
      if (en.target.hasAttribute('data-count')) count(en.target)
    })
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0.12 }) : null
  function count(el) {
    var to = Number(el.getAttribute('data-count')), t0 = performance.now()
    var step = function (t) { var k = Math.min(1, (t - t0) / 1300); el.textContent = Math.round(to * (1 - Math.pow(1 - k, 3))); if (k < 1) requestAnimationFrame(step) }
    requestAnimationFrame(step)
  }
  Array.prototype.forEach.call(document.querySelectorAll('.rv, .k-bars-list, [data-count]'), function (el) {
    if (io) io.observe(el); else el.classList.add('is-in')
  })
  doc.classList.add('is-ready')

  // network map: a legend entry or a line lights its route and dims the others
  var map = document.querySelector('.k-map')
  if (map) {
    var fig = map.closest('[data-map]')
    var light = function (k) {
      map.classList.toggle('has-on', k != null)
      Array.prototype.forEach.call(fig.querySelectorAll('[data-line]'), function (el) {
        el.classList.toggle('is-on', k != null && el.getAttribute('data-line') === String(k))
      })
    }
    var pick = function (ev) {
      var el = ev.target.closest && ev.target.closest('[data-line]')
      light(el ? el.getAttribute('data-line') : null)
    }
    fig.addEventListener('pointerover', pick)
    fig.addEventListener('pointerleave', function () { light(null) })
    fig.addEventListener('focusin', pick)
    fig.addEventListener('focusout', function (ev) { if (!fig.contains(ev.relatedTarget)) light(null) })
    if (reduce && map.pauseAnimations) map.pauseAnimations()
  }
})()
