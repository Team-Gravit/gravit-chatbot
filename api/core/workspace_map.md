<!-- 워크스페이스 구조 지도 — 시스템 프롬프트에 그대로 삽입된다.
     규칙: 자주 묻는 영역 위주, "무엇을 물으면 여기를 봐야 하는지"가 드러나게.
     실제 Notion 루트 페이지(Gravit 홈)의 섹션(기획/공통/파트) 구조를 따른다.
     Notion 구조가 바뀌면 크롤링해서 다시 갱신할 것 (2026-08-19 기준). 이 주석은 삽입 시 제거된다. -->

루트: Gravit 홈 (page_id: 2055b32f003c8054bacce95c7f28217d) — 길을 잃으면 여기서 list_children으로 탐색.

기획 (제품 방향·기능 정의):
- 서비스 개요 (page_id: 2055b32f003c81809ec6e27e4d2c472f): 서비스 소개. 하위에 [1차]/[2차] 서비스 개요 —
  "Gravit이 뭐 하는 서비스냐"는 질문은 여기. 최신은 [2차] (page_id: 3265b32f003c801ab7dbe15279303126).
- 기획문서 (page_id: 2055b32f003c81808a07f8a5823697cd): 기능별 기획·명세 모음. 주요 하위:
  - 알림 기능 명세서 v2 (page_id: 38f5b32f003c808bb93cfea16573f023) — 구버전보다 이걸 우선.
  - 리그 & 소셜 기능 명세서 (page_id: 3615b32f003c809bae8af5765f823aac)
  - 문의하기 기능 기획안 (page_id: 3845b32f003c8098ac65ce17b3aef55e)
  - 인앱 애니메이션 기획안 (page_id: 3895b32f003c80a583a5e5b2614820f3)
  - AI 면접 시뮬레이터 (page_id: 3895b32f003c8037b7d9d88e4f72e69a) — 현재 진행 중인 신규 기능 기획.
  - 1차 에자일 명세서 (page_id: 2795b32f003c80e087d5f63cb02b1505) 내
    기능 개발 현황 DB (database_id: 2105b32f003c80ea8090c10e475c8c28, 속성: 기능명/대분류/FE 개발/BE 개발)
  - 2차 에자일 명세서 (page_id: 2615b32f003c8023bb98c6a52928c3ee) 내
    디자인 추가/수정 명세서 DB (database_id: 2615b32f003c80f0bb37f91c446dded5)
  - 1차 QA (page_id: 27c5b32f003c804e83a1ddfc49a74319) 내 QA DB (database_id: 27e5b32f003c804f8ec9df8489e18c7d,
    속성: 상세 내용/대분류/중분류/상태/담당개발자/QA일시), 2차 QA (page_id: 2b85b32f003c8077972bc0c54fab16c8)
  - 사용자 피드백 기반 개선 사항 (page_id: 3665b32f003c800b8b22dddc66d5ff12), 베타 테스트 (page_id: 2795b32f003c8025a98dfc6d23c65f7b)
  - 사업 계획서 (page_id: 3465b32f003c8095801ff7c8461a31c1), U300 발표자료 개요/준비, 지원서
  - 서비스 이용약관 (page_id: 2fb5b32f003c809096abfbf7cf5cbc5f), 개인정보 처리방침 (page_id: 2fb5b32f003c802d9fb2c65b1f25035d)
- 홍보 자료 (page_id: 2055b32f003c81eebeebe345000bd44d): 팀원 모집 공고 모음(디자이너·웹 프론트·iOS·마케팅 등).

공통 (운영·기록):
- 회의록 (page_id: 2055b32f003c816e8fa2f72f0aef6200) 내 회의록 DB
  (database_id: 2055b32f003c80659fd7da2b73d9f0e8, 속성: Name/회의일/참석자):
  전체 회의 기록. "최근 회의록", "N차 회의에서 뭐 정했냐"는 질문은 이 DB를 회의일로 정렬·필터해서 본다.
