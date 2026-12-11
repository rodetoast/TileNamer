# STL V3 — (5) TileNamer 구현 화면

2026-12-11 · [실행 소스 08f6e22](https://github.com/rodetoast/TileNamer/commit/08f6e228332202c98b858a83a96d70e6189553a7) · Windows Qt 네이티브 플랫폼, 시스템 배율 150% · 소스 표시 v0.1.6. 합성 Aseprite 192×128 문서와 격리 설정을 사용했다.

| 화면 | 확인 항목 |
| --- | --- |
| [01 작업 공간 · Light](01-workspace-light.png) | 파일·검수·출력 분리, 맞춤 표시, 등록 결과와 출력 예정 수 |
| [07 최소 창 · Dark](07-workspace-dark-minimum.png) | 논리 1100×680, 타일시트 조작과 주요 버튼 접근 |
| [02 레이어·격자 · Light](02-aseprite-grid-light.png) | 두 합성 레이어, 현재 절단 격자, 감지 불확실과 수동 원점, 별도의 픽셀 보정 |
| [03 빈 미리보기 · Light](03-preview-empty-light.png) | 예시·진단 OFF, 실제 등록 0, 상세 기본 접힘 |
| [04 펼친 상세 · Light](04-preview-details-light.png) | 140 논리 px 이내 스크롤, 역할·셀 집계 |
| [05 Platform 미리보기 · Dark](05-preview-platform-dark.png) | 실제 타일 3역할 준비, 예시·진단 별도 투명도 |
| [06 도움말 · Dark](06-help-dark.png) | 실제 동작을 안내하는 도움말 |
| [08 제품 정보 · Dark](08-about-icon-dark.png) | 승인 원본에서 만든 제품 아이콘 사용 |
| [09 진단 · Dark](09-diagnostics-dark.png) | 규칙·예시·아이콘 확인과 Aseprite 탐색 구분, JSON 복사. 캡처용 실행에는 영구 로그를 활성화하지 않았다. |

[승인 UI 및 아이콘 원본](../../design-references/stl-v3/README.md) · [구현 전 화면](https://github.com/rodetoast/TileNamer/blob/5b4c93c227dfa68bbb848f07215da88b865ff191/docs/ui-reviews/stl-v3-baseline/README.md)
