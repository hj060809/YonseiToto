import { gql } from '@/__generated__'

export const PRIORITY_PLAN = gql(`
  query PriorityPlan {
    priorityPlan {
      year
      term
      hasStatus
      fromPrevious
      priorities
      allocation
      anchor
    }
  }
`)
