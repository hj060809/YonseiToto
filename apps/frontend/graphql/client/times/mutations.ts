import { gql } from '@/__generated__'

export const SAVE_TIME_PLAN = gql(`
  mutation SaveTimePlan($input: TimePlanInput!) {
    saveTimePlan(input: $input)
  }
`)
