import { AbsoluteFill, Img, staticFile } from 'remotion'
import { C, FONT } from './theme'

// 인스타그램 게시물 표지 (1080×1080 한 장): 데모 버전 출시 알림
// 위: 점수를 썼다 지운 시간표 과목 칸들이 수북이 쌓인 더미와 물음표(지어낸 장면) + 말풍선 스티커 둘(오른쪽 위, 오른쪽 아래) / 아래: 질문, 슬로건, 큰 로고, 실제 마일리지 화면

const PAD = 64

// 시간표 속 과목 칸들: 강의 정보와, 썼다 지운 점수(tries)·지금 고민 중인 점수(now). 지어낸 장면
// 여러 장이 어긋나게 쌓여 있다. x, y 는 칸 가운데, r 은 기울기, s 는 크기, top 은 맨 위 칸(점수 고르는 화살표가 붙는다)
// 색은 앱 시간표(apps/frontend/components/timetable/shared.tsx COLORS)와 같다: 옅은 바탕, 진한 글자, 왼쪽 띠
const TONES = {
  blue: { bg: '#dbe7f7', ink: '#0b3a75', bar: '#2f6fc4' },
  green: { bg: '#dcf0e5', ink: '#1d5b3f', bar: '#2f9467' },
  orange: { bg: '#fde6d4', ink: '#8a3a0b', bar: '#e07a32' },
  purple: { bg: '#ebe3f8', ink: '#4b2a83', bar: '#7c55c7' },
  pink: { bg: '#fbe2e8', ink: '#8a1f3b', bar: '#d24a6c' },
  yellow: { bg: '#fff2c7', ink: '#6b5200', bar: '#d1a300' },
  teal: { bg: '#dff2f8', ink: '#0e5566', bar: '#2a9bb6' },
}
type Block = {
  name: string; time: string; room: string; tries: number[]; now: string
  tone: keyof typeof TONES; x: number; y: number; r: number; s: number; top?: boolean
}
// 아래에서 위 순서
const BLOCKS: Block[] = [
  { name: '컴퓨터네트워크', time: '화 5-6', room: '공학관 B041', tries: [9], now: '7', tone: 'teal', x: 300, y: 70, r: 7, s: 0.95 },
  { name: '심리학의이해', time: '목 2-3', room: '위당관 105', tries: [], now: '1', tone: 'yellow', x: 620, y: 75, r: -9, s: 0.95 },
  { name: '미적분학', time: '월 1-2, 수 1', room: '과학관 120', tries: [4], now: '2', tone: 'green', x: 110, y: 255, r: -6, s: 0.95 },
  { name: '현대사회와윤리', time: '금 4-5', room: '외솔관 311', tries: [3], now: '5', tone: 'orange', x: 480, y: 425, r: -4, s: 0.95 },
  { name: '회로이론', time: '화 3, 목 4-5', room: '공학관 A410', tries: [15], now: '11', tone: 'pink', x: 770, y: 400, r: 10, s: 0.95 },
  { name: '데이터베이스', time: '수 6-7', room: '공학관 B042', tries: [], now: '?', tone: 'blue', x: 160, y: 130, r: -14, s: 0.95 },
  { name: '일반물리학', time: '화 2, 목 2-3', room: '과학관 101', tries: [6], now: '4', tone: 'pink', x: 720, y: 110, r: 18, s: 0.95 },
  { name: '경제학원론', time: '월 7-8', room: '대우관 207', tries: [12], now: '10', tone: 'teal', x: 170, y: 400, r: 9, s: 0.95 },
  { name: '확률과통계', time: '화 6, 목 5-6', room: '과학관 330', tries: [11], now: '7', tone: 'purple', x: 730, y: 290, r: -13, s: 0.95 },
  { name: '인터넷프로그래밍', time: '금 5-7', room: '공학관 C039', tries: [14], now: '16', tone: 'green', x: 170, y: 265, r: 13, s: 0.95 },
  { name: '알고리즘분석', time: '월 4, 수 6-7', room: '공학관 A531', tries: [25], now: '20', tone: 'orange', x: 440, y: 110, r: 8, s: 0.95 },
  { name: '선형대수', time: '월 3, 수 4-5', room: '과학관 215', tries: [8], now: '6', tone: 'yellow', x: 290, y: 190, r: -20, s: 1 },
  { name: '대학글쓰기', time: '금 2-3', room: '연희관 302', tries: [5], now: '3', tone: 'pink', x: 560, y: 180, r: 17, s: 1 },
  { name: '컴퓨터구조', time: '목 6-7, 금 6', room: '공학관 A529', tries: [18], now: '12', tone: 'orange', x: 270, y: 340, r: -11, s: 1 },
  { name: '객체지향프로그래밍', time: '화 7-8, 목 7', room: '공학관 C040', tries: [10, 14], now: '9', tone: 'teal', x: 590, y: 330, r: 12, s: 1 },
  { name: '이산구조', time: '월 2, 수 2-3', room: '과학관 112', tries: [10], now: '18', tone: 'purple', x: 380, y: 210, r: -7, s: 1.05 },
  { name: '운영체제', time: '월 5-6, 수 5', room: '공학관 B039', tries: [20], now: '15', tone: 'green', x: 490, y: 250, r: 6, s: 1.08 },
  { name: '자료구조', time: '화 3-4, 목 3', room: '공학관 A528', tries: [36, 30, 20], now: '24', tone: 'blue', x: 420, y: 300, r: -3, s: 1.25, top: true },
]
// 칸 더미 위에 얹힌 물음표들
const MARKS = [
  { x: 10, y: 0, size: 110, r: -16, color: '#2f6fc4' },
  { x: 860, y: 250, size: 96, r: 14, color: '#7c55c7' },
  { x: 40, y: 330, size: 90, r: -10, color: '#2f9467' },
]

