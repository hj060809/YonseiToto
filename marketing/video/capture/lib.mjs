// 장면 캡처 공용: 로컬(DB 복사본) 화면을 장면마다 세로 전체로 찍고 manifest.json 에 적는다.
// 다음에 누를 곳이 있으면 그 자리(가운데·상자·둥근 정도)와, 마우스를 올린 화면(hover)도 찍는다
import { chromium } from 'playwright'
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'

export const BASE = 'http://localhost:3000'

/** 창을 페이지보다 높게 두어 스크롤 없이 찍는다. 그래서 창 좌표 = 페이지 좌표 */
export async function open(dir, height = 1700) {
  const out = `public/${dir}`
  rmSync(out, { recursive: true, force: true })
  mkdirSync(out, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge' })
  const context = await browser.newContext({ viewport: { width: 1440, height }, deviceScaleFactor: 2 })
  await context.addCookies([{ name: 'yonpick_session', value: 'yonpick-video-token-local-only', domain: 'localhost', path: '/' }])
  // 시범 운영 안내는 닫은 것으로, Next 개발 표시·개발용 입력 보기(details)·입력 커서는 숨긴다
  await context.addInitScript(() => {
    sessionStorage.setItem('yonpick:trial-notice-seen', '1')
    document.addEventListener('DOMContentLoaded', () => {
      const s = document.createElement('style')
      s.textContent = 'nextjs-portal{display:none!important} *{caret-color:transparent!important} details:has(> summary){display:none!important}'
      document.head.appendChild(s)
    })
  })
  const page = await context.newPage()
  const shots = []
  const file = (name) => `${String(shots.length + 1).padStart(2, '0')}_${name}`

  /**
   * 찍는다. target: 다음에 누를 곳 (locator 또는 {x, y}). hold: 끄는 중이라 마우스를 그대로 둔다.
   * extra: manifest 에 같이 적을 것 (칸 위치 등)
   */
  async function shot(name, target, { hold = false, extra = {} } = {}) {
    if (!hold) await page.mouse.move(0, 0)
    await page.evaluate(() => window.scrollTo(0, 0))
    await page.waitForTimeout(600)
    const base = file(name)
    await page.screenshot({ path: `${out}/${base}.png`, fullPage: true })
    const entry = { file: `${base}.png`, name, height: await page.evaluate(() => document.documentElement.scrollHeight), at: null, ...extra }
    if (target?.evaluate) {
      entry.box = await target.evaluate((el) => {
        const r = el.getBoundingClientRect()
        return { x: r.x, y: r.y, w: r.width, h: r.height, r: getComputedStyle(el).borderRadius }
      })
      entry.at = { x: entry.box.x + entry.box.w / 2, y: entry.box.y + entry.box.h / 2 }
      // 마우스를 올린 화면 (실제 hover 스타일)
      await page.mouse.move(entry.at.x, entry.at.y)
      await page.waitForTimeout(300)
      entry.hover = `${base}_hover.png`
      await page.screenshot({ path: `${out}/${entry.hover}`, fullPage: true })
    } else if (target) entry.at = target
    shots.push(entry)
    console.log(entry.file, entry.height, entry.at && [Math.round(entry.at.x), Math.round(entry.at.y)])
  }

  /** locator 의 상자 (페이지 좌표) */
  const rect = (t) => t.evaluate((el) => {
    const r = el.getBoundingClientRect()
    return { x: r.x, y: r.y, w: r.width, h: r.height }
  })

  async function done() {
    writeFileSync(`${out}/manifest.json`, JSON.stringify(shots, null, 1))
    await page.context().browser().close()
  }
  return { page, shot, rect, done }
}
