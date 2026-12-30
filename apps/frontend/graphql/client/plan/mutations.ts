import { gql } from '@/__generated__'

export const SAVE_COURSE_PLAN = gql(`
  mutation SaveCoursePlan($courses: [CourseChoiceInput!]!, $areas: [AreaChoiceInput!]!) {
    saveCoursePlan(courses: $courses, areas: $areas)
  }
`)
