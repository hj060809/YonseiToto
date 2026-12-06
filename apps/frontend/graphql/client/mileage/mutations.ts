import { gql } from '@/__generated__'

export const SAVE_MILEAGE = gql(`
  mutation SaveMileage($timetableId: Int!, $bids: [MileageInput!]!) {
    saveMileage(timetableId: $timetableId, bids: $bids)
  }
`)
