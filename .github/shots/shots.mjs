// Screenshots (Chromium and WebKit), horizontal overflow check, README SVG renders. Runs only in CI.
import { chromium, webkit } from 'playwright'
import fs from 'node:fs'
const root = process.argv[2]
const base = 'http://localhost:8080/kwy404/'
fs.mkdirSync('out', { recursive: true })
const pages = { en: '', pt: 'pt/', hire: 'hire/', '404': '404.html' }
const bad = []
for (const [name, type] of [['chromium', chromium], ['webkit', webkit]]) {
  const b = await type.launch()
  // overflow check on every main page
  for (const w of [320, 375, 390, 768, 1280]) {
    const p = await b.newPage({ viewport: { width: w, height: 800 } })
    for (const [k, rel] of Object.entries(pages)) {
      await p.goto(base + rel, { waitUntil: 'load' })
      await p.waitForTimeout(300)
      const r = await p.evaluate(() => [document.scrollingElement.scrollWidth, innerWidth,
        [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1 && getComputedStyle(e).position !== 'fixed').slice(0, 4).map(e => e.tagName + '.' + e.className).join(' | ')])
      if (r[0] > r[1]) bad.push(`${name} ${w} ${k}: scrollWidth ${r[0]} > ${r[1]} ${r[2]}`)
    }
    await p.close()
  }
  // screenshots
  const widths = name === 'chromium' ? [390, 768, 1280, 1920] : [390]
  for (const w of widths) {
    const p = await b.newPage({ viewport: { width: w, height: w < 800 ? 844 : 1000 }, deviceScaleFactor: 1 })
    for (const k of ['en', 'pt']) {
      await p.goto(base + pages[k], { waitUntil: 'load' })
      await p.waitForTimeout(3500)
      await p.screenshot({ path: `out/${name}-${k}-${w}.png` })
      if (w === 390 && k === 'en') {
        await p.evaluate(() => { document.querySelectorAll('.rv').forEach(e => e.classList.add('is-in')); scrollTo(0, 0) })
        await p.screenshot({ path: `out/${name}-${k}-${w}-full.png`, fullPage: true, clip: { x: 0, y: 0, width: w, height: 5200 } })
      }
    }
    await p.close()
  }
  // README SVGs
  const svgs = fs.readdirSync(root + '/assets/readme').filter(f => f.endsWith('.svg')).map(f => 'assets/readme/' + f).concat(['dark.svg', 'light.svg'])
  const p = await b.newPage({ viewport: { width: 940, height: 480 } })
  for (const f of svgs) {
    try {
      const bg = f.includes('light') ? '#f7f7f5' : '#0d1117'
      await p.setContent(`<body style="margin:20px;background:${bg}"><img src="http://localhost:8080/repo/${f}" style="max-width:900px"></body>`)
      await p.waitForTimeout(3000)
      await p.screenshot({ path: `out/${name}-svg-${f.replace(/\W+/g, '_')}.png`, timeout: 15000 })
    } catch (err) { bad.push('svg ' + f + ' ' + err.message.split('\n')[0]) }
  }
  await b.close()
}
fs.writeFileSync('out/overflow.txt', bad.length ? bad.join('\n') : 'no horizontal overflow')
console.log(bad.length ? bad.join('\n') : 'no horizontal overflow')
if (bad.length) process.exitCode = 1
