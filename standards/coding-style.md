# Coding Style Standard

언어별 파일을 직접 읽어라. 두 파일을 동시에 로드하지 말 것 (토큰 낭비).

## 네이밍
- 클래스/인터페이스: `PascalCase` / 메서드·변수: `camelCase` / 상수: `UPPER_SNAKE_CASE`
- 패키지: `lowercase.no.underscore`

| 언어 | 파일 |
|---|---|
| Kotlin | `standards/coding-style-kotlin.md` |
| Java | `standards/coding-style-java.md` |

언어 감지: 타겟 프로젝트의 `src/main/kotlin/` 또는 `src/main/java/` 존재 여부로 판별.
아래 공통 규칙은 언어 파일과 함께 적용한다. target `ARCHITECTURE.md` 와 다르면 그쪽이 우선이다.

## 공통 (JVM)
- 파일·클래스: 같은 호출자·비슷한 성격의 기능은 기존 서비스에 메서드로 넣는다. 클래스 이름은 영역, 기능은 메서드 이름. 목적이 뚜렷이 다르면 작아도 분리한다.
- 한 곳에서만 쓰는 짧은 로직을 private 메서드로 잘게 나누지 않는다.
- 모델(DTO·port 모델·결과 객체)은 API·용도별 파일로 나눈다. 작아도 합치지 않는다.
- 객체 → 객체 매핑은 대상 클래스의 팩토리(`from`/`of`)에 둔다. 서비스 private 매퍼·호출부 인라인 금지.
- 예외: 범용 `check`/`checkNotNull`/`error()`/`IllegalStateException` 대신 원인이 이름에 드러나는 예외. 사용자 흐름 실패는 오류 코드가 있는 예외.
- DB: 중복 방어는 unique key + insert 예외 처리(서비스 조회로 막지 않음). DB 접근은 `Repository`, 외부 호출은 `Port` 로 이름 짓는다. 쓰기는 트랜잭션 안에서, 반복 쿼리 대신 일괄 삭제·bulk insert.