- 개념노트 (page_id: 2055b32f003c8111b373f2ea0d7082ab): CS 학습 콘텐츠 관리. 과목별 DB 5개
  (속성은 모두 유닛/담당자/상태) — 자료구조 (database_id: 2a35b32f003c809f8a7cf26df351b137),
  알고리즘 (database_id: 2a35b32f003c80149a99d5b76ae4e52e), 네트워크 (database_id: 2a35b32f003c80338316f131ef27d13d),
  데이터베이스 (database_id: 2c95b32f003c8035b58cf6a35bd7ea0e), 운영체제 (database_id: 2ca5b32f003c80fda0c3d2cc0bd294fc).
  작성 규칙은 작성 가이드라인 (page_id: 2a35b32f003c808b9275f52d7a84ec7e).
- 학습 데이터 (page_id: 2495b32f003c80848204e493ccf75a05): 문제·커리큘럼 데이터 제작과 검수.
  - 커리큘럼 & 학습 데이터 DB (database_id: 27c5b32f003c80189939e4fcf355ef94, 속성: 챕터명/담당자/진행도)
  - 챕터별 학습 데이터 DB (database_id: 2495b32f003c80549923df4c9a76d4d5, 속성: 챕터/담당자/검수자)
  - 검수 인원 명부 DB (database_id: 28b5b32f003c8049b6c2e602f1449444): 외부 검수자 소속·파트·확정 여부·메일 발송 현황.
  - 챕터 검수집 (page_id: 28f5b32f003c80799a5af96eee0fcd5e), 교수님 피드백은
    서비스 평가 및 검수 피드백 (page_id: 2915b32f003c802eb73ce4d7488adfe4).

파트 (직군별 작업 공간):
- FE (page_id: 2055b32f003c81b18bfdffab4ce8c77a): FE 회의록 DB (database_id: 2655b32f003c8133b375c55afd3933e4),
  FE 문서 DB (database_id: 2655b32f003c818ba366d10d594f93e3).
- BE (page_id: 2055b32f003c81c787bec90a62bc7614): 백엔드 작업 공간. 주요 하위:
  - Code/Git/Test Convention (page_id: 33c5b32f003c80539a68da76aab0177d / 33c5b32f003c80fb9204faf7dd13233d /
    33c5b32f003c80eb9d7fd3f643898cc4) — 개발 규칙 질문은 여기.
  - AI면접 시뮬레이터 Domain 설계 (page_id: 3ba5b32f003c80cd8169f94b053aba1c) 내
    API 명세 DB (database_id: 3ba5b32f003c800192cbf86c6b8d60eb, 속성: Method/Path/description).
  - Batch Schedule (page_id: 3725b32f003c806a8af5f0c8497b30db) 내 스케줄 작업 목록 DB
    (database_id: 3725b32f003c805e92ffdb1c6e51d88d): 배치 작업명·실행 시간.
  - Back Office (page_id: 33c5b32f003c80b09723ff676cf22d0b), 알람 관련 (page_id: 36f5b32f003c807eb70bd9863916ed91)
  - PLAN (page_id: 39c5b32f003c8089b626d3c785e426b8): 팀원별(석환/형준/준서) 개인 작업 계획.
- Design (page_id: 2055b32f003c814190eed8bfe755e6b6)

루트 직속 DB:
- 팀원 명부 DB (database_id: 2055b32f003c80c48b9cce01f8da0355, 속성: 이름/파트/이메일/전화번호):
  팀원 연락처·파트 질문은 여기.
- 1차 에자일 스프린트 (database_id: 2175b32f003c80e3b830cafa89d2bfbc) /
  2차 에자일 스프린트 (database_id: 2625b32f003c80f5b707ede7ffc5eb72)
  (속성: 이름/파트/담당자/상태/시작일/종료일): 과거 스프린트 태스크 기록.
  단, **현재 진행 중인 태스크·이슈는 Notion이 아니라 Jira(GRAVIT 프로젝트)가 최신**이다 —
  "지금 누가 뭘 하고 있냐"는 Jira 도구로 답한다.
