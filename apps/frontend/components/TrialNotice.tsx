'use client'

import { useEffect, useState } from 'react'

// 임시: 시범 운영 안내. 정식으로 열 때 이 파일과 app/layout.tsx 의 <TrialNotice /> 를 지운다
const KEY = 'yonpick:trial-notice-seen'

/** 사이트에 처음 들어오면 시범 운영 안내를 띄운다. 닫으면 이 탭에서는 다시 띄우지 않는다 (sessionStorage). */
export function TrialNotice() {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (!sessionStorage.getItem(KEY)) setOpen(true)
  }, [])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && close()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  function close() {
    sessionStorage.setItem(KEY, '1')
    setOpen(false)
  }

  if (!open) return null
  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/40 p-4"
      onClick={(e) => e.target === e.currentTarget && close()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="trial-notice-title"
        className="w-full max-w-[440px] rounded-[16px] bg-white p-6 shadow-xl"
      >
        <p className="inline-flex rounded-full bg-[#fdf1d2] px-2.5 py-1 text-[12px] font-semibold text-[#8a5a00]">
          시범 운영 중
        </p>
        <h2 id="trial-notice-title" className="mt-3 text-[19px] font-bold text-ink">
          연픽은 아직 테스트 중이에요
        </h2>
        <ul className="mt-3 flex flex-col gap-2.5 text-[14px] leading-[1.6] text-ink">
          <li>기능과 계산 결과가 예고 없이 바뀔 수 있어요.</li>
          <li>
            2027-1학기 수강편람(개설 분반, 정원, 마일리지 상한)이 아직 나오지 않았어요. 그래서 시간표는{' '}
            <strong className="font-semibold">2026-1학기 개설 분반</strong>으로 만들고, 마일리지는{' '}
            <strong className="font-semibold">2026-1학기까지의 기록</strong>으로 계산해요.
          </li>
        </ul>
        <button
          type="button"
          autoFocus
          onClick={close}
          className="mt-6 h-11 w-full rounded-full bg-navy text-[15px] font-semibold text-white hover:bg-[#002a5a]"
        >
          확인했어요
        </button>
      </div>
    </div>
  )
}