export const Cover = () => (
  <AbsoluteFill style={{ background: '#fff', fontFamily: FONT, letterSpacing: '-0.03em', color: C.ink, overflow: 'hidden' }}>
    {BLOCKS.map((b) => (
      <div key={b.name} style={{ position: 'absolute', left: b.x, top: b.y, transform: `scale(${b.s})` }}>
        <BlockCard {...b} />
      </div>
    ))}
    {MARKS.map((m) => (
      <span key={m.x} style={{ position: 'absolute', left: m.x, top: m.y, fontSize: m.size, fontWeight: 900, lineHeight: 1, color: m.color, WebkitTextStroke: '6px #fff', paintOrder: 'stroke fill', transform: `rotate(${m.r}deg)` }}>?</span>
    ))}
    <Sticker lines={['시간표는 언제', '짜지..?']} left={750} top={40} rotate={6} tail="left" bg="#fff" />
    <Sticker lines={['몇 점 걸어야', '붙지…?']} left={620} top={430} rotate={-6} tail="top" bg={C.yellow} />
    <div style={{ position: 'absolute', left: PAD, top: 640 }}>
      <div style={{ fontSize: 30, fontWeight: 500, color: C.muted }}>마일리지, 아직도 감으로 거세요?</div>
      <div style={{ marginTop: 8, fontSize: 64, fontWeight: 800, letterSpacing: '-0.05em', color: C.ink }}>수강신청 고민, 이젠 연픽으로</div>
      <div style={{ marginTop: 26, display: 'flex', alignItems: 'center', gap: 22 }}>
        <Img src={staticFile('logo_mark.png')} style={{ height: 132 }} />
        <span style={{ fontSize: 168, fontWeight: 900, lineHeight: 1, letterSpacing: '-0.06em', color: C.navy }}>연픽</span>
      </div>
      <div style={{ marginTop: 22, display: 'inline-flex', alignItems: 'center', gap: 12, fontSize: 26, fontWeight: 700, color: C.navy }}>
        <span style={{ padding: '6px 14px', borderRadius: 999, background: C.yellow, color: C.ink }}>데모 버전 출시</span>
        yonpick.duckdns.org
      </div>
    </div>
    <Screen />
  </AbsoluteFill>
)

