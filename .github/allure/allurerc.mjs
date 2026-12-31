// Allure 3 리포트 설정. `npx allure@3.34.1 generate -c .github/allure/allurerc.mjs` 로 쓴다.
// npx 로 받은 allure 는 이 파일 위치에서 import 할 수 없으므로 defineConfig 없이 객체를 그대로 내보낸다.
export default {
  // 읽는 데 필요 없는 정보는 숨긴다
  hideLabels: ["host", "thread", "framework", "language", "package", "suite", "parentSuite", "subSuite"],
  // 위에서부터 처음 맞는 카테고리에 들어간다
  categories: {
    rules: [
      {
        name: "알려진 문제",
        matchers: { statuses: ["skipped"], labels: { feature: "알려진 문제" } },
      },
      {
        name: "알려진 문제가 고쳐진 것 같음",
        matchers: { statuses: ["failed"], labels: { feature: "알려진 문제" } },
      },
      { name: "결과가 기대와 다름", matchers: { statuses: ["failed"] } },
      { name: "서버 문제", matchers: { statuses: ["broken"], message: "ServerProblem: " } },
      { name: "준비 단계나 테스트 코드 문제", matchers: { statuses: ["broken"] } },
    ],
  },
  plugins: {
    awesome: {
      options: {
        // 한 파일(index.html)로 만든다 — 여러 파일 리포트는 더블클릭으로 열면 데이터를 못 읽어 화면이 빈다
        singleFile: true,
        reportLanguage: "kr",
        groupBy: ["feature"],
      },
    },
  },
};
