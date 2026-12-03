import { ApolloClient, HttpLink, InMemoryCache } from '@apollo/client'

const client = new ApolloClient({
  // 환경 변수가 없으면 로컬 백엔드(client, 4000번)로 보낸다.
  // 없을 때 기본값 /graphql 로 가면 Next 가 404 를 돌려줘 학과 목록이 안 뜬다
  link: new HttpLink({
    uri: process.env.NEXT_PUBLIC_GRAPHQL_ENDPOINT ?? 'http://localhost:4000/graphql',
    // 로그인 세션 쿠키(HttpOnly)를 같이 보낸다
    credentials: 'include',
  }),
  cache: new InMemoryCache(),
})

export default client
