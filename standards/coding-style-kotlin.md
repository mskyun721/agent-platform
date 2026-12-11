# Coding Style — Kotlin

- Kotlin 2.x / JVM 21+, Spring Boot 3.x + WebFlux

## 코드 원칙
- `val > var`, `data class` 기본 — Immutable first
- `!!` 사용 금지 (테스트 코드 예외), `?.let {}` 체인은 2단계까지
- Nullable 반환 대신 `Result<T>` 또는 sealed class 선호
- Early return으로 중첩 최소화 (최대 3단계), 함수 30줄 초과 시 분리
- 매직 넘버 → `companion object` 상수

## 주석
- 최대한 남기지 않는다. 이름과 코드로 알 수 있는 내용은 쓰지 않는다.
- 남기는 것은 아래뿐이고 모두 한 줄이다. 한글 기반으로 쓰되 용어·식별자·짧은 영어 표현은 섞어도 된다.
  - 서비스 로직 단계: 여러 단계를 순서대로 하는 메서드에 `// 1. 서버 id 조회`, `// 2-1. volume type id 조회 + 볼륨 생성` 처럼 번호를 붙인다.
  - 지우면 다음 사람이 버그로 보고 고칠 만한 동작상 주의점(트랜잭션 경계, 예외를 올리지 않음, 취소돼도 끝까지 실행, 시간대, 순서 의존, 동시성, 민감정보 마스킹).
  - 외부 표준·벤더 규격 근거(RFC 등).
  - 꼭 필요한 결정: `// yy-mm-dd: <케이스> → <결정>`. 날짜는 확인된 것만 쓰고, 자세한 내용은 DECISIONS·WORK 문서에 둔다.
- 클래스·인터페이스·메서드·프로퍼티 KDoc 은 쓰지 않는다(위 주의점이 있을 때만 한 줄).
- 쓰지 않는다: 요구사항·결정 번호(`BR-`, `AC-`, `ADR-`, `D-` 등), PRD·TASK·DECISIONS·REVIEW 같은 문서 이름과 참조, 리뷰 지적 번호, 결정 배경·대안 설명, 과거 상태 설명.
- 로그·예외 메시지 문자열은 주석이 아니므로 이 규칙으로 고치지 않는다.

## Coroutine
- Controller: `suspend fun` 또는 `coRouter`
- 블로킹 호출: `withContext(Dispatchers.IO)` 감싸기
- `GlobalScope` 금지, `runBlocking`은 테스트/main에서만

## 예외
- 도메인 예외: sealed class로 정의, `application/exception/` 에 모음
- `@RestControllerAdvice`로 일괄 처리, 빈 catch 금지

## 빌드 / Lint
- Gradle Kotlin DSL (`*.gradle.kts`), `buildSrc/` convention plugin, `libs.versions.toml`
- ktlint + detekt 필수 — 커밋 전 `./gradlew ktlintCheck detekt` 통과
