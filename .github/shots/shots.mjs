// Screenshots of the built site and the banners, uploaded as a workflow artifact for review.
import puppeteer from 'puppeteer-core'
import { mkdirSync, readFileSync } from 'node:fs'

const root = process.argv[2]
const out = new URL('./out/', import.meta.url).pathname
mkdirSync(out, { recursive: true })
const browser = await puppeteer.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox', '--hide-scrollbars'] })
const page = await browser.newPage()
const wait = (ms) => new Promise((r) => setTimeout(r, ms))

async function shot(url, name, width, full) {
  await page.setViewport({ width, height: width < 500 ? 844 : width < 1000 ? 1024 : width < 1500 ? 800 : 1080, deviceScaleFactor: 1 })
  await page.goto(url, { waitUntil: 'networkidle0' })
  await wait(2600)
  if (full) {
    const h = await page.evaluate(() => document.body.scrollHeight)
    for (let y = 0; y < h; y += 600) { await page.evaluate((v) => scrollTo(0, v), y); await wait(120) }
    await page.evaluate(() => scrollTo(0, 0)); await wait(1200)
  }
  const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
  if (over > 0) console.log('overflow', name, over + 'px')
  await page.screenshot({ path: out + name + '.png', fullPage: !!full })
}

const base = 'http://localhost:8080/kwy404/'
for (const w of [390, 768, 1280, 1920]) await shot(base, `en-${w}`, w)
for (const w of [390, 1280]) await shot(base + 'pt/', `pt-${w}`, w)
await shot(base, 'en-full-1280', 1280, true)
await shot(base, 'en-full-390', 390, true)
await shot(base + 'hire/', 'hire-1280', 1280)

for (const theme of ['dark', 'light']) {
  const svg = readFileSync(`${root}/${theme}.svg`, 'utf8')
  await page.setViewport({ width: 1000, height: 400, deviceScaleFactor: 1 })
  await page.setContent(`<body style="margin:0;background:${theme === 'dark' ? '#0d1117' : '#fff'}"><img src="data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}" style="width:1000px;display:block"></body>`)
  await wait(1500)
  await page.screenshot({ path: out + `banner-${theme}.png`, fullPage: true })
}
await browser.close()