/** 시간표 속 과목 칸: 과목명, 시간, 강의실, 아래에 지운 점수들과 고민 중인 점수 */
const BlockCard = ({ name, time, room, tries, now, tone, r, top }: Block) => {
  const t = TONES[tone]
  return (
    <div style={{ position: 'absolute', left: 0, top: 0, transform: `translate(-50%, -50%) rotate(${r}deg)`, whiteSpace: 'nowrap', padding: '14px 20px 12px 18px', borderRadius: 12, borderLeft: `8px solid ${t.bar}`, background: t.bg, color: t.ink, boxShadow: '0 12px 26px rgba(0,40,90,.16)' }}>
      <div style={{ fontSize: 23, fontWeight: 800, letterSpacing: '-0.04em' }}>{name}</div>
      <div style={{ marginTop: 4, fontSize: 16, fontWeight: 600, lineHeight: 1.35, opacity: 0.8 }}>
        {time}
        <br />
        {room}
      </div>
      <div style={{ marginTop: 8, paddingTop: 6, borderTop: `2px dashed ${t.bar}55`, display: 'flex', alignItems: 'baseline', gap: 8 }}>
        {tries.map((v) => (
          <span key={v} style={{ fontSize: 20, fontWeight: 700, opacity: 0.4, textDecoration: 'line-through', textDecorationColor: '#e5484d', textDecorationThickness: 3 }}>{v}</span>
        ))}
        <span style={{ fontSize: 34, fontWeight: 900, letterSpacing: '-0.04em' }}>
          {now}
          <span style={{ fontSize: 20 }}>점?</span>
        </span>
        {top && (
          <span style={{ marginLeft: 'auto', alignSelf: 'center', display: 'flex', flexDirection: 'column', gap: 3 }}>
            {['▲', '▼'].map((a) => (
              <span key={a} style={{ width: 30, height: 22, borderRadius: 6, background: '#fff', border: `2px solid ${t.bar}66`, display: 'grid', placeItems: 'center', fontSize: 11, color: t.bar }}>{a}</span>
            ))}
          </span>
        )}
      </div>
    </div>
  )
}

/** 말풍선 스티커. tail 은 꼬리가 붙는 쪽: 위·아래면 왼쪽 가까이, 왼쪽이면 세로 가운데 */
type StickerProps = { lines: [string, string]; left: number; top: number; rotate: number; tail: 'top' | 'bottom' | 'left'; bg: string }
const Sticker = ({ lines, left, top, rotate, tail, bg }: StickerProps) => (
  <div style={{ position: 'absolute', left, top, transform: `rotate(${rotate}deg)` }}>
    <div style={{ position: 'relative', padding: '22px 30px', borderRadius: 22, background: bg, border: `4px solid ${C.ink}`, boxShadow: `8px 8px 0 ${C.ink}`, fontSize: 40, fontWeight: 900, lineHeight: 1.25, letterSpacing: '-0.05em', textAlign: 'center', whiteSpace: 'nowrap' }}>
      {lines[0]}
      <br />
      {lines[1]}
      {/* 꼬리 */}
      <span
        style={{
          position: 'absolute', width: 34, height: 34, background: bg, transform: 'rotate(45deg) skew(8deg, 8deg)',
          ...(tail === 'top'
            ? { left: 46, top: -24, borderLeft: `4px solid ${C.ink}`, borderTop: `4px solid ${C.ink}` }
            : tail === 'bottom'
              ? { left: 46, bottom: -24, borderRight: `4px solid ${C.ink}`, borderBottom: `4px solid ${C.ink}` }
              : { left: -24, top: 'calc(50% - 17px)', borderLeft: `4px solid ${C.ink}`, borderBottom: `4px solid ${C.ink}` }),
        }}
      />
    </div>
  </div>
)

/** 오른쪽 아래: 실제 마일리지 배분 화면 (추천대로 건 상태). 브라우저 창, 오른쪽·아래로 잘려 나간다 */
const CROP = { x: 160, y: 270, w: 560, h: 560 } // 페이지 CSS px: 시간표 월~수 쪽
const WIN = { left: 660, top: 800, width: 480 }
const Screen = () => {
  const s = WIN.width / CROP.w
  return (
    <div style={{ position: 'absolute', left: WIN.left, top: WIN.top, width: WIN.width, borderRadius: '18px 0 0 0', overflow: 'hidden', border: `2px solid ${C.line}`, boxShadow: '0 20px 60px rgba(0,40,90,.18)', background: '#fff' }}>
      <div style={{ height: 34, display: 'flex', alignItems: 'center', gap: 7, padding: '0 14px', background: '#eef1f5', borderBottom: `1px solid ${C.line}` }}>
        {['#ff5f57', '#febc2e', '#28c840'].map((c) => (
          <span key={c} style={{ width: 11, height: 11, borderRadius: '50%', background: c }} />
        ))}
      </div>
      <div style={{ position: 'relative', height: CROP.h * s, overflow: 'hidden' }}>
        <Img src={staticFile('video4/04_mileage.png')} style={{ position: 'absolute', left: -CROP.x * s, top: -CROP.y * s, width: 1440 * s }} />
      </div>
    </div>
  )
}
