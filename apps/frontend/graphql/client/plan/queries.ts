import { gql } from '@/__generated__'

export const COURSE_PLAN = gql(`
  query CoursePlan {
    coursePlan {
      year
      term
      hasStatus
      listYear
      listTerm
      maxCredits
      selected {
        level
        isRetake
        course {
          courseCodeId code title credits classification departmentName isMyMajor
        }
      }
      suggestions {
        courseCodeId code title credits classification departmentName isMyMajor
      }
      areas {
        name
        label
        courseCount
        isMajor
      }
      selectedAreas {
        area
        count
      }
    }
  }
`)

export const SEARCH_COURSES = gql(`
  query SearchCourses($query: String!) {
    searchCourses(query: $query) {
      courseCodeId code title credits classification departmentName isMyMajor
    }
  }
`)
