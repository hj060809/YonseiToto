import { gql } from '@/__generated__'

export const COLLEGES = gql(`
  query Colleges {
    colleges {
      id
      name
      departments {
        id
        name
        collegeId
        engineDepartmentId
      }
    }
  }
`)

export const MILEAGE_BUDGET = gql(`
  query MileageBudget($departmentId: String!, $admissionYear: Int!, $grade: Int!) {
    mileageBudget(departmentId: $departmentId, admissionYear: $admissionYear, grade: $grade) {
      budget
      reason
      source
    }
  }
`)
