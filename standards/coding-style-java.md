# Coding Style — Java

- Java 21+, Spring Boot 3.x + WebFlux (Project Reactor)

## 코드 원칙
- 필드는 `final` 기본, setter 금지 — Immutable first
- 값 객체는 `record` 사용 (Java 16+)
- `Optional` 남용 금지 — 반환 타입에만, 필드·파라미터 금지
- Early return으로 중첩 최소화 (최대 3단계), 메서드 30줄 초과 시 분리
- 매직 넘버 → `static final` 상수

## 주석
- 최대한 남기지 않는다. 이름과 코드로 알 수 있는 내용은 쓰지 않는다.
- 남기는 것은 아래뿐이고 모두 한 줄이다. 한글 기반으로 쓰되 용어·식별자·짧은 영어 표현은 섞어도 된다.
  - 서비스 로직 단계: 여러 단계를 순서대로 하는 메서드에 `// 1. 서버 id 조회`, `// 2-1. volume type id 조회 + 볼륨 생성` 처럼 번호를 붙인다.
  - 지우면 다음 사람이 버그로 보고 고칠 만한 동작상 주의점(트랜잭션 경계, 예외를 올리지 않음, 취소돼도 끝까지 실행, 시간대, 순서 의존, 동시성, 민감정보 마스킹).
  - 외부 표준·벤더 규격 근거(RFC 등).
  - 꼭 필요한 결정: `// yy-mm-dd: <케이스> → <결정>`. 날짜는 확인된 것만 쓰고, 자세한 내용은 DECISIONS·WORK 문서에 둔다.
- 클래스·인터페이스·메서드·필드 Javadoc 은 쓰지 않는다(위 주의점이 있을 때만 한 줄).
- 쓰지 않는다: 요구사항·결정 번호(`BR-`, `AC-`, `ADR-`, `D-` 등), PRD·TASK·DECISIONS·REVIEW 같은 문서 이름과 참조, 리뷰 지적 번호, 결정 배경·대안 설명, 과거 상태 설명.
- 로그·예외 메시지 문자열은 주석이 아니므로 이 규칙으로 고치지 않는다.

## Reactor
- `Mono<T>` / `Flux<T>` 반환 타입 필수 (블로킹 반환 금지)
- Reactor 체인 내 블로킹 I/O 절대 금지 (`block()`, `Thread.sleep()` 등)
- 블로킹 작업 격리: `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`
- `subscribe()`는 진입점에서만, 체인 중간 호출 금지

## 예외
- 도메인 예외: sealed interface + record 구현체로 정의
- `@RestControllerAdvice`로 일괄 처리, 빈 catch 금지

## 빌드 / Lint
- Gradle Kotlin DSL 또는 Maven (`pom.xml`)
- Checkstyle 필수 (`google_checks.xml` 기반)
- 커밋 전 `./gradlew checkstyleMain` 또는 `mvn checkstyle:check` 통과
