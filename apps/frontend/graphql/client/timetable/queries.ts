import { gql } from '@/__generated__'

export const TIMETABLE_DRAFTS = gql(`
  query TimetableDrafts {
    timetableDrafts {
      id
      name
      year
      term
      candidate
      confirmed
      credits
      maxCredits
      updatedAt
      savedMileage
      courses {
        courseCodeId
        division
        title
        credits
        building
        code
        practiceDivision
        professors
        rooms
        source
        times {
          day
          period
          kind
        }
      }
    }
  }
`)

export const TIMETABLE_DRAFT = gql(`
  query TimetableDraft($id: Int!) {
    timetableDraft(id: $id) {
      id
      name
      year
      term
      candidate
      confirmed
      credits
      maxCredits
      updatedAt
      courses {
        courseCodeId
        division
        title
        credits
        building
        code
        practiceDivision
        professors
        rooms
        source
        times {
          day
          period
          kind
        }
      }
    }
  }
`)

// 저장하지 않은 새 시간표 (후보를 고른 뒤 편집 화면을 나가기 전까지). id 는 0
export const TIMETABLE_DRAFT_PREVIEW = gql(`
  query TimetableDraftPreview($sections: [DraftSectionInput!]!, $candidate: Int) {
    timetableDraftPreview(sections: $sections, candidate: $candidate) {
      id
      name
      year
      term
      candidate
      confirmed
      credits
      maxCredits
      updatedAt
      courses {
        courseCodeId
        division
        title
        credits
        building
        code
        practiceDivision
        professors
        rooms
        source
        times {
          day
          period
          kind
        }
      }
    }
  }
`)

export const COURSE_SECTIONS = gql(`
  query CourseSections($courseCodeId: Int!) {
    courseSections(courseCodeId: $courseCodeId) {
      courseCodeId
      division
      title
      credits
      building
      code
      practiceDivision
      professors
      rooms
      source
      times {
        day
        period
        kind
      }
    }
  }
`)
