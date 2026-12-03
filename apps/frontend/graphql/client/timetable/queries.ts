import { gql } from '@/__generated__'

export const TIMETABLE_DRAFT = gql(`
  query TimetableDraft {
    timetableDraft {
      year
      term
      exists
      candidate
      confirmed
      credits
      maxCredits
      fake
      courses {
        courseCodeId
        division
        title
        credits
        building
        fakeTime
        source
        times {
          day
          period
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
      fakeTime
      source
      times {
        day
        period
      }
    }
  }
`)
