// 영상 2: 3단계 시간 채우기 → 4단계 우선순위 바꾸기
// 빈 표와 다 칠한 표를 찍고 칸 위치를 적는다. 영상에서 커서가 훑는 대로 칸을 드러낸다
// 먼저: python capture/demo_state.py <복사본.db> v2, 찍은 뒤: ... v2-after
import { BASE, open } from './lib.mjs'

const { page, shot, rect, done } = await open('video2')

await page.goto(BASE + '/times', { waitUntil: 'networkidle' })
const cell = (day, hour) => page.getByRole('button', { name: new RegExp(`^${day} ${hour}시:`) })
const brush = (name) => page.getByRole('radiogroup', { name: '칠할 색' }).getByRole('radio', { name })
const center = async (t) => {
  const b = await t.boundingBox()
  return [b.x + b.width / 2, b.y + b.height / 2]
}
/** from 칸에서 to 칸까지 끌어 칠한다 */
async function drag(from, to) {
  await page.mouse.move(...(await center(cell(...from))))
  await page.mouse.down()
  await page.mouse.move(...(await center(cell(...to))), { steps: 8 })
  await page.mouse.up()
}

// 칸과 요일 머리 (요일 머리는 토요일을 다 칠하면 '공강'으로 바뀐다)
const boxes = async (selector) => Promise.all((await page.locator(selector).all()).map(rect))
const cells = [...(await boxes('[data-cell]')), ...(await boxes('button[aria-label$="요일 공강"]'))]
await shot('times', null, { extra: { cells } })

await brush('이때가 좋아요').click()
for (const hour of [9, 10, 13, 14]) await drag(['월', hour], ['목', hour])
await brush('수업 안 돼요').click()
await drag(['토', 9], ['토', 17])
await brush('피하고 싶어요').click()
await drag(['금', 9], ['금', 17])
await brush('수업 안 돼요').click() // 붓은 처음 상태로 (빈 표와 같게)
const next = page.getByRole('button', { name: '다음' })
await shot('painted', next)
await next.click()
await page.waitForURL(/priorities/)
await page.waitForLoadState('networkidle')

// 우선순위: 학생 선호도를 1위로, 공강을 두 칸 위로
const up = (title) => page.getByRole('button', { name: `${title} 위로` })
const moves = ['학생 선호도', '공강', '공강']
await shot('priorities', up(moves[0]))
for (let i = 0; i < moves.length; i++) {
  await up(moves[i]).click()
  await page.waitForTimeout(400)
  await shot(`moved${i + 1}`, i + 1 < moves.length ? up(moves[i + 1]) : page.getByRole('button', { name: '시간표 만들기' }).last())
}
await done()
