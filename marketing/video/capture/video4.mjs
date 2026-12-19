// 영상 4: 시간표 후보 1안 고르기 → 고치기 화면 → 마일리지 배분 (점수 바꿔 보고 저장)
// 먼저: python capture/demo_state.py <복사본.db> v4 (영상 3 까지 찍은 상태에서)
import { BASE, open } from './lib.mjs'

const { page, shot, done } = await open('video4')

// '계산하는 중' 화면을 찍을 수 있게 처음 한 번 마일리지 계산 응답을 2.5초 늦춘다
let delayed = false
await page.route('**/graphql', async (route) => {
  if (!delayed && route.request().postData()?.includes('MileagePlan')) {
    delayed = true
    await new Promise((r) => setTimeout(r, 2500))
  }
  await route.continue()
})

await page.goto(BASE + '/results', { waitUntil: 'networkidle' })
const pick = page.getByRole('button', { name: '이 시간표로 고치기' })
await pick.waitFor({ timeout: 60000 })
await page.waitForTimeout(1500)
await shot('results', pick)
await pick.click()
await page.waitForURL(/timetable/)
const confirm = page.getByRole('button', { name: '이 시간표로 마일리지 배분하기' })
await page.waitForFunction(() => [...document.querySelectorAll('button')].some((b) => b.textContent.includes('마일리지 배분하기') && !b.disabled), null, { timeout: 60000 })
await page.waitForTimeout(800)
await shot('editor', confirm)
await confirm.click()
await page.waitForURL(/mileage/)
await page.getByText('합격 확률을 계산하는 중이에요').waitFor()
await shot('loading')
await page.getByText('쓴 마일리지').waitFor({ timeout: 120000 })
await page.waitForTimeout(1500)

const block = page.locator('section[aria-label="시간표"] button', { hasText: '자료구조' }).first()
await shot('mileage', block)
await block.click()
// 곡선에서 12점 자리 (x = 왼쪽 여백 34 + (12-1)/(36-1) × 그림 폭)
const curve = page.getByRole('img', { name: /^자료구조 합격 확률 곡선/ })
const b = await curve.boundingBox()
const at12 = { x: b.x + 34 + (11 / 35) * (b.width - 42), y: b.y + b.height * 0.4 }
await shot('selected', at12)
await page.mouse.move(at12.x, at12.y, { steps: 8 })
await shot('hover', at12, { hold: true })
await page.mouse.down()
await page.mouse.up()
const recommend = page.getByRole('button', { name: /^추천 \d+점/ })
await shot('lowered', recommend)
await recommend.click()
const save = page.getByRole('button', { name: '저장하기' })
await shot('restored', save)
await save.click()
await page.waitForTimeout(1500)
await shot('saved')
await done()
