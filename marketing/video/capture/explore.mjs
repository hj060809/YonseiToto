// 로컬(DB 복사본) 연픽 화면을 PC 크기로 찍어 본다 (장면 고르기용). 쿠키는 복사본에 넣은 세션
import { chromium } from 'playwright'

const BASE = 'http://localhost:3000'
const browser = await chromium.launch({ channel: 'msedge' })
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
await context.addCookies([{ name: 'yonpick_session', value: 'yonpick-video-token-local-only', domain: 'localhost', path: '/' }])
await context.addInitScript(() => sessionStorage.setItem('yonpick:trial-notice-seen', '1'))
const page = await context.newPage()
for (const path of process.argv.slice(2)) {
  await page.goto(BASE + path, { waitUntil: 'networkidle', timeout: 180000 })
  await page.waitForTimeout(1500)
  await page.screenshot({ path: `out/explore/${path.replaceAll('/', '_') || '_root'}.png`, fullPage: true })
  console.log(path, '→', page.url())
}
await browser.close()
