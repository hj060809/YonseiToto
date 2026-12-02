import type { CodegenConfig } from '@graphql-codegen/cli'

const config: CodegenConfig = {
  schema: '../backend/schema.graphql',
  documents: ['./graphql/**/*.{ts,tsx}'],
  generates: {
    './__generated__/': { preset: 'client', presetConfig: { gqlTagName: 'gql' } },
  },
  ignoreNoDocuments: true,
}

export default config
