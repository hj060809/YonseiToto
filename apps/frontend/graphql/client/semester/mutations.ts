import { gql } from '@/__generated__'

export const SAVE_SEMESTER_STATUS = gql(`
  mutation SaveSemesterStatus($input: SemesterStatusInput!) {
    saveSemesterStatus(input: $input) {
      grade
      creditCompletionRate
      earnedBefPerAllowed
    }
  }
`)
