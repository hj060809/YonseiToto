import { gql } from '@/__generated__'

export const SAVE_MILEAGE = gql(`
  mutation SaveMileage($bids: [MileageInput!]!) {
    saveMileage(bids: $bids)
  }
`)
