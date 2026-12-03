// 메인 페이지 예시 시간표. 실제 데이터 아님.

export type Tone = 'navy' | 'sky' | 'lime'

export type DemoBlock = {
  name: string
  day: number // 0 = 월
  start: number // 9시부터 몇 시간 뒤
  length: number // 시간 수
  mileage: number
  tone: Tone
}

export const BUDGET = 72
export const MAX_PER_COURSE = 36

// 등장 순서 = 배열 순서
export const DEMO_BLOCKS: DemoBlock[] = [
  { name: '운영체제', day: 3, start: 1, length: 2, mileage: 24, tone: 'navy' },
  { name: '자료구조', day: 0, start: 0, length: 2, mileage: 20, tone: 'navy' },
  { name: '선형대수', day: 2, start: 0, length: 2, mileage: 12, tone: 'sky' },
  { name: '경제학원론', day: 1, start: 4, length: 2, mileage: 8, tone: 'lime' },
  { name: '확률통계', day: 0, start: 5, length: 2, mileage: 4, tone: 'sky' },
  { name: '글쓰기', day: 4, start: 4, length: 2, mileage: 4, tone: 'lime' },
]

export const TONE_CLASS: Record<Tone, string> = {
  navy: 'bg-navy text-white',
  sky: 'bg-sky text-navy',
  lime: 'bg-lime text-ink',
}

// 블록과 마일리지 자 구간이 같은 박자로 나타나도록 공유
export const blockDelay = (order: number) => `${0.3 + order * 0.3}s`
