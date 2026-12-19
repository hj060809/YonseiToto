// 영상 3: 시간표 만들기 → 찾는 중 → 후보 1안·2안 → 2안 고치기 (과목 하나 빼고 건강심리학 더하기)
// 먼저: python capture/demo_state.py <복사본.db> v2-after (영상 2 를 찍었다면), 그리고 v4 (저장한 시간표 비우기)
import { BASE, open } from './lib.mjs'

const { page, shot, rect, done } = await open('video3')

// '찾는 중' 화면을 찍을 수 있게 시간표 만들기 응답을 3초 늦춘다
await page.route('**/graphql', async (route) => {
  if (route.request().postData()?.includes('prepareTimetable')) await new Promise((r) => setTimeout(r, 3000))
  await route.continue()
})
await page.goto(BASE + '/priorities', { waitUntil: 'networkidle' })
const make = page.getByRole('button', { name: '시간표 만들기' }).last()
await shot('priorities', make)
await make.click()
await page.getByText('시간표를 찾는 중이에요.').waitFor()
await shot('loading')
const tab = (n) => page.getByRole('tab', { name: new RegExp(`^${n}안`) })
await tab(1).waitFor({ timeout: 60000 })
await page.waitForTimeout(1500)
const card = async (n) => ({ card: await rect(page.locator(`section[aria-label="${n}안"]`)) })
await shot('results1', tab(2), { extra: await card(1) })
await tab(2).click()
await page.waitForTimeout(900) // 옆으로 넘어가는 스크롤이 끝나게
const edit = page.getByRole('button', { name: '이 시간표로 고치기' })
await shot('results2', edit, { extra: await card(2) })
await edit.click()
await page.waitForURL(/timetable/)
await page.waitForTimeout(2500)

const remove = page.getByRole('button', { name: '세계평화와발전의국제관계 빼기' })
await shot('editor', remove)
await remove.click()
const add = page.getByRole('button', { name: '+ 과목 더하기' })
await shot('removed', add)
await add.click()
const box = page.getByLabel('과목 찾기')
await shot('adding')
const word = '건강심리'
for (let i = 1; i <= word.length; i++) {
  await box.fill(word.slice(0, i))
  await page.waitForTimeout(i === word.length ? 1800 : 150)
  const found = i === word.length ? page.locator('ul li button', { hasText: '건강심리학' }).first() : undefined
  await shot(`search${i}`, found)
}
await page.locator('ul li button', { hasText: '건강심리학' }).first().click()
await page.waitForTimeout(1500)
const division = page.locator('button', { hasText: '1분반' }).filter({ hasText: '월 7-8' }).first()
await shot('picked', division) // 마우스를 올린 화면은 시간표에 미리 보기가 뜬다
await division.click()
await page.waitForTimeout(800)
await shot('added')
await done()
