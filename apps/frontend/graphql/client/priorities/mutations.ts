import { gql } from '@/__generated__'

export const SAVE_PRIORITY_PLAN = gql(`
  mutation SavePriorityPlan($priorities: [String!]!, $allocation: String!, $anchor: String) {
    savePriorityPlan(priorities: $priorities, allocation: $allocation, anchor: $anchor)
  }
`)
