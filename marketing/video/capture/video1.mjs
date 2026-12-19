// 영상 1: 메인 → 1단계 이번 학기 정보 입력 → 2단계 과목 고르기 (저장까지)
// 먼저: python capture/demo_state.py <복사본.db> v1. 학년은 프로필 학년(2)이 미리 골라져 있다
import { BASE, open } from './lib.mjs'

const { page, shot, done } = await open('video1')

await page.goto(BASE + '/', { waitUntil: 'networkidle' })
const start = page.getByRole('link', { name: 'Get Start' }).first()
await shot('main', start)
await start.click()
await page.waitForURL(/semester/)
await page.waitForLoadState('networkidle')

/** 칸을 누르고 한 글자씩 적는다. 글자마다 찍고, 마지막 장에 다음 누를 곳을 적는다 */
async function type(name, input, text, next) {
  await input.click()
  await shot(`${name}0`)
  for (let i = 1; i <= text.length; i++) {
    await input.fill(text.slice(0, i))
    await page.waitForTimeout(i === text.length ? 700 : 100)
    await shot(`${name}${i}`, i === text.length ? next : undefined)
  }
}

const graduate = page.getByRole('radiogroup', { name: '이번 학기 졸업 또는 수료 신청' }).getByRole('radio', { name: '아니요' })
const earned = page.getByLabel('지금까지 딴 학점')
const prev = page.getByLabel('직전 학기에 딴 학점')
const allowed = page.getByLabel('직전 학기 최대 수강 학점')
await shot('semester', graduate)
await graduate.click()
await shot('graduate', earned)
await type('earned', earned, '32', prev)
await type('prev', prev, '19', allowed)
await allowed.selectOption('22')
const next = page.getByRole('button', { name: '다음' })
await shot('allowed', next)
await next.click()
await page.waitForURL(/courses/)
await page.waitForLoadState('networkidle')

const search = page.getByPlaceholder('과목 이름이나 학정 번호')
await shot('courses', search)
const word = '이산구조'
await type('search', search, word, page.getByRole('button', { name: '이산구조 담기' }).first())
await page.getByRole('button', { name: '이산구조 담기' }).first().click()
const chip = (t) => page.locator('button', { hasText: t }).filter({ hasText: '전기' }).first()
await shot('added1', chip('자료구조'))
await chip('자료구조').click()
await shot('added2', chip('객체지향프로그래밍'))
await chip('객체지향프로그래밍').click()
const must = page.getByRole('radiogroup', { name: '이산구조 얼마나 듣고 싶은지' }).getByRole('radio', { name: '꼭 들어요' })
await shot('added3', must)
await must.click()
const save = page.getByRole('button', { name: '다음' })
await shot('must', save)
await save.click() // 담은 과목은 다음을 눌러야 저장된다 (영상 3·4 가 쓴다)
await page.waitForURL(/times/, { timeout: 60000 })
await done()
