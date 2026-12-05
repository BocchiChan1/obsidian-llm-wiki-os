# 400.resource/480.outbox — Unified Verified Deliverables & Public Release Hub
- 외부 협업자·기관·타 시스템에 전달하는 최종 검증 완료 단일 정본(`481.deliverables/481-001.pdf`~`481-005.notebooks`, `481-999.log`, `_superseded/`)과 공개 GitHub 아키텍처·블루프린트 배포 스테이징(`482.github/`, `941.raw` 이관 예외)을 통합 관리합니다.
- 모든 대외 출고 산출물은 본 폴더로 단일 정본화하며, 재발행 시 구버전은 `_superseded/`로 자동 격리하고 `,.py.outbox.map-sync.py` 및 `tsha`로 무결성을 검증합니다.
