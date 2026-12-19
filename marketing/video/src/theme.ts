import { continueRender, delayRender, staticFile } from 'remotion'

// 카드뉴스(marketing/cardnews)와 같은 색
export const C = {
  navy: '#003876',
  blue: '#1f4fd8',
  ink: '#111827',
  muted: '#5b6474',
  line: '#e3e8ef',
  soft: '#f3f6fa',
  yellow: '#ffc629',
  green: '#1f9d3a',
}

export const FONT = "'Pretendard Variable', sans-serif"

// 글꼴을 다 불러온 뒤에 프레임을 찍는다
const wait = delayRender('Pretendard')
const face = new FontFace('Pretendard Variable', `url(${staticFile('PretendardVariable.woff2')})`, {
  weight: '45 920',
})
face.load().then((f) => {
  document.fonts.add(f)
  continueRender(wait)
})
